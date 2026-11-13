from fastapi import HTTPException  # Infracción deliberada para demostrar la regla.

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol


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
    def __init__(self, repositorio: RepositorioMenu):
        self.repositorio = repositorio

    def ejecutar(self, fecha: date) -> Menu:
        return self.repositorio.consultar(fecha)
