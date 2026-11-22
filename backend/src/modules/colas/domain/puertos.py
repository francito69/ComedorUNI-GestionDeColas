from abc import ABC, abstractmethod
from typing import ContextManager


class RepositorioTurnos(ABC):
    @abstractmethod
    def tiene_turno(self, estudiante_id: int, turno_dia_id: int) -> bool:
        """Comprueba turnos no cancelados dentro del bloqueo de reserva."""
        pass

    @abstractmethod
    def bloquear(self, turno_dia_id: int) -> ContextManager[None]:
        """Mantiene la transacción exclusiva durante la reserva."""
        pass

    @abstractmethod
    def obtener_disponibilidad(self, turno_dia_id: int) -> tuple[int, int]:
        """Devuelve (raciones máximas, turnos no cancelados) bajo bloqueo."""
        pass

    @abstractmethod
    def obtener_ultimo_numero(self, turno_dia_id: int) -> int:
        pass

    @abstractmethod
    def guardar(self, estudiante_id: int, turno_dia_id: int, numero_turno: int) -> int:
        pass
