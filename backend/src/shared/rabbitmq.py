"""
Publicación y consumo de eventos `turno.*` en RabbitMQ (contrato de la semana 10).

El publicador está protegido con las tres defensas, en este orden (ver
docs/resiliencia.md, donde está el experimento y el motivo de cada número):

  circuit breaker (pybreaker)
    └─ timeout total de la operación (_con_tope)
         └─ reintentos SOLO al conectar (tenacity)
              └─ publish con confirmación del broker

Por qué así:
- El evento es accesorio para quien lo dispara: el turno ya quedó guardado en
  Postgres antes de publicar. Si RabbitMQ no contesta, /queue/join NO debe
  esperarlo; se degrada (sin push ni historial inmediato), no se cae.
- Reintentar el publish en sí podría duplicar el evento (el broker pudo
  recibirlo y perderse solo la confirmación). Por eso solo se reintenta la
  conexión, que es repetible. Igual el reenvío es "al menos una vez": los
  consumidores son idempotentes (INSERT ... ON CONFLICT DO NOTHING en M5).
- Mientras el circuito está abierto el evento no se pierde: va a una lista en
  Redis y reenviar_pendientes() lo publica cuando el broker vuelve. El estado
  vive fuera del proceso, así que cualquier copia del backend puede reenviarlo.
"""
import asyncio
import json
import os
from typing import Awaitable, Callable, TypeVar

import aio_pika
import pybreaker
import redis.asyncio as aioredis
from aio_pika import DeliveryMode, ExchangeType, Message
from aio_pika.abc import AbstractConnection, AbstractExchange
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

RABBITMQ_URL = (
    f"amqp://{os.getenv('RABBITMQ_USER', 'guest')}:"
    f"{os.getenv('RABBITMQ_PASS', 'guest')}@"
    f"{os.getenv('RABBITMQ_HOST', 'localhost')}:"
    f"{os.getenv('RABBITMQ_PORT', '5672')}/"
)
EXCHANGE_NAME = "comedor"

# Valores por defecto; compose.yaml los expone como variables. El motivo de
# cada número está en docs/resiliencia.md.
PUBLISH_TIMEOUT_S   = float(os.getenv("RABBITMQ_PUBLISH_TIMEOUT_S", "2"))
CONNECT_ATTEMPTS    = int(os.getenv("RABBITMQ_CONNECT_ATTEMPTS", "3"))
BREAKER_FAIL_MAX    = int(os.getenv("RABBITMQ_BREAKER_FAIL_MAX", "5"))
BREAKER_RESET_S     = float(os.getenv("RABBITMQ_BREAKER_RESET_S", "30"))
REENVIO_INTERVALO_S = 5

PENDIENTES_KEY  = "rabbitmq:eventos_pendientes"
PENDIENTES_MAX  = 10_000     # tope para que una caída larga no llene la RAM de Redis
REDIS_TIMEOUT_S = 1         # socket_timeout del cliente de respaldo

# Un breaker por proceso: con varios workers de uvicorn cada uno aprende solo.
# Con 5 fallas por worker el costo extra es acotado; compartirlo en Redis se
# justifica recién si hay muchas copias.
breaker = pybreaker.CircuitBreaker(
    fail_max=BREAKER_FAIL_MAX,
    reset_timeout=BREAKER_RESET_S,
    exclude=[asyncio.CancelledError],  # el cliente que cuelga no es culpa del broker
    name="rabbitmq",
)

# Una sola conexión de publicación por proceso (antes se abría una por evento).
_pub_conn: AbstractConnection | None = None
_pub_exchange: AbstractExchange | None = None
_pub_lock = asyncio.Lock()

# Conexión robusta de los consumidores M4/M5 (se reconecta sola).
_connection: aio_pika.RobustConnection | None = None

T = TypeVar("T")


async def _con_tope(coro: Awaitable[T], segundos: float) -> T:
    """
    Corre `coro` en SU PROPIA tarea y deja de esperarla a los `segundos`.

    Si una librería se traga la cancelación (aiormq lo hace cuando se la corta
    a mitad de conectar), el estado de cancelación de la tarea que llama queda
    intacto. Solo se usa para RabbitMQ: los comandos de Redis NO se cortan
    desde afuera (ver _get_redis).
    """
    tarea = asyncio.ensure_future(coro)
    # Si la tarea termina con error después de abandonarla, se consume aquí
    # para no ensuciar el log con "Task exception was never retrieved".
    tarea.add_done_callback(lambda t: t.cancelled() or t.exception())
    try:
        hechas, _ = await asyncio.wait({tarea}, timeout=segundos)
    except asyncio.CancelledError:
        tarea.cancel()
        raise
    if not hechas:
        tarea.cancel()
        raise TimeoutError(f"sin respuesta en {segundos}s")
    return tarea.result()


async def get_connection() -> aio_pika.RobustConnection:
    global _connection
    if _connection is None or _connection.is_closed:
        _connection = await aio_pika.connect_robust(RABBITMQ_URL)
    return _connection


async def _conectar() -> tuple[AbstractConnection, AbstractExchange]:
    conn = await aio_pika.connect(RABBITMQ_URL)
    channel = await conn.channel()  # publisher confirms activados por defecto
    exchange = await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.TOPIC, durable=True)
    return conn, exchange


async def _get_exchange() -> AbstractExchange:
    global _pub_conn, _pub_exchange
    async with _pub_lock:
        if _pub_exchange is None or _pub_conn is None or _pub_conn.is_closed:
            async for intento in AsyncRetrying(
                retry=retry_if_exception_type((OSError, aio_pika.exceptions.AMQPConnectionError)),
                stop=stop_after_attempt(CONNECT_ATTEMPTS),
                wait=wait_exponential_jitter(initial=0.1, max=0.5),
                reraise=True,
            ):
                with intento:
                    _pub_conn, _pub_exchange = await _conectar()
        return _pub_exchange


async def _descartar_conexion() -> None:
    global _pub_conn, _pub_exchange
    conn, _pub_conn, _pub_exchange = _pub_conn, None, None
    if conn is not None and not conn.is_closed:
        try:
            await _con_tope(conn.close(), 1)
        except Exception:
            pass


async def _publicar(routing_key: str, body: bytes) -> None:
    exchange = await _get_exchange()
    await exchange.publish(
        Message(body=body, delivery_mode=DeliveryMode.PERSISTENT),
        routing_key=routing_key,
    )


async def _publicar_protegido(routing_key: str, body: bytes) -> None:
    """Lanza CircuitBreakerError (circuito abierto), TimeoutError o el error del broker."""
    with breaker.calling():
        try:
            await _con_tope(_publicar(routing_key, body), PUBLISH_TIMEOUT_S)
        except Exception:
            # La conexión puede haber quedado a medias: la próxima se rehace.
            await _descartar_conexion()
            raise


_respaldo: aioredis.Redis | None = None


def _get_redis() -> aioredis.Redis:
    """
    Cliente Redis PROPIO del respaldo de eventos, con timeouts de socket.

    Por qué no el de ws_bus ni un tope externo (medido en el Lab 11): cortar un
    comando de Redis desde afuera deja su conexión marcada para reconectar, y
    redis-py 8 la desconecta dentro de ConnectionPool.release() SIN soltar el
    lock del pool, esperando wait_closed() sin límite (socket_connect_timeout
    era None). Todos los comandos siguientes del cliente hacían fila en ese
    lock: el LPUSH del respaldo vencía siempre y se perdían 9-14 de 20 eventos.
    Con socket_timeout redis-py corta solo y limpio. No se le pone al cliente de
    ws_bus porque su pubsub.listen() espera mensajes indefinidamente.
    """
    global _respaldo
    if _respaldo is None:
        _respaldo = aioredis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            decode_responses=True,
            socket_timeout=REDIS_TIMEOUT_S,
            socket_connect_timeout=REDIS_TIMEOUT_S,
        )
    return _respaldo


async def _guardar_pendiente(routing_key: str, payload: dict) -> None:
    evento = json.dumps({"routing_key": routing_key, "payload": payload})
    try:
        r = _get_redis()
        await r.lpush(PENDIENTES_KEY, evento)
        await r.ltrim(PENDIENTES_KEY, 0, PENDIENTES_MAX - 1)
    except Exception as e:
        # Sin Redis tampoco hay sesiones: el sistema ya está caído por otro lado.
        print(f"[RabbitMQ] Evento '{routing_key}' PERDIDO: tampoco se pudo guardar en Redis ({e!r})")


async def publish(routing_key: str, payload: dict) -> bool:
    """
    Publica un evento. Nunca lanza ni espera más de PUBLISH_TIMEOUT_S.
    Retorna False si el evento quedó pendiente (se reenviará cuando el broker vuelva).
    """
    try:
        await _publicar_protegido(routing_key, json.dumps(payload).encode())
        return True
    except pybreaker.CircuitBreakerError:
        motivo = "circuito abierto"
    except Exception as e:
        motivo = str(e) or repr(e)
    print(f"[RabbitMQ] '{routing_key}' queda pendiente ({motivo}); circuito={breaker.current_state}")
    await _guardar_pendiente(routing_key, payload)
    return False


async def reenviar_pendientes() -> int:
    """Reenvía los eventos pendientes, del más viejo al más nuevo. Retorna cuántos salieron."""
    r = _get_redis()
    enviados = 0
    while True:
        raw = await r.rpop(PENDIENTES_KEY)
        if raw is None:
            return enviados
        evento = json.loads(raw)
        try:
            # Pasa por el mismo breaker: con el circuito abierto falla al
            # instante, y vencido reset_timeout este reenvío ES la prueba
            # del estado semiabierto aunque no haya peticiones de usuarios.
            await _publicar_protegido(evento["routing_key"], json.dumps(evento["payload"]).encode())
            enviados += 1
        except Exception:
            await r.rpush(PENDIENTES_KEY, raw)  # vuelve a su lugar (el más viejo)
            return enviados


async def reenviar_pendientes_loop() -> None:
    """Tarea de fondo, una por worker (RPOP es atómico: no se reparten dos veces)."""
    while True:
        await asyncio.sleep(REENVIO_INTERVALO_S)
        try:
            n = await reenviar_pendientes()
            if n:
                print(f"[RabbitMQ] Reenviados {n} eventos pendientes")
        except Exception as e:
            print(f"[RabbitMQ] Reenvío de pendientes falló: {e!r}")


async def estado() -> dict:
    """Para /health: estado del circuito y eventos esperando."""
    try:
        pendientes = await _get_redis().llen(PENDIENTES_KEY)
    except Exception:
        pendientes = None
    return {"circuito": breaker.current_state, "fallas_seguidas": breaker.fail_counter,
            "eventos_pendientes": pendientes}


async def start_consumer(
    queue_name:   str,
    routing_keys: list[str],
    handler:      Callable,
) -> None:
    conn    = await get_connection()
    channel = await conn.channel()
    await channel.set_qos(prefetch_count=10)
    exchange = await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.TOPIC, durable=True)
    queue    = await channel.declare_queue(queue_name, durable=True)
    for key in routing_keys:
        await queue.bind(exchange, key)
    await queue.consume(handler)
    print(f"[RabbitMQ] '{queue_name}' escuchando: {routing_keys}")
