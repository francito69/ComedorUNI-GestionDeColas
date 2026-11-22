from unittest.mock import MagicMock

import pytest

from backend.src.modules.colas.domain.casos_uso import AsignarTurno, RacionesAgotadas, TurnoDuplicado
from backend.src.modules.colas.infraestructura import adaptador_postgres


def conexion(monkeypatch, respuestas):
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    cur.fetchone.side_effect = respuestas
    monkeypatch.setattr(adaptador_postgres, 'get_db_conn', lambda: conn)
    return conn, cur


def test_reserva_usa_misma_transaccion_y_bloquea_antes_de_leer(monkeypatch):
    conn, cur = conexion(monkeypatch, [(1,), (False,), (10, 9), (12,), (13,)])
    reserva = AsignarTurno(adaptador_postgres.RepositorioTurnosPostgres()).reservar(101, 1)
    assert (reserva.numero, reserva.raciones_restantes) == (13, 0)
    consultas = [c.args[0] for c in cur.execute.call_args_list]
    assert 'FOR UPDATE' in consultas[0]
    assert 'SELECT EXISTS' in consultas[1]
    assert cur.execute.call_args_list[1].args[1] == (101, 1)
    assert 'COUNT(*)' in consultas[2]
    assert "estado != 'CANCELADO'" in consultas[2]
    assert 'MAX(numero_turno)' in consultas[3]
    assert 'INSERT INTO turnos' in consultas[4]
    conn.commit.assert_called_once()
    conn.rollback.assert_not_called()
    conn.close.assert_called_once()


def test_agotadas_hace_rollback_sin_insertar(monkeypatch):
    conn, cur = conexion(monkeypatch, [(1,), (False,), (10, 10)])
    with pytest.raises(RacionesAgotadas):
        AsignarTurno(adaptador_postgres.RepositorioTurnosPostgres()).ejecutar(101, 1)
    assert cur.execute.call_count == 3
    conn.commit.assert_not_called()
    conn.rollback.assert_called_once()
    conn.close.assert_called_once()


def test_error_al_guardar_hace_rollback(monkeypatch):
    conn, cur = conexion(monkeypatch, [(1,), (False,), (10, 9), (12,)])
    cur.execute.side_effect = [None, None, None, None, RuntimeError('fallo SQL')]
    with pytest.raises(RuntimeError, match='fallo SQL'):
        AsignarTurno(adaptador_postgres.RepositorioTurnosPostgres()).ejecutar(101, 1)
    conn.commit.assert_not_called()
    conn.rollback.assert_called_once()
    conn.close.assert_called_once()


def test_duplicado_bajo_bloqueo_revierte_sin_insertar(monkeypatch):
    conn, cur = conexion(monkeypatch, [(1,), (True,)])
    with pytest.raises(TurnoDuplicado):
        AsignarTurno(adaptador_postgres.RepositorioTurnosPostgres()).reservar(101, 1)
    assert cur.execute.call_count == 2
    assert 'FOR UPDATE' in cur.execute.call_args_list[0].args[0]
    assert "estado != 'CANCELADO'" in cur.execute.call_args_list[1].args[0]
    conn.commit.assert_not_called()
    conn.rollback.assert_called_once()
    conn.close.assert_called_once()
