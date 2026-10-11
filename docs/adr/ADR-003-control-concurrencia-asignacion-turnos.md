# ADR-003 Estrategia de control de concurrencia para la asignación atómica de turnos

Estado aceptado, con implementación parcial (ver "Estado actual del código"), 10 de octubre de 2026.

## Contexto

El escenario de calidad #1, el de mayor prioridad, es este. Quedan 1 ración y 100 estudiantes piden turno al mismo tiempo, y el sistema tiene que darle el turno a uno solo y decirles a los otros 99 que ya no hay.

Parece obvio, pero es fácil hacerlo mal. Si dos pedidos llegan casi juntos, los dos pueden ver "queda 1 ración" antes de que cualquiera la tome, y los dos terminan con turno. En la práctica, si el comedor tiene 200 almuerzos y se reparten 201 turnos, alguien hace su cola, llega a la ventanilla y no hay comida para él. Eso es justo lo que el sistema debería evitar.

La ficha del sistema (`docs/ficha-del-sistema.md`, sección 9) ya lo marcaba como deuda, porque se hacía "contar e insertar" sin bloqueo. Desde entonces se agregó un `FOR UPDATE` en `crear_turno()`, pero no cubre todo el problema, como explicamos más abajo.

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

El índice único parcial sobre `(estudiante_id, turno_dia_id)` para turnos activos (escenario 2) se queda como segunda red de seguridad contra turnos duplicados del mismo estudiante.

## Estado actual del código

Lo dejamos escrito para no engañarnos, la decisión está tomada pero el código todavía no la cumple del todo.

`crear_turno()` en `queues/service.py` sí hace el `FOR UPDATE`. El problema es que la revisión de raciones se hace **antes**, en `queues/router.py`, con `raciones_usadas()`, que usa otra conexión y no espera el bloqueo. Varios pedidos pueden pasar esa revisión al mismo tiempo y todos llegan a insertar, o sea que el problema del escenario 1 todavía puede pasar. Además, cuando no hay cupo hoy se responde `400` y no `409`.

Lo que falta es mover los pasos 3 a 5 dentro de `crear_turno()` y sacar esa lógica del router, lo que de paso cierra uno de los puntos del ADR-002.

## Consecuencias

### Lo que ganamos

Cuando arreglemos lo que falta en el código ya no se podrán dar más turnos que raciones, que es lo que pide el escenario 1.

El estudiante sabe al toque si alcanzó o no.

No hay que instalar nada nuevo, PostgreSQL ya lo trae.

### Lo que perdemos o tenemos que cuidar

En la hora punta los pedidos esperan su turno para entrar al bloqueo, con la cantidad de alumnos que tenemos no debería notarse pero no lo hemos probado con carga real.

Si por un error una transacción se queda abierta y nunca suelta el bloqueo, nadie más puede sacar turno en ese horario, hoy `crear_turno()` no hace rollback cuando falla así que hay que agregarlo y ponerle un tiempo máximo de espera.

Los números de turno se pueden repetir si alguien cancela, porque el número sale de contar los turnos activos, todavía no decidimos cómo arreglarlo.

Si RabbitMQ está caído justo después de dar el turno, el estudiante igual tiene su turno pero el seguimiento no se entera, por ahora lo dejamos así.
