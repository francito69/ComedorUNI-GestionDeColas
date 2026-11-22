# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401

from datetime import date
from pydantic import Field, field_validator
from typing import Any, Optional
from typing_extensions import Annotated
from ..models.error_response import ErrorResponse
from ..models.http_validation_error import HTTPValidationError
from ..models.menu_dia_response import MenuDiaResponse
from ..security_api import get_token_BearerAuth

class BaseMenuApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseMenuApi.subclasses = BaseMenuApi.subclasses + (cls,)
    async def get_menu_dia_v1_menu_get(
        self,
        fecha: Annotated[Optional[date], Field(description="Fecha del menú en formato YYYY-MM-DD, sin hora ni zona. Cualquier otro formato, incluido un datetime, devuelve 422. Si se omite, se usa hoy.")],
        if_none_match: Annotated[Optional[str], Field(description="Valor del `ETag` recibido en una llamada anterior. Si el menú no cambió, la respuesta es 304 sin cuerpo.")],
    ) -> MenuDiaResponse:
        """Retorna el menú de una fecha. Si no se indica, usa la fecha de hoy en hora de Perú (UTC-5).  Endpoint privado: lo usa el sistema de gestión de turnos del comedor UNI. Requiere la cabecera &#x60;Authorization: Bearer &lt;jwt&gt;&#x60;, con el JWT que emite y renueva el sistema de gestión de turnos. Esta API solo valida la firma y la vigencia. Límite: 60 llamadas por minuto por credencial.  La operación solo lee datos y puede repetirse sin riesgo. Un menú ya publicado puede corregirse; la respuesta trae &#x60;actualizado_en&#x60; y un &#x60;ETag&#x60; para detectarlo.  Forma del cuerpo cuando falla: 401, 404 y 429 devuelven &#x60;ErrorResponse&#x60; (&#x60;detail&#x60; como texto y &#x60;code&#x60; estable); 422 devuelve &#x60;HTTPValidationError&#x60; (&#x60;detail&#x60; como lista). Esta correspondencia no cambia dentro de la v1.  Reintentos: ante un timeout o un error de conexión se puede repetir la misma llamada, con espera creciente y hasta 3 intentos. Un 404 con &#x60;code&#x60; igual a &#x60;menu_no_publicado&#x60; puede consultarse de nuevo más tarde; con &#x60;sin_servicio&#x60; no tiene sentido reintentar. Un 422 no se corrige reintentando. Ante un 401 con &#x60;code&#x60; igual a &#x60;token_expirado&#x60;, pedir un JWT nuevo al sistema de turnos y repetir la llamada una sola vez. Ante un 429, esperar los segundos de &#x60;Retry-After&#x60;."""
        ...
