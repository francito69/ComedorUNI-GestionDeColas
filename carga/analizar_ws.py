"""Latencia de reparto de los broadcasts de /queue/ws/active-service.

Lee la salida `--out json` de k6 (carga/escenario_ws.js). Cada broadcast llega a
los 500 clientes casi a la vez; las llegadas se agrupan por cercanía y, dentro
de cada grupo, la latencia de un cliente es su llegada menos la primera llegada
del grupo. Es la demora de reparto entre clientes (y entre workers), no la
latencia desde que el servidor publica: el mensaje no lleva hora de envío.

    python carga/analizar_ws.py ws.json
"""
import json
import sys
from datetime import datetime

SEPARACION_S = 5.0  # los broadcasts salen cada 15 s; 5 s de hueco separa grupos


def percentil(valores: list[float], p: float) -> float:
    orden = sorted(valores)
    return orden[min(len(orden) - 1, int(round(p / 100 * (len(orden) - 1))))]


def llegadas(ruta: str) -> list[float]:
    tiempos = []
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            punto = json.loads(linea)
            if punto.get("type") == "Point" and punto.get("metric") == "ws_broadcast_rx":
                tiempos.append(datetime.fromisoformat(punto["data"]["time"]).timestamp())
    return sorted(tiempos)


def agrupar(tiempos: list[float]) -> list[list[float]]:
    grupos: list[list[float]] = []
    for t in tiempos:
        if grupos and t - grupos[-1][-1] <= SEPARACION_S:
            grupos[-1].append(t)
        else:
            grupos.append([t])
    return grupos


def main() -> None:
    grupos = agrupar(llegadas(sys.argv[1]))
    demoras = []
    for i, g in enumerate(grupos, 1):
        d = [(t - g[0]) * 1000 for t in g]
        demoras += d
        print(f"broadcast {i}: {len(g)} clientes, reparto p95 {percentil(d, 95):.1f} ms, max {max(d):.1f} ms")
    if demoras:
        print(f"TOTAL: {len(demoras)} entregas, p50 {percentil(demoras, 50):.1f} ms, "
              f"p95 {percentil(demoras, 95):.1f} ms, max {max(demoras):.1f} ms")
    else:
        print("sin broadcasts recibidos")


if __name__ == "__main__":
    assert agrupar([0, 0.1, 0.2, 15, 15.3]) == [[0, 0.1, 0.2], [15, 15.3]]
    assert percentil([1, 2, 3, 4, 5], 50) == 3
    main()
