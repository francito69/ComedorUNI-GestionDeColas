from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.composicion_menu import configurar_menu
from backend.src.modules.oferta.menu.adaptadores import http
from backend.src.modules.oferta.menu.domain.consulta import (
    Comida, ConsultarMenu, Menu, MenuNoPublicado, Plato, SinServicio,
)
from backend.src.modules.oferta.menu.domain.eventos import MenuConsultado


DAY = date(2026, 11, 13)
MENU = Menu(DAY, datetime(2026, 11, 13, tzinfo=timezone.utc), (
    Comida(1, 'desayuno', *(Decimal('1.0') for _ in range(4)), (Plato(1, 'Pan'),)),
))


@pytest.fixture
def flujo():
    app = FastAPI()
    configurar_menu(app)
    return app, Mock(consultar=Mock(return_value=MENU))


def test_caso_de_uso_registra_consulta_en_otro_modulo(flujo):
    app, repo = flujo
    inicio = datetime.now(timezone.utc)
    caso = ConsultarMenu(repo, app.state.publicador_menu)

    assert caso.ejecutar(DAY) is MENU

    registro, = app.state.historial_consultas_menu.registros
    assert registro.fecha == DAY
    assert inicio <= registro.consultado_en <= datetime.now(timezone.utc)
    assert registro.consultado_en.utcoffset().total_seconds() == 0
    repo.consultar.assert_called_once_with(DAY)


def test_endpoint_ejecuta_caso_y_consumidor_incluido_304(flujo, monkeypatch):
    app, repo = flujo
    # Conserva el proveedor real del caso de uso y la composición de producción.
    monkeypatch.setattr(http, 'RepositorioMenuPostgres', lambda: repo)
    app.dependency_overrides[http.autorizar] = lambda: None
    with TestClient(app) as client:
        response = client.get('/v1/menu', params={'fecha': str(DAY)})
        assert response.status_code == 200
        assert len(app.state.historial_consultas_menu.registros) == 1
        response = client.get('/v1/menu', params={'fecha': str(DAY)},
                              headers={'If-None-Match': response.headers['ETag']})
        assert response.status_code == 304
        assert response.content == b''
    assert [r.fecha for r in app.state.historial_consultas_menu.registros] == [DAY, DAY]
    assert repo.consultar.call_count == 2


@pytest.mark.parametrize('error', [MenuNoPublicado, SinServicio])
def test_consulta_fallida_no_genera_historial(flujo, error):
    app, repo = flujo
    repo.consultar.side_effect = error
    with pytest.raises(error):
        ConsultarMenu(repo, app.state.publicador_menu).ejecutar(DAY)
    assert app.state.historial_consultas_menu.registros == ()


def test_consumidor_fallido_no_interrumpe_consulta_ni_otros_consumidores(flujo, caplog):
    app, repo = flujo
    bus = app.state.publicador_menu
    falla = Mock(side_effect=RuntimeError('fallo de seguimiento'))
    adicional = Mock()
    bus.suscribir(MenuConsultado, falla)
    bus.suscribir(MenuConsultado, adicional)

    assert ConsultarMenu(repo, bus).ejecutar(DAY) is MENU

    assert len(app.state.historial_consultas_menu.registros) == 1
    falla.assert_called_once()
    adicional.assert_called_once_with(falla.call_args.args[0])
    assert 'fallo de seguimiento' in caplog.text


def test_evento_es_inmutable():
    evento = MenuConsultado(DAY, datetime.now(timezone.utc))
    with pytest.raises(FrozenInstanceError):
        evento.fecha = date(2026, 11, 14)
