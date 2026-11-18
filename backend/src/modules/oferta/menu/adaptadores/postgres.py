from decimal import Decimal, ROUND_HALF_UP

from .....shared.db import get_db_conn
from ..domain.consulta import Comida, Menu, MenuNoPublicado, Plato, SinServicio


class RepositorioMenuPostgres:
    def consultar(self, fecha):
        conn = get_db_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT s.sin_servicio, s.actualizado_en, m.id, m.tipo_comida,
                           m.energia_kcal, m.lipidos_g, m.proteinas_g, m.carbohidratos_g,
                           c.id, c.nombre, p.es_refresco
                    FROM menu_publicacion s
                    LEFT JOIN menu_dia m ON m.fecha = s.fecha
                    LEFT JOIN menu_platos p ON p.menu_dia_id = m.id
                    LEFT JOIN platos_catalogo c ON c.id = p.plato_id
                    WHERE s.fecha = %s
                    ORDER BY CASE m.tipo_comida WHEN 'DESAYUNO' THEN 1
                             WHEN 'ALMUERZO' THEN 2 WHEN 'CENA' THEN 3 END,
                             p.es_refresco, p.orden, p.id
                """, (fecha,))
                rows = cur.fetchall()
        finally:
            conn.close()
        if not rows:
            raise MenuNoPublicado()
        if rows[0][0]:
            raise SinServicio()
        comidas = {}
        for _, _, identificador, tipo, *valores in rows:
            if identificador is None:
                raise MenuNoPublicado()
            nutrientes, plato_id, nombre, refresco = valores[:4], *valores[4:]
            if identificador not in comidas:
                comidas[identificador] = [tipo.lower(), nutrientes, [], False]
            if plato_id is not None:
                comidas[identificador][2].append(Plato(plato_id, nombre))
                comidas[identificador][3] |= refresco
        for tipo, nutrientes, platos, tiene_refresco in comidas.values():
            if not platos or any(valor is None or valor < 0 for valor in nutrientes):
                raise MenuNoPublicado()
            if tipo in ("almuerzo", "cena") and not tiene_refresco:
                raise MenuNoPublicado()

        def decimal(valor):
            return Decimal(str(valor)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)
        return Menu(fecha, rows[0][1], tuple(
            Comida(identificador, tipo, *(decimal(v) for v in nutrientes), tuple(platos))
            for identificador, (tipo, nutrientes, platos, _) in comidas.items()
        ))
