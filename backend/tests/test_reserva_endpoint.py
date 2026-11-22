from unittest.mock import AsyncMock, Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.modules.colas import router as http
from backend.src.modules.colas.domain.casos_uso import RacionesAgotadas


def test_raciones_agotadas_responde_409_sin_publicar_encolamiento(monkeypatch):
    monkeypatch.setattr(http, "get_session", lambda sid: {"codigo": "20260001"})
    monkeypatch.setattr(
        http, "get_turno_dia_activo_por_tipo",
        lambda tipo: {"config_id": 7, "tipo": "ALMUERZO"},
    )
    monkeypatch.setattr(http, "get_estudiante_id", lambda codigo: 11)
    monkeypatch.setattr(http, "get_turno_dia_id", lambda config_id: 23)
    monkeypatch.setattr(http, "turno_existente", lambda estudiante, turno: None)
    reservar = Mock(side_effect=RacionesAgotadas("Se agotaron las raciones para este turno"))
    publicar = AsyncMock()
    monkeypatch.setattr(http, "reservar_turno", reservar)
    monkeypatch.setattr(http, "publish", publicar)

    app = FastAPI()
    app.include_router(http.router)
    with TestClient(app) as cliente:
        respuesta = cliente.post("/queue/join", json={"sid": "sesion-prueba", "tipo": "ALMUERZO"})

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": "Se agotaron las raciones para este turno"}
    reservar.assert_called_once_with(11, 23)
    publicar.assert_not_called()
