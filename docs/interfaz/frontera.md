# Frontera interfaz / dominio (Semana 07, paso 6)

La interfaz valida formato, campos obligatorios y rangos obvios: es comodidad,
no seguridad. El dominio valida la regla de negocio completa, siempre, aunque
no exista pantalla.

**Prueba aplicada a cada tabla:** si se llama al caso de uso sin pantalla (desde
una prueba o con `curl` directo a la API), ¿el sistema sigue siendo correcto?
Si no, hay regla de negocio viviendo en la app y esa fila pasa al dominio.

Cada fila se verificó contra el código: `frontend/src/app/*.tsx` para la
interfaz, y `backend/src/modules/*/router.py`, `service.py` y
`backend/migrations/001_init.sql` para el dominio.

## Flujo 1 — Unirse a la cola (`POST /queue/join`)

| Valida la interfaz | Valida el dominio |
|---|---|
| Que haya un usuario con sesión antes de mandar la solicitud (`home.tsx`). | Que el `sid` corresponda a una sesión viva en Redis (`_require_session`). |
| Que haya un turno activo cargado; si no, muestra "No hay un turno activo en este horario" sin llamar a la API. | Que el turno pedido esté abierto en el horario actual (`get_turno_dia_activo_por_tipo`) y que el administrador lo haya habilitado hoy. |
| Desactiva el botón mientras se envía, para evitar el doble toque. | Que el estudiante no tenga ya un turno en ese servicio (`turno_existente`, respaldado por el índice único `idx_turnos_activo`). |
| — | Que queden raciones (`raciones_max - raciones_usadas > 0`). |
| — | Que el número de turno sea único y correlativo bajo concurrencia (`SELECT ... FOR UPDATE` + índice `idx_turnos_numero_turno_unico`, ADR-003). |

**Resultado de la prueba:** pasa. Un `curl` a `POST /queue/join` fuera de
horario, sin raciones o con un turno ya tomado devuelve 400/409 aunque la app
no exista. La comprobación de "turno activo" en `home.tsx` es comodidad.

**Hallazgo:** las reglas están en el backend, pero en `router.py` (capa HTTP),
no en el caso de uso `AsignarTurno`. Si se llama a `AsignarTurno.ejecutar()`
desde una prueba, asigna un número sin revisar horario, duplicados ni raciones.
Para que la frontera quede donde la guía la pide, esas reglas tienen que
pasar al caso de uso (ver la lectura de `docs/acoplamiento/2026-10-17.md`).

## Flujo 2 — Verificación biométrica (`POST /verify-biometric`)

| Valida la interfaz | Valida el dominio |
|---|---|
| Que haya una foto capturada y una sesión antes de enviar (`index.tsx`). | Que la sesión exista y no haya expirado (401 si no). |
| Que la cámara devuelva la imagen en base64. | Que exista una foto de referencia del Portal UNI en la sesión (404 si no). |
| — | Que el rostro coincida con la foto de referencia (DeepFace/Facenet, umbral de distancia). La app solo muestra el resultado. |

**Resultado de la prueba:** pasa. La decisión de si la persona es quien dice
ser la toma solo el backend; la app no puede marcarse a sí misma como
verificada.

## Flujo 3 — Ser llamado y confirmar presencia (`POST /queue/confirm`, `POST /queue/leave`)

| Valida la interfaz | Valida el dominio |
|---|---|
| Desactiva "Confirmar presencia" mientras se envía. | Que el estudiante tenga un turno activo (404 si no). |
| Pide confirmación antes de salir de la cola ("Sí, salir" / "Cancelar"). | Que el turno no esté ya `ATENDIDO` o `CANCELADO` (400 si lo está). |
| — | Que el estado guardado sea uno de los cuatro válidos (`CHECK (estado IN ('ESPERANDO','LLAMADO','ATENDIDO','CANCELADO'))`). |
| — | Que un turno `LLAMADO` sin respuesta en 3 minutos se cancele (`cancelar_inactivos`), se avise al estudiante (mensaje WebSocket `cancelado` y evento `turno.cancelado` para el push) y se llame al siguiente. Lo corre el worker de inactividad cada 60 s, aunque la app esté cerrada. Los turnos `ESPERANDO` no se cancelan solos. |

**Resultado de la prueba:** pasa. El vencimiento de los 3 minutos no depende
de un temporizador en la app sino del worker del backend, así que un
estudiante con la app cerrada igual pierde el turno, como pide la regla.

## Qué nos llevamos del recorrido cognitivo

Las fallas del acta (`acta-recorrido-cognitivo.md`) son todas de la columna
izquierda: mensajes y estados que la interfaz no muestra (sin cupos, rechazo
de la foto, turno vencido). Ninguna obliga a mover una regla de negocio a la
app; lo que falta es que la app muestre lo que el dominio ya decide. Un
ejemplo concreto: el backend ya envía el aviso de turno cancelado por
WebSocket y push, pero el boceto no tiene la pantalla que lo muestra, y por
eso el visitante creyó que el estudiante se enteraría recién en la ventanilla.
