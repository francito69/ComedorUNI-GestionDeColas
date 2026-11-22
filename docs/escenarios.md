# Escenarios de calidad — ComedorUNI

Revisión: 22 de noviembre de 2026. Cada escenario distingue fuente, estímulo, artefacto, entorno, respuesta y medida; añade instrumento, responsable y evidencia. Las medidas son criterios de aceptación y requieren resultados de ejecución para considerarse verificadas.

Los instrumentos son la selección técnica de esta revisión, sin atribuir su aprobación previa al equipo. Se identifican los scripts pendientes. Los nombres completos de quienes ejecutarán cada escenario requieren confirmación del equipo.

## 1. Adecuación funcional: asignación atómica de raciones

- **Fuente:** 100 estudiantes distintos con sesiones válidas.
- **Estímulo:** Solicitan `POST /queue/join` simultáneamente cuando queda una ración en el mismo turno del día.
- **Artefacto:** Router y servicio de `backend/src/modules/colas`, `domain/casos_uso.py`, `domain/puertos.py`, `infraestructura/adaptador_postgres.py` y PostgreSQL.
- **Entorno:** Servicio habilitado y dentro de su horario, estudiantes registrados sin reserva previa, PostgreSQL operativo y una ración disponible en una base de pruebas con estado inicial conocido.
- **Respuesta:** El dominio comprueba capacidad e inserta bajo el mismo bloqueo `FOR UPDATE` del turno del día. Una solicitud recibe HTTP 200 y las otras 99 reciben HTTP 409 por raciones agotadas.
- **Medida:** Una reserva nueva, ninguna ración sobreasignada y ningún número de turno duplicado. El total de turnos no cancelados no supera la capacidad efectiva del día.
- **Instrumento:** `pytest` con `httpx.AsyncClient`, barrera de inicio de las 100 solicitudes y consulta final mediante `psycopg2`. El script de carga HTTP está pendiente.
- **Responsable:** Pendiente de asignación nominal por el equipo.
- **Decisión:** [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md): bloqueo por turno del día, comprobación en dominio y una sola conexión para leer e insertar; publicación posterior al commit.
- **Evidencia actual:** `backend/tests/test_asignar_turno.py` comprueba capacidad y concurrencia en memoria; `test_reserva_postgres.py` verifica secuencia SQL, commit y rollback con conexión simulada; `test_reserva_endpoint.py` comprueba HTTP 409 sin publicación. `test_reserva_postgres_integracion.py` contiene una prueba de 20 reservas concurrentes con capacidad 5, pendiente de ejecución con `TEST_POSTGRES_DSN`. Estas pruebas no acreditan la carga HTTP de 100 solicitudes.

## 2. Adecuación funcional: integridad de la regla de reserva única

- **Fuente:** Un estudiante con sesión válida.
- **Estímulo:** Envía 20 solicitudes simultáneas a `POST /queue/join` con el mismo `sid` para el mismo turno del día.
- **Artefacto:** `AsignarTurno.reservar`, el puerto `RepositorioTurnos.tiene_turno`, sus adaptadores, el router de Colas y el índice `idx_turnos_activo` de `backend/migrations/001_init.sql`.
- **Entorno:** Servicio habilitado y dentro de su horario, al menos 20 raciones disponibles y ninguna reserva previa del estudiante. Colas autentica mediante sesión por `sid` en Redis, no mediante JWT.
- **Respuesta:** Después de bloquear el turno del día, el dominio comprueba si existe un turno no cancelado del estudiante. Solo la primera reserva se guarda; las demás generan `TurnoDuplicado`, rollback y HTTP 409 sin publicar un encolamiento exitoso.
- **Medida:** Una respuesta HTTP 200, 19 respuestas HTTP 409 y exactamente un turno no cancelado del estudiante en ese bloque. La regla incluye `ESPERANDO`, `LLAMADO` y `ATENDIDO`; permite reservar de nuevo tras cancelar y en otro turno del día.
- **Instrumento:** `pytest`, `httpx.AsyncClient` y consulta final con `psycopg2`. La concurrencia HTTP de extremo a extremo está pendiente; las pruebas existentes separan dominio, adaptador y traducción HTTP.
- **Responsable:** Pendiente de asignación nominal por el equipo.
- **Decisión:** [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md): validar duplicados bajo el mismo bloqueo que la capacidad; conservar el índice único parcial como protección adicional.
- **Evidencia actual:** `test_mismo_estudiante_concurrente_solo_reserva_una_vez` verifica 30 intentos en memoria. Las pruebas de estados y cancelación verifican el alcance de la regla; `test_duplicado_bajo_bloqueo_revierte_sin_insertar` verifica rollback con conexión simulada; `test_conflicto_responde_409_sin_publicar_encolamiento` verifica el endpoint con dependencias simuladas. `test_mismo_estudiante_concurrente_en_postgres` está preparado, pero no ejecutado por falta de `TEST_POSTGRES_DSN`.

Este escenario mide integridad de una regla de negocio con credenciales válidas. La autenticación y la resistencia a accesos no autorizados requieren pruebas separadas de seguridad.

## 3. Fiabilidad: aislamiento de fallos de publicación en RabbitMQ

- **Fuente:** Caída de RabbitMQ o interrupción de su conexión.
- **Estímulo:** Falla `publish("turno.cancelado", ...)` después de que `cancelar_inactivos` confirmó la cancelación en PostgreSQL.
- **Artefacto:** `backend/src/modules/colas/worker.py`, `service.py` y `backend/src/shared/rabbitmq.py`.
- **Entorno:** PostgreSQL y Redis operativos; un turno `LLAMADO` supera el umbral de inactividad. El fallo se provoca en RabbitMQ después de persistir la cancelación y enviar al bus WebSocket.
- **Respuesta:** La cancelación confirmada permanece en PostgreSQL. `publish` captura el error y registra su diagnóstico sin propagarlo al worker, que puede continuar el ciclo. El evento fallido no se conserva para reenvío.
- **Medida:** El turno continúa `CANCELADO`, el diagnóstico identifica `turno.cancelado`, no sale una excepción de `publish` y el worker alcanza la siguiente operación del ciclo en una prueba controlada. La recuperación del evento perdido queda fuera de este alcance.
- **Instrumento:** `pytest` con `AsyncMock` para hacer fallar `aio_pika.connect_robust` y captura del diagnóstico; integración deteniendo el servicio RabbitMQ de `backend/docker-compose.yml`, consultando PostgreSQL con `psycopg2` y revisando logs del backend. Ambas verificaciones específicas están pendientes.
- **Responsable:** Pendiente de asignación nominal por el equipo.
- **Decisión explícita documentada en esta revisión:** Confirmar el estado de negocio antes de publicar y aislar la excepción de publicación, conservando el estado confirmado si falla el broker. Describe el comportamiento existente; corresponde al procesamiento asíncrono del [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) y al límite de publicación posterior al commit del [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md).
- **Evidencia actual:** `cancelar_inactivos` confirma en PostgreSQL antes de devolver los turnos al worker. `shared/rabbitmq.py` captura errores, sin tabla de salida, almacenamiento local ni reintento de esa publicación. Esta evidencia de código no sustituye una prueba de fallo ejecutada.

**Ajuste de alcance:** Se retira la promesa anterior de cero eventos perdidos y recuperación en menos de diez segundos: no está implementada ni medida. La entrega garantizada queda como deuda que requiere decidir persistencia de eventos, reintentos e idempotencia del consumidor. Los reintentos de arranque de consumidores en `main.py` no recuperan publicaciones perdidas. El equipo debe validar este ajuste para la entrega; no se presenta como aceptación del docente.

## 4. Eficiencia de desempeño: notificaciones WebSocket entre réplicas

- **Fuente:** 500 clientes WebSocket con sesiones válidas, distribuidos entre tres réplicas del backend.
- **Estímulo:** Una réplica modifica el estado de un turno y publica una notificación para un cliente conectado a otra réplica.
- **Artefacto:** `backend/src/shared/ws_bus.py`, `modules/colas/manager.py`, los publicadores del router y worker y el listener iniciado por el `lifespan` de `main.py`.
- **Entorno:** Tres réplicas tras un balanceador, Redis y PostgreSQL operativos, listeners suscritos antes del estímulo y conexiones estables durante la medición. El despliegue de prueba está pendiente de preparar.
- **Respuesta:** La réplica emisora publica en Redis Pub/Sub; los listeners reciben el mensaje y el administrador local que conserva el socket lo entrega al destinatario.
- **Medida:** Entrega del 100% de las notificaciones de prueba a los destinatarios conectados, con latencia individual menor a 500 ms desde la confirmación del cambio en PostgreSQL hasta la recepción. Registrar cantidad enviada y recibida, pérdidas y latencia máxima. Son metas pendientes de medición.
- **Instrumento:** `k6` para mantener las 500 conexiones y recibir mensajes, acompañado de un coordinador que registre el instante de confirmación en PostgreSQL y correlacione cada cambio con su notificación. Los relojes de emisor y clientes deben estar sincronizados. El script, la instrumentación y los resultados todavía no existen en el repositorio.
- **Responsable:** Pendiente de asignación nominal por el equipo.
- **Decisión explícita documentada en esta revisión:** Redis Pub/Sub distribuye notificaciones entre procesos; los sockets permanecen en administradores locales. Es el mecanismo descrito en el [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) para escalar WebSockets sin separar módulos en microservicios.
- **Evidencia actual:** `publish_to_session`, `publish_broadcast` y `start_ws_bus_listener` están implementados en `shared/ws_bus.py`; el router y los workers usan el bus y `main.py` inicia un listener por proceso. Esto acredita el recorrido del código, sin demostrar 500 conexiones, tres réplicas ni el umbral de latencia.

Redis Pub/Sub no conserva mensajes para listeners desconectados. La meta del 100% corresponde a las condiciones controladas anteriores; no es una garantía ante caídas.

## 5. Seguridad: configuración de orígenes y dependencias

- **Fuente:** Revisión de seguridad antes del despliegue.
- **Estímulo:** Auditoría de dependencias y solicitudes HTTP de navegador desde un origen permitido y otro ajeno a la lista de configuración.
- **Artefacto:** `backend/requirements.txt`, dependencias instaladas, `frontend/src/package.json`, `package-lock.json`, CORS de `backend/src/main.py` y `frontend/src/constants/api.ts`.
- **Entorno:** Instalación de pruebas equivalente al despliegue y lista explícita de orígenes permitidos. La configuración restrictiva está pendiente.
- **Respuesta:** CORS permite el origen configurado y no autoriza al origen ajeno a leer respuestas desde el navegador. Las dependencias con vulnerabilidades altas o críticas se corrigen y vuelven a auditarse. Las URL de conexión y la fuente de configuración remota se administran por entorno.
- **Medida:** Cero hallazgos altos o críticos en las versiones auditadas según los informes conservados; `Access-Control-Allow-Origin` correcto para el origen permitido y ausente para el ajeno, con preflight ajeno rechazado; ausencia de comodín CORS y de fuente remota fija fuera de la configuración por entorno. CORS no sustituye la autenticación ni impide llamadas de clientes ajenos al navegador.
- **Instrumento:** `pip-audit -r backend/requirements.txt --format json`, `npm audit --json` desde `frontend/src` y `pytest` con `TestClient` para orígenes y preflight. Conservar las versiones resueltas y los informes. Las auditorías y pruebas específicas están pendientes y no forman parte del workflow actual.
- **Responsable:** Pendiente de asignación nominal por el equipo.
- **Decisión relacionada:** [ADR-001](adr/ADR-001-backend-url-configuration.md) recoge `EXPO_PUBLIC_API_URL` y `EXPO_PUBLIC_WS_URL`. Debe actualizarse para describir la configuración remota y su precedencia; no acredita el cumplimiento del escenario.
- **Evidencia actual:** `main.py` mantiene `allow_origins=["*"]`; `backend/requirements.txt` tiene dependencias sin versiones exactas. `api.ts` usa valores de respaldo `EXPO_PUBLIC_*`, pero la caché y un Gist con URL fija pueden reemplazarlos al arrancar. `.github/workflows/ci.yml` ejecuta contratos y pruebas, sin auditorías. El escenario sigue pendiente.

## Priorización y estado de verificación

| Prioridad | Escenario | Impacto | Trabajo pendiente |
| --- | --- | --- | --- |
| 1 | Raciones | Alto: asignar reservas por encima de capacidad impide atender lo prometido. | Ejecutar integración PostgreSQL y preparar carga HTTP de 100 solicitudes. |
| 2 | Reserva única | Alto: un estudiante puede consumir varias raciones del mismo servicio. | Ejecutar concurrencia PostgreSQL y preparar concurrencia HTTP con el mismo `sid`. |
| 3 | Fallo de RabbitMQ | Alto: el estado persistido puede no llegar a Seguimiento o Notificaciones. | Probar aislamiento, validar el alcance ajustado y decidir recuperación durable de eventos. |
| 4 | WebSockets entre réplicas | Medio: una notificación tardía o perdida deja información desactualizada. | Preparar despliegue e instrumentación y medir carga; el bus Redis ya existe. |
| 5 | Configuración segura | Medio: CORS permisivo y dependencias sin auditar requieren corrección antes del despliegue. | Configurar orígenes, revisar configuración remota y ejecutar auditorías y pruebas. |

Las prioridades 1 y 2 protegen reglas del servicio antes de medir rendimiento. La prioridad 3 conserva un riesgo de entrega aunque el estado permanezca en la base. Se mantiene el orden previo; un hallazgo crítico en una auditoría exige reevaluarlo antes del despliegue.

## Seguimiento de la revisión cruzada del Equipo N.° 1

La revisión anterior solicitó instrumentos concretos y responsables para los cinco escenarios. Se conserva ese hallazgo y se retira el veredicto de «los cinco pasan»: nombrar herramientas alternativas y roles genéricos no completaba la verificación.

Se corrigieron los atributos de los escenarios 2 y 5, se eligieron instrumentos, se identificaron decisiones y evidencias y se separaron metas de comportamiento implementado. Siguen pendientes la asignación nominal de responsables, los scripts y ejecuciones indicados y la validación del ajuste del escenario 3 por el equipo. No se declara cerrada la observación del docente.
