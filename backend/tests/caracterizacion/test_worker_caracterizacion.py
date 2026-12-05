import asyncio
from unittest.mock import AsyncMock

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
