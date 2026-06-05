from ...shared.db import get_db_conn


def upsert_estudiante(
    codigo: str,
    nombres: str,
    apellido_paterno: str,
    apellido_materno: str,
    email: str,
    foto_base64: str,
) -> None:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO estudiantes
                    (codigo, nombres, apellido_paterno, apellido_materno, email, foto_base64)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                (codigo, nombres, apellido_paterno, apellido_materno, email, foto_base64),
            )
        conn.commit()
    finally:
        conn.close()


def get_foto(codigo: str) -> str | None:
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT foto_base64 FROM estudiantes WHERE codigo = %s", (codigo,)
            )
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()
