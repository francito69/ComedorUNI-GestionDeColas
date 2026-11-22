from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from backend.src.modules.oferta.menu.adaptadores import postgres
from backend.src.modules.oferta.menu.domain.consulta import MenuNoPublicado, SinServicio


DAY = date(2026, 11, 7)
UPDATED = datetime(2026, 11, 6, 18, 30, tzinfo=timezone.utc)
ROW = (False, UPDATED, 12, 'ALMUERZO', Decimal('850.05'), Decimal('0'),
       Decimal('38'), Decimal('110.24'), 106, 'Refresco', True)


def consultar(monkeypatch, rows):
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.fetchall.return_value = rows
    monkeypatch.setattr(postgres, 'get_db_conn', lambda: conn)
    result = postgres.RepositorioMenuPostgres().consultar(DAY)
    conn.close.assert_called_once()
    return result


def test_traduce_filas_preserva_cero_y_redondea(monkeypatch):
    menu = consultar(monkeypatch, [ROW])
    assert menu.fecha == DAY
    assert menu.actualizado_en == UPDATED
    assert menu.comidas[0].tipo_comida == 'almuerzo'
    assert menu.comidas[0].energia_kcal == Decimal('850.1')
    assert menu.comidas[0].lipidos_g == Decimal('0.0')
    assert menu.comidas[0].carbohidratos_g == Decimal('110.2')
    assert menu.comidas[0].platos[0].id == 106


@pytest.mark.parametrize('rows', [[], [(False, UPDATED, None, None, *([None] * 7))],
    [ROW[:4] + (None,) + ROW[5:]], [ROW[:4] + (Decimal('-1'),) + ROW[5:]],
    [ROW[:8] + (None, None, None)], [ROW[:-1] + (False,)]])
def test_menu_incompleto_no_se_publica(monkeypatch, rows):
    with pytest.raises(MenuNoPublicado):
        consultar(monkeypatch, rows)


def test_dia_sin_servicio(monkeypatch):
    with pytest.raises(SinServicio):
        consultar(monkeypatch, [(True, UPDATED, *([None] * 9))])


def test_libera_conexion_si_falla_consulta(monkeypatch):
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.execute.side_effect = RuntimeError('error SQL')
    monkeypatch.setattr(postgres, 'get_db_conn', lambda: conn)
    with pytest.raises(RuntimeError):
        postgres.RepositorioMenuPostgres().consultar(DAY)
    conn.close.assert_called_once()
