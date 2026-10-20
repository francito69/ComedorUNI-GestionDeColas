# Frontera interfaz / dominio

La interfaz valida formato, campos obligatorios y rangos obvios: es comodidad, no seguridad. El dominio valida la regla de negocio completa, siempre, aunque no exista pantalla.

Prueba aplicada a cada tabla: si se llama al caso de uso sin pantalla (desde una prueba o con `curl` directo a la API), ¿el sistema sigue siendo correcto? Si no, hay regla de negocio viviendo en la app y esa fila pasa al dominio.

Cada fila se verificó contra el código: `frontend/src/app/*.tsx` para la interfaz, y `backend/src/modules/*/router.py`, `service.py` y `backend/migrations/001_init.sql` para el dominio.

## Flujo 1: Unirse a la cola (`POST /queue/join`)

| Valida la interfaz                                                                                             | Valida el dominio                                                                                                                                 |
| -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Que haya un usuario con sesión antes de mandar la solicitud (`home.tsx`).                                   | Que el `sid` corresponda a una sesión viva en Redis (`_require_session`).                                                                    |
| Que haya un turno activo cargado; si no, muestra "No hay un turno activo en este horario" sin llamar a la API. | Que el turno pedido esté abierto en el horario actual (`get_turno_dia_activo_por_tipo`) y que el administrador lo haya habilitado hoy.         |
| Desactiva el botón mientras se envía, para evitar el doble toque.                                            | Que el estudiante no tenga ya un turno en ese servicio (`turno_existente`, respaldado por el índice único `idx_turnos_activo`).             |
| Ninguna                                                                                                        | Que queden raciones (`raciones_max - raciones_usadas > 0`). Hoy la revisión está en `router.py` (`raciones_usadas()`), antes del bloqueo. |
| Ninguna                                                                                                        | Que no se den más turnos que raciones bajo concurrencia (`SELECT ... FOR UPDATE` en `crear_turno()`, ADR-003).                               |

Resultado de la prueba: pasa a nivel de API y no pasa a nivel de caso de uso. Un `curl` a `POST /queue/join` fuera de horario, sin raciones o con un turno ya tomado devuelve un error aunque la app no exista (400 hoy en el caso de raciones agotadas; el ADR-003 fija 409). En cambio, `AsignarTurno.ejecutar()` llamado desde una prueba asigna un número sin revisar horario, duplicados ni raciones, porque esas reglas están en `router.py` (capa HTTP) y no en el caso de uso. La comprobación de "turno activo" en `home.tsx` es comodidad.

Hallazgo: según el ADR-003 (sección Estado actual del código), `crear_turno()` en `service.py` ya hace el `FOR UPDATE`, pero la revisión de raciones se hace antes, en `router.py`, con otra conexión que no espera el bloqueo. Varios pedidos pueden pasar esa revisión al mismo tiempo, así que el escenario de calidad 1 (una ración y cien pedidos) todavía puede fallar. Para que la frontera quede donde la guía la pide, esas reglas tienen que pasar al caso de uso (ver la lectura de `docs/acoplamiento/2026-10-17.md`).

## Flujo 2: Verificación biométrica (`POST /verify-biometric`)

| Valida la interfaz                                                         | Valida el dominio                                                                                                           |
| -------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Que haya una foto capturada y una sesión antes de enviar (`index.tsx`). | Que la sesión exista y no haya expirado (401 si no).                                                                       |
| Que la cámara devuelva la imagen en base64.                               | Que exista una foto de referencia del Portal UNI en la sesión (404 si no).                                                 |
| Ninguna                                                                    | Que el rostro coincida con la foto de referencia (DeepFace/Facenet, umbral de distancia). La app solo muestra el resultado. |

Resultado de la prueba: pasa. Solo el backend decide si la persona es quien dice ser, y la app no puede marcarse a sí misma como verificada.

## Flujo 3: Ser llamado y confirmar presencia (`POST /queue/confirm`, `POST /queue/leave`)

| Valida la interfaz                                                        | Valida el dominio                                                                                                                                                                                                                                                                                                                             |
| ------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Desactiva "Confirmar presencia" mientras se envía.                       | Que el estudiante tenga un turno activo (404 si no).                                                                                                                                                                                                                                                                                          |
| Pide confirmación antes de salir de la cola ("Sí, salir" / "Cancelar"). | Que el turno no esté ya `ATENDIDO` o `CANCELADO` (400 si lo está).                                                                                                                                                                                                                                                                      |
| Ninguna                                                                   | Que el estado guardado sea uno de los cuatro válidos (`CHECK (estado IN ('ESPERANDO','LLAMADO','ATENDIDO','CANCELADO'))`).                                                                                                                                                                                                                 |
| Ninguna                                                                   | Que un turno `LLAMADO` sin respuesta en 3 minutos se cancele (`cancelar_inactivos`), se avise al estudiante (mensaje WebSocket `cancelado` y evento `turno.cancelado` para el push) y se llame al siguiente. Lo corre el worker de inactividad cada 60 s, aunque la app esté cerrada. Los turnos `ESPERANDO` no se cancelan solos. |

Resultado de la prueba: pasa. El worker del backend vence el turno a los 3 minutos, así que un estudiante con la app cerrada igual lo pierde.

## Lo que muestran las actas del recorrido

Las fallas de las actas ([flujo 1](acta-flujo-1-equipo-1.md), [flujo 2](acta-flujo-2-equipo-1.md) y [flujo 3](acta-flujo-3-equipo-1.md)) están todas en la columna de la interfaz: mensajes y estados que la app no muestra (sin cupos, rechazo de la foto, turno vencido). Ninguna obliga a mover una regla de negocio a la app. Falta que la app muestre lo que el dominio ya decide. Por ejemplo, el backend ya envía el aviso de turno cancelado por WebSocket y push, pero el boceto no tiene la pantalla que lo muestra, y por eso el visitante pensó que el estudiante podría enterarse recién en la ventanilla.
