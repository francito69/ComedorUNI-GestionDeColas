from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Protocol

from .eventos import MenuConsultado, PublicadorEventos


@dataclass(frozen=True)
class Plato:
    id: int
    nombre: str


@dataclass(frozen=True)
class Comida:
    id: int
    tipo_comida: str
    energia_kcal: Decimal
    lipidos_g: Decimal
    proteinas_g: Decimal
    carbohidratos_g: Decimal
    platos: tuple[Plato, ...]


@dataclass(frozen=True)
class Menu:
    fecha: date
    actualizado_en: datetime
    comidas: tuple[Comida, ...]


class MenuNoPublicado(Exception):
    pass


class SinServicio(Exception):
    pass


class RepositorioMenu(Protocol):
    def consultar(self, fecha: date) -> Menu: ...


class ConsultarMenu:
    def __init__(self, repositorio: RepositorioMenu, publicador: PublicadorEventos):
        self.repositorio = repositorio
        self.publicador = publicador

    def ejecutar(self, fecha: date) -> Menu:
        menu = self.repositorio.consultar(fecha)
        self.publicador.publicar(MenuConsultado(menu.fecha, datetime.now(timezone.utc)))
        return menu
