import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest

from backend.src.shared import ws_bus


@pytest.mark.parametrize('canal,conectado', [
    (ws_bus.CHANNEL_SESSION, True),
    (ws_bus.CHANNEL_SESSION, False),
    (ws_bus.CHANNEL_BROADCAST, False),
])
def test_listener_entrega_solo_a_las_conexiones_locales(monkeypatch, canal, conectado):
    contenido = {'type': 'llamado', 'turno': 7}
    payload = {'codigo': '101', 'message': contenido} if canal == ws_bus.CHANNEL_SESSION else contenido

    async def mensajes():
        yield {'type': 'message', 'channel': canal, 'data': json.dumps(payload)}
        raise asyncio.CancelledError()

    pubsub = Mock()
    pubsub.subscribe = AsyncMock()
    pubsub.listen = mensajes
    cliente = Mock()
    cliente.pubsub.return_value = pubsub
    monkeypatch.setattr(ws_bus, '_get_redis', lambda: cliente)
    sesiones = Mock()
    sesiones.is_connected.return_value = conectado
    sesiones.send = AsyncMock()
    servicio = Mock()
    servicio.broadcast = AsyncMock()

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(ws_bus.start_ws_bus_listener(sesiones, servicio))

    pubsub.subscribe.assert_awaited_once_with(ws_bus.CHANNEL_SESSION, ws_bus.CHANNEL_BROADCAST)
    if canal == ws_bus.CHANNEL_SESSION and conectado:
        sesiones.send.assert_awaited_once_with('101', contenido)
    else:
        sesiones.send.assert_not_called()
    if canal == ws_bus.CHANNEL_BROADCAST:
        servicio.broadcast.assert_awaited_once_with(contenido)
    else:
        servicio.broadcast.assert_not_called()
