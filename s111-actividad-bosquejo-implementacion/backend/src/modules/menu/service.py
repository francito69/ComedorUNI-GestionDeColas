from datetime import date
from zoneinfo import ZoneInfo

from ...shared.db import get_db_conn

LIMA_TZ = ZoneInfo("America/Lima")


def fecha_peru() -> date:
    from datetime import datetime
    return datetime.now(LIMA_TZ).date()


def get_menu(fecha: date) -> list[dict]:
    """
    Retorna las comidas del día con sus platos y aporte nutricional.
    Ordenadas DESAYUNO → ALMUERZO → CENA.
    """
    conn = get_db_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT m.id, m.tipo_comida,
                       m.energia_kcal, m.lipidos_g, m.proteinas_g, m.carbohidratos_g,
                       p.id, p.nombre
                FROM menu_dia m
                LEFT JOIN menu_platos p ON p.menu_dia_id = m.id
                WHERE m.fecha = %s
                ORDER BY
                    CASE m.tipo_comida
                        WHEN 'DESAYUNO' THEN 1
                        WHEN 'ALMUERZO' THEN 2
                        WHEN 'CENA'     THEN 3
                    END,
                    p.id ASC
                """,
                (fecha,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    # Agrupar platos por comida
    comidas: dict[int, dict] = {}
    for row in rows:
        menu_id, tipo, energia, lipidos, proteinas, carbohidratos, plato_id, plato_nombre = row
        if menu_id not in comidas:
            comidas[menu_id] = {
                "id": menu_id,
                "tipo_comida": tipo,
                "energia_kcal": float(energia) if energia else None,
                "lipidos_g": float(lipidos) if lipidos else None,
                "proteinas_g": float(proteinas) if proteinas else None,
                "carbohidratos_g": float(carbohidratos) if carbohidratos else None,
                "platos": [],
            }
        if plato_id:
            comidas[menu_id]["platos"].append({"id": plato_id, "nombre": plato_nombre})

    return list(comidas.values())
