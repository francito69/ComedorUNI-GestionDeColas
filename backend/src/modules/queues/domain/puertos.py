from abc import ABC, abstractmethod


class RepositorioTurnos(ABC):
    @abstractmethod
    def asignar_siguiente(self, estudiante_id: int, turno_dia_id: int) -> int:
        """Asigna el siguiente número disponible para el turno del día."""
        raise NotImplementedError
