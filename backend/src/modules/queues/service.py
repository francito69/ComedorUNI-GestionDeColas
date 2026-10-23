from datetime import date, datetime
from typing import Optional
from zoneinfo import ZoneInfo

from ...shared.db import get_db_conn

TOLERANCIA_LLAMADO_SECONDS = 180  # plazo para confirmar desde que te llaman
LIMA_TZ = ZoneInfo("America/Lima")


def fecha_lima() -> date:
    return datetime.now(LIMA_TZ).date()


def ensure_turno_dia_hoy() -> None:
    """Crea los turno_dia del día Lima si no existen. Se llama al arrancar el backend."""
    hoy = fecha_lima()
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, tipo, raciones_max FROM turnos_config WHERE activo = TRUE")
            configs = cur.fetchall()
            for config_id, tipo, raciones_max in configs:
                cur.execute(
                    "INSERT INTO turno_dia (config_id, fecha, raciones_max) VALUES (%s, %s, %s) ON CONFLICT (config_id, fecha) DO NOTHING",
                    (config_id, hoy, raciones_max),
                )
                print(f"[Setup] turno_dia {tipo} {hoy} — OK")
        conn.commit()
    finally:
        conn.close()


# ── turno_dia ────────────────────────────────────────────────────────────────

def get_turnos_dia_activos(conn=None) -> list[dict]:
    """
    Retorna todos los turno_dia vigentes según la hora actual.
    Un turno está activo si hora_apertura <= ahora <= hora_cierre.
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
                WHERE td.fecha    = %s
                  AND td.abierto  = TRUE
                  AND tc.activo   = TRUE
                  AND COALESCE(td.hora_apertura, tc.hora_apertura) <= %s
                  AND COALESCE(td.hora_cierre,   tc.hora_cierre)   >= %s
                """,
                (fecha_lima(), ahora, ahora),
            )
            rows = cur.fetchall()
            return [
                {
                    "id": r[0], "config_id": r[1], "tipo": r[2],
                    "hora_apertura": r[3], "hora_inicio": r[4],
                    "hora_cierre": r[5], "raciones_max": r[6],
                }
                for r in rows
            ]
    finally:
        if conn is None:
            _conn.close()


def get_turno_dia_activo(conn=None) -> Optional[dict]:
    """Compatibilidad: retorna el primer turno activo (para WS y confirm)."""
    turnos = get_turnos_dia_activos(conn)
    return turnos[0] if turnos else None


def active_service_payload(conn=None) -> dict:
    """
    Snapshot serializable de los turnos activos. Usado por GET /queue/active-service
    y por el WebSocket público /queue/ws/active-service (snapshot inicial + broadcast
    cuando cambia, ver active_service_worker en worker.py).
    """
    turnos = get_turnos_dia_activos(conn)
    if not turnos:
        return {"activo": False, "turnos": []}
    return {
        "activo": True,
        "turnos": [
            {
                "tipo":        t["tipo"],
                "hora_inicio": str(t["hora_inicio"]),
                "hora_cierre": str(t["hora_cierre"]),
            }
            for t in turnos
        ],
    }


def get_turno_dia_activo_por_tipo(tipo: str, conn=None) -> Optional[dict]:
    turnos = get_turnos_dia_activos(conn)
    for t in turnos:
        if t["tipo"] == tipo:
            return t
    return None


def get_turno_dia_id(config_id: int, conn=None) -> Optional[int]:
    """Obtiene el turno_dia de hoy para el config dado. Lo crean los admins."""
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM turno_dia WHERE config_id = %s AND fecha = %s AND abierto = TRUE",
                (config_id, fecha_lima()),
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


def get_turno_activo_por_codigo(codigo: str, conn=None) -> Optional[dict]:
    """Busca el turno activo del estudiante en el día de hoy sin importar el horario."""
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.id, t.numero_turno, t.estado, t.turno_dia_id, tc.tipo
                FROM turnos t
                JOIN turno_dia td ON td.id = t.turno_dia_id
                JOIN turnos_config tc ON tc.id = td.config_id
                JOIN estudiantes e ON e.id = t.estudiante_id
                WHERE e.codigo = %s
                  AND td.fecha = %s
                  AND t.estado NOT IN ('CANCELADO', 'ATENDIDO')
                LIMIT 1
                """,
                (codigo, fecha_lima()),
            )
            row = cur.fetchone()
            return {
                "id": row[0], "numero_turno": row[1], "estado": row[2],
                "turno_dia_id": row[3], "tipo": row[4],
            } if row else None
    finally:
        if conn is None:
            _conn.close()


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


import math

def calcular_turno_asignado(posicion: int, raciones_max: int) -> int:
    """Turno grupo (1–10) que corresponde a una posición de llegada."""
    batch_size = max(1, math.ceil(raciones_max / 10))
    return math.ceil(posicion / batch_size)


def turno_asignado_de(turno_id: int, raciones_max: int, conn=None) -> int:
    """
    Grupo de comedor de un turno ATENDIDO según el ORDEN EN QUE CONFIRMÓ, no su
    número de cola: quien confirma tarde (lo pasaron mientras no respondía)
    entra al grupo que se está atendiendo en ese momento, sin recuperar su
    lugar original ni desplazar a quienes ya confirmaron.
    """
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM turnos t
                JOIN turnos yo ON yo.id = %s
                WHERE t.turno_dia_id = yo.turno_dia_id
                  AND t.estado = 'ATENDIDO'
                  AND (t.confirmado_at, t.id) <= (yo.confirmado_at, yo.id)
                """,
                (turno_id,),
            )
            orden = cur.fetchone()[0]
        if orden < 1:
            raise ValueError(f"el turno {turno_id} no está ATENDIDO")
        return calcular_turno_asignado(orden, raciones_max)
    finally:
        if conn is None:
            _conn.close()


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


def crear_turno(estudiante_id: int, turno_dia_id: int, conn=None) -> int:
    """Calcula y crea el siguiente turno dentro de una transacción mutex sobre turno_dia."""
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM turno_dia WHERE id = %s FOR UPDATE",
                (turno_dia_id,),
            )
            if cur.fetchone() is None:
                raise ValueError(f"turno_dia_id {turno_dia_id} no existe")

            cur.execute(
                """
                SELECT COALESCE(MAX(numero_turno), 0) + 1
                FROM turnos
                WHERE turno_dia_id = %s
                """,
                (turno_dia_id,),
            )
            numero_generado = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO turnos (estudiante_id, turno_dia_id, numero_turno)
                VALUES (%s, %s, %s) RETURNING numero_turno
                """,
                (estudiante_id, turno_dia_id, numero_generado),
            )
            numero = cur.fetchone()[0]
        _conn.commit()
        return numero
    finally:
        if conn is None:
            _conn.close()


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
                  AND td.fecha = %s
                  AND t.estado != 'CANCELADO'
                ORDER BY t.numero_turno ASC
                LIMIT 1
                """,
                (codigo, fecha_lima()),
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


def cancelar_inactivos() -> list[dict]:
    """
    Cancela los turnos LLAMADO que no confirmaron dentro de los 3 minutos
    contados desde que fueron llamados. El plazo es fijo: los pings de la app
    no lo extienden (solo "Confirmar presencia" salva el turno).
    Los turnos ESPERANDO no se cancelan: su lugar se mantiene aunque la app
    esté en segundo plano.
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
                  AND t.llamado_at < NOW() - make_interval(secs => %s)
                RETURNING e.codigo, t.turno_dia_id, e.push_token
                """,
                (TOLERANCIA_LLAMADO_SECONDS,),
            )
            rows = cur.fetchall()
        conn.commit()
        return [{"codigo": r[0], "turno_dia_id": r[1], "push_token": r[2]} for r in rows]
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
                WHERE td.fecha   = %s
                  AND td.abierto = TRUE
                  AND tc.hora_inicio <= %s
                  AND COALESCE(td.hora_cierre, tc.hora_cierre) >= %s
                """,
                (fecha_lima(), ahora, ahora),
            )
            return [r[0] for r in cur.fetchall()]
    finally:
        conn.close()
