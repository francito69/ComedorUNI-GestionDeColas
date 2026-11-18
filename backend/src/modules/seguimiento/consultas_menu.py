from dataclasses import dataclass
from datetime import date, datetime
from threading import Lock


@dataclass(frozen=True)
class RegistroConsultaMenu:
    fecha: date
    consultado_en: datetime


class HistorialConsultasMenu:
    def __init__(self):
        self._registros = []
        self._lock = Lock()

    def registrar(self, fecha: date, consultado_en: datetime) -> None:
        with self._lock:
            self._registros.append(RegistroConsultaMenu(fecha, consultado_en))

    @property
    def registros(self) -> tuple[RegistroConsultaMenu, ...]:
        with self._lock:
            return tuple(self._registros)
