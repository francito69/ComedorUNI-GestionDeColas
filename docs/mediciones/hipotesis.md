# Hipótesis de rendimiento

**Escenario de la semana 2 (Escenario 4 — Eficiencia de Desempeño):** 500 conexiones WebSocket concurrentes solicitan el estado del turno mientras el sistema atiende el despacho activo de turnos, con una latencia de entrega menor a `500 ms` y una tasa de éxito del `100%`.

Creemos que el cuello de botella es el **backend FastAPI corriendo con 1 solo worker** (un único proceso en `uvicorn`), porque al tener un solo proceso atendiendo las 500 conexiones WebSocket abiertas en paralelo junto con las peticiones HTTP y la lectura del bus de eventos, ese único event loop se va a saturar y las notificaciones se van a retrasar. Con varias réplicas o workers compartiendo el bus de Redis (`ws_bus`) la carga se repartiría mejor.

Esperamos un **p95 de ~800 ms** con **500 conexiones WebSocket concurrentes** (por encima del umbral de `500 ms` del escenario).
