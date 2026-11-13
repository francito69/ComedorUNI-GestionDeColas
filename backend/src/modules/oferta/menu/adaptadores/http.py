import hashlib
import json
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from ..domain.consulta import ConsultarMenu, MenuNoPublicado, SinServicio
from .postgres import RepositorioMenuPostgres
from .seguridad import LimiteRedis, validar_credencial
from .generado.apis.menu_api_base import BaseMenuApi
from .generado.models.menu_dia_response import MenuDiaResponse
from .generado.models.error_response import ErrorResponse
from .....shared.eventos_memoria import PublicadorEventosMemoria


LIMA = ZoneInfo("America/Lima")
router = APIRouter(prefix="/v1", tags=["menu"])


def obtener_consulta(request: Request):
    return ConsultarMenu(RepositorioMenuPostgres(), request.app.state.publicador_menu)


def obtener_limite():
    return LimiteRedis()


def hoy_peru():
    return datetime.now(LIMA).date()


def _error(status, code, detail, headers=None):
    return JSONResponse(status_code=status,
                        content=ErrorResponse(code=code, detail=detail).model_dump(),
                        headers=headers)


def autorizar(credencial=Depends(validar_credencial), limite=Depends(obtener_limite)):
    limite.verificar(credencial)


@router.get("/menu", response_model=MenuDiaResponse,
            operation_id="get_menu_dia_v1_menu_get", responses={
    200: {"headers": {"ETag": {"schema": {"type": "string"}},
                      "Cache-Control": {"schema": {"type": "string"}}}},
    304: {"description": "El menú no cambió"},
    401: {"model": ErrorResponse}, 404: {"model": ErrorResponse},
    429: {"model": ErrorResponse, "headers": {"Retry-After": {"schema": {"type": "integer"}}}},
})
async def consultar_menu(
    fecha: str | None = Query(default=None),
    if_none_match: str | None = Header(default=None, alias="If-None-Match"),
    consulta=Depends(obtener_consulta),
    autorizado=Depends(autorizar),
):
    try:
        if fecha is None:
            dia = hoy_peru()
        elif re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", fecha):
            dia = date.fromisoformat(fecha)
        else:
            raise ValueError()
    except ValueError:
        return JSONResponse(status_code=422, content={"detail": [{
            "loc": ["query", "fecha"], "msg": "Use una fecha válida YYYY-MM-DD",
            "type": "date_from_datetime_parsing", "input": fecha,
        }]})
    return await MenuHttp(consulta).get_menu_dia_v1_menu_get(dia, if_none_match)


class MenuHttp(BaseMenuApi):
    def __init__(self, consulta):
        self.consulta = consulta

    async def get_menu_dia_v1_menu_get(self, fecha, if_none_match):
        return await run_in_threadpool(self._responder, fecha, if_none_match)

    def _responder(self, fecha, if_none_match):
        dia = fecha or hoy_peru()
        try:
            menu = self.consulta.ejecutar(dia)
        except MenuNoPublicado:
            return _error(404, "menu_no_publicado", f"El menú de la fecha {dia} aún no ha sido publicado")
        except SinServicio:
            return _error(404, "sin_servicio", f"No hay servicio de comedor en la fecha {dia}")
        modelo = MenuDiaResponse.model_validate({
            "fecha": menu.fecha, "actualizado_en": menu.actualizado_en.astimezone(LIMA),
            "comidas": [{
                "id": comida.id, "tipo_comida": comida.tipo_comida,
                **{nombre: float(getattr(comida, nombre)) for nombre in (
                    "energia_kcal", "lipidos_g", "proteinas_g", "carbohidratos_g")},
                "platos": [{"id": plato.id, "nombre": plato.nombre} for plato in comida.platos],
            } for comida in menu.comidas],
        })
        cuerpo = modelo.model_dump(mode="json", by_alias=True)
        etag = '"' + hashlib.sha256(json.dumps(cuerpo, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode()).hexdigest() + '"'
        headers = {"ETag": etag, "Cache-Control": "private, max-age=300"}
        if if_none_match and any(
            valor.strip().removeprefix("W/") in (etag, "*") for valor in if_none_match.split(",")
        ):
            return Response(status_code=304, headers=headers)
        return JSONResponse(content=cuerpo, headers=headers)


def instalar_menu(app, publicador=None):
    app.state.publicador_menu = publicador if publicador is not None else PublicadorEventosMemoria()
    from fastapi.exception_handlers import http_exception_handler
    anterior = app.exception_handlers.get(HTTPException, http_exception_handler)

    async def manejar_error(request, exc):
        if request.url.path == "/v1/menu" and isinstance(exc.detail, dict):
            if "code" in exc.detail and "detail" in exc.detail:
                return _error(exc.status_code, **exc.detail, headers=exc.headers)
        return await anterior(request, exc)

    app.add_exception_handler(HTTPException, manejar_error)
    app.include_router(router)
