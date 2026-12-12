# ADR-004 Sincronización de WebSockets entre procesos con Redis Pub/Sub

Estado aceptado, 12 de diciembre de 2026. Es un registro retroactivo: el mecanismo se implementó el 27 de septiembre de 2026 (commit `b189c5f`, "simulacion-produccion") y hasta ahora solo estaba mencionado de paso en el ADR-002 y en el escenario 4.

## Contexto

El estudiante no tiene que refrescar la pantalla para enterarse de lo que pasa con su turno. El backend le avisa en vivo por WebSocket cuando lo llaman, cuando confirma o cuando se cancela su turno por inactividad. La pantalla de inicio, además, se entera sola de si el almuerzo o la cena están abiertos. Hoy hay tres canales

| Endpoint | Para qué | Quién guarda los sockets |
|---|---|---|
| `/queue/ws/{sid}` | Ticket del estudiante: `llamado`, `estado`, `cancelado`, `pong` | `QueueConnectionManager` (por `codigo`), `modules/colas/manager.py` |
| `/queue/ws/active-service` | Pantalla de inicio, pública: estado de los turnos activos | `ActiveServiceConnectionManager` (conjunto), mismo archivo |
| `/session/ws/{sid}` | Una por dispositivo: avisa `session_revoked` cuando otro dispositivo toma la sesión | `SessionConnectionManager` (por `sid`), `modules/identidad/session_manager.py` |

Un socket abierto vive en la memoria del proceso que aceptó la conexión, y no se puede pasar a otro proceso. Con un solo proceso de uvicorn eso no importa. Pero el despliegue de producción corre varios (`WEB_CONCURRENCY`, 4 por defecto en `backend/docker-compose.prod.yml`, la mejora del Lab 12), y entonces el estudiante queda conectado a un proceso y el aviso puede originarse en otro, por ejemplo

- el endpoint `/queue/confirm` o `/queue/leave` que llama al siguiente lo atiende otro proceso;
- `inactivity_worker` cancela y llama turnos en el proceso que ganó el lock de Redis (`shared/leader_lock.py`), que no tiene por qué ser el del estudiante.

Si ese proceso hiciera `manager.send()` sobre su manager local, no encontraría el socket y el aviso se perdería sin ningún error. El escenario 4 (`docs/escenarios.md`) pide entregar avisos a 500 clientes repartidos entre réplicas en menos de 500 ms.

## Alternativas consideradas

### 1. Redis Pub/Sub como bus entre procesos (la elegida)

Quien genera el aviso lo publica en un canal de Redis. Todos los procesos están suscritos; cada uno lo recibe y solo lo entrega si tiene ese socket conectado. Redis ya está en el stack para sesiones, el lock de líder y el respaldo de eventos pendientes, así que no se agrega infraestructura.

### 2. Sticky sessions en el balanceador

Que cada estudiante caiga siempre en el mismo proceso. No resuelve el problema: el aviso no lo genera el estudiante, lo genera el endpoint de otro estudiante o el worker de inactividad, que corren donde les toque. Además uvicorn con `--workers` reparte las conexiones desde el sistema operativo y no ofrece afinidad.

### 3. Mandar los avisos por RabbitMQ

RabbitMQ ya se usa para eventos de dominio (`turno.llamado`, `turno.cancelado`) que consume el módulo de notificaciones push. Se podría crear una cola por proceso con un exchange fanout. Funciona, pero agrega colas efímeras que hay que limpiar cuando un proceso muere, y la durabilidad de RabbitMQ no sirve de mucho aquí: si el socket no está conectado cuando llega el mensaje, igual no hay a quién entregarlo. Para avisos efímeros a sockets es más maquinaria de la necesaria.

### 4. Que el cliente consulte el estado periódicamente (polling)

Sin WebSockets, el ticket preguntaría `/queue/status` cada pocos segundos. Es lo más simple, pero 500 clientes consultando cada 2 s son 250 peticiones por segundo a PostgreSQL solo para ver que nada cambió, y el aviso de "es tu turno" llega con hasta 2 s de retraso dentro de una ventana de confirmación de 3 minutos. Se conserva como respaldo (el ticket consulta `/queue/status` al abrir), no como mecanismo principal.

### 5. Un servicio aparte que tenga todos los sockets

Un gateway de WebSockets independiente al que el backend le pide entregar. Concentraría las conexiones en un solo lugar, pero es partir el monolito, justo lo que el ADR-002 descartó por costo de mantenimiento para un equipo de 4 personas.

## Decisión

Usamos **Redis Pub/Sub** como bus entre procesos y dejamos los sockets en los managers locales de cada proceso. Implementación en `backend/src/shared/ws_bus.py`

- Dos canales: `ws:session` (aviso dirigido a un `codigo`) y `ws:broadcast` (estado de turnos activos para todos).
- `publish_to_session(codigo, mensaje)` y `publish_broadcast(mensaje)` son lo único que usan los publicadores: el router de colas (`_avisar_siguientes`, `/leave`, confirmación por WebSocket) y `worker.py` (`_notificar_cancelado`, `_notificar_llamado`, `ejecutar_ciclo_servicio_activo`).
- `start_ws_bus_listener` corre una vez por proceso, lanzado desde el `lifespan` de `main.py`. Entrega en `ws:session` solo si `manager.is_connected(codigo)` y en `ws:broadcast` a todas sus conexiones locales. Si la suscripción se cae, reintenta cada 3 s.
- Las respuestas al mismo socket que hizo la petición (el `pong` del ping) se mandan directo con el manager local, porque ese socket siempre está en el proceso que la atiende.
- `active_service_worker` y `inactivity_worker` usan el lock de líder para que solo un proceso publique por ciclo. Sin él, cada proceso publicaría el mismo aviso y el cliente lo recibiría repetido.
- El cliente de Redis del bus no tiene `socket_timeout`, porque `pubsub.listen()` espera indefinidamente y un timeout lo cortaría (ver `docs/resiliencia.md`).

## Estado actual del código

Revisión del 12 de diciembre de 2026 sobre `main` (`70aff06`).

**Cubierto por el bus:** todos los avisos de `/queue/ws/{sid}` que se originan fuera de la conexión del estudiante, y el broadcast de `/queue/ws/active-service`.

**No cubierto:** `session_takeover` en `modules/identidad/router.py` llama a `session_manager.revoke(old_sid)` sobre el manager local. Con varios procesos, si el dispositivo viejo está conectado a otro proceso, no recibe `session_revoked` y su socket queda abierto. La sesión en Redis sí se reemplaza, así que sus siguientes peticiones fallan con 401, pero el aviso en vivo no llega. Se corrige con un tercer canal (`ws:revoke`, por `sid`) en el mismo bus. Queda pendiente; todavía no está en el inventario de `docs/deuda.md`.

**Evidencia:** `backend/tests/test_ws_bus.py` verifica la entrega dirigida solo a conexiones locales y la difusión, con Redis y managers simulados. No hay prueba con varios procesos reales ni medición del escenario 4 entre réplicas.

## Consecuencias

### Lo que ganamos

Un aviso llega al estudiante sin importar qué proceso lo genere, y el backend puede correr con varios procesos sin cambiar los publicadores.

No se agrega infraestructura: Redis ya estaba.

Los publicadores no saben dónde está el socket, solo llaman a `publish_to_session`. Agregar procesos o réplicas no toca su código.

### Lo que perdemos o tenemos que cuidar

**Pub/Sub no guarda mensajes.** Si el estudiante no está conectado en el momento del aviso, o el listener de su proceso está reconectándose, el aviso se pierde. Lo mitigan dos cosas que no dependen del bus: el evento `turno.llamado` por RabbitMQ dispara la notificación push, y el ticket consulta `/queue/status` al abrir. Ojo: hoy el socket del ticket (`frontend/src/app/ticket.tsx`) no se reconecta solo al cerrarse, a diferencia del de inicio y el de sesión; mientras el usuario no reabra la pantalla, depende del push.

**Cada aviso llega a todos los procesos.** Con N procesos, cada `publish_to_session` se procesa N veces y solo uno entrega. Con 4 procesos y el volumen del comedor es despreciable; habría que revisarlo si se escala a decenas de réplicas.

**Un socket por estudiante y proceso.** `QueueConnectionManager` indexa por `codigo`: si el mismo estudiante abre el ticket dos veces en el mismo proceso, la segunda conexión pisa a la primera. Entre procesos distintos ambas reciben el aviso. Es aceptable porque la toma de sesión deja un solo dispositivo activo.

**Redis pasa a ser necesario para los avisos en vivo.** Si Redis se cae, no hay avisos entre procesos (tampoco sesiones, así que el sistema ya estaría degradado). Al volver, el listener se resuscribe solo.
