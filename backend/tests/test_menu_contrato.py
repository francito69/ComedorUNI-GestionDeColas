from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock

import jwt
import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from backend.src.modules.oferta.menu.adaptadores import http, seguridad
from backend.src.modules.oferta.menu.domain.consulta import (
    Comida, ConsultarMenu, Menu, MenuNoPublicado, Plato, SinServicio,
)


ROOT = Path(__file__).resolve().parents[2]
CONTRACT = yaml.safe_load((ROOT / 'docs/api/openapi.yaml').read_text(encoding='utf-8'))
RESOURCE = Resource.from_contents({"$schema": "https://json-schema.org/draft/2020-12/schema", **CONTRACT})
REGISTRY = Registry().with_resource('urn:menu', RESOURCE)
KEY = 'clave-de-pruebas-del-sistema-de-turnos-123456789'
DAY = date(2026, 11, 7)
MENU = Menu(DAY, datetime(2026, 11, 6, 18, 30, tzinfo=timezone(timedelta(hours=-5))), (
    Comida(11, 'desayuno', Decimal('420.0'), Decimal('0.0'), Decimal('15.0'), Decimal('62.5'),
           (Plato(100, 'Pan con huevo'),)),
    Comida(12, 'almuerzo', Decimal('850.0'), Decimal('28.5'), Decimal('38.0'), Decimal('110.2'),
           (Plato(102, 'Sopa'), Plato(106, 'Refresco de maracuyá'))),
))


def validar_respuesta(response):
    codigo = str(response.status_code)
    declarado = CONTRACT['paths']['/v1/menu']['get']['responses'][codigo]
    if codigo == '304':
        assert response.content == b''
        return
    schema = declarado['content']['application/json']['schema']
    schema = {'$ref': 'urn:menu' + schema['$ref']}
    Draft202012Validator(schema, registry=REGISTRY,
                         format_checker=FormatChecker()).validate(response.json())


def token(**claims):
    return jwt.encode({'exp': datetime.now(timezone.utc) + timedelta(minutes=5), **claims}, KEY)


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv('MENU_JWT_KEY', KEY)
    monkeypatch.setenv('MENU_JWT_ALGORITHM', 'HS256')
    repo = Mock()
    repo.consultar.return_value = MENU
    limite = Mock()
    app = FastAPI()
    http.instalar_menu(app)
    app.dependency_overrides[http.obtener_consulta] = lambda: ConsultarMenu(repo, Mock())
    app.dependency_overrides[http.obtener_limite] = lambda: limite
    with TestClient(app) as client:
        client.headers['Authorization'] = 'Bearer ' + token()
        yield client, repo, limite


def test_menu_exitoso_con_cabeceras_y_nutrientes_cero(cliente):
    client, repo, _ = cliente
    response = client.get('/v1/menu', params={'fecha': str(DAY)})
    assert response.status_code == 200
    validar_respuesta(response)
    repo.consultar.assert_called_once_with(DAY)
    assert response.headers['Cache-Control'] == 'private, max-age=300'
    assert response.headers['ETag'].startswith('"')
    assert response.json()['actualizado_en'].endswith('-05:00')
    assert response.json()['comidas'][0]['lipidos_g'] == 0.0
    assert isinstance(response.json()['comidas'][0]['lipidos_g'], float)


def test_fecha_omitida_usa_hoy_peru(cliente, monkeypatch):
    client, repo, _ = cliente
    monkeypatch.setattr(http, 'hoy_peru', lambda: DAY)
    assert client.get('/v1/menu').status_code == 200
    repo.consultar.assert_called_once_with(DAY)


@pytest.mark.parametrize('fecha', ['hola', '', 'null', '2026-11-07T00:00:00',
    '2026-11-07T10:00:00-05:00', '2026-02-30', '2026-1-7', '20261107', '1794000000',
    '0000-01-01', '２０２６-１１-０７'])
def test_fecha_estricta_devuelve_422(cliente, fecha):
    client, repo, _ = cliente
    response = client.get('/v1/menu', params={'fecha': fecha})
    assert response.status_code == 422
    validar_respuesta(response)
    assert response.json()['detail'][0]['loc'] == ['query', 'fecha']
    repo.consultar.assert_not_called()


@pytest.mark.parametrize('excepcion,code', [
    (MenuNoPublicado, 'menu_no_publicado'), (SinServicio, 'sin_servicio'),
])
def test_404_distingue_motivos(cliente, excepcion, code):
    client, repo, _ = cliente
    repo.consultar.side_effect = excepcion
    response = client.get('/v1/menu', params={'fecha': str(DAY)})
    assert response.status_code == 404
    assert response.json()['code'] == code
    validar_respuesta(response)


@pytest.mark.parametrize('credencial,code', [
    (None, 'no_autorizado'), ('Basic algo', 'no_autorizado'),
    ('Bearer invalido', 'no_autorizado'),
    ('Bearer ' + token(exp=datetime.now(timezone.utc) - timedelta(minutes=1)), 'token_expirado'),
    ('Bearer ' + jwt.encode({'exp': 9999999999}, 'otra-clave-invalida-12345678901234567890'), 'no_autorizado'),
    ('Bearer ' + jwt.encode({}, KEY), 'no_autorizado'),
])
def test_401(cliente, credencial, code):
    client, repo, limite = cliente
    client.headers.pop('Authorization')
    response = client.get('/v1/menu', headers={'Authorization': credencial} if credencial else {})
    assert response.status_code == 401
    assert response.json()['code'] == code
    assert response.headers['WWW-Authenticate'] == 'Bearer'
    validar_respuesta(response)
    repo.consultar.assert_not_called()
    limite.verificar.assert_not_called()


@pytest.mark.parametrize('plantilla', ['{}', 'W/{}', '"otro", {}', '*'])
def test_304_sin_cuerpo(cliente, plantilla):
    client, _, _ = cliente
    etag = client.get('/v1/menu').headers['ETag']
    response = client.get('/v1/menu', headers={'If-None-Match': plantilla.format(etag)})
    assert response.status_code == 304
    assert response.headers['ETag'] == etag
    validar_respuesta(response)


def test_menu_corregido_cambia_etag(cliente):
    client, repo, _ = cliente
    etag = client.get('/v1/menu').headers['ETag']
    repo.consultar.return_value = replace(MENU, actualizado_en=MENU.actualizado_en + timedelta(seconds=1))
    response = client.get('/v1/menu', headers={'If-None-Match': etag})
    assert response.status_code == 200
    assert response.headers['ETag'] != etag
    validar_respuesta(response)


def test_429_con_retry_after(cliente, monkeypatch):
    client, repo, _ = cliente
    redis = Mock()
    redis.eval.return_value = [61, 29501]
    monkeypatch.setattr(seguridad, 'Redis', Mock(return_value=redis))
    client.app.dependency_overrides[http.obtener_limite] = seguridad.LimiteRedis
    response = client.get('/v1/menu')
    assert response.status_code == 429
    assert response.headers['Retry-After'] == '30'
    validar_respuesta(response)
    repo.consultar.assert_not_called()


def test_limite_permite_la_llamada_60_y_aisla_credenciales(monkeypatch):
    redis = Mock()
    redis.eval.return_value = [60, 1]
    monkeypatch.setattr(seguridad, 'Redis', Mock(return_value=redis))
    limite = seguridad.LimiteRedis()
    limite.verificar('credencial-a')
    limite.verificar('credencial-b')
    assert redis.eval.call_args_list[0].args[2] != redis.eval.call_args_list[1].args[2]


def test_interfaz_generada_implementada():
    from backend.src.modules.oferta.menu.adaptadores.generado.apis.menu_api_base import BaseMenuApi
    assert issubclass(http.MenuHttp, BaseMenuApi)


def test_importacion_con_la_estructura_de_despliegue():
    subprocess.run([sys.executable, '-c',
        'from src.modules.oferta.menu.adaptadores.http import instalar_menu'],
        cwd=ROOT / 'backend', check=True, capture_output=True)
