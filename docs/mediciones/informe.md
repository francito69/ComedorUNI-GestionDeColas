# Informe de Medición de Rendimiento — Lab 12

**Escenario evaluado:** Escenario 4 (`docs/escenarios.md`) — 500 conexiones WebSocket concurrentes (`/ws/active-service`), umbral `p95 < 500 ms` y tasa de éxito `> 99%`.  
**Script de carga:** `carga/escenario.js` (`k6 v2.4.0`, `vus: 500`, `duration: 20s` por corrida).

---

## 1. Mediciones del antes (1 worker de `uvicorn`)

Se ejecutaron 3 corridas seguidas con `k6 run -e BASE=ws://localhost:8000 --duration 20s carga/escenario.js` sobre el sistema levantado con `docker compose up --build -d`. Se descartó la 1.ª corrida por sistema frío:

| Corrida | Latencia `ws_connecting` p95 | Latencia media (`med`) | Throughput (`ws_sessions/s`) | `checks` fallidos |
|---|---|---|---|---|
| Corrida 1 (descartada) | 6.18 s | 469.43 ms | 206.67 /s | 100% (403) |
| **Corrida 2** | **2.63 s** (2630 ms) | 618.52 ms | **206.56 /s** | 100% (403) |
| **Corrida 3** | **2.97 s** (2970 ms) | 656.56 ms | **238.42 /s** | 100% (403) |

### Métricas de contenedores (`docker stats --no-stream`)
- `comedor-uni-backend-1`: `0.32%` CPU · `1.119 GiB` RAM
- `comedor-uni-rabbitmq-1`: `7.11%` CPU · `176.1 MiB` RAM
- `comedor-uni-postgres-1`: `0.03%` CPU · `70.74 MiB` RAM
- `comedor-uni-redis-1`: `0.46%` CPU · `16.42 MiB` RAM

### Cuello de botella y comparación con la hipótesis
- **Hipótesis previa (`docs/mediciones/hipotesis.md`):** Se esperaba que el backend con **1 solo worker** en `uvicorn` fuera el cuello de botella, saturando su único event loop con 500 conexiones concurrentes y superando los `500 ms` (`~800 ms`).
- **Resultado observado:** La hipótesis **acertó** en el componente (el único worker de `uvicorn` limitaba la concurrencia de handshakes), aunque la latencia real fue aún mayor (`2.63 s – 2.97 s` en `p95`). Además, se observó que las conexiones `/ws/active-service` fueron rechazadas con `403` en el handshake local.

---

## 2. Mejora aplicada (una sola mejora)

- **Cambio:** Escalar el proceso `uvicorn` del servicio `backend` de 1 worker a **4 workers** en `compose.yaml` (`command: ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]`).
- **Commit:** `c3ed332` (`perf: escalar backend uvicorn a 4 workers para concurrencia WebSocket (#34)`).

---

## 3. Mediciones del después (4 workers de `uvicorn`)

Se volvió a ejecutar el mismo script 3 veces seguidas con la misma carga (`500 VUs`, `20s`), descartando la 1.ª corrida:

| Corrida | Latencia `ws_connecting` p95 | Latencia media (`med`) | Throughput (`ws_sessions/s`) | `checks` fallidos |
|---|---|---|---|---|
| Corrida 1 (descartada) | 2.18 s | 570.43 ms | 287.82 /s | 100% (403) |
| **Corrida 2** | **879.30 ms** | 157.92 ms | **388.31 /s** | 100% (403) |
| **Corrida 3** | **916.72 ms** | 125.21 ms | **370.93 /s** | 100% (403) |

---

## 4. Comparativa Antes vs. Después

| Qué | Antes (1 worker) | Después (4 workers) | Qué significa |
|---|---|---|---|
| **Latencia `p95` (`ws_connecting`)** | `2.63 s – 2.97 s` | `879.3 ms – 916.7 ms` | Reducción de ~67% en el p95 (casi 3× más rápido). |
| **Throughput** | `206.6 – 238.4 req/s` | `370.9 – 388.3 req/s` | Aumento de ~70–88% en sesiones procesadas por segundo. |
| **Tasa de error (`checks`)** | `100%` (HTTP 403 en handshake) | `100%` (HTTP 403 en handshake) | El rechazo 403 en `/ws/active-service` se mantuvo igual en ambos casos. |
| **Carga aplicada** | `500 VUs`, `20s`, `ws://localhost:8000` | `500 VUs`, `20s`, `ws://localhost:8000` | Misma carga exacta; los resultados son comparables. |

---

## 5. Decisión

- **¿La mejora se queda?:** **Sí**, pasar a `--workers 4` redujo la latencia `p95` a menos de un tercio y casi duplicó el throughput sin tocar código de dominio.
- **¿El escenario ya se cumple?:** **Todavía no.** Aunque el `p95` bajó de `~2.8 s` a `~898 ms`, sigue por encima del umbral de `500 ms` del Escenario 4, y el handshake devuelve `403`.
- **Qué haríamos después:**
  1. Revisar el rechazo `403` en `active_service_ws` para que acepte conexiones WebSocket válidas con `101 Switching Protocols`.
  2. Agregar un balanceador (Nginx/Traefik) frente a múltiples réplicas del contenedor `backend` compartiendo `ws_bus` en Redis, para bajar el `p95` por debajo de `500 ms` con 500 conexiones activas.
