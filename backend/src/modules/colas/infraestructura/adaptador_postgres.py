from contextlib import contextmanager

from ....shared.db import get_db_conn
from ..domain.puertos import RepositorioTurnos


class RepositorioTurnosPostgres(RepositorioTurnos):
    def __init__(self, conn=None):
        self._conexion_externa = conn
        self._conn = None

    @contextmanager
    def bloquear(self, turno_dia_id):
        conn = self._conexion_externa or get_db_conn()
        self._conn = conn
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM turno_dia WHERE id = %s FOR UPDATE", (turno_dia_id,))
                if cur.fetchone() is None:
                    raise ValueError(f"turno_dia_id {turno_dia_id} no existe")
            yield
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._conn = None
            if self._conexion_externa is None:
                conn.close()

    def obtener_disponibilidad(self, turno_dia_id):
        with self._conn.cursor() as cur:
            cur.execute("""
                SELECT COALESCE(td.raciones_max, tc.raciones_max),
                       (SELECT COUNT(*) FROM turnos t
                        WHERE t.turno_dia_id = td.id AND t.estado != 'CANCELADO')
                FROM turno_dia td JOIN turnos_config tc ON tc.id = td.config_id
                WHERE td.id = %s
            """, (turno_dia_id,))
            return cur.fetchone()

    def tiene_turno(self, estudiante_id, turno_dia_id):
        with self._conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM turnos
                    WHERE estudiante_id = %s AND turno_dia_id = %s
                      AND estado != 'CANCELADO'
                )
            """, (estudiante_id, turno_dia_id))
            return cur.fetchone()[0]

    def obtener_ultimo_numero(self, turno_dia_id):
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT COALESCE(MAX(numero_turno), 0) FROM turnos WHERE turno_dia_id = %s",
                (turno_dia_id,),
            )
            return cur.fetchone()[0]

    def guardar(self, estudiante_id, turno_dia_id, numero_turno):
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO turnos (estudiante_id, turno_dia_id, numero_turno) VALUES (%s, %s, %s) RETURNING numero_turno",
                (estudiante_id, turno_dia_id, numero_turno),
            )
            return cur.fetchone()[0]
