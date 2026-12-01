from ..domain.puertos import RepositorioTurnos
from contextlib import contextmanager
from threading import RLock


class RepositorioTurnosMemoria(RepositorioTurnos):
    def __init__(self, raciones_max=100):
        self.turnos=[]
        self.raciones_max = raciones_max
        self._lock = RLock()

    @contextmanager
    def bloquear(self, turno_dia_id):
        with self._lock:
            yield

    def obtener_disponibilidad(self, turno_dia_id):
        usadas = sum(t['turno_dia_id'] == turno_dia_id and t.get('estado') != 'CANCELADO'
                     for t in self.turnos)
        return self.raciones_max, usadas

    def tiene_turno(self, estudiante_id, turno_dia_id):
        return any(t['estudiante_id'] == estudiante_id
                   and t['turno_dia_id'] == turno_dia_id
                   and t.get('estado') != 'CANCELADO' for t in self.turnos)

    def obtener_ultimo_numero(self, turno_dia_id):
        maximo=0
        for t in self.turnos:
            if t["turno_dia_id"]==turno_dia_id:
                if t["numero_turno"]>maximo:
                    maximo=t["numero_turno"]
        return maximo

    def guardar(self, estudiante_id, turno_dia_id, numero_turno):
        self.turnos.append({
            "estudiante_id": estudiante_id,
            "turno_dia_id": turno_dia_id,
            "numero_turno": numero_turno
        })
        return numero_turno

