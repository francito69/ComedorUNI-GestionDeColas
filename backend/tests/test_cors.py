"""Escenario 5: CORS solo autoriza los orígenes configurados (shared/cors.py)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.shared.cors import configurar_cors, origenes_permitidos

PERMITIDO = "http://localhost:8081"
AJENO = "https://sitio-ajeno.example"


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    app = FastAPI()
    configurar_cors(app)

    @app.get("/ping")
    def ping():
        return {"status": "ok"}

    return TestClient(app)


def test_origen_permitido_recibe_cabecera(cliente):
    r = cliente.get("/ping", headers={"Origin": PERMITIDO})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == PERMITIDO


def test_origen_ajeno_no_recibe_cabecera(cliente):
    r = cliente.get("/ping", headers={"Origin": AJENO})
    assert "access-control-allow-origin" not in r.headers


def test_preflight_ajeno_rechazado_y_permitido_aceptado(cliente):
    pedido = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    ajeno = cliente.options("/ping", headers={"Origin": AJENO, **pedido})
    assert ajeno.status_code == 400
    assert "access-control-allow-origin" not in ajeno.headers
    ok = cliente.options("/ping", headers={"Origin": PERMITIDO, **pedido})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == PERMITIDO


def test_lista_desde_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://a.example/, https://b.example")
    assert origenes_permitidos() == ["https://a.example", "https://b.example"]


def test_variable_vacia_usa_origen_de_desarrollo(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "")
    assert origenes_permitidos() == [PERMITIDO]


def test_comodin_no_se_acepta(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(ValueError):
        origenes_permitidos()
