from dataclasses import dataclass

from .puertos import RepositorioTurnos


class RacionesAgotadas(Exception):
    pass


class TurnoDuplicado(Exception):
    pass


@dataclass(frozen=True)
class ReservaTurno:
    numero: int
    raciones_restantes: int


class AsignarTurno:
    def __init__(self, repositorio: RepositorioTurnos):
        self.repositorio = repositorio

    def ejecutar(self, estudiante_id: int, turno_dia_id: int) -> int:
        return self.reservar(estudiante_id, turno_dia_id).numero

    def reservar(self, estudiante_id: int, turno_dia_id: int) -> ReservaTurno:
        with self.repositorio.bloquear(turno_dia_id):
            if self.repositorio.tiene_turno(estudiante_id, turno_dia_id):
                raise TurnoDuplicado("Ya tienes un turno no cancelado para este servicio")
            maximas, usadas = self.repositorio.obtener_disponibilidad(turno_dia_id)
            if usadas >= maximas:
                raise RacionesAgotadas("Se agotaron las raciones para este turno")
            ultimo = self.repositorio.obtener_ultimo_numero(turno_dia_id)
            numero = self.repositorio.guardar(estudiante_id, turno_dia_id, ultimo + 1)
            return ReservaTurno(numero, maximas - usadas - 1)
