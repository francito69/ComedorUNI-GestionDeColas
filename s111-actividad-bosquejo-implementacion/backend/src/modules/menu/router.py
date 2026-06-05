from datetime import date
from typing import Optional

from fastapi import APIRouter

from .schemas import MenuDiaResponse
from .service import fecha_peru, get_menu

router = APIRouter(prefix="/menu", tags=["menu"])


@router.get("", response_model=MenuDiaResponse)
def get_menu_dia(fecha: Optional[date] = None):
    """
    Retorna el menú del día.
    Si no se pasa fecha, usa la fecha actual en hora de Perú (UTC-5).
    """
    fecha_consulta = fecha or fecha_peru()
    comidas = get_menu(fecha_consulta)
    return MenuDiaResponse(fecha=fecha_consulta, comidas=comidas)
