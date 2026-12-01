"""PostgreSQL real: TEST_POSTGRES_DSN debe apuntar a una base de pruebas."""
from concurrent.futures import ThreadPoolExecutor
import os
from threading import Barrier, BoundedSemaphore, Lock
from uuid import uuid4

import psycopg2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.modules.colas.domain.casos_uso import AsignarTurno, RacionesAgotadas, TurnoDuplicado
from backend.src.modules.colas.infraestructura.adaptador_postgres import RepositorioTurnosPostgres
from backend.src.modules.colas import router as http, service
from backend.src.modules.colas.infraestructura import adaptador_postgres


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


@pytest.mark.parametrize('cantidad,mismo_estudiante,capacidad', [
    (100, False, 1),
    (20, True, 20),
])
def test_http_concurrente_reserva_real_sin_publicar_rechazos(
    base_reservas, monkeypatch, cantidad, mismo_estudiante, capacidad,
):
    """HTTP en proceso y PostgreSQL real; sesion y publicacion simuladas."""
    dsn, esquema = base_reservas

    def conectar():
        return psycopg2.connect(dsn, options=f'-c search_path={esquema}')

    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute('UPDATE turno_dia SET raciones_max = %s WHERE id = 1', (capacidad,))
        conn.commit()
    finally:
        conn.close()

    monkeypatch.setattr(adaptador_postgres, 'get_db_conn', conectar)
    monkeypatch.setattr(service, 'get_db_conn', conectar)
    monkeypatch.setattr(http, 'get_session', lambda sid: {'codigo': sid})
    monkeypatch.setattr(http, 'get_estudiante_id', int)
    monkeypatch.setattr(http, 'get_turno_dia_activo_por_tipo',
                        lambda tipo: {'config_id': 1, 'tipo': tipo})
    monkeypatch.setattr(http, 'get_turno_dia_id', lambda config_id: 1)
    # Acota conexiones para ejecutar tambien en PostgreSQL con limites por defecto.
    # Las solicitudes salen juntas; hasta 16 reservas compiten por el bloqueo SQL.
    reservas_en_curso = BoundedSemaphore(16)

    def reservar(estudiante_id, turno_dia_id):
        with reservas_en_curso:
            return service.reservar_turno(estudiante_id, turno_dia_id)

    monkeypatch.setattr(http, 'reservar_turno', reservar)
    eventos = []
    candado_eventos = Lock()

    async def publicar(clave, contenido):
        with candado_eventos:
            eventos.append((clave, contenido))

    monkeypatch.setattr(http, 'publish', publicar)
    app = FastAPI()
    app.include_router(http.router)
    barrera = Barrier(cantidad, timeout=60)

    def solicitar(indice):
        sid = '101' if mismo_estudiante else str(indice + 1)
        with TestClient(app) as cliente:
            barrera.wait()
            return cliente.post('/queue/join', json={'sid': sid, 'tipo': 'PRUEBA'})

    with ThreadPoolExecutor(max_workers=cantidad) as pool:
        respuestas = list(pool.map(solicitar, range(cantidad)))
    assert [r.status_code for r in respuestas].count(200) == 1
    assert [r.status_code for r in respuestas].count(409) == cantidad - 1
    aceptada = next(r.json() for r in respuestas if r.status_code == 200)
    assert aceptada['numero_turno'] == 1
    assert aceptada['posicion'] == 0
    assert aceptada['raciones_restantes'] == capacidad - 1
    motivo = ('Ya tienes un turno no cancelado para este servicio' if mismo_estudiante
              else 'Se agotaron las raciones para este turno')
    assert all(r.json() == {'detail': motivo} for r in respuestas if r.status_code == 409)
    assert len(eventos) == 1
    assert eventos[0][0] == 'turno.encolado'
    assert eventos[0][1]['numero_turno'] == 1
    conn = conectar()
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(*), COUNT(DISTINCT numero_turno) FROM turnos')
            assert cur.fetchone() == (1, 1)
    finally:
        conn.close()
