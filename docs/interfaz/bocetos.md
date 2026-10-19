# Bocetos de los flujos principales (Semana 07, paso 4)

Tres flujos principales de ComedorUNI, dibujados a mano y fotografiados. Son
los flujos de la sección 5 del informe del proyecto. Lo que salió del taller
(ver [`acta-recorrido-cognitivo.md`](acta-recorrido-cognitivo.md)) corrige y
amplía esa sección.

Cada flujo se revisó contra lo que la interfaz tiene que cuidar: **estado
visible**, **lenguaje del usuario**, **prevenir el error** y **salida clara**.

## Flujo 1 — Unirse a la cola

Tarea: *conseguir un turno para almorzar o cenar.*

![Boceto flujo 1](bocetos/flujo-1-unirse-a-la-cola.jpg)

| Criterio | Cómo queda en el boceto |
|---|---|
| Estado visible | Al final se muestra número de turno y posición. Falta qué se ve si no hay cupos o si no hay turno abierto. |
| Lenguaje del usuario | "Unirse a la cola" es el nombre del endpoint, no lo que busca el estudiante ("pedir mi turno"). |
| Prevenir el error | El botón se desactiva mientras se envía la solicitud (evita el doble toque). Fuera de horario el botón sigue visible con "…" y recién al tocarlo avisa "No hay un turno activo"; sería mejor desactivarlo y decir cuándo abre el siguiente turno. |
| Salida clara | No se dibujó cómo volver atrás si el login con el Portal UNI falla. |

## Flujo 2 — Verificación biométrica

Tarea: *confirmar que soy yo para poder usar la app.*

![Boceto flujo 2](bocetos/flujo-2-verificacion-biometrica.jpg)

| Criterio | Cómo queda en el boceto |
|---|---|
| Estado visible | El caso de éxito está claro ("identidad confirmada"). Falta qué se ve mientras se compara la foto, que puede tardar varios segundos. |
| Lenguaje del usuario | "Verificación biométrica" suena técnico; el estudiante no sabe por qué le piden la cara. |
| Prevenir el error | No hay guía antes de la foto (luz, lentes, encuadre), que es la causa más probable de un rechazo. |
| Salida clara | El rechazo solo dice "reintentar", sin decir por qué ni cuántos intentos quedan. |

## Flujo 3 — Ser llamado y confirmar presencia

Tarea: *llegar a la ventanilla cuando me toca, sin perder mi turno.*

![Boceto flujo 3](bocetos/flujo-3-llamado-y-confirmacion.jpg)

| Criterio | Cómo queda en el boceto |
|---|---|
| Estado visible | El llamado llega por WebSocket y por push. Falta qué ve el estudiante después de confirmar, y el aviso cuando el turno se cancela por no responder. |
| Lenguaje del usuario | "Confirmar presencia" se entiende; "Estoy aquí" sería más directo. |
| Prevenir el error | Los 3 minutos para confirmar no se ven como cuenta regresiva en el boceto. |
| Salida clara | En la app existe "Salir de la cola" con un modal de confirmación ("Sí, salir" / "Cancelar"), pero no se dibujó en el boceto. |
