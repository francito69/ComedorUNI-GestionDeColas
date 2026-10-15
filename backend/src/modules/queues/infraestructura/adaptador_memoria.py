from ..domain.puertos import RepositorioTurnos


class RepositorioTurnosMemoria(RepositorioTurnos):
    def __init__(self):
        self.turnos = []

    def asignar_siguiente(self, estudiante_id, turno_dia_id):
        ultimo_numero = max(
            (
                turno["numero_turno"]
                for turno in self.turnos
                if turno["turno_dia_id"] == turno_dia_id
            ),
            default=0,
        )
        numero_turno = ultimo_numero + 1
        self.turnos.append({
            "estudiante_id": estudiante_id,
            "turno_dia_id": turno_dia_id,
            "numero_turno": numero_turno
        })
        return numero_turno
