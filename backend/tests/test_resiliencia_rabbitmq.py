"""
Comportamiento del publicador de eventos ante un RabbitMQ que falla
(docs/resiliencia.md). Sin broker real: se reemplaza la conexión por dobles
que cuelgan, fallan o funcionan, y el buffer de Redis por una lista en memoria.
"""
import asyncio
import json
import time

import pybreaker
import pytest

from backend.src.shared import rabbitmq as rmq


class RedisFalso:
    def __init__(self):
        self.lista: list[str] = []

    async def lpush(self, _key, valor):
        self.lista.insert(0, valor)

    async def ltrim(self, _key, _ini, _fin):
        pass

    async def rpop(self, _key):
        return self.lista.pop() if self.lista else None

    async def rpush(self, _key, valor):
        self.lista.append(valor)

    async def llen(self, _key):
        return len(self.lista)


class ExchangeFalso:
    def __init__(self):
        self.publicados: list[str] = []

    async def publish(self, message, routing_key):
        self.publicados.append(routing_key)


@pytest.fixture
def entorno(monkeypatch):
    redis = RedisFalso()
    llamadas = {"conectar": 0}
    monkeypatch.setattr(rmq, "_get_redis", lambda: redis)
    monkeypatch.setattr(rmq, "PUBLISH_TIMEOUT_S", 0.2)
    monkeypatch.setattr(rmq, "breaker", pybreaker.CircuitBreaker(
        fail_max=2, reset_timeout=60, exclude=[asyncio.CancelledError]))

    def usar(comportamiento):
        async def _get_exchange():
            llamadas["conectar"] += 1
            return await comportamiento()
        monkeypatch.setattr(rmq, "_get_exchange", _get_exchange)

    return redis, llamadas, usar


def test_broker_colgado_no_cuelga_la_peticion_y_guarda_el_evento(entorno):
    redis, _, usar = entorno

    async def colgado():
        await asyncio.sleep(30)

    usar(colgado)
    t0 = time.perf_counter()
    ok = asyncio.run(rmq.publish("turno.encolado", {"numero_turno": 1}))
    assert ok is False
    assert time.perf_counter() - t0 < 1, "el timeout no cortó la espera"
    assert json.loads(redis.lista[0]) == {"routing_key": "turno.encolado", "payload": {"numero_turno": 1}}


def test_circuito_abierto_responde_al_instante_sin_tocar_el_broker(entorno):
    redis, llamadas, usar = entorno

    async def caido():
        raise ConnectionError("broker caído")

    usar(caido)
    for i in range(2):  # fail_max = 2 → la segunda falla abre el circuito
        asyncio.run(rmq.publish("turno.encolado", {"numero_turno": i}))
    assert rmq.breaker.current_state == pybreaker.STATE_OPEN

    antes = llamadas["conectar"]
    ok = asyncio.run(rmq.publish("turno.encolado", {"numero_turno": 99}))
    assert ok is False
    assert llamadas["conectar"] == antes, "con el circuito abierto no se debe llamar al broker"
    assert len(redis.lista) == 3, "ningún evento se pierde: los tres quedan pendientes"


def test_eventos_pendientes_se_reenvian_cuando_el_broker_vuelve(entorno):
    redis, _, usar = entorno
    redis.lista = [json.dumps({"routing_key": f"turno.k{i}", "payload": {}}) for i in (3, 2, 1)]
    exchange = ExchangeFalso()

    async def sano():
        return exchange

    usar(sano)
    reenviados = asyncio.run(rmq.reenviar_pendientes())
    assert reenviados == 3
    assert exchange.publicados == ["turno.k1", "turno.k2", "turno.k3"], "se reenvían del más viejo al más nuevo"
    assert redis.lista == []


def test_si_el_broker_sigue_caido_el_pendiente_vuelve_a_la_cola(entorno):
    redis, _, usar = entorno
    redis.lista = [json.dumps({"routing_key": "turno.encolado", "payload": {}})]

    async def caido():
        raise ConnectionError("broker caído")

    usar(caido)
    assert asyncio.run(rmq.reenviar_pendientes()) == 0
    assert len(redis.lista) == 1


def test_libreria_que_se_traga_la_cancelacion_no_contamina_al_que_llama():
    """_con_tope aísla al que llama de una librería que ignora el cancel (como aiormq al conectar)."""
    async def terca():
        for _ in range(3):
            try:
                await asyncio.sleep(0.3)
            except asyncio.CancelledError:
                pass  # se traga la cancelación y sigue

    async def escenario():
        with pytest.raises(TimeoutError):
            await rmq._con_tope(terca(), 0.1)
        # La misma tarea sigue sana: un timeout posterior se comporta normal.
        async with asyncio.timeout(1):
            await asyncio.sleep(0.01)
        assert asyncio.current_task().cancelling() == 0

    t0 = time.perf_counter()
    asyncio.run(escenario())
    assert time.perf_counter() - t0 < 2
