"""Circuit breaker de Postgres (shared/db.py): con la BD caída, se deja de hacer fila."""
import time

import psycopg2
import pybreaker
import pytest

from backend.src.shared import db


def test_bd_caida_abre_el_circuito_y_responde_al_instante(monkeypatch):
    llamadas = {"n": 0}

    def pool_caido():
        llamadas["n"] += 1
        time.sleep(0.05)  # el intento de conexión cuesta tiempo
        raise psycopg2.OperationalError("could not translate host name")

    monkeypatch.setattr(db, "_get_pool", pool_caido)
    monkeypatch.setattr(db, "db_breaker", pybreaker.CircuitBreaker(
        fail_max=3, reset_timeout=60, exclude=[psycopg2.pool.PoolError]))

    for _ in range(3):
        with pytest.raises((psycopg2.OperationalError, pybreaker.CircuitBreakerError)):
            db.get_db_conn()
    assert db.db_breaker.current_state == pybreaker.STATE_OPEN

    t0 = time.perf_counter()
    with pytest.raises(pybreaker.CircuitBreakerError):
        db.get_db_conn()
    assert time.perf_counter() - t0 < 0.01, "con el circuito abierto no se intenta conectar"
    assert llamadas["n"] == 3


def test_pool_lleno_no_abre_el_circuito(monkeypatch):
    def pool_lleno():
        raise psycopg2.pool.PoolError("connection pool exhausted")

    monkeypatch.setattr(db, "_get_pool", pool_lleno)
    monkeypatch.setattr(db, "db_breaker", pybreaker.CircuitBreaker(
        fail_max=2, reset_timeout=60, exclude=[psycopg2.pool.PoolError]))
    for _ in range(5):
        with pytest.raises(psycopg2.pool.PoolError):
            db.get_db_conn()
    assert db.db_breaker.current_state == pybreaker.STATE_CLOSED
