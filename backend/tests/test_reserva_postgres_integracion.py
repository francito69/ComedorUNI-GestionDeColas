"""PostgreSQL real: TEST_POSTGRES_DSN debe apuntar a una base de pruebas."""
from concurrent.futures import ThreadPoolExecutor
import os
from uuid import uuid4

import psycopg2
import pytest

from backend.src.modules.colas.domain.casos_uso import AsignarTurno, RacionesAgotadas, TurnoDuplicado
from backend.src.modules.colas.infraestructura.adaptador_postgres import RepositorioTurnosPostgres


@pytest.fixture
def base_reservas():
    dsn = os.getenv('TEST_POSTGRES_DSN')
    if not dsn:
        pytest.skip('Definir TEST_POSTGRES_DSN para probar contra PostgreSQL real')
    esquema = 'reserva_test_' + uuid4().hex
    admin = psycopg2.connect(dsn)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f'CREATE SCHEMA {esquema}')
            cur.execute(f'SET search_path TO {esquema}')
            cur.execute('CREATE TABLE turnos_config (id int PRIMARY KEY, raciones_max int NOT NULL)')
            cur.execute('CREATE TABLE turno_dia (id int PRIMARY KEY, config_id int, raciones_max int)')
            cur.execute("""CREATE TABLE turnos (
                estudiante_id int, turno_dia_id int, numero_turno int,
                estado text NOT NULL DEFAULT 'ESPERANDO',
                UNIQUE (turno_dia_id, numero_turno))""")
            cur.execute('INSERT INTO turnos_config VALUES (1, 5)')
            cur.execute('INSERT INTO turno_dia VALUES (1, 1, NULL)')
        yield dsn, esquema
    finally:
        with admin.cursor() as cur:
            cur.execute(f'DROP SCHEMA IF EXISTS {esquema} CASCADE')
        admin.close()


def test_concurrencia_real_no_sobrevende_y_cancelado_libera_racion(base_reservas):
    dsn, esquema = base_reservas

    def reservar(estudiante):
        conn = psycopg2.connect(dsn, options=f'-c search_path={esquema}')
        try:
            return AsignarTurno(RepositorioTurnosPostgres(conn)).reservar(estudiante, 1)
        except RacionesAgotadas:
            return None
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=10) as pool:
        resultados = list(pool.map(reservar, range(20)))
    aceptadas = [r for r in resultados if r is not None]
    assert sorted(r.numero for r in aceptadas) == [1, 2, 3, 4, 5]
    assert sorted(r.raciones_restantes for r in aceptadas) == [0, 1, 2, 3, 4]

    conn = psycopg2.connect(dsn, options=f'-c search_path={esquema}')
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(*) FROM turnos')
            assert cur.fetchone()[0] == 5
            cur.execute("UPDATE turnos SET estado = 'CANCELADO' WHERE numero_turno = 2")
        conn.commit()
    finally:
        conn.close()
    reserva = reservar(999)
    assert (reserva.numero, reserva.raciones_restantes) == (6, 0)


def test_mismo_estudiante_concurrente_en_postgres(base_reservas):
    dsn, esquema = base_reservas

    def reservar(_):
        conn = psycopg2.connect(dsn, options=f'-c search_path={esquema}')
        try:
            return AsignarTurno(RepositorioTurnosPostgres(conn)).ejecutar(101, 1)
        except TurnoDuplicado:
            return None
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=10) as pool:
        resultados = list(pool.map(reservar, range(20)))
    assert resultados.count(1) == 1
    assert resultados.count(None) == 19
    conn = psycopg2.connect(dsn, options=f'-c search_path={esquema}')
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(*) FROM turnos WHERE estudiante_id = 101 AND turno_dia_id = 1')
            assert cur.fetchone()[0] == 1
    finally:
        conn.close()
