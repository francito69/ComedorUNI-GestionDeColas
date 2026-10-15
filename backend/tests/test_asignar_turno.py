import pytest

from backend.src.modules.queues.domain.casos_uso import AsignarTurno
from backend.src.modules.queues.infraestructura.adaptador_memoria import RepositorioTurnosMemoria
from backend.src.modules.queues.infraestructura.adaptador_postgres import (
    RepositorioTurnosPostgres,
)


class FakePostgresDatabase:
    def __init__(self):
        self.turno_dia_ids = {1, 2}
        self.turnos = []

    def connect(self):
        return FakePostgresConnection(self)


class FakePostgresConnection:
    def __init__(self, database):
        self.database = database
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return FakePostgresCursor(self.database)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakePostgresCursor:
    def __init__(self, database):
        self.database = database
        self.result = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, query, params):
        normalized_query = " ".join(query.lower().split())
        if normalized_query.startswith("select id from turno_dia"):
            turno_dia_id = params[0]
            self.result = (
                (turno_dia_id,)
                if turno_dia_id in self.database.turno_dia_ids
                else None
            )
        elif normalized_query.startswith("select coalesce(max(numero_turno)"):
            turno_dia_id = params[0]
            ultimo = max(
                (
                    turno["numero_turno"]
                    for turno in self.database.turnos
                    if turno["turno_dia_id"] == turno_dia_id
                ),
                default=0,
            )
            self.result = (ultimo + 1,)
        elif normalized_query.startswith("insert into turnos"):
            estudiante_id, turno_dia_id, numero_turno = params
            self.database.turnos.append({
                "estudiante_id": estudiante_id,
                "turno_dia_id": turno_dia_id,
                "numero_turno": numero_turno,
            })
            self.result = (numero_turno,)
        else:
            raise AssertionError(f"Consulta SQL inesperada: {query}")

    def fetchone(self):
        return self.result


@pytest.fixture(params=["memoria", "postgres"], ids=["memoria", "postgres"])
def repositorio_turnos(request):
    if request.param == "memoria":
        return RepositorioTurnosMemoria()
    database = FakePostgresDatabase()
    return RepositorioTurnosPostgres(database.connect)


def test_asignar_turnos_consecutivos_con_cualquier_adaptador(repositorio_turnos):
    caso_uso = AsignarTurno(repositorio_turnos)

    assert caso_uso.ejecutar(estudiante_id=101, turno_dia_id=1) == 1
    assert caso_uso.ejecutar(estudiante_id=102, turno_dia_id=1) == 2
    assert caso_uso.ejecutar(estudiante_id=103, turno_dia_id=2) == 1
