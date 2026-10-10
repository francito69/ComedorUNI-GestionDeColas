# ADR-003 — Estrategia de control de concurrencia para la asignación atómica de turnos

- Estado: Aceptado
- Fecha: 2026-10-10

## Contexto

El escenario de calidad #1 (prioridad máxima) describe el problema central: cuando 100 estudiantes solicitan turno simultáneamente y queda solo 1 ración, el sistema debe asignar exactamente una y rechazar las 99 restantes. Hoy la asignación usa "contar e insertar" sin transacciones bloqueantes (`docs/ficha-del-sistema.md`, sección 9: *"Bajo carga, dos estudiantes pueden recibir el mismo número o superar la capacidad"*).

Esto es un defecto real del sistema, no un escenario teórico. Si el comedor tiene 200 raciones de almuerzo y se asignan 201, hay un estudiante que llega, espera su turno, y no hay comida para él. Eso rompe la regla de negocio central del sistema.

El backend es un monolito modular sobre FastAPI (ADR-002) con PostgreSQL como base de datos. La asignación de turnos vive en `modules/queues/service.py` y usa una sola base de datos relacional, lo que nos permite aprovechar transacciones ACID locales.

## Alternativas consideradas

### 1. `SELECT ... FOR UPDATE` — bloqueo pesimista a nivel de fila (elegida)

Dentro de una transacción PostgreSQL, se bloquea la fila del bloque horario (`turno_dia`) con `SELECT ... FOR UPDATE`, se cuentan los turnos activos para ese bloque, y solo si hay cupo se inserta el nuevo turno. Las demás solicitudes concurrentes esperan a que se libere el bloqueo.

### 2. Control optimista con versión/retry

Se lee el conteo de raciones sin bloquear, se intenta insertar, y si hay conflicto (violación de constraint o version mismatch) se reintenta la operación. Menos bloqueo bajo carga baja, pero con 100 solicitudes simultáneas los reintentos se acumulan y la latencia se dispara.

**Descartada porque:** el escenario de calidad describe exactamente el caso de 100 solicitudes simultáneas por 1 cupo. Con control optimista, 99 de esas solicitudes fallarían en el primer intento y tendrían que reintentar, generando una cascada de retries que podría degradar el tiempo de respuesta para todos los estudiantes. El bloqueo pesimista es más predecible: una solicitud espera unos milisegundos y obtiene una respuesta definitiva.

### 3. Cola de asignación serializada (FIFO con worker)

Las solicitudes de turno se encolan en RabbitMQ y un worker las procesa una por una en orden de llegada. Garantiza serialización total y evita cualquier problema de concurrencia.

**Descartada porque:** agrega latencia real al estudiante (tiene que esperar a que el worker procese las solicitudes anteriores), introduce un nuevo punto de fallo (si el worker se cae, nadie recibe turno), y el escenario 3 ya documenta que RabbitMQ puede caerse. Además, rompe la experiencia: el estudiante toca "solicitar turno" y no recibe respuesta inmediata, sino que tiene que esperar una notificación posterior. El sistema ya usa RabbitMQ para notificaciones y seguimiento (que son asíncronos por naturaleza), pero la asignación de turnos necesita ser síncrona.

### 4. Procedimiento almacenado atómico en PostgreSQL

Toda la lógica de validación de cupo + inserción de turno vive dentro de una `FUNCTION` de PostgreSQL, ejecutada como una sola llamada desde el backend. La atomicidad la garantiza el motor de la base de datos.

**Descartada porque:** mover la lógica de negocio a la base de datos hace que sea invisible para el equipo que trabaja en Python/FastAPI. Los tests tienen que correr contra PostgreSQL real (no se puede mockear), el debugging es más difícil (PL/pgSQL vs Python), y cualquier cambio en las reglas de asignación requiere una migración de base de datos en vez de un cambio en `service.py`. Además, ya elegimos separar la lógica de negocio en los módulos del backend (ADR-002), y esto iría en contra de esa decisión.

## Decisión

Usamos **`SELECT ... FOR UPDATE`** (bloqueo pesimista a nivel de fila) dentro de una transacción PostgreSQL para la asignación de turnos. El flujo es:

1. Se abre una transacción.
2. Se ejecuta `SELECT ... FROM turno_dia WHERE id = ? FOR UPDATE` para bloquear la fila del bloque horario.
3. Se cuentan los turnos activos (`ESPERANDO`, `LLAMADO`) para ese bloque.
4. Si el conteo es menor al máximo de raciones, se inserta el nuevo turno.
5. Si no hay cupo, se hace rollback y se devuelve `409 Conflict` o `422 Unprocessable Entity`.
6. Se hace commit y se publica el evento `turno.encolado` en RabbitMQ.

El índice único parcial sobre `(estudiante_id, turno_dia_id)` para turnos activos (escenario 2) sigue actuando como segunda barrera de seguridad contra duplicados del mismo estudiante.

## Consecuencias

### Positivas

- garantiza exactamente 0 raciones asignadas por encima del límite y 0 turnos duplicados, que es la medida del escenario 1
- el estudiante recibe respuesta inmediata (turno asignado o rechazado), sin esperar colas ni workers
- es una solución conocida y bien soportada por PostgreSQL, no requiere infraestructura adicional
- la lógica de asignación sigue viviendo en `queues/service.py` (Python), donde es testeable y modificable sin tocar la base de datos

### Negativas

- bajo carga extrema (muchas solicitudes simultáneas para el mismo bloque), las solicitudes se serializan en el bloqueo y la latencia puede subir — pero para el volumen real de ComedorUNI (cientos de estudiantes, no miles simultáneos) esto no es un problema práctico
- si una transacción se queda colgada (por ejemplo, por un bug en el código que no hace commit/rollback), bloquea a todas las demás solicitudes para ese bloque hasta que PostgreSQL la mate por timeout
- el equipo tiene que ser disciplinado con el manejo de transacciones: todo `FOR UPDATE` debe tener un `try/finally` o un context manager que garantice el commit o rollback
