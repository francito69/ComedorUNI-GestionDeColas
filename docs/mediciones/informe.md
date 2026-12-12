# Informe de Medición de Rendimiento — Lab 12

> Las secciones 1 a 5 son la medición original del 25 de noviembre de 2026 y se conservan como registro histórico. La **sección 6** es la remedición del 12 de diciembre de 2026, que corrige sus límites (una sola corrida después de la mejora, `GET /health` en vez de WebSockets y saturación no medida con `docker stats`) y es la que debe citarse.

## 1. Carga aplicada y escenario
- **Escenario de referencia:** Escenario 4 de [`docs/escenarios.md`](../escenarios.md) (umbral `p95 < 500 ms`, tasa de éxito `> 99%`).
- **Script ejecutado:** [`carga/escenario.js`](../../carga/escenario.js) con `k6 run -e BASE=http://localhost:8000 carga/escenario.js` (`500 VUs` concurrentes durante `30 s`, `sleep(1)`, apuntando a `GET /health`).
- **Metodología:** 3 corridas seguidas antes de la mejora y 3 corridas seguidas después de la mejora; se descarta la 1.ª corrida de cada bloque por estar el sistema en frío.

## 2. Cuello de botella identificado
Durante las pruebas iniciales con `docker stats --no-stream` y los resultados de `k6`:
- `comedor-uni-backend-1` (1 solo worker de `uvicorn`): `1.39% CPU` promedio en reposo, `1.044 GiB` RAM, saturando su único event loop y su cola de conexiones TCP cuando 500 VUs conectan simultáneamente (`4.73%` de `connectex: No connection could be made` y `p95 = 2.48 s` en la corrida 3).
- `comedor-uni-postgres-1` (`76 MiB`), `rabbitmq` (`173 MiB`) y `redis` (`15.7 MiB`) no mostraron saturación.

**Comparación con la hipótesis ([`hipotesis.md`](hipotesis.md)):** La hipótesis acertó en señalar al **backend FastAPI con 1 solo worker** como el cuello de botella (esperábamos `~800 ms` y medimos `459.65 ms` en corrida 2 y `2.48 s` en corrida 3, superando el umbral de `500 ms`).

## 3. Única mejora aplicada
En [`compose.yaml`](../../compose.yaml) (commit `perf: aumentar a 4 workers de uvicorn en compose.yaml (#34)`), se pasó de 1 worker por defecto a **4 workers**:
```yaml
command: ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

## 4. Comparación Antes vs. Después

| Qué | Antes (1 worker) — Corrida 2 / 3 | Después (4 workers) — Corrida 3 | Qué significa |
|---|---|---|---|
| **Latencia p95** | `459.65 ms` / **`2.48 s`** (`2480 ms`) | **`368.22 ms`** | Cumple el umbral `< 500 ms` de forma estable |
| **Throughput** | `399.10 req/s` / **`265.16 req/s`** | **`414.29 req/s`** | +56% más peticiones atendidas por segundo |
| **Tasa de error** | `2.42%` / **`4.73%`** | **`2.92%`** | Bajaron los rechazos TCP, pero aún quedan en el pico inicial |
| **Carga aplicada** | `500 VUs · 30 s · GET /health` | `500 VUs · 30 s · GET /health` | Misma carga: comparación válida |

## 5. Decisión
- **¿Se queda la mejora?** **Sí**, se queda `--workers 4` en `compose.yaml` porque reduce la latencia `p95` por debajo de `500 ms` (`368.22 ms`) y aumenta el throughput a `414.29 req/s`.
- **¿Ya se cumple el escenario?** Cumple la latencia (`p95 < 500 ms`), pero la tasa de éxito (`97.07%`) aún no llega al `> 99%` por rechazos TCP en el arranque brusco de 500 VUs en 1 solo contenedor.
- **Siguiente paso:** Agregar un balanceador (`nginx` o réplicas en Compose) o ajustar `--backlog` de `uvicorn` y probar con `ramping-vus` para eliminar el `2.92%` de rechazos iniciales.

## 6. Remedición del 12 de diciembre de 2026

### 6.1 Qué se midió y cómo

- **Configuraciones:** 1 worker y 4 workers de uvicorn, con el mismo código y el mismo `compose.yaml`. La cantidad de workers se elige con `BACKEND_WORKERS` (por defecto 4), sin editar el archivo. Se verificó con `docker compose top`: 1 proceso con 1 worker y, con 4 workers, el proceso padre más 4 de trabajo (además del rastreador de recursos de `multiprocessing`).
- **Cargas** (500 clientes que arrancan a la vez, igual que en la medición original):
  - [`carga/escenario.js`](../../carga/escenario.js): `GET /health` durante 30 s. Es la misma carga del 25 de noviembre, para comparar.
  - [`carga/escenario_ws.js`](../../carga/escenario_ws.js): 500 WebSockets a `/queue/ws/active-service`. Es lo que plantea la [hipótesis](hipotesis.md). Mide el tiempo desde que se abre la conexión hasta recibir el snapshot del estado de turnos (*snapshot*), y la latencia de reparto de los broadcasts periódicos entre clientes y workers con [`carga/analizar_ws.py`](../../carga/analizar_ws.py).
- **Origen de la carga:** k6 en Windows contra `localhost:8000`, como en la medición original, y k6 dentro de la red de Compose contra `backend:8000` (imagen `grafana/k6`), para separar lo que pasa en el backend de lo que pasa en el reenvío de puertos de Windows a Docker Desktop.
- **Corridas:** 3 seguidas por tipo y configuración, con el backend recién reiniciado y 20 s de pausa entre corridas. Se descarta la 1.ª (en frío) y se reportan la 2.ª y la 3.ª. Durante cada corrida desde Windows se tomaron muestras de `docker stats`.
- **Entorno:** Windows 11, Docker 29.8.2 (VM de 12 CPU y 8 GB) y k6 2.4.0. En la misma VM había contenedores de otros proyectos encendidos, que en reposo sumaban cerca del 25 % de un núcleo.
- **Evidencia:** [`remedicion-2026-12-12/`](remedicion-2026-12-12/) guarda el resumen de k6, el log y las muestras de `docker stats` de cada corrida, además de [`resumen.txt`](remedicion-2026-12-12/resumen.txt) con todas las corridas, incluidas las descartadas. No se versionó la salida JSON completa de k6 de las corridas WebSocket (15 MB); se regenera con los comandos de 6.5.

### 6.2 Resultados (corridas 2 y 3)

**`GET /health`**

| Origen | Workers | p95 | req/s | Error | CPU backend (mediana / pico, % de un núcleo) |
|---|---|---|---|---|---|
| Windows | 1 | 84.3 / 101.7 ms | 484.9 / 487.1 | 2.41 / 2.38 % | 28–33 / 54–56 % |
| Windows | 4 | **16.7 / 13.0 ms** | 492.2 / 492.5 | 2.41 / 2.39 % | 48 / 68–69 % |
| Red de Compose | 1 | 76.2 / 66.3 ms | 486.9 / 484.5 | **0 %** | — |
| Red de Compose | 4 | 14.6 / 23.3 ms | 495.6 / 491.6 | **0 %** | — |

**WebSockets (`/queue/ws/active-service`)**

| Origen | Workers | Conectan | Snapshot p95 | Snapshot mediana | Reparto del broadcast p95 |
|---|---|---|---|---|---|
| Red de Compose | 1 | 500 de 500 | **1632 / 1551 ms** | 847 / 782 ms | 17.7 / 29.7 ms |
| Red de Compose | 4 | 500 de 500 | **672 / 544 ms** | 460 / 333 ms | 6.0 / 4.2 ms |
| Windows | 1 | 206 de 500 | 747 / 944 ms | 455 / 549 ms | 18.5 / 16.5 ms |
| Windows | 4 | 205 y 208 de 500 | 315 / 334 ms | 205 / 217 ms | 10.3 / 3.6 ms |

### 6.3 Qué muestran

1. **Los rechazos no los produce el backend.** Desde Windows, cerca del 2.4 % de las peticiones HTTP fallan con `connectex: … actively refused` y unos 295 de 500 handshakes WebSocket no se completan (fallan en 16 a 34 ms). Pasa igual con 1 y con 4 workers. Esas conexiones no aparecen en el log de uvicorn, y desde dentro de la red de Compose hay **0 %** de errores y 500 de 500 WebSockets conectados. El límite está en el camino de Windows al contenedor (el reenvío de puertos de Docker Desktop) ante 500 conexiones simultáneas, no en uvicorn. Agregar workers no lo corrige. En producción ese camino lo reemplazaría el balanceador o proxy real, que no se midió.
2. **Con `GET /health`, 1 worker ya cumplía el umbral en esta máquina** (p95 de 66 a 102 ms). No se reproducen los 2.48 s del 25 de noviembre. Con 4 workers el p95 baja de 3 a 8 veces según la corrida (13 a 23 ms) y el throughput apenas cambia (+1 a 2 %), porque lo fija la carga: 500 clientes con `sleep(1)` dan como máximo unas 500 req/s.
3. **Con WebSockets, que es lo que plantea la hipótesis, 1 worker no cumple y 4 workers tampoco del todo.** Con los 500 clientes conectados, el snapshot tiene un p95 de 1.55 a 1.63 s con 1 worker, peor que los ~800 ms esperados. Con 4 workers baja a 0.54 a 0.67 s, de 2.4 a 2.9 veces mejor, pero sigue **por encima de 500 ms**. Las corridas desde Windows parecían cumplir con 4 workers (315 a 334 ms), pero solo porque conectaba el 41 % de los clientes. No sirven para evaluar el escenario.
4. **El reparto entre workers por Redis Pub/Sub no es el cuello de botella.** Un broadcast llega a los 500 clientes con una diferencia p95 de 4 a 30 ms entre el primero y el último, con 1 y con 4 workers (ver [ADR-004](../adr/ADR-004-sincronizacion-websockets-entre-workers.md)). Es la demora de reparto entre clientes, no la latencia desde la publicación, porque el mensaje no lleva hora de envío.
5. **La CPU no confirma un event loop saturado.** Con 1 worker y `GET /health`, el backend usó como máximo 54 a 56 % de un núcleo; durante las corridas WebSocket desde Windows, menos aún. Lo que tarda es la entrega del snapshot: cada conexión nueva consulta PostgreSQL en un hilo (`asyncio.to_thread(active_service_payload)`), y cada proceso tiene un pool de 1 a 20 conexiones y un pool de hilos limitado. Que 500 consultas simultáneas hagan fila ahí es la explicación más probable, y explicaría por qué 4 procesos, con 4 pools, mejoran. **No se midió**: queda como hipótesis para la siguiente iteración.

### 6.4 Decisión

- **Se mantienen los 4 workers.** Mejoran el p95 del snapshot WebSocket de 2.4 a 2.9 veces y el de HTTP de 3 a 8 veces, sin errores nuevos.
- **El escenario 4 todavía no se cumple:** el snapshot WebSocket queda en 0.54 a 0.67 s de p95 con 500 conexiones simultáneas.
- **Siguiente paso:** medir dónde espera la conexión nueva (pool de PostgreSQL o de hilos) y probar a servir el snapshot desde una copia en memoria o en Redis que ya actualiza `active_service_worker` cada 15 s, en vez de consultar la base por cada conexión. Repetir con llegada escalonada (`ramping-vus`) y con un proxy delante, para separar el arranque brusco del límite del backend.

### 6.5 Reproducir

Con el sistema arriba (`docker compose up -d --build`; `BACKEND_WORKERS=1` para 1 worker), desde la raíz:

```powershell
k6 run -e BASE=http://localhost:8000 carga/escenario.js
k6 run -e BASE=ws://localhost:8000 --out json=ws.json carga/escenario_ws.js
python carga/analizar_ws.py ws.json
# Desde la red de Compose (sin el reenvío de puertos de Windows):
docker run --rm --network comedor-uni_default -v ${PWD}/carga:/scripts grafana/k6 run -e BASE=ws://backend:8000 /scripts/escenario_ws.js
```
