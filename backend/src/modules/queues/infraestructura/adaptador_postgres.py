from ....shared.db import get_db_conn
from ..domain.puertos import RepositorioTurnos


class RepositorioTurnosPostgres(RepositorioTurnos):
    def __init__(self, connection_factory=get_db_conn, close_connection=True):
        self.connection_factory = connection_factory
        self.close_connection = close_connection

    def asignar_siguiente(self, estudiante_id, turno_dia_id):
        conn = self.connection_factory()
        try:
            with conn.cursor() as cur:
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
                numero_turno = cur.fetchone()[0]

                cur.execute(
                    """
                    INSERT INTO turnos (estudiante_id, turno_dia_id, numero_turno)
                    VALUES (%s, %s, %s) RETURNING numero_turno
                    """,
                    (estudiante_id, turno_dia_id, numero_turno),
                )
                numero_asignado = cur.fetchone()[0]
            conn.commit()
            return numero_asignado
        except Exception:
            conn.rollback()
            raise
        finally:
            if self.close_connection:
                conn.close()
