import os
import threading
from contextlib import contextmanager

import psycopg2
import psycopg2.extensions
import psycopg2.pool
import pybreaker

_pool: psycopg2.pool.ThreadedConnectionPool | None = None
_pool_init_lock = threading.Lock()

# Circuit breaker al TOMAR conexión (docs/resiliencia.md). Medido en el Lab 11:
# con Postgres caído cada intento de conexión tarda ~4 s (el DNS de "postgres"
# no resuelve) y ThreadedConnectionPool los crea dentro de su lock, así que 10
# peticiones hacían fila: 10 × 4 s, varias pasaban los 30 s. Con el circuito
# abierto se responde 503 al instante (handler en main.py) en vez de hacer fila.
# PoolError (pool lleno) es sobrecarga, no caída: no abre el circuito.
db_breaker = pybreaker.CircuitBreaker(
    fail_max=int(os.getenv("DB_BREAKER_FAIL_MAX", "3")),
    reset_timeout=float(os.getenv("DB_BREAKER_RESET_S", "10")),
    exclude=[psycopg2.pool.PoolError],
    name="postgres",
)


class _PooledConnectionProxy:
    """
    Envuelve una conexión real tomada del pool. Todo se delega a la conexión
    real vía __getattr__ (cursor(), commit(), rollback(), .closed, etc.);
    solo close() se comporta distinto: en vez de cerrar físicamente, la
    devuelve al pool para que otro request la reuse.

    Importante: NO se puede lograr esto subclaseando psycopg2.extensions.connection
    y sobreescribiendo close() ahí — el propio pool, al recibir una conexión
    con putconn(), a veces necesita cerrarla físicamente de verdad (p. ej. si
    ya hay suficientes conexiones libres) y para eso llama conn.close() sobre
    el objeto real; si ese objeto fuera nuestra subclase, esa llamada
    dispararía nuestro override de nuevo y putconn() se reentraría sobre un
    lock no reentrante. Por eso el wrapper vive por fuera, en un objeto que
    el pool nunca ve ni gestiona directamente.
    """

    __slots__ = ("_conn",)

    def __init__(self, conn):
        object.__setattr__(self, "_conn", conn)

    def close(self) -> None:
        conn = object.__getattribute__(self, "_conn")
        _get_pool().putconn(conn)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "_conn"), name)

    def __setattr__(self, name, value):
        setattr(object.__getattribute__(self, "_conn"), name, value)

    def __enter__(self):
        return object.__getattribute__(self, "_conn").__enter__()

    def __exit__(self, exc_type, exc, tb):
        return object.__getattribute__(self, "_conn").__exit__(exc_type, exc, tb)


def _get_pool() -> psycopg2.pool.ThreadedConnectionPool:
    global _pool
    if _pool is None:
        # Double-checked locking: sin esto, dos threads que llegan aquí a la
        # vez (típico en el arranque, con varios requests concurrentes en el
        # threadpool de FastAPI) verían _pool is None simultáneamente y cada
        # uno crearía su PROPIA instancia de ThreadedConnectionPool — solo la
        # última en asignar `global _pool` sobrevive, y las conexiones que el
        # otro thread ya tomó de su pool "perdedor" quedan huérfanas: al
        # cerrarlas, _get_pool() ya apunta a otro pool que nunca las registró
        # (PoolError: trying to put unkeyed connection).
        with _pool_init_lock:
            if _pool is None:
                host     = os.getenv("DB_HOST", "localhost")
                port     = int(os.getenv("DB_PORT", "5432"))
                dbname   = os.getenv("DB_NAME", "comedor_uni")
                user     = os.getenv("DB_USER", "postgres")
                password = os.getenv("DB_PASSWORD", "postgres")
                minconn  = int(os.getenv("DB_POOL_MIN", "1"))
                maxconn  = int(os.getenv("DB_POOL_MAX", "20"))
                # Sin esto libpq espera lo que diga el TCP del sistema operativo
                # (minutos) si Postgres no contesta. Ver docs/resiliencia.md.
                connect_timeout = int(os.getenv("DB_CONNECT_TIMEOUT_S", "3"))
                print(f"[DB] Creando pool ({minconn}-{maxconn}) hacia {host}:{port}/{dbname} como {user}")
                _pool = psycopg2.pool.ThreadedConnectionPool(
                    minconn, maxconn,
                    host=host, port=port, dbname=dbname, user=user, password=password,
                    connect_timeout=connect_timeout,
                )
    return _pool


def get_db_conn() -> psycopg2.extensions.connection:
    """
    Toma una conexión del pool singleton (mismo patrón que get_redis() en
    redis_store.py). El código llamador sigue haciendo conn.close() al
    terminar, tal como antes — eso ahora libera la conexión de vuelta al
    pool en vez de cerrarla físicamente.
    """
    return _PooledConnectionProxy(db_breaker.call(_tomar_conexion))


def _tomar_conexion() -> psycopg2.extensions.connection:
    pool = _get_pool()
    conn = pool.getconn()
    if conn.closed:
        # El servidor pudo haber matado esta conexión (timeout, reinicio).
        # La descartamos del pool y pedimos una nueva.
        pool.putconn(conn, close=True)
        conn = pool.getconn()
    return conn


@contextmanager
def db_conn():
    """Conexión única reutilizable dentro de un bloque with. Uso:
        with db_conn() as conn:
            resultado_a = funcion_a(conn=conn)
            resultado_b = funcion_b(conn=conn)
    """
    conn = get_db_conn()
    try:
        yield conn
    finally:
        conn.close()
