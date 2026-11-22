import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from backend.src.shared import rabbitmq
from backend.src.modules.colas import worker


def respaldo_simulado(monkeypatch):
    redis = Mock()
    redis.lpush = AsyncMock()
    redis.ltrim = AsyncMock()
    monkeypatch.setattr(rabbitmq, '_get_redis', lambda: redis)
    monkeypatch.setattr(rabbitmq, '_publicar_protegido',
                        AsyncMock(side_effect=ConnectionError('broker no disponible')))
    return redis


def test_fallo_de_publicacion_guarda_pendiente_sin_propagar(monkeypatch, capsys):
    redis = respaldo_simulado(monkeypatch)

    assert asyncio.run(rabbitmq.publish('turno.cancelado', {'codigo': '101'})) is False

    redis.lpush.assert_awaited_once()
    redis.ltrim.assert_awaited_once_with(rabbitmq.PENDIENTES_KEY, 0, rabbitmq.PENDIENTES_MAX - 1)
    salida = capsys.readouterr().out
    assert 'turno.cancelado' in salida
    assert 'queda pendiente' in salida


def test_broker_y_respaldo_caidos_registran_perdida(monkeypatch, capsys):
    redis = respaldo_simulado(monkeypatch)
    redis.lpush.side_effect = ConnectionError('redis no disponible')

    assert asyncio.run(rabbitmq.publish('turno.cancelado', {'codigo': '101'})) is False

    assert 'PERDIDO' in capsys.readouterr().out
    redis.ltrim.assert_not_called()


def test_worker_continua_tras_fallo_de_publicacion(monkeypatch, capsys):
    monkeypatch.setattr(worker.asyncio, 'sleep', AsyncMock(side_effect=[None, asyncio.CancelledError()]))
    monkeypatch.setattr(worker, 'try_acquire', AsyncMock(return_value=True))
    cancelar = Mock(return_value=[{'codigo': '101', 'turno_dia_id': 1}])
    monkeypatch.setattr(worker, 'cancelar_inactivos', cancelar)
    notificar = AsyncMock()
    monkeypatch.setattr(worker, 'publish_to_session', notificar)
    redis = respaldo_simulado(monkeypatch)
    monkeypatch.setattr(worker, 'get_turno_dias_en_servicio', lambda: [1])
    siguiente = Mock(return_value=[])
    monkeypatch.setattr(worker, 'llamar_siguiente', siguiente)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(worker.inactivity_worker())

    cancelar.assert_called_once()
    notificar.assert_awaited_once()
    redis.lpush.assert_awaited_once()
    siguiente.assert_called_once_with(1)
    assert 'turno.cancelado' in capsys.readouterr().out
