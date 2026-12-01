from backend.src.modules.colas.domain.casos_uso import AsignarTurno
from backend.src.modules.colas.infraestructura.adaptador_memoria import RepositorioTurnosMemoria
from backend.src.modules.colas.domain.casos_uso import RacionesAgotadas, TurnoDuplicado
from concurrent.futures import ThreadPoolExecutor
import pytest


def test_asignar_primer_turno_en_memoria():
    repo = RepositorioTurnosMemoria()
    caso_uso = AsignarTurno(repo)
    numero = caso_uso.ejecutar(estudiante_id=101, turno_dia_id=1)
    assert numero == 1


def test_asignar_turnos_consecutivos_en_memoria():
    repo = RepositorioTurnosMemoria()
    caso_uso = AsignarTurno(repo)
    t1 = caso_uso.ejecutar(estudiante_id=101, turno_dia_id=1)
    t2 = caso_uso.ejecutar(estudiante_id=102, turno_dia_id=1)
    assert t1 == 1
    assert t2 == 2


def test_ultima_racion_y_rechazo_sin_insertar():
    repo = RepositorioTurnosMemoria(raciones_max=1)
    caso = AsignarTurno(repo)
    reserva = caso.reservar(101, 1)
    assert reserva.numero == 1
    assert reserva.raciones_restantes == 0
    with pytest.raises(RacionesAgotadas):
        caso.ejecutar(102, 1)
    assert len(repo.turnos) == 1


def test_cancelado_libera_racion_sin_reutilizar_numero():
    repo = RepositorioTurnosMemoria(raciones_max=1)
    caso = AsignarTurno(repo)
    caso.ejecutar(101, 1)
    repo.turnos[0]['estado'] = 'CANCELADO'
    assert caso.ejecutar(102, 1) == 2


@pytest.mark.parametrize('capacidad', [0, -1])
def test_sin_capacidad_no_inserta(capacidad):
    repo = RepositorioTurnosMemoria(raciones_max=capacidad)
    with pytest.raises(RacionesAgotadas):
        AsignarTurno(repo).ejecutar(101, 1)
    assert repo.turnos == []


def test_raciones_independientes_por_turno_dia():
    caso = AsignarTurno(RepositorioTurnosMemoria(raciones_max=1))
    assert caso.ejecutar(101, 1) == 1
    assert caso.ejecutar(102, 2) == 1


def test_solicitudes_concurrentes_no_sobrevenden():
    repo = RepositorioTurnosMemoria(raciones_max=5)

    def intentar(estudiante):
        try:
            return AsignarTurno(repo).ejecutar(estudiante, 1)
        except RacionesAgotadas:
            return None

    with ThreadPoolExecutor(max_workers=10) as pool:
        resultados = list(pool.map(intentar, range(30)))
    assert sorted(n for n in resultados if n is not None) == [1, 2, 3, 4, 5]
    assert len(repo.turnos) == 5


def test_mismo_estudiante_concurrente_solo_reserva_una_vez():
    repo = RepositorioTurnosMemoria()

    def intentar(_):
        try:
            return AsignarTurno(repo).ejecutar(101, 1)
        except TurnoDuplicado:
            return None

    with ThreadPoolExecutor(max_workers=10) as pool:
        resultados = list(pool.map(intentar, range(30)))
    assert resultados.count(1) == 1
    assert resultados.count(None) == 29
    assert len(repo.turnos) == 1


@pytest.mark.parametrize('estado', ['ESPERANDO', 'LLAMADO', 'ATENDIDO'])
def test_turno_no_cancelado_impide_otra_reserva(estado):
    repo = RepositorioTurnosMemoria()
    caso = AsignarTurno(repo)
    caso.ejecutar(101, 1)
    repo.turnos[0]['estado'] = estado
    with pytest.raises(TurnoDuplicado):
        caso.ejecutar(101, 1)
    assert len(repo.turnos) == 1


def test_mismo_estudiante_puede_reservar_otro_bloque_o_tras_cancelar():
    repo = RepositorioTurnosMemoria()
    caso = AsignarTurno(repo)
    assert caso.ejecutar(101, 1) == 1
    assert caso.ejecutar(101, 2) == 1
    repo.turnos[0]['estado'] = 'CANCELADO'
    assert caso.ejecutar(101, 1) == 2
