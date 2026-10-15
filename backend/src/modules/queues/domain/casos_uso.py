from .puertos import RepositorioTurnos


class AsignarTurno:
    def __init__(self, repositorio: RepositorioTurnos):
        self.repositorio = repositorio

    def ejecutar(self, estudiante_id: int, turno_dia_id: int) -> int:
        return self.repositorio.asignar_siguiente(estudiante_id, turno_dia_id)
