# Resiliencia — Lab 11: un comando, y después romperlo

**Dependencia que se hace fallar:** RabbitMQ, el broker del otro lado del contrato de eventos `turno.*` de la semana 10 (Colas publica, M4 Avisos y M5 Seguimiento consumen). Como segundo caso se apaga Postgres.

**Cómo se mide (reproducible):** con el sistema arriba (`docker compose up --build`), desde la raíz:

```bash
python backend/scripts/experimento_resiliencia.py --falla rabbitmq-stop   # o rabbitmq-pause, postgres-stop, ninguna
```

El script crea estudiantes y sesiones de prueba, provoca la falla, dispara una ola de `POST /queue/join` en paralelo y una segunda ola secuencial con la falla todavía activa, mide un `GET /ping` en medio, restaura el servicio y cuenta cuántos eventos `turno.encolado` llegaron de verdad a M5 (`historial_encolamiento`).

- `stop`: el contenedor no existe. Docker tarda **4.01 s** en contestar que el nombre `rabbitmq` no resuelve (medido con `getaddrinfo` dentro del contenedor).
- `pause`: el contenedor existe pero no contesta. Es la dependencia colgada o lenta.

Entorno: Docker Desktop 29.9.2 en Windows 11, un worker de uvicorn, 10 peticiones en paralelo (5 en `pause`), tope del cliente de 30 s.

## Hipótesis

> **Cuándo se escribió.** La guía pedía escribir la hipótesis *antes* de provocar la falla, y el equipo no lo hizo antes de la primera corrida (14-nov-2026). El único pronóstico previo registrado es el de la IA, al leer el código: *"al apagar RabbitMQ, cada `publish` se queda reintentando y la petición que lo disparó se pone lenta"*. La tabla siguiente se registró el 12-dic-2026, **después** de las corridas, y se reconstruyó solo a partir del código anterior al patrón (`publish()` que atrapa e imprime el error, sin timeout, y psycopg2 dentro de endpoints `async`), sin usar los resultados. No se presenta como previa.

| Qué se apaga | Qué esperamos (equipo) | ¿Se cumplió? |
|---|---|---|
| RabbitMQ (`stop`) | `/join` responde 200 porque `publish()` atrapa el error, pero cada petición paga el tiempo de la conexión fallida y el evento se pierde sin dejar rastro. | Sí |
| RabbitMQ (`pause`) | Sin timeout, `/join` queda esperando al broker con el turno ya guardado en la base. | Sí |
| Postgres (`stop`) | `/join` falla con 500, pero el resto del backend (`/ping` incluido) sigue respondiendo. | **No**: psycopg2 síncrono bloqueó el event loop y congeló todo el backend. |

## Antes del patrón (código original, medido el 14-nov-2026)

| Falla | `/queue/join` | `/ping` durante la falla | Eventos entregados a M5 |
|---|---|---|---|
| ninguna (control) | 10×200 · mediana 0.23 s | 0.01 s | 20 de 20 |
| `stop rabbitmq` | 10×200, pero **de 4.05 a 19.47 s** (mediana 11.77): cada `publish` espera los 4 s del DNS y las peticiones se apilan. 2ª ola: 3.9 s cada una | 0.01 s | **0 de 20, perdidos para siempre** |
| `pause rabbitmq` | **5 de 5 colgadas** (el cliente corta a 30 s), y el turno **sí** se creó en la BD | 0.02 s | 10 de 10 al despausar |
| `stop postgres` | 5×500 con traceback y 5 colgadas (4 a 30 s) | **colgado 30 s** | — |

**Lo que se vio:**

1. **RabbitMQ caído se come los eventos en silencio.** `publish()` atrapa el error, lo imprime y sigue: el estudiante obtiene su turno, pero nunca recibe la push ni queda en el historial. No hay rastro para recuperarlos.
2. **RabbitMQ colgado deja a la petición esperando para siempre.** No hay límite de espera. Peor: el turno ya está en la BD, así que el estudiante ve un error, reintenta y recibe `409 Ya tienes el turno`.
3. **Postgres caído tumba el backend entero, hasta `/ping`.** Esto no se esperaba. Causa: `join_queue` y `confirm_presence` son `async def` pero llaman a psycopg2, que es síncrono, y eso **bloquea el event loop** del proceso. Mientras una petición espera los 4 s de la conexión fallida, nadie más es atendido. Es la cascada: falla la BD y deja de responder todo.
4. **Hallazgo lateral:** el healthcheck `rabbitmq-diagnostics ping` daba "healthy" antes de que el puerto AMQP aceptara conexiones. El backend arrancaba y su primer intento fallaba con `Connection refused`.

## El patrón aplicado

En `backend/src/shared/rabbitmq.py`, con librerías mantenidas (`pybreaker` y `tenacity`, como pide la guía para Python):

```
circuit breaker (pybreaker)
  └─ timeout total de la operación
       └─ reintentos SOLO al conectar (tenacity, espera creciente con jitter)
            └─ publish con confirmación del broker
```

- **Respuesta con el circuito abierto:** el turno ya está guardado y `/queue/join` responde normal, solo que sin esperar a RabbitMQ (degradación). El evento va a una lista en Redis (`rabbitmq:eventos_pendientes`, con tope de 10 000) y una tarea de fondo lo reenvía cuando el broker vuelve. Ese reenvío también sirve de prueba del estado semiabierto aunque no haya tráfico.
- **No se reintenta el `publish`, solo la conexión.** El broker pudo recibir el mensaje y perderse solo la confirmación: reintentarlo duplicaría el evento. El reenvío desde Redis es "al menos una vez", y es seguro porque M5 es idempotente (`INSERT ... ON CONFLICT DO NOTHING` sobre `UNIQUE (estudiante_id, turno_dia_id)`).
- **`/health`** muestra el estado del circuito, las fallas seguidas y los eventos pendientes.

Cambios que el experimento obligó a hacer:

- **Postgres:** el trabajo de BD de los endpoints `async`, del WebSocket, de los workers y del consumidor M5 se movió a hilos (`asyncio.to_thread`). Además, `connect_timeout` de 3 s en el pool, un **circuit breaker al tomar conexión** (`shared/db.py`, pybreaker) y un **503 con `Retry-After: 5`** en vez del 500 con traceback. El breaker hizo falta porque `ThreadedConnectionPool` crea las conexiones dentro de su lock: con la BD caída, 10 peticiones hacían fila a 4 s cada una y varias pasaban los 30 s.
- **Respaldo en Redis:** usa un cliente propio con `socket_timeout` y `socket_connect_timeout`. Los comandos de Redis no se cortan desde afuera (ver "Un error en el propio patrón").
- **Healthcheck de RabbitMQ:** `check_port_connectivity` en vez de `ping`.

### Valores elegidos y su motivo

> La IA propuso estos números a partir de las mediciones. **El equipo tiene que revisarlos y defenderlos** (o cambiarlos en `.env`): la guía dice que un valor copiado no es una decisión.

| Parámetro | Valor | Por qué |
|---|---|---|
| `RABBITMQ_PUBLISH_TIMEOUT_S` | 2 s | Un `/join` sano tarda 0.23 s y un publish sano unos milisegundos. 2 s es casi 10 veces lo normal: no corta a un broker sano pero cargado. Además es menor que los 4 s del DNS fallido, así que se corta antes de pagarlos. |
| `RABBITMQ_CONNECT_ATTEMPTS` | 3, espera 0.1→0.5 s con jitter | Cubre el parpadeo (un `Connection refused` mientras el broker reinicia vuelve al instante) dentro de los 2 s. No sirve contra la caída real, y para eso está el breaker. |
| `RABBITMQ_BREAKER_FAIL_MAX` | 5 fallas seguidas | Una falla suelta es un parpadeo; cinco seguidas es una caída. El costo de aprenderlo está acotado a 5 × 2 s por worker. |
| `RABBITMQ_BREAKER_RESET_S` | 30 s | Se observó que RabbitMQ tarda entre 20 y 40 s en aceptar conexiones tras un `start`. Probar más seguido solo gasta pruebas que van a fallar. |
| `DB_CONNECT_TIMEOUT_S` | 3 s | Sin esto, libpq espera lo que diga el TCP del sistema operativo (minutos). |
| `DB_BREAKER_FAIL_MAX` | 3 fallas seguidas | Cada intento fallido cuesta unos 4 s y van en fila, así que la primera ola paga unos 3 × 4 s = 12 s antes de que el circuito abra. Con 2 serían unos 8 s, pero un solo corte de red pasajero lo abriría. **Decisión del equipo.** |
| `DB_BREAKER_RESET_S` | 10 s | Postgres vuelve en pocos segundos tras un reinicio, más rápido que RabbitMQ. |

## Después del patrón (misma falla, mismo script, código final del 15-nov-2026)

| Falla | `/queue/join` | `/ping` | Eventos entregados a M5 |
|---|---|---|---|
| ninguna (control) | 10×200 · mediana 0.28 s | 0.00 s | 20 de 20 |
| `stop rabbitmq` | 10×200 · mediana **2.24 s**, máx 2.26 (antes hasta 19.47). 2ª ola, con el circuito abierto: **0.01 s** (antes 3.9) | 0.02 s | **20 de 20** (antes 0), en 2 corridas seguidas |
| `pause rabbitmq` | 5×200 · **de 2.11 a 3.11 s** (antes colgado para siempre). 2ª ola: **0.01 s** | 0.02 s | **10 de 10** |
| `stop postgres` | **10×503 limpio**, ninguna colgada (antes 5×500 con traceback y 5 colgadas). Las primeras pagan unos 12 s hasta que abre el circuito; después, 0.01 s | **0.03 s** (antes colgado 30 s) | — |

**Lo que cambió:**

- Ninguna petición espera más que el tope.
- RabbitMQ caído o colgado ya no le cuesta nada al usuario una vez abierto el circuito: el turno se entrega y el evento llega después.
- Una BD caída ya no tumba al resto del backend.

**Lo que sigue abierto:**

- En la primera corrida después de reiniciar el backend, la mediana de la primera ola con `stop rabbitmq` fue 8.06 s; en la siguiente, 2.24 s. No se investigó.
- La primera ola contra Postgres caído paga ~12 s (ver `DB_BREAKER_FAIL_MAX`). Bajarlo requiere detectar la caída más rápido que el DNS de 4 s.
- Con Postgres *colgado* (`pause`), una consulta ya en curso sobre una conexión abierta no tiene tope del lado del cliente: `connect_timeout` solo cubre la conexión, y `statement_timeout` lo aplica un servidor que está congelado. No se midió.
- El circuito vive dentro de cada proceso: con varios workers, cada uno paga sus 5 fallas antes de abrir.

### Un error en el propio patrón (lo encontró el experimento)

La primera versión del patrón todavía **perdía de 9 a 14 de 20 eventos** con RabbitMQ caído (3 de 3 corridas). El log decía `tampoco se pudo guardar en Redis (TimeoutError)`.

- **Dos hipótesis se descartaron midiendo:** pool de hilos agotado (había 12 hilos) y DNS de Docker atascado (resolver `redis` tardaba 1 ms aunque hubiera 10 consultas colgadas a `rabbitmq`).
- **La pila de la tarea trabada lo mostró:** el `LPUSH` no estaba hablando con Redis, estaba esperando el **lock del pool de conexiones** de redis-py (`client.py:929`, `pool.get_connection()`).
- **El mecanismo:** cortar un comando de Redis desde afuera (el tope de 1 s) deja su conexión marcada para reconectar. redis-py 8.1 la desconecta dentro de `ConnectionPool.release()` **sin soltar el lock**, esperando `wait_closed()` sin límite, porque `socket_connect_timeout` era `None`. Todos los comandos siguientes de ese cliente hacían fila detrás.
- **La corrección:** el respaldo usa un cliente Redis propio con `socket_timeout=1` y `socket_connect_timeout=1`, y ningún comando de Redis se corta desde afuera. No se toca el cliente de `ws_bus`, porque su `pubsub.listen()` espera mensajes indefinidamente y un `socket_timeout` lo rompería.
- **Resultado:** 20 de 20 en 2 de 2 corridas.

La lección: un timeout mal puesto puede ser peor que ninguno. Es la misma idea de la clase, aplicada al propio patrón.

## Bitácora del experimento

| Qué se apagó | Qué esperábamos | Qué pasó de verdad | Qué cambió con el patrón |
|---|---|---|---|
| RabbitMQ (`stop`) | 200, pero lento y con el evento perdido (ver "Hipótesis", registrada después) | `/join` de 4 a 19 s; 0 de 20 eventos, perdidos en silencio | `/join` ~2.2 s y 0.01 s con el circuito abierto; 20 de 20 eventos entregados |
| RabbitMQ (`pause`) | `/join` colgado con el turno ya guardado | `/join` colgado para siempre; el turno se crea igual → 409 al reintentar | `/join` de 2.1 a 3.1 s y 0.01 s con el circuito abierto; 10 de 10 eventos |
| Postgres (`stop`) | 500 en `/join`, el resto sigue respondiendo (no se cumplió) | 500 o colgado, y **todo** el backend congelado (hasta `/ping`) | 503 limpio y nada colgado; `/ping` en 0.03 s; las primeras pagan ~12 s hasta que abre el circuito |

## Conciliación de Entrega 1 con c21828c

La revisión conserva las mediciones anteriores como resultados históricos del equipo, sin declararlas repetidas. El router mantiene las operaciones SQL en hilos y ahora delega capacidad y reserva única al dominio bajo el bloqueo del adaptador. Ante conflicto devuelve HTTP 409 sin invocar al publicador.

Se mantienen timeout, reintentos de conexión, circuit breaker, confirmación del broker y respaldo/reenvío por Redis. El `await publish` espera el intento protegido y, ante fallo, el respaldo: el límite al broker no es un límite medido de la respuesta HTTP completa.

El respaldo no es outbox transaccional. Quedan ventanas entre commit y guardado, ante indisponibilidad de Redis, al exceder 10 000 pendientes y si un proceso cae después de RPOP. Las entregas pueden repetirse si se perdió una confirmación; la idempotencia de M5 no equivale a exactamente una vez para cualquier consumidor. Estas limitaciones acotan las afirmaciones anteriores de entrega garantizada.

La prueba del worker detectó una referencia a `get_turnos_a_notificar`, que no existe en el servicio. Se retiró ese bloque inválido, conservando cancelación y reasignación en hilos. La evidencia conciliada está en [evidencias-reserva](arquitectura/evidencias-reserva/README.md); una prueba simulada del ciclo no acredita de nuevo el experimento Docker.