from datetime import date, datetime
from typing import Optional

from ...shared.db import get_db_conn

PING_TIMEOUT_SECONDS = 180  # 3 minutos


# ── turno_dia ────────────────────────────────────────────────────────────────

def get_turno_dia_activo(conn=None) -> Optional[dict]:
    """
    Retorna el turno_dia vigente según la hora actual.
    Un turno está activo si hora_apertura <= ahora <= hora_cierre.
    Acepta conn externo para reutilizar la misma conexión en el WS handler.
    """
    ahora = datetime.now().time()
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                """
                SELECT td.id, td.config_id, tc.tipo,
                       COALESCE(td.hora_apertura, tc.hora_apertura) AS hora_apertura,
                       tc.hora_inicio,
                       COALESCE(td.hora_cierre,   tc.hora_cierre)   AS hora_cierre,
                       COALESCE(td.raciones_max,  tc.raciones_max)  AS raciones_max
                FROM turno_dia td
                JOIN turnos_config tc ON tc.id = td.config_id
                WHERE td.fecha    = CURRENT_DATE
                  AND td.abierto  = TRUE
                  AND tc.activo   = TRUE
                  AND COALESCE(td.hora_apertura, tc.hora_apertura) <= %s
                  AND COALESCE(td.hora_cierre,   tc.hora_cierre)   >= %s
                """,
                (ahora, ahora),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                "id": row[0], "config_id": row[1], "tipo": row[2],
                "hora_apertura": row[3], "hora_inicio": row[4],
                "hora_cierre": row[5], "raciones_max": row[6],
            }
    finally:
        if conn is None:
            _conn.close()


def get_turno_dia_id(config_id: int, conn=None) -> Optional[int]:
    """Obtiene el turno_dia de hoy para el config dado. Lo crean los admins."""
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM turno_dia WHERE config_id = %s AND fecha = CURRENT_DATE AND abierto = TRUE",
                (config_id,),
            )
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        if conn is None:
            _conn.close()


def servicio_iniciado(turno_dia: dict) -> bool:
    """True si ya empezó la atención (hora_inicio <= ahora)."""
    return datetime.now().time() >= turno_dia["hora_inicio"]


# ── turnos ───────────────────────────────────────────────────────────────────

def get_estudiante_id(codigo: str, conn=None) -> Optional[int]:
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute("SELECT id FROM estudiantes WHERE codigo = %s", (codigo,))
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        if conn is None:
            _conn.close()


def get_push_token(codigo: str) -> Optional[str]:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT push_token FROM estudiantes WHERE codigo = %s", (codigo,))
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def save_push_token(codigo: str, token: str) -> None:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE estudiantes SET push_token = %s WHERE codigo = %s",
                (token, codigo),
            )
        conn.commit()
    finally:
        conn.close()


def raciones_usadas(turno_dia_id: int) -> int:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) FROM turnos
                WHERE turno_dia_id = %s AND estado != 'CANCELADO'
                """,
                (turno_dia_id,),
            )
            return cur.fetchone()[0]
    finally:
        conn.close()


def get_turno_activo_por_codigo(codigo: str) -> Optional[dict]:
    """Busca el turno activo del estudiante en el día de hoy sin importar el horario."""
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.numero_turno, t.estado
                FROM turnos t
                JOIN turno_dia td ON td.id = t.turno_dia_id
                JOIN estudiantes e ON e.id = t.estudiante_id
                WHERE e.codigo = %s
                  AND td.fecha = CURRENT_DATE
                  AND t.estado NOT IN ('CANCELADO', 'ATENDIDO')
                LIMIT 1
                """,
                (codigo,),
            )
            row = cur.fetchone()
            return {"id": row[0], "numero_turno": row[1], "estado": row[2]} if row else None
    finally:
        conn.close()


def cancelar_turno(turno_id: int) -> None:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE turnos SET estado='CANCELADO', cancelado_at=NOW()
                WHERE id = %s AND estado NOT IN ('ATENDIDO', 'CANCELADO')
                """,
                (turno_id,),
            )
        conn.commit()
    finally:
        conn.close()


def turno_existente(estudiante_id: int, turno_dia_id: int) -> Optional[dict]:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, numero_turno, estado FROM turnos
                WHERE estudiante_id = %s AND turno_dia_id = %s
                  AND estado != 'CANCELADO'
                """,
                (estudiante_id, turno_dia_id),
            )
            row = cur.fetchone()
            return {"id": row[0], "numero_turno": row[1], "estado": row[2]} if row else None
    finally:
        conn.close()


def siguiente_numero(turno_dia_id: int, raciones_max: int = 0) -> int:
    """Posición de llegada individual: MAX + 1."""
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COALESCE(MAX(numero_turno), 0) + 1 FROM turnos WHERE turno_dia_id = %s",
                (turno_dia_id,),
            )
            return cur.fetchone()[0]
    finally:
        conn.close()


import math

def calcular_turno_asignado(numero_turno: int, raciones_max: int) -> int:
    """Turno grupo al que pertenece una posición dada (1–10)."""
    batch_size = max(1, math.ceil(raciones_max / 10))
    return math.ceil(numero_turno / batch_size)


def get_raciones_max_turno_dia(turno_dia_id: int) -> int:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(td.raciones_max, tc.raciones_max)
                FROM turno_dia td
                JOIN turnos_config tc ON tc.id = td.config_id
                WHERE td.id = %s
                """,
                (turno_dia_id,),
            )
            row = cur.fetchone()
            return row[0] if row else 100
    finally:
        conn.close()


def crear_turno(estudiante_id: int, turno_dia_id: int, numero: int) -> int:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO turnos (estudiante_id, turno_dia_id, numero_turno)
                VALUES (%s, %s, %s) RETURNING id
                """,
                (estudiante_id, turno_dia_id, numero),
            )
            turno_id = cur.fetchone()[0]
        conn.commit()
        return turno_id
    finally:
        conn.close()


def posicion_en_cola(turno_dia_id: int, numero_turno: int) -> int:
    """Cuántas personas están adelante en la cola (aún ESPERANDO)."""
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) FROM turnos
                WHERE turno_dia_id = %s AND estado = 'ESPERANDO'
                  AND numero_turno < %s
                """,
                (turno_dia_id, numero_turno),
            )
            return cur.fetchone()[0]
    finally:
        conn.close()


def get_turno_actual(turno_dia_id: int) -> int:
    """Último número ATENDIDO."""
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(MAX(numero_turno), 0) FROM turnos
                WHERE turno_dia_id = %s AND estado = 'ATENDIDO'
                """,
                (turno_dia_id,),
            )
            return cur.fetchone()[0]
    finally:
        conn.close()


def get_turno_by_codigo(codigo: str, turno_dia_id: int, conn=None) -> Optional[dict]:
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.numero_turno, t.estado, t.llamado_at, tc.tipo
                FROM turnos t
                JOIN turno_dia td ON td.id = t.turno_dia_id
                JOIN turnos_config tc ON tc.id = td.config_id
                JOIN estudiantes e ON e.id = t.estudiante_id
                WHERE e.codigo = %s AND t.turno_dia_id = %s
                  AND t.estado != 'CANCELADO'
                """,
                (codigo, turno_dia_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {"id": row[0], "numero_turno": row[1], "estado": row[2],
                    "llamado_at": row[3], "tipo": row[4]}
    finally:
        if conn is None:
            _conn.close()


def confirmar_turno(turno_id: int, estado_actual: str, conn=None) -> str:
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            if estado_actual == "LLAMADO":
                cur.execute(
                    "UPDATE turnos SET estado='ATENDIDO', confirmado_at=NOW() WHERE id=%s",
                    (turno_id,),
                )
                nuevo = "ATENDIDO"
            else:
                cur.execute(
                    "UPDATE turnos SET ultimo_ping=NOW() WHERE id=%s",
                    (turno_id,),
                )
                nuevo = "ESPERANDO"
        _conn.commit()
        return nuevo
    finally:
        if conn is None:
            _conn.close()


# ── llamar siguiente (auto-advance) ─────────────────────────────────────────

def llamar_siguiente(turno_dia_id: int, conn=None) -> list[dict]:
    """
    Llama a todos los alumnos del siguiente turno-grupo.
    El grupo se determina por la posición mínima ESPERANDO y el batch_size
    (raciones_max / 10). Solo actúa si no hay nadie en LLAMADO.
    """
    import math
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM turnos WHERE turno_dia_id=%s AND estado='LLAMADO'",
                (turno_dia_id,),
            )
            if cur.fetchone()[0] > 0:
                return []

            cur.execute(
                """
                SELECT COALESCE(td.raciones_max, tc.raciones_max)
                FROM turno_dia td
                JOIN turnos_config tc ON tc.id = td.config_id
                WHERE td.id = %s
                """,
                (turno_dia_id,),
            )
            raciones_max = (cur.fetchone() or [100])[0]
            batch_size = max(1, math.ceil(raciones_max / 10))

            cur.execute(
                "SELECT MIN(numero_turno) FROM turnos WHERE turno_dia_id=%s AND estado='ESPERANDO'",
                (turno_dia_id,),
            )
            row = cur.fetchone()
            if not row or row[0] is None:
                return []
            min_pos = row[0]

            turno_grupo = math.ceil(min_pos / batch_size)
            pos_inicio  = (turno_grupo - 1) * batch_size + 1
            pos_fin     = turno_grupo * batch_size

            cur.execute(
                """
                UPDATE turnos t SET estado='LLAMADO', llamado_at=NOW(), ultimo_ping=NOW()
                FROM estudiantes e
                WHERE t.estudiante_id = e.id
                  AND t.turno_dia_id = %s
                  AND t.numero_turno BETWEEN %s AND %s
                  AND t.estado = 'ESPERANDO'
                RETURNING t.id, t.numero_turno, e.codigo, e.push_token
                """,
                (turno_dia_id, pos_inicio, pos_fin),
            )
            llamados = [
                {"turno_id": r[0], "numero_turno": r[1], "codigo": r[2], "push_token": r[3],
                 "turno_grupo": turno_grupo}
                for r in cur.fetchall()
            ]
        _conn.commit()
        return llamados
    finally:
        if conn is None:
            _conn.close()


# ── inactividad ──────────────────────────────────────────────────────────────

def get_turno_hoy_por_codigo(codigo: str) -> Optional[dict]:
    """
    Busca el turno activo (ESPERANDO o LLAMADO) del estudiante para hoy,
    sin requerir que haya una ventana de servicio activa en este momento.
    """
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.numero_turno, t.estado, t.llamado_at,
                       tc.tipo, td.id AS turno_dia_id
                FROM turnos t
                JOIN turno_dia td ON td.id = t.turno_dia_id
                JOIN turnos_config tc ON tc.id = td.config_id
                JOIN estudiantes e ON e.id = t.estudiante_id
                WHERE e.codigo = %s
                  AND td.fecha = CURRENT_DATE
                  AND t.estado != 'CANCELADO'
                ORDER BY t.numero_turno ASC
                LIMIT 1
                """,
                (codigo,),
            )
            row = cur.fetchone()
            if not row:
                return None
            return {
                "id": row[0], "numero_turno": row[1], "estado": row[2],
                "llamado_at": row[3], "tipo": row[4], "turno_dia_id": row[5],
            }
    finally:
        conn.close()


def get_turnos_a_notificar() -> list[dict]:
    """
    Turnos LLAMADO sin ping en los últimos 3 min.
    Solo se notifica a quien ya fue llamado (necesita confirmar su presencia).
    Los tickets ESPERANDO no requieren ping activo.
    """
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.estado, e.codigo, e.push_token, t.numero_turno
                FROM turnos t
                JOIN estudiantes e ON e.id = t.estudiante_id
                JOIN turno_dia td ON td.id = t.turno_dia_id
                WHERE t.estado = 'LLAMADO'
                  AND t.ultimo_ping < NOW() - INTERVAL '3 minutes'
                  AND td.fecha = CURRENT_DATE
                """
            )
            return [
                {"id": r[0], "estado": r[1], "codigo": r[2],
                 "push_token": r[3], "numero_turno": r[4]}
                for r in cur.fetchall()
            ]
    finally:
        conn.close()


def cancelar_inactivos() -> list[str]:
    """
    Cancela solo turnos LLAMADO sin respuesta en 3 min.
    Los tickets ESPERANDO no se cancelan automáticamente: el usuario
    puede tener el app en segundo plano y su lugar en la cola se mantiene
    hasta que sea su turno.
    """
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE turnos t SET estado='CANCELADO', cancelado_at=NOW()
                FROM estudiantes e
                WHERE t.estudiante_id = e.id
                  AND t.estado = 'LLAMADO'
                  AND t.ultimo_ping < NOW() - INTERVAL '3 minutes'
                RETURNING e.codigo, t.turno_dia_id
                """
            )
            rows = cur.fetchall()
        conn.commit()
        return [{"codigo": r[0], "turno_dia_id": r[1]} for r in rows]
    finally:
        conn.close()


def get_turno_dias_en_servicio() -> list[int]:
    """turno_dia IDs donde ya empezó la atención (hora_inicio <= ahora <= hora_cierre)."""
    ahora = datetime.now().time()
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT td.id FROM turno_dia td
                JOIN turnos_config tc ON tc.id = td.config_id
                WHERE td.fecha   = CURRENT_DATE
                  AND td.abierto = TRUE
                  AND tc.hora_inicio <= %s
                  AND COALESCE(td.hora_cierre, tc.hora_cierre) >= %s
                """,
                (ahora, ahora),
            )
            return [r[0] for r in cur.fetchall()]
    finally:
        conn.close()
