# Revisión del informe de Entrega 1

Revisión del 22 de noviembre de 2026 contra el PDF `uni-2026-2-sw708-20224085D-equipo4-informe-p2.pdf`, encontrado en la carpeta superior al repositorio. Tiene 23 páginas, identifica Entrega 1 y declara `dfdb81d99fe7486f522c17400b63ee2277bb8969` como commit revisado. SHA-256 del archivo: `8BBAE992933D266FEBB3D43BBD7840B5B74B161EF9B9B1C49D4658B06739C574`.

Se extrajo el texto y se revisaron visualmente las páginas relevantes, incluidas las figuras de contexto y la tabla 6.2. El PDF original se conserva sin modificaciones. Este documento prepara correcciones para su fuente editable o una nueva edición; no afirma que el informe ya haya sido reexportado ni entregado.

## Correcciones por página

| Páginas | Hallazgo comprobado | Sustitución preparada |
| --- | --- | --- |
| 1 y 4 | Declaran `dfdb81d`, mientras la nueva revisión contiene correcciones posteriores. | Conservar ese hash al describir la entrega original. Para una nueva entrega, declarar el commit exacto efectivamente publicado y verificado; no presentar cambios locales sin commit como parte de aquel hash. |
| 5 a 7 | Los escenarios 2 y 5 siguen clasificados como Seguridad y Mantenibilidad. La priorización no cuenta con decisiones documentadas para 3 y 4. | Usar [escenarios actuales](../escenarios.md), con integridad funcional, seguridad, instrumentos concretos, decisiones y límites de pruebas. Asignación nominal todavía pendiente. |
| 8, figura 3.1 | La imagen dice Portal ORCE / Intranet UNI; el texto de la página dice Portal Alumnos UNI. | Sustituir por [Contexto.png](../c4/img/Contexto.png), generado desde el DSL. Pie: «Contexto de ComedorUNI: Estudiante, Administrador, Portal Alumnos UNI y Expo Push». |
| 8 a 10 | Los diagramas y el fragmento DSL pertenecen a la organización anterior. Componentes no presenta caso de uso, puerto y adaptadores. | Usar [Contenedores](../c4/img/Contenedores.png), [Componentes](../c4/img/Componentes.png) y el detalle [Reserva](../c4/img/Reserva.png); añadir [Menú](../c4/img/Menu.png) si se describe esa ampliación. Regeneración en [C4](../c4/README.md). |
| 11 y 12 | Las rutas `docs/adr/0001-...`, `0002-...` y `0003-...` no corresponden a los nombres del repositorio. | Usar las rutas ADR de la tabla siguiente. No basta con cambiar el rótulo dentro del informe: debe funcionar el enlace. |
| 11 | La explicación de configuración no desarrolla la precedencia caché/Gist y su alcance. | Tomar [ADR-001](../adr/ADR-001-backend-url-configuration.md); distinguir respaldo de entorno y reemplazo remoto. |
| 13 | Aparece «al toque» y se describe el estado anterior de capacidad fuera del bloqueo. | Usar «El estudiante recibe el resultado de la reserva en la respuesta HTTP» y el estado actualizado de [ADR-003](../adr/ADR-003-control-concurrencia-asignacion-turnos.md). |
| 15 a 17 | Rutas `modules/queues`, dominio que solo delega y extractos de router, puerto y tests anteriores. Se dice que `await publish` no bloquea la respuesta. | Sustituir por la [trazabilidad actual](../rodaja-vertical-trazabilidad.md): dominio decide capacidad y duplicados bajo bloqueo, puerto propio, adaptador transaccional y publicación esperada después del commit. El consumo M5 es independiente, pero el router espera al intento de publicación. |
| 18, tabla 6.1 | Cita cinco pruebas y un build de la entrega original. | Conservarlos solo como evidencia histórica del commit declarado. Añadir la [evidencia actual](../arquitectura/evidencias-reserva/README.md), separando resultado local de CI remota aún no comprobada. |
| 18, tabla 6.2 | Los valores 5, 23, 11 y 13 no coinciden con el recuento reproducible del periodo y commit definidos abajo. | Sustituir por la tabla reproducible de esta revisión y declarar periodo, referencia, uso de mailmap y tratamiento de merges. No deducir cantidad o calidad de aportes solo del número de commits. |
| 19 y 20 | Bitácora de IA solo histórica. | Mantener la atribución histórica y añadir el trabajo actual de Codex según [bitácora](../bitacora-ia.md), sin atribuir implementación o mediciones de esta sesión a trabajo manual. |
| 21 | Afirma que el adaptador no reemplaza el recorrido de producción y propone conectar una rodaja que ya estaba conectada en `dfdb81d`. | Distinguir conexión de la rodaja y regla de capacidad: el servicio histórico sí invocaba `AsignarTurno`, pero la regla seguía fuera del dominio. Ahora capacidad y duplicados están en el dominio bajo el mismo bloqueo. |
| 21 | Afirma verificación de extremo a extremo con seis workers. | No trasladar esa afirmación al nuevo estado sin recuperar su evidencia y commit. Las pruebas actuales del bus son simuladas; no acreditan tres réplicas ni 500 sockets. |
| 22 | Dice que solo Colas tiene puertos/adaptadores y que Menú mantiene todo su acceso embebido. | Reconocer la consulta contractual de Menú con dominio y adaptadores, sin afirmar que todas las rutas antiguas se hayan refactorizado. Véase la [leyenda C4](../c4/leyenda.md). |

## Rutas correctas de decisiones y arquitectura

| Referencia | Ruta vigente |
| --- | --- |
| ADR-001 | [docs/adr/ADR-001-backend-url-configuration.md](../adr/ADR-001-backend-url-configuration.md) |
| ADR-002 | [docs/adr/ADR-002-estilo-arquitectonico-monolito-modular.md](../adr/ADR-002-estilo-arquitectonico-monolito-modular.md) |
| ADR-003 | [docs/adr/ADR-003-control-concurrencia-asignacion-turnos.md](../adr/ADR-003-control-concurrencia-asignacion-turnos.md) |
| Contratos y pruebas | [docs/arquitectura/README.md](../arquitectura/README.md) |

## Tabla 6.2 reproducible

Criterio explícito de esta tabla: commits alcanzables desde `dfdb81d`, con fecha desde `2026-09-01T00:00:00-05:00`, autores normalizados mediante el `.mailmap` actual. Se excluye así el historial heredado de marzo a junio. La primera columna de cantidades incluye merges; la segunda los excluye. El periodo es el de esta reconstrucción, no un criterio atribuido al informe original, que no lo especifica en la tabla.

| Integrante | Incluidos merges | Sin merges |
| --- | ---: | ---: |
| Yazid Elio Fernández Dueñas | 12 | 6 |
| Carlos Benjamín Fernández Iquise | 16 | 5 |
| Franz Joe Inga Champi | 10 | 8 |
| Jhostin Leonardo Rodríguez Neyra | 13 | 11 |
| Total | 51 | 30 |

Comandos desde la raíz del repositorio:

```powershell
git shortlog -sne dfdb81d --since=2026-09-01T00:00:00-05:00
git shortlog -sne dfdb81d --since=2026-09-01T00:00:00-05:00 --no-merges
git rev-list --count dfdb81d --since=2026-09-01T00:00:00-05:00
```

`git shortlog` aplica el mailmap. No se reasignan contribuciones de `admin-teaching` o de autores anteriores al equipo actual. La tabla acredita autoría registrada en Git para ese conjunto, sin inventar el reparto de tareas ni cambiar el historial.

## Texto de sustitución de la rodaja

La operación `POST /queue/join` valida la sesión y las precondiciones del servicio en el adaptador HTTP. `service.reservar_turno` compone `AsignarTurno` con `RepositorioTurnosPostgres`. El caso de uso depende de `RepositorioTurnos` y, dentro del bloqueo de `turno_dia`, comprueba reserva única, capacidad y siguiente número histórico. El adaptador consulta e inserta en una sola conexión, confirma al terminar y revierte ante excepciones. El ayudante del router, ejecutado mediante `asyncio.to_thread`, traduce `RacionesAgotadas` y `TurnoDuplicado` a HTTP 409 sin publicar éxito. Tras confirmar, consulta posición y espera al intento de publicación de `turno.encolado`. La entrega a M5 es independiente y no constituye una transacción distribuida: un fallo posterior al commit puede dejar reserva sin evento o sin respuesta recibida por el cliente.

## Pendientes de la nueva edición

Insertar figuras y textos en la fuente editable, revisar puntuación sin coloquialismos ni rayas largas como incisos, regenerar índice y referencias, exportar a PDF y revisar visualmente el resultado. El documento editable no se encontró; se dispone del PDF histórico. No se copia al repositorio la nota de UNIVIRTUAL.

## Conciliación posterior con main

La revisión técnica se concilió con c21828c: Compose y Dockerfile de raíz, timeout/circuit breaker y respaldo Redis de eventos, y SQL en hilos. Las mediciones históricas de resiliencia se conservan como tales. La validación combinada registra 84 pruebas y cuatro contratos; no equivale a CI remota ni a una nueva edición del PDF.
