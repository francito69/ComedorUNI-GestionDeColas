# ADR-004 WebSockets y tareas periódicas con varios workers de Uvicorn

Estado aceptado. Implementado el 27 de septiembre de 2026 (commit b189c5f); registrado como ADR el 12 de diciembre de 2026, a pedido de la revisión de la Entrega 1.

## Contexto

ADR-002 dejó todo el backend en un solo proceso FastAPI. Para atender la hora punta, `compose.yaml` levanta ese proceso con varios workers de Uvicorn (4 desde la semana 12, PR #37). Cada worker es un proceso aparte, con su propia memoria, y eso rompe dos cosas que funcionaban con un solo proceso:

1. **Los WebSockets.** Cada worker guarda en memoria los sockets que él aceptó (`modules/colas/manager.py`). Si el turno de un estudiante conectado al worker A lo llama el worker B, un `manager.send()` local en B no encuentra el socket y el aviso se pierde sin error.
2. **Las tareas periódicas.** `inactivity_worker` (cada 60 s) y `active_service_worker` (cada 15 s) arrancan en el `lifespan`, uno por proceso. Con 4 workers, cada ciclo cancelaría y llamaría turnos 4 veces y publicaría eventos repetidos.

El escenario 4 de calidad pide que la notificación llegue al destinatario sin importar en qué proceso esté conectado.

## Alternativas consideradas

| Alternativa | A favor | En contra |
| --- | --- | --- |
| Un solo worker | Sin problema de memoria compartida. | El Lab 12 midió que un worker satura su event loop con 500 VUs (p95 de 2480 ms). |
| Sesiones pegajosas en un balanceador | El socket y quien lo llama quedarían en el mismo proceso. | El llamado lo dispara el worker de inactividad o la acción de otro estudiante, no el propio cliente: la afinidad no lo resuelve. |
| RabbitMQ para los avisos WebSocket | Ya está en el sistema. | Habría que crear una cola por proceso. Los avisos son efímeros y no necesitan persistencia ni confirmación. |
| **Redis Pub/Sub para los avisos y un lock en Redis para las tareas (elegida)** | Redis ya guarda las sesiones. Pub/Sub entrega a todos los suscriptores, y `SET NX EX` da un lock con vencimiento en una línea. | Pub/Sub no guarda mensajes: si un listener está desconectado, el aviso se pierde. |
| Sacar las tareas a un proceso aparte (cron o worker dedicado) | No compiten entre workers. | Un contenedor más que operar. Contradice el despliegue de un solo backend de ADR-002. |

## Decisión

- **Avisos:** el código de Colas no envía directo al manager local. Publica en Redis con `publish_to_session` (canal `ws:session`, dirigido a un `codigo`) o `publish_broadcast` (canal `ws:broadcast`). Cada worker corre `start_ws_bus_listener` desde el `lifespan`: recibe todo y entrega solo a los sockets que tiene localmente. Si la suscripción se cae, se reconecta a los 3 s (`shared/ws_bus.py`).
- **Tareas periódicas:** antes de cada ciclo, el worker pide `try_acquire(nombre, ttl)`, que es `SET lock:<nombre> 1 NX EX ttl` (`shared/leader_lock.py`). Solo el que gana ejecuta el ciclo; los demás se saltan esa vuelta. El TTL es un poco menor que el intervalo (55 s y 12 s), así que si el ganador muere, el lock ya venció en el ciclo siguiente.
- `active_service_worker` manda siempre el estado completo y no la diferencia con el ciclo anterior, porque ese «último valor» viviría en la memoria del worker que ganó el lock y cambia de un ciclo a otro.

## Consecuencias

### Lo que ganamos

- Se pueden subir los workers sin tocar el código de Colas. La mejora del Lab 12 (de 1 a 4 workers: p95 de 2480 a 368 ms) se apoyó en esto.
- Un ciclo de inactividad corre una sola vez por intervalo, sin turnos llamados ni cancelados por duplicado.
- Todo queda dentro del despliegue único de ADR-002; Redis ya estaba en el sistema.

### Lo que perdemos o tenemos que cuidar

- Redis pasa a ser necesario para los avisos en tiempo real. Si se cae, los turnos se siguen reservando en PostgreSQL, pero nadie recibe el aviso hasta reconectar. La app recupera el estado con `GET /queue/status`.
- Pub/Sub es «a lo sumo una vez»: un aviso publicado mientras un listener se reconecta se pierde. Los eventos de negocio no pasan por aquí; van por RabbitMQ con el respaldo de `docs/resiliencia.md`.
- El lock no es un algoritmo de consenso. Si un ciclo tarda más que su TTL, otro worker puede empezar el siguiente mientras el primero sigue corriendo. Con 55 s de TTL y ciclos de milisegundos no ha pasado, pero es el límite conocido.
- La entrega entre procesos reales con 500 conexiones no está medida: `test_ws_bus.py` la prueba con Redis y managers simulados, y el Lab 12 midió `GET /health` (escenario 4).

## Evidencia

- Código: `backend/src/shared/ws_bus.py`, `backend/src/shared/leader_lock.py`, `backend/src/modules/colas/worker.py` y el `lifespan` de `backend/src/main.py`.
- Pruebas: `backend/tests/test_ws_bus.py` y las de caracterización de `colas/worker.py` (ciclo sin lock no ejecuta acciones).
- Relación: complementa [ADR-002](ADR-002-estilo-arquitectonico-monolito-modular.md) y el escenario 4 de [escenarios](../escenarios.md).
