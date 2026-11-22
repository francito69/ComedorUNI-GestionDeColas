# ADR-003 Estrategia de control de concurrencia para la asignación atómica de turnos

Estado aceptado, con implementación parcial (ver "Estado actual del código"), 10 de octubre de 2026.

Revisión de implementación: 22 de noviembre de 2026. La reserva de raciones y la validación de duplicados están protegidas por el mismo bloqueo transaccional. Se verificaron con PostgreSQL real y solicitudes HTTP en proceso; la medición de rendimiento del despliegue completo sigue pendiente.

## Contexto

El escenario de calidad #1, el de mayor prioridad, es este. Quedan 1 ración y 100 estudiantes piden turno al mismo tiempo, y el sistema tiene que darle el turno a uno solo y decirles a los otros 99 que ya no hay.

Parece obvio, pero es fácil hacerlo mal. Si dos pedidos llegan casi juntos, los dos pueden ver "queda 1 ración" antes de que cualquiera la tome, y los dos terminan con turno. En la práctica, si el comedor tiene 200 almuerzos y se reparten 201 turnos, alguien hace su cola, llega a la ventanilla y no hay comida para él. Eso es justo lo que el sistema debería evitar.

La ficha del sistema (`docs/ficha-del-sistema.md`, sección 9) identificó como deuda la secuencia de contar e insertar sin bloqueo. La implementación actual lleva la comprobación de capacidad al caso de uso de dominio y realiza las lecturas y la inserción bajo el mismo bloqueo de PostgreSQL.

A nuestro favor tenemos que todo vive en una sola base PostgreSQL y en un solo backend (ADR-002), así que podemos apoyarnos en las transacciones de la base de datos sin agregar infraestructura.

## Alternativas consideradas

### 1. Bloquear la fila del bloque horario con `SELECT ... FOR UPDATE` (la elegida)

Dentro de una transacción se "agarra" la fila de `turno_dia` que corresponde a ese almuerzo o desayuno. Mientras la tenemos, nadie más puede asignar turnos en ese bloque y los demás pedidos esperan unos milisegundos en fila. Con la fila bloqueada contamos cuántas raciones van, y si queda alguna insertamos el turno.

### 2. Un contador que se descuenta en una sola instrucción

La idea es guardar en `turno_dia` cuántas raciones van usadas y hacer esto

```sql
UPDATE turno_dia SET usados = usados + 1
WHERE id = ? AND usados < raciones_max
RETURNING usados;
```

Si devuelve una fila, el estudiante alcanzó, y si no devuelve nada, ya no hay. Es atómico, rápido y no deja una transacción abierta mucho tiempo. La verdad es que es una muy buena opción.

No la elegimos ahora porque obliga a agregar una columna nueva y a mantenerla al día en todos los lugares que cambian el estado de un turno, como cancelar, reasignar o el worker de inactividad. Si algún lugar se olvida de devolver la ración, el contador queda mal y nadie lo nota. Contar los turnos reales es más lento, pero siempre da el número correcto. Si el bloqueo se vuelve un cuello de botella, esta es la primera opción que vamos a revisar.

### 3. Control optimista, intentar y reintentar si choca

No se bloquea nada. Cada pedido intenta insertar y, si detecta que otro le ganó, vuelve a intentar. Funciona bien cuando hay pocos choques, pero nuestro caso es lo contrario, muchos pedidos peleando por lo mismo a la misma hora. La mayoría chocaría, reintentaría y volvería a chocar, y el tiempo de respuesta se volvería impredecible justo en el momento de más demanda.

### 4. Mandar los pedidos a una cola de RabbitMQ y procesarlos de uno en uno

Así nunca hay dos asignaciones al mismo tiempo. Pero el estudiante ya no recibe la respuesta al instante, toca el botón y tiene que esperar una notificación. Además, si el worker o RabbitMQ se caen (el escenario 3 dice que puede pasar), nadie recibe turno. Para notificaciones y seguimiento la cola sí tiene sentido, para asignar no.

### 5. Meter toda la lógica en una función de PostgreSQL

La base de datos se encargaría de todo en una sola llamada. Funciona, pero la regla de negocio más importante quedaría escrita en PL/pgSQL, que la mayoría del equipo no maneja. Cualquier cambio necesitaría una migración y probarlo sería más difícil. Además iría contra lo decidido en ADR-002, donde dijimos que las reglas viven en el `service.py` del módulo.

## Decisión

Usamos **`SELECT ... FOR UPDATE` sobre la fila de `turno_dia`** y hacemos **todo** el chequeo dentro de esa misma transacción. El flujo queda así

1. Se abre la transacción.
2. Se bloquea el bloque horario con `SELECT ... FROM turno_dia WHERE id = ? FOR UPDATE`.
3. Se revisa si el estudiante ya tiene un turno activo en ese bloque.
4. Se cuentan las raciones usadas, que son todos los turnos del bloque **menos los cancelados**. Los atendidos también cuentan, porque esa ración ya se entregó.
5. Si no queda cupo, se hace rollback y se responde **`409 Conflict`** con el mensaje "Se agotaron las raciones para este turno".
6. Si hay cupo, se inserta el turno y se hace commit.
7. Recién después del commit se publica `turno.encolado` en RabbitMQ.

El índice único parcial sobre `(estudiante_id, turno_dia_id)` de `backend/migrations/001_init.sql` es una segunda protección contra duplicados. Su definición debe estar aplicada en la base utilizada. Tanto este índice como la comprobación del dominio consideran todos los estados distintos de `CANCELADO`, incluido `ATENDIDO`.

## Estado actual del código

El recorrido real es `POST /queue/join` en `backend/src/modules/colas/router.py` → `reservar_turno` en `service.py` → `AsignarTurno.reservar` en `domain/casos_uso.py` → puerto `RepositorioTurnos` en `domain/puertos.py` → `RepositorioTurnosPostgres` en `infraestructura/adaptador_postgres.py`.

El adaptador bloquea la fila de `turno_dia` con `FOR UPDATE`. Con la misma conexión obtiene la capacidad efectiva del día (o la de configuración cuando la primera es nula), cuenta todos los turnos no cancelados, consulta el máximo histórico de numeración e inserta la reserva. El dominio rechaza la reserva si las raciones usadas alcanzan la capacidad. El siguiente número es `MAX(numero_turno) + 1`, incluidos los cancelados; cancelar libera capacidad sin reutilizar un número anterior.

Al salir correctamente del contexto de bloqueo, el adaptador hace commit. Ante una excepción, incluida `RacionesAgotadas`, hace rollback; cierra la conexión si la creó y conserva abierta una conexión proporcionada por el llamador. `_unirse_a_la_cola`, ejecutado por `join_queue` mediante `asyncio.to_thread`, traduce `RacionesAgotadas` a HTTP 409 y solo intenta publicar `turno.encolado` después de que la reserva haya terminado. `crear_turno` delega en el mismo recorrido. La búsqueda de inserciones en `backend/src` encontró únicamente la del adaptador.

`AsignarTurno.reservar` consulta `RepositorioTurnos.tiene_turno` después de adquirir el bloqueo y antes de comprobar capacidad. El adaptador usa la misma conexión para buscar un turno no cancelado del estudiante en ese turno del día. Si existe, el dominio lanza `TurnoDuplicado`, el contexto hace rollback y el ayudante del router responde HTTP 409 sin publicar un encolamiento; la operación SQL permanece en un hilo. Se retiró la comprobación previa del router. Dos reservas que respeten este recorrido quedan serializadas; una inserción externa que omita el bloqueo todavía depende del índice único y no tiene traducción específica de su excepción SQL a HTTP 409.

### Evidencia y límites

- `backend/tests/test_asignar_turno.py`: última ración, rechazo sin insertar, cancelación sin reutilizar número, bloques independientes y concurrencia con repositorio en memoria.
- `backend/tests/test_reserva_postgres.py`: orden de bloqueo, lecturas e inserción, commit y rollback mediante conexión simulada.
- `backend/tests/test_reserva_endpoint.py`: respuesta HTTP 409 y ausencia de publicación por raciones agotadas o turno duplicado, con router real y dependencias simuladas.
- `backend/tests/test_reserva_postgres_integracion.py`: cuatro casos ejecutados con PostgreSQL 18.4 real mediante `TEST_POSTGRES_DSN`. Incluyen capacidad y cancelación, duplicados concurrentes, 100 solicitudes HTTP en proceso por una ración y 20 solicitudes HTTP del mismo estudiante. Sesión y publicación están simuladas; hasta 16 reservas SQL compiten a la vez en la prueba HTTP.

La [evidencia local](../arquitectura/evidencias-reserva/README.md) acredita integridad en esos casos controlados. No acredita latencia de red, Redis y RabbitMQ reales, arranque completo ni CI remota. La CI está preparada para PostgreSQL 15, pero su resultado remoto sigue sin comprobarse.

## Consecuencias

### Lo que ganamos

La comprobación de capacidad y la inserción se serializan por turno del día cuando todas las reservas pasan por este adaptador y respetan el mismo bloqueo.

El estudiante recibe el resultado de la reserva en la respuesta HTTP.

No hay que instalar nada nuevo, PostgreSQL ya lo trae.

### Lo que perdemos o tenemos que cuidar

En hora punta las solicitudes del mismo turno del día esperan para adquirir el bloqueo. El impacto en latencia queda pendiente de medición con carga real.

El adaptador ya revierte la transacción ante excepciones. Todavía no configura un tiempo máximo de espera del bloqueo; una transacción retenida puede retrasar las demás reservas de ese turno del día.

La numeración histórica puede dejar huecos después de cancelaciones. Es deliberado: los números anteriores no se reutilizan.

La reserva y la publicación no forman una transacción distribuida. Se conserva el publicador de main con timeout, reintentos de conexión, circuit breaker y respaldo de pendientes en Redis, más reenvío periódico. El router espera el intento protegido y el respaldo; no espera al consumidor M5. Este mecanismo reduce pérdidas, pero no elimina las ventanas entre commit y respaldo, la indisponibilidad de Redis, el límite de pendientes o la caída del proceso durante el reenvío. Véanse `docs/resiliencia.md` y el escenario 3. El límite de espera del broker no es una garantía medida de latencia HTTP total.
