from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


@dataclass(frozen=True)
class MenuConsultado:
    fecha: date
    consultado_en: datetime


class PublicadorEventos(Protocol):
    def publicar(self, evento: MenuConsultado) -> None: ...
