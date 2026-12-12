# Escenarios de calidad — ComedorUNI

Revisión: 22 de noviembre de 2026. Cada escenario distingue fuente, estímulo, artefacto, entorno, respuesta y medida; añade instrumento, responsable y evidencia. Las medidas son criterios de aceptación y requieren resultados de ejecución para considerarse verificadas.

Los instrumentos son la selección técnica de esta revisión, sin atribuir su aprobación previa al equipo. Se identifican los scripts pendientes. Cada escenario tiene un responsable con nombre, asignado el 12 de diciembre de 2026 según quién implementó o midió la parte que el escenario verifica.

## 1. Adecuación funcional: asignación atómica de raciones

- **Fuente:** 100 estudiantes distintos con sesiones válidas.
- **Estímulo:** Solicitan `POST /queue/join` simultáneamente cuando queda una ración en el mismo turno del día.
- **Artefacto:** Router y servicio de `backend/src/modules/colas`, `domain/casos_uso.py`, `domain/puertos.py`, `infraestructura/adaptador_postgres.py` y PostgreSQL.
- **Entorno:** Servicio habilitado y dentro de su horario, estudiantes registrados sin reserva previa, PostgreSQL operativo y una ración disponible en una base de pruebas con estado inicial conocido.
- **Respuesta:** El dominio comprueba capacidad e inserta bajo el mismo bloqueo `FOR UPDATE` del turno del día. Una solicitud recibe HTTP 200 y las otras 99 reciben HTTP 409 por raciones agotadas.
- **Medida:** Una reserva nueva, ninguna ración sobreasignada y ningún número de turno duplicado. El total de turnos no cancelados no supera la capacidad efectiva del día.
- **Instrumento:** `pytest`, `TestClient` y `ThreadPoolExecutor` con barrera de inicio de 100 solicitudes HTTP en proceso; reserva y consulta final mediante `psycopg2` real. Se limita a 16 reservas SQL en curso para respetar la capacidad de conexiones del entorno de pruebas.
- **Responsable:** Fernández Iquise, Carlos Benjamín (implementó la regla en el dominio, PR #33).
- **Decisión:** [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md): bloqueo por turno del día, comprobación en dominio y una sola conexión para leer e insertar; publicación posterior al commit.
- **Evidencia actual:** Las pruebas de memoria y del cursor simulado se complementan con `test_reserva_postgres_integracion.py`, ejecutado contra PostgreSQL 18.4 real: capacidad 5 con 20 reservas, liberación por cancelación y 100 solicitudes HTTP por una ración (una respuesta 200, 99 respuestas 409 y una publicación). Sesión, selección de servicio y publicación se simulan; no es una prueba de red, login real ni entrega a RabbitMQ. Véase [evidencia de reserva](arquitectura/evidencias-reserva/README.md).

## 2. Adecuación funcional: integridad de la regla de reserva única

- **Fuente:** Un estudiante con sesión válida.
- **Estímulo:** Envía 20 solicitudes simultáneas a `POST /queue/join` con el mismo `sid` para el mismo turno del día.
- **Artefacto:** `AsignarTurno.reservar`, el puerto `RepositorioTurnos.tiene_turno`, sus adaptadores, el router de Colas y el índice `idx_turnos_activo` de `backend/migrations/001_init.sql`.
- **Entorno:** Servicio habilitado y dentro de su horario, al menos 20 raciones disponibles y ninguna reserva previa del estudiante. Colas autentica mediante sesión por `sid` en Redis, no mediante JWT.
- **Respuesta:** Después de bloquear el turno del día, el dominio comprueba si existe un turno no cancelado del estudiante. Solo la primera reserva se guarda; las demás generan `TurnoDuplicado`, rollback y HTTP 409 sin publicar un encolamiento exitoso.
- **Medida:** Una respuesta HTTP 200, 19 respuestas HTTP 409 y exactamente un turno no cancelado del estudiante en ese bloque. La regla incluye `ESPERANDO`, `LLAMADO` y `ATENDIDO`; permite reservar de nuevo tras cancelar y en otro turno del día.
- **Instrumento:** `pytest`, `TestClient`, barrera de inicio y `ThreadPoolExecutor` para 20 solicitudes en proceso, con reserva y consulta final en PostgreSQL real. La integración completa con sesión Redis y RabbitMQ sigue pendiente.
- **Responsable:** Fernández Iquise, Carlos Benjamín (reserva única bajo el mismo bloqueo, PR #33).
- **Decisión:** [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md): validar duplicados bajo el mismo bloqueo que la capacidad; conservar el índice único parcial como protección adicional.
- **Evidencia actual:** Además de las pruebas de memoria, rollback y conflictos HTTP, se ejecutaron `test_mismo_estudiante_concurrente_en_postgres` y el caso HTTP del mismo estudiante: una reserva, 19 conflictos y una publicación. PostgreSQL es real; sesión y publicación se simulan. La tabla mínima no tiene índice único por estudiante, por lo que el resultado verifica el bloqueo y la regla del dominio, sin depender de ese índice. Véase [evidencia de reserva](arquitectura/evidencias-reserva/README.md).

Este escenario mide integridad de una regla de negocio con credenciales válidas. La autenticación y la resistencia a accesos no autorizados requieren pruebas separadas de seguridad.

## 3. Fiabilidad: degradación y reenvío ante fallos de RabbitMQ

- **Fuente:** Caída o lentitud del broker RabbitMQ.
- **Estímulo:** Falla o vence el intento de publicación de un evento de turno después del commit en PostgreSQL.
- **Artefacto:** `shared/rabbitmq.py`, el router y worker de Colas, la lista Redis `rabbitmq:eventos_pendientes` y `reenviar_pendientes_loop` iniciado en `main.py`.
- **Entorno:** PostgreSQL y Redis operativos, capacidad de pendientes no agotada, backend activo y RabbitMQ temporalmente no disponible. El circuito es local a cada proceso.
- **Respuesta:** La reserva permanece confirmada. El publicador limita el intento al broker, reintenta conexiones y utiliza circuit breaker. Ante fallo intenta guardar el evento en Redis y devuelve False; la tarea periódica intenta reenviarlo cuando vuelve el broker. El router espera este intento protegido y el respaldo, sin esperar a M5.
- **Medida:** En pruebas controladas, timeout del intento al broker, ausencia de nuevas conexiones cuando el circuito está abierto, evento conservado en el respaldo simulado y reenvío posterior en orden. La caída simultánea de broker y respaldo debe registrar pérdida. La persistencia de negocio y entrega real a M5 requieren integración adicional; no se promete cero pérdidas ni recuperación inferior a diez segundos.
- **Instrumento:** `pytest` con `test_resiliencia_rabbitmq.py`, `test_resiliencia_db.py` y `test_rabbitmq_fallos.py`. Para infraestructura real, `backend/scripts/experimento_resiliencia.py` con Compose y sus modos rabbitmq-stop, rabbitmq-pause y postgres-stop.
- **Responsable:** Rodríguez Neyra, Jhostin Leonardo (patrón de resiliencia y experimento, PR #32).
- **Decisión:** Conservar el patrón integrado en main: timeout + reintentos de conexión + circuit breaker + pendientes Redis, documentado en [resiliencia](resiliencia.md). Complementa [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) y el commit de negocio previo a publicar de [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md).
- **Evidencia actual:** Las pruebas de main verifican timeout, circuito abierto, reenvío y retorno del pendiente a la cola si el broker sigue caído. Las pruebas conciliadas verifican respaldo del evento cancelado, pérdida si Redis también falla y continuidad del worker. La [evidencia de reserva](arquitectura/evidencias-reserva/README.md) distingue la ejecución conciliada de los experimentos históricos que reporta el equipo en `resiliencia.md`.

El respaldo Redis está implementado y no debe confundirse con la versión anterior que solo imprimía errores. Tampoco constituye outbox transaccional: puede perderse un evento entre commit y respaldo, si Redis falla, al exceder el máximo de 10 000 o si un proceso cae después de extraer un pendiente y antes de publicarlo. El reenvío puede duplicar una entrega cuya confirmación se perdió; M5 ignora conflictos de inserción, pero no se afirma entrega exactamente una vez para todos los consumidores. Los reintentos de arranque de consumidores son otro mecanismo.

## 4. Eficiencia de desempeño: notificaciones WebSocket entre réplicas

- **Fuente:** 500 clientes WebSocket con sesiones válidas, distribuidos entre tres réplicas del backend.
- **Estímulo:** Una réplica modifica el estado de un turno y publica una notificación para un cliente conectado a otra réplica.
- **Artefacto:** `backend/src/shared/ws_bus.py`, `modules/colas/manager.py`, los publicadores del router y worker y el listener iniciado por el `lifespan` de `main.py`.
- **Entorno:** Tres réplicas tras un balanceador, Redis y PostgreSQL operativos, listeners suscritos antes del estímulo y conexiones estables durante la medición. El despliegue de prueba está pendiente de preparar.
- **Respuesta:** La réplica emisora publica en Redis Pub/Sub; los listeners reciben el mensaje y el administrador local que conserva el socket lo entrega al destinatario.
- **Medida:** Entrega del 100% de las notificaciones de prueba a los destinatarios conectados, con latencia individual menor a 500 ms desde la confirmación del cambio en PostgreSQL hasta la recepción. Registrar cantidad enviada y recibida, pérdidas y latencia máxima. Son metas pendientes de medición.
- **Instrumento:** `k6` para mantener las 500 conexiones y recibir mensajes, acompañado de un coordinador que registre el instante de confirmación en PostgreSQL y correlacione cada cambio con su notificación. Los relojes de emisor y clientes deben estar sincronizados. El script, la instrumentación y los resultados todavía no existen en el repositorio.
- **Responsable:** Inga Champi, Franz Joe (medición con k6 del Lab 12, PR #35 y #37).
- **Decisión explícita documentada en esta revisión:** Redis Pub/Sub distribuye notificaciones entre procesos; los sockets permanecen en administradores locales. Es el mecanismo descrito en el [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) para escalar WebSockets sin separar módulos en microservicios.
- **Evidencia actual:** `publish_to_session`, `publish_broadcast` y `start_ws_bus_listener` están implementados en `shared/ws_bus.py`; el router y los workers usan el bus y `main.py` inicia un listener por proceso. Esto acredita el recorrido del código, sin demostrar 500 conexiones, tres réplicas ni el umbral de latencia.

`backend/tests/test_ws_bus.py` verifica entrega dirigida solo a conexiones locales y difusión del estado del servicio, con cliente Redis y administradores simulados. Estas pruebas no miden escalamiento ni entrega entre procesos reales.

Redis Pub/Sub no conserva mensajes para listeners desconectados. La meta del 100% corresponde a las condiciones controladas anteriores; no es una garantía ante caídas.

## 5. Seguridad: configuración de orígenes y dependencias

- **Fuente:** Revisión de seguridad antes del despliegue.
- **Estímulo:** Auditoría de dependencias y solicitudes HTTP de navegador desde un origen permitido y otro ajeno a la lista de configuración.
- **Artefacto:** `backend/requirements.txt`, dependencias instaladas, `frontend/src/package.json`, `package-lock.json`, CORS de `backend/src/shared/cors.py` y `frontend/src/constants/api.ts`.
- **Entorno:** Instalación de pruebas equivalente al despliegue y lista explícita de orígenes permitidos en `CORS_ORIGINS`.
- **Respuesta:** CORS permite el origen configurado y no autoriza al origen ajeno a leer respuestas desde el navegador. Las dependencias con vulnerabilidades altas o críticas se corrigen y vuelven a auditarse. Las URL de conexión y la fuente de configuración remota se administran por entorno.
- **Medida:** Cero hallazgos altos o críticos en las versiones auditadas según los informes conservados; `Access-Control-Allow-Origin` correcto para el origen permitido y ausente para el ajeno, con preflight ajeno rechazado; ausencia de comodín CORS y de fuente remota fija fuera de la configuración por entorno. CORS no sustituye la autenticación ni impide llamadas de clientes ajenos al navegador.
- **Instrumento:** `pip-audit -r backend/requirements.txt --format json`, `npm audit --json` desde `frontend/src` y `pytest` con `TestClient` para orígenes y preflight. Los informes se conservan en `docs/arquitectura/evidencias-seguridad/`. Las pruebas de CORS corren en la CI; las auditorías se ejecutan a mano.
- **Responsable:** Fernández Dueñas, Yazid Elio (configuración de CORS, PR #46).
- **Decisión relacionada:** [ADR-001](adr/ADR-001-backend-url-configuration.md) recoge `EXPO_PUBLIC_API_URL`, `EXPO_PUBLIC_WS_URL` y la precedencia de caché/Gist. Documenta los límites actuales y no acredita el cumplimiento del escenario.
- **Evidencia actual:** CORS cumplido: `shared/cors.py` toma la lista de `CORS_ORIGINS`, rechaza el comodín y `test_cors.py` verifica origen permitido, origen ajeno y preflight (PR #46). Dependencias: `pip-audit` no encontró vulnerabilidades en los 79 paquetes del backend; `npm audit` encontró 2 críticas y 18 altas en el árbol de Expo del frontend, que no se corrigieron antes de P4 para no cambiar versiones mayores del SDK sin probar la app. Sigue pendiente la fuente remota fija del Gist (ADR-001). Ver [evidencias de seguridad](arquitectura/evidencias-seguridad/README.md).

## Priorización y estado de verificación

| Prioridad | Escenario | Impacto | Trabajo pendiente |
| --- | --- | --- | --- |
| 1 | Raciones | Alto: asignar reservas por encima de capacidad impide atender lo prometido. | Integración PostgreSQL y 100 solicitudes HTTP en proceso verificadas; falta recorrido completo con Redis, broker y despliegue real. |
| 2 | Reserva única | Alto: un estudiante puede consumir varias raciones del mismo servicio. | Concurrencia PostgreSQL y HTTP en proceso verificadas; falta integración completa de sesión y mensajería. |
| 3 | Fallo de RabbitMQ | Alto: el estado persistido puede no llegar a Seguimiento o Notificaciones. | Repetir el experimento real con la versión conciliada y evaluar las ventanas de pérdida del respaldo Redis. |
| 4 | WebSockets entre réplicas | Medio: una notificación tardía o perdida deja información desactualizada. | Preparar despliegue e instrumentación y medir carga; el bus Redis ya existe. |
| 5 | Configuración segura | Medio: un origen ajeno o una dependencia vulnerable exponen datos del estudiante. | CORS restringido y backend sin vulnerabilidades conocidas; faltan actualizar el SDK de Expo (20 hallazgos altos o críticos) y controlar la configuración remota por entorno. |

Las prioridades 1 y 2 protegen reglas del servicio antes de medir rendimiento. La prioridad 3 conserva un riesgo de entrega aunque el estado permanezca en la base. Se mantiene el orden previo; un hallazgo crítico en una auditoría exige reevaluarlo antes del despliegue.

## Seguimiento de la revisión cruzada del Equipo N.° 1

La revisión anterior solicitó instrumentos concretos y responsables para los cinco escenarios. Se conserva ese hallazgo y se retira el veredicto de «los cinco pasan»: nombrar herramientas alternativas y roles genéricos no completaba la verificación.

Se corrigieron los atributos de los escenarios 2 y 5, se eligieron instrumentos, se identificaron decisiones y evidencias y se separaron metas de comportamiento implementado. Los responsables nominales quedaron asignados el 12 de diciembre de 2026. Siguen pendientes los scripts y ejecuciones indicados y la revisión de parámetros y límites del escenario 3 por el equipo. No se declara cerrada la observación del docente.
