"""
Experimento de resiliencia (Lab 11): inyecta UNA falla y mide qué le hace al
sistema. Se corre igual antes y después de aplicar el patrón, para comparar
la misma falla con los mismos números.

Requisitos: el sistema levantado con `docker compose up --build` desde la raíz.
Solo usa la librería estándar; se ejecuta desde la raíz del repo:

    python backend/scripts/experimento_resiliencia.py --falla rabbitmq-stop
    python backend/scripts/experimento_resiliencia.py --falla rabbitmq-pause
    python backend/scripts/experimento_resiliencia.py --falla postgres-stop
    (con Podman: agregar --motor podman)

Qué hace:
  1. Crea N estudiantes de prueba y sus sesiones (Postgres + Redis).
  2. Provoca la falla (stop = el servicio no existe; pause = el servicio
     existe pero no contesta: la dependencia "colgada").
  3. Dispara N POST /queue/join en paralelo y mide cada respuesta, más un
     GET /ping durante la falla (¿se cae todo o solo lo que depende?).
  4. Restaura el servicio y cuenta cuántos eventos turno.encolado llegaron
     de verdad al consumidor M5 (tabla historial_encolamiento).
"""
import argparse
import json
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid

CLIENTE_TIMEOUT_S = 30  # tope del cliente: más que esto cuenta como "colgado"

FALLAS = {
    "rabbitmq-stop":  ("rabbitmq", "stop",  "start"),
    "rabbitmq-pause": ("rabbitmq", "pause", "unpause"),
    "postgres-stop":  ("postgres", "stop",  "start"),
    "postgres-pause": ("postgres", "pause", "unpause"),
    "ninguna":        (None, None, None),
}


def compose(motor: str, *args: str, entrada: str | None = None) -> str:
    r = subprocess.run(
        [motor, "compose", *args], input=entrada, capture_output=True,
        text=True, encoding="utf-8", check=True,
    )
    return r.stdout


def psql(motor: str, sql: str) -> str:
    return compose(motor, "exec", "-T", "postgres", "psql", "-U", "postgres",
                   "-d", "comedor_uni", "-tA", "-c", sql).strip()


def preparar(motor: str, n: int, run_id: str) -> list[tuple[str, str]]:
    codigos = [f"X{run_id}{i:03d}" for i in range(n)]
    valores = ",".join(f"('{c}','Prueba','Resiliencia')" for c in codigos)
    psql(motor, f"INSERT INTO estudiantes (codigo, nombres, apellido_paterno) VALUES {valores};")
    # El turno PRUEBA está siempre abierto; se le da cupo de sobra.
    psql(motor, "UPDATE turno_dia SET raciones_max = 100000, abierto = TRUE "
                "WHERE config_id = (SELECT id FROM turnos_config WHERE tipo = 'PRUEBA');")
    pares = []
    for c in codigos:
        sid = uuid.uuid4().hex
        sesion = json.dumps({"codigo": c, "email": "", "nombre": "Prueba", "creditos": 0,
                             "foto_base64": "", "device_id": "exp"})
        compose(motor, "exec", "-T", "redis", "redis-cli", "SET", f"session:{sid}", sesion, "EX", "3600")
        pares.append((c, sid))
    return pares


def pedir(url: str, cuerpo: dict | None = None) -> tuple[int | str, float]:
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=CLIENTE_TIMEOUT_S) as r:
            estado: int | str = r.status
    except urllib.error.HTTPError as e:
        estado = e.code
    except TimeoutError:
        estado = "colgado"
    except urllib.error.URLError as e:
        estado = "colgado" if isinstance(e.reason, TimeoutError) else f"error:{e.reason}"
    return estado, time.perf_counter() - t0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # la consola de Windows usa cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--falla", choices=FALLAS, required=True)
    ap.add_argument("-n", type=int, default=10, help="peticiones /queue/join en paralelo")
    ap.add_argument("--puerto", type=int, default=8000)
    ap.add_argument("--motor", default="docker", choices=["docker", "podman"])
    ap.add_argument("--espera-entrega", type=int, default=45,
                    help="segundos a esperar, tras restaurar, a que lleguen los eventos")
    a = ap.parse_args()

    # 127.0.0.1 y no localhost: en Windows, localhost puede resolver a ::1 y caer
    # en otro proceso (p. ej. el relay de WSL) que escucha el mismo puerto.
    base = f"http://127.0.0.1:{a.puerto}"
    run_id = uuid.uuid4().hex[:6]
    servicio, romper, restaurar = FALLAS[a.falla]

    pares = preparar(a.motor, a.n, run_id)
    print(f"[exp] {a.falla}: {a.n} estudiantes de prueba (run {run_id})")

    if servicio:
        compose(a.motor, romper, servicio)
        print(f"[exp] {a.motor} compose {romper} {servicio}")
        time.sleep(2)

    resultados: list[tuple[int | str, float]] = [None] * a.n  # type: ignore[list-item]

    def una(i: int, sid: str) -> None:
        resultados[i] = pedir(f"{base}/queue/join", {"sid": sid, "tipo": "PRUEBA"})

    hilos = [threading.Thread(target=una, args=(i, sid)) for i, (_, sid) in enumerate(pares)]
    t0 = time.perf_counter()
    for h in hilos:
        h.start()
    time.sleep(0.5)
    ping = pedir(f"{base}/ping")  # mientras los join están en vuelo
    for h in hilos:
        h.join()
    total = time.perf_counter() - t0

    # Segunda ola, con la falla todavía activa: ¿aprendió el sistema algo de
    # la primera (circuito abierto) o vuelve a pagar el mismo costo?
    pares2 = preparar(a.motor, a.n, run_id + "b") if servicio != "postgres" else []
    resultados2 = [pedir(f"{base}/queue/join", {"sid": sid, "tipo": "PRUEBA"}) for _, sid in pares2]

    if servicio:
        compose(a.motor, restaurar, servicio)
        print(f"[exp] {a.motor} compose {restaurar} {servicio}; esperando {a.espera_entrega}s la entrega")
        time.sleep(a.espera_entrega)

    estados = [r[0] for r in resultados]
    tiempos = [r[1] for r in resultados]
    turnos = psql(a.motor, f"SELECT count(*) FROM turnos t JOIN estudiantes e ON e.id = t.estudiante_id "
                           f"WHERE e.codigo LIKE 'X{run_id}%';")
    entregados = psql(a.motor, f"SELECT count(*) FROM historial_encolamiento h JOIN estudiantes e "
                               f"ON e.id = h.estudiante_id WHERE e.codigo LIKE 'X{run_id}%';")

    print("\n── Resultado ─────────────────────────────────────────────")
    print(f"falla                 : {a.falla}")
    print(f"/queue/join estados   : { {s: estados.count(s) for s in set(estados)} }")
    print(f"/queue/join tiempo    : min {min(tiempos):.2f}s · mediana {statistics.median(tiempos):.2f}s · max {max(tiempos):.2f}s")
    print(f"ola completa          : {total:.2f}s")
    print(f"/ping durante la falla: {ping[0]} en {ping[1]:.2f}s")
    if resultados2:
        t2 = [r[1] for r in resultados2]
        e2 = [r[0] for r in resultados2]
        print(f"2ª ola (secuencial)   : { {s: e2.count(s) for s in set(e2)} } · mediana {statistics.median(t2):.2f}s · max {max(t2):.2f}s")
    print(f"turnos creados en BD  : {turnos} de {a.n + len(pares2)}")
    print(f"eventos entregados M5 : {entregados} de {turnos} (tras {a.espera_entrega}s de restaurar)")


if __name__ == "__main__":
    main()
