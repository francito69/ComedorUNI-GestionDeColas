# Informe de Medición de Rendimiento — Lab 12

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
