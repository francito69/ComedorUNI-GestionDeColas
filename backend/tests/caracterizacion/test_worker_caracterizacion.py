import asyncio
from unittest.mock import AsyncMock

import pytest

from backend.src.modules.colas import worker


def test_evento_base_agrega_timestamp_y_preserva_payload():
    resultado = worker._evento_base({"evento": "turno.llamado", "codigo": "20230001A"})

    assert resultado["evento"] == "turno.llamado"
    assert resultado["codigo"] == "20230001A"
    assert isinstance(resultado["timestamp"], str)
    assert "T" in resultado["timestamp"]


def test_ciclo_inactividad_sin_lock_no_ejecuta_acciones(monkeypatch):
    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=False))
    cancelar_mock = monkeypatch.setattr(worker, "cancelar_inactivos", lambda: [])
    _ = cancelar_mock

    ejecutado = asyncio.run(worker.ejecutar_ciclo_inactividad())

    assert ejecutado is False


def test_ciclo_inactividad_cancela_y_llama_turnos(monkeypatch):
    sesiones = []
    eventos = []

    async def fake_publish_to_session(codigo, payload):
        sesiones.append((codigo, payload))

    async def fake_publish(routing_key, payload):
        eventos.append((routing_key, payload))

    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=True))
    monkeypatch.setattr(
        worker,
        "cancelar_inactivos",
        lambda: [{"codigo": "20230001A", "turno_dia_id": 10, "push_token": "tok-1"}],
    )
    monkeypatch.setattr(worker, "get_turno_dias_en_servicio", lambda: [10])
    monkeypatch.setattr(
        worker,
        "llamar_siguiente",
        lambda turno_dia_id: [
            {"codigo": "20230002B", "numero_turno": 5, "push_token": "tok-2"}
        ],
    )
    monkeypatch.setattr(worker, "publish_to_session", fake_publish_to_session)
    monkeypatch.setattr(worker, "publish", fake_publish)

    ejecutado = asyncio.run(worker.ejecutar_ciclo_inactividad())

    assert ejecutado is True
    assert sesiones == [
        (
            "20230001A",
            {
                "type": "cancelado",
                "mensaje": "Tu turno fue cancelado por inactividad.",
            },
        ),
        (
            "20230002B",
            {
                "type": "llamado",
                "turno": 5,
                "mensaje": "¡Es tu turno! Confirma en los próximos 3 minutos.",
            },
        ),
    ]
    assert [e[0] for e in eventos] == ["turno.cancelado", "turno.llamado"]
    assert eventos[0][1]["codigo"] == "20230001A"
    assert eventos[0][1]["turno_dia_id"] == 10
    assert eventos[1][1]["codigo"] == "20230002B"
    assert eventos[1][1]["numero_turno"] == 5


def test_ciclo_inactividad_captura_excepcion_sin_propagar(monkeypatch):
    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=True))

    def falla():
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(worker, "cancelar_inactivos", falla)

    ejecutado = asyncio.run(worker.ejecutar_ciclo_inactividad())

    assert ejecutado is True


def test_ciclo_servicio_activo_sin_lock_retorna_false(monkeypatch):
    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=False))

    ejecutado = asyncio.run(worker.ejecutar_ciclo_servicio_activo())

    assert ejecutado is False


def test_ciclo_servicio_activo_publica_snapshot(monkeypatch):
    broadcasts = []

    async def fake_broadcast(payload):
        broadcasts.append(payload)

    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=True))
    monkeypatch.setattr(worker, "active_service_payload", lambda: {"activos": 3})
    monkeypatch.setattr(worker, "publish_broadcast", fake_broadcast)

    ejecutado = asyncio.run(worker.ejecutar_ciclo_servicio_activo())

    assert ejecutado is True
    assert broadcasts == [{"activos": 3}]


def test_ciclo_servicio_activo_captura_excepcion(monkeypatch):
    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=True))

    def falla():
        raise RuntimeError("error payload")

    monkeypatch.setattr(worker, "active_service_payload", falla)

    ejecutado = asyncio.run(worker.ejecutar_ciclo_servicio_activo())

    assert ejecutado is True


# ── Casos borde (propuestos con IA, ver docs/bitacora-ia.md) ────────────────

def _registrar_salidas(monkeypatch):
    """Reemplaza los efectos externos del worker y devuelve lo que se envió."""
    salidas = {"sesiones": [], "eventos": [], "locks": []}

    async def fake_try_acquire(nombre, ttl):
        salidas["locks"].append((nombre, ttl))
        return True

    async def fake_publish_to_session(codigo, payload):
        salidas["sesiones"].append((codigo, payload))

    async def fake_publish(routing_key, payload):
        salidas["eventos"].append((routing_key, payload))
        return True

    monkeypatch.setattr(worker, "try_acquire", fake_try_acquire)
    monkeypatch.setattr(worker, "publish_to_session", fake_publish_to_session)
    monkeypatch.setattr(worker, "publish", fake_publish)
    monkeypatch.setattr(worker, "cancelar_inactivos", lambda: [])
    monkeypatch.setattr(worker, "get_turno_dias_en_servicio", lambda: [])
    return salidas


def test_ciclo_inactividad_sin_lock_no_toca_bd_ni_publica(monkeypatch):
    salidas = _registrar_salidas(monkeypatch)
    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=False))

    def no_debe_llamarse():
        raise AssertionError("no debe consultar la BD sin lock")

    monkeypatch.setattr(worker, "cancelar_inactivos", no_debe_llamarse)
    monkeypatch.setattr(worker, "get_turno_dias_en_servicio", no_debe_llamarse)

    assert asyncio.run(worker.ejecutar_ciclo_inactividad()) is False
    assert salidas["sesiones"] == [] and salidas["eventos"] == []


def test_locks_usan_nombre_y_ttl_menor_al_intervalo(monkeypatch):
    salidas = _registrar_salidas(monkeypatch)
    monkeypatch.setattr(worker, "active_service_payload", lambda: {})
    monkeypatch.setattr(worker, "publish_broadcast", AsyncMock())

    asyncio.run(worker.ejecutar_ciclo_inactividad())
    asyncio.run(worker.ejecutar_ciclo_servicio_activo())

    assert salidas["locks"] == [("inactivity_worker", 55), ("active_service_worker", 12)]


def test_ciclo_inactividad_listas_vacias_no_publica(monkeypatch):
    salidas = _registrar_salidas(monkeypatch)

    assert asyncio.run(worker.ejecutar_ciclo_inactividad()) is True
    assert salidas["sesiones"] == [] and salidas["eventos"] == []


def test_cancelado_sin_push_token_publica_none(monkeypatch):
    salidas = _registrar_salidas(monkeypatch)
    monkeypatch.setattr(
        worker, "cancelar_inactivos", lambda: [{"codigo": "20230001A", "turno_dia_id": 10}]
    )

    asyncio.run(worker.ejecutar_ciclo_inactividad())

    (routing_key, evento), = salidas["eventos"]
    assert routing_key == "turno.cancelado"
    assert evento["push_token"] is None
    assert evento["evento"] == "turno.cancelado"
    assert "timestamp" in evento


def test_llamado_sin_push_token_corta_el_resto_del_ciclo(monkeypatch):
    # Conducta actual: llamado["push_token"] lanza KeyError, el except general
    # lo atrapa y los llamados siguientes no se notifican en este ciclo.
    salidas = _registrar_salidas(monkeypatch)
    monkeypatch.setattr(worker, "get_turno_dias_en_servicio", lambda: [10])
    monkeypatch.setattr(
        worker,
        "llamar_siguiente",
        lambda turno_dia_id: [
            {"codigo": "20230002B", "numero_turno": 5},
            {"codigo": "20230003C", "numero_turno": 6, "push_token": "tok-3"},
        ],
    )

    assert asyncio.run(worker.ejecutar_ciclo_inactividad()) is True
    assert salidas["sesiones"] == [] and salidas["eventos"] == []


def test_fallo_en_publish_to_session_corta_el_resto_del_ciclo(monkeypatch):
    # Conducta actual: un error de Redis a mitad de la lista deja sin aviso a
    # los cancelados restantes y no auto-llama a nadie en este ciclo.
    salidas = _registrar_salidas(monkeypatch)
    monkeypatch.setattr(
        worker,
        "cancelar_inactivos",
        lambda: [
            {"codigo": "20230001A", "turno_dia_id": 10},
            {"codigo": "20230002B", "turno_dia_id": 10},
        ],
    )
    monkeypatch.setattr(worker, "get_turno_dias_en_servicio", lambda: [10])
    monkeypatch.setattr(
        worker,
        "llamar_siguiente",
        lambda turno_dia_id: [{"codigo": "20230003C", "numero_turno": 7, "push_token": None}],
    )

    async def publish_to_session_falla_en_el_segundo(codigo, payload):
        if codigo == "20230002B":
            raise ConnectionError("redis caido")
        salidas["sesiones"].append((codigo, payload))

    monkeypatch.setattr(worker, "publish_to_session", publish_to_session_falla_en_el_segundo)

    assert asyncio.run(worker.ejecutar_ciclo_inactividad()) is True
    assert [c for c, _ in salidas["sesiones"]] == ["20230001A"]
    assert [r for r, _ in salidas["eventos"]] == ["turno.cancelado"]


def test_varios_dias_en_servicio_notifica_en_orden_con_su_turno_dia(monkeypatch):
    salidas = _registrar_salidas(monkeypatch)
    monkeypatch.setattr(worker, "get_turno_dias_en_servicio", lambda: [10, 20])
    llamados = {
        10: [
            {"codigo": "A", "numero_turno": 1, "push_token": "t-a"},
            {"codigo": "B", "numero_turno": 2, "push_token": None},
        ],
        20: [{"codigo": "C", "numero_turno": 1, "push_token": "t-c"}],
    }
    monkeypatch.setattr(worker, "llamar_siguiente", lambda turno_dia_id: llamados[turno_dia_id])

    asyncio.run(worker.ejecutar_ciclo_inactividad())

    assert [c for c, _ in salidas["sesiones"]] == ["A", "B", "C"]
    assert [
        (e["codigo"], e["numero_turno"], e["push_token"], e["turno_dia_id"])
        for _, e in salidas["eventos"]
    ] == [("A", 1, "t-a", 10), ("B", 2, None, 10), ("C", 1, "t-c", 20)]


def test_error_en_try_acquire_se_propaga_y_detiene_el_worker(monkeypatch):
    # Conducta actual: try_acquire está fuera del try; si Redis falla, la
    # excepción sale del bucle y la tarea del worker termina.
    esperas = []

    async def fake_sleep(segundos):
        esperas.append(segundos)

    monkeypatch.setattr(worker.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(worker, "try_acquire", AsyncMock(side_effect=ConnectionError("redis caido")))

    for bucle in (worker.inactivity_worker, worker.active_service_worker):
        with pytest.raises(ConnectionError):
            asyncio.run(bucle())

    assert esperas == [60, 15]


def test_servicio_activo_difunde_siempre_aunque_no_cambie(monkeypatch):
    enviados = []

    async def fake_broadcast(payload):
        enviados.append(payload)

    monkeypatch.setattr(worker, "try_acquire", AsyncMock(return_value=True))
    monkeypatch.setattr(worker, "active_service_payload", lambda: {"activos": 3})
    monkeypatch.setattr(worker, "publish_broadcast", fake_broadcast)

    asyncio.run(worker.ejecutar_ciclo_servicio_activo())
    asyncio.run(worker.ejecutar_ciclo_servicio_activo())

    assert enviados == [{"activos": 3}, {"activos": 3}]
