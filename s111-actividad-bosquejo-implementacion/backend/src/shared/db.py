import os
import psycopg2

def get_db_conn() -> psycopg2.extensions.connection:
    host     = os.getenv("DB_HOST", "localhost")
    port     = int(os.getenv("DB_PORT", "5432"))
    dbname   = os.getenv("DB_NAME", "comedor_uni")
    user     = os.getenv("DB_USER", "postgres")
    print(f"[DB] Conectando a {host}:{port}/{dbname} como {user}")
    return psycopg2.connect(host=host, port=port, dbname=dbname, user=user,
                            password=os.getenv("DB_PASSWORD", "postgres"))
