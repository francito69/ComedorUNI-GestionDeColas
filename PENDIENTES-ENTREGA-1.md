# Seguimiento temporal de observaciones de Entrega 1

Actualizado el 22 de noviembre de 2026. Sustituye los estados intermedios del seguimiento inicial.

## Acceso recuperado y reevaluación obligatoria

Git local ya está autenticado como **carlosfer3**, con esa selección configurada solo en este repositorio; se conservó cxrlosfer3. La API oficial confirma el usuario y el repositorio canónico `francito69/ComedorUNI-GestionDeColas` (ID 1367467095). Origin se corrigió a esa URL verificada. No se mostraron ni guardaron credenciales.

Main remoto actualizado: **c21828c87d570269c45450d6506df7e340693b9f**, con checks build, contenedores y update-pip-graph correctos. PR #6 ya integrado el 14 de noviembre (merge b4f08da): no integrarlo otra vez. PR de Entrega 1: **#25**, abierto e integrable, rama docs/24-observaciones-entrega-1 y head 0566a04d; discusión actual leída.

**Conciliación completada localmente, pendiente de commit y publicación:** main c21828c está incorporado en la rama mediante un merge sin commit, con sus conflictos resueltos. Se respaldaron y recuperaron todos los avances sin commit. Se conservan Compose/Dockerfile de raíz, el job de contenedores, SQL en hilos y las defensas RabbitMQ/PostgreSQL. Se añadió migración 002 y configuración JWT de Menú al Compose local. Se corrigió la llamada inválida del worker a get_turnos_a_notificar, que impedía cancelación y reasignación.

La combinación se verificó en la copia aislada: **84 pruebas aprobadas, ninguna omitida y cuatro contratos cumplidos**, con PostgreSQL 18.4 real; se trasladó el mismo contenido a la copia original. Evidencia actualizada, C4 regenerado y documentación conciliada. El servidor de pruebas quedó detenido. Docker no está disponible aquí: el arranque completo del futuro commit sigue pendiente del job remoto. El borrador de respuesta está actualizado pero no publicado. Los estados inferiores de avances previos deben interpretarse con esta actualización: no atribuir 76 pruebas al código conciliado ni afirmar ausencia del respaldo Redis ya implementado.

**Eliminar este archivo únicamente cuando estén completadas y verificadas todas las tareas, incluido el cierre correcto del PR de observaciones. Conservarlo mientras queden pendientes o estados sin confirmar.** No incorporar la nota de UNIVIRTUAL al repositorio.

## Estado local y commits

Rama: `fix/24-raciones-identidades`. Se conservó `feat/taller-docker` y no se mezcló su trabajo. No se han publicado ni integrado las correcciones.

| Commit  | Avance                                                             |
| ------- | ------------------------------------------------------------------ |
| b1bb167 | Capacidad en dominio bajo bloqueo, mailmap e inventario de reglas. |
| 323c44d | Prohibición de domain -> shared en Colas y Menú.                 |
| a168469 | Cobertura de agotamiento HTTP 409 sin publicación.                |
| febfdd7 | Estado inicial actualizado de ADR-003.                             |
| 0629355 | Reserva única dentro del bloqueo y HTTP 409 por duplicado.        |
| 58f0941 | Escenarios alineados con implementación y evidencias.             |
| 9bf4e86 | C4 actualizado, cinco figuras y script reproducible.               |
| 4d74191 | ADR-001 y ejemplo de entorno versionable.                          |
| b1c4a03 | README y trazabilidad actualizados.                                |

El avance actual de integración PostgreSQL, fallos, workflow, evidencia y revisión del informe está **pendiente de commit**. El usuario solicita un commit por avance y los ha autorizado de forma explícita en cada paso. No crear el siguiente sin su solicitud.

## Acceso remoto y comprobación previa a publicar

- [ ] Recuperar acceso y confirmar URL. `git ls-remote origin` sigue devolviendo Repository not found para `https://github.com/francito69/SW708U-grupo4.git`. El conector devuelve 404 para ese repositorio y para `francito69/ComedorUNI-GestionDeColas`; su búsqueda tampoco devuelve el repositorio. No cambiar el remoto por una suposición.
- [ ] Actualizar referencias remotas y comparar con main sin sobrescribir cambios. Última referencia local conocida: `origin/main` en c9353ef, 14 de noviembre. No afirmar que es el main remoto actual.
- [ ] Recuperar número, estado, rama, comentarios y checks del PR de observaciones. La referencia local conocida es `origin/docs/24-observaciones-entrega-1`; no deducir el número de su nombre.
- [ ] Leer el PR #6 y sus comentarios completos.
- [ ] Publicar correcciones en PR propios, comprobar CI del commit exacto y acordar separación por cambio antes de integrar. Los commits separados en la rama local no equivalen a un PR por cambio.

## 1. Escenarios de calidad

- [X] Atributos 2 y 5 corregidos; instrumentos seleccionados sin alternativas abiertas ni roles ficticios.
- [X] Decisiones explícitas de aislamiento de publicación y Redis Pub/Sub vinculadas con ADR-002/003 y evidencia de código.
- [X] Escenario 3 ajustado justificadamente: no hay outbox ni reintento de publicaciones perdidas. Esa deuda permanece explícita; reintentos de consumidores no la resuelven.
- [X] Pruebas de publicación fallida y continuidad del worker, con fallos simulados.
- [X] Pruebas del listener WebSocket con Redis y administradores simulados.
- [X] Cuatro casos de reserva ejecutados en PostgreSQL real: capacidad/cancelación, duplicados y dos escenarios HTTP concurrentes.
- [ ] Asignar nombres completos de responsables 1–5 con confirmación del equipo. Se solicitó esa información; no hay respuesta todavía.
- [ ] Validar con el equipo el ajuste de alcance del escenario 3 y ejecutar la caída de RabbitMQ real, incluida persistencia de la cancelación.
- [ ] Preparar y ejecutar medición k6 de 500 sockets en tres réplicas, con correlación y latencia desde commit. No confundir tests simulados con esa medición.
- [ ] Completar el escenario 5: orígenes explícitos, configuración remota por entorno, auditorías y pruebas específicas. El documento declara el estado pendiente y no acredita cumplimiento.

## 2. C4 e informe

- [X] DSL actualizado con rutas actuales, dominio/puerto/adaptadores y bus WebSocket.
- [X] Figuras actuales Contexto, Contenedores, Componentes, Reserva y Menú generadas desde DSL; validadas, renderizadas y revisadas visualmente.
- [X] Leyenda y enlaces corregidos. Las imágenes dark anteriores se conservan como antecedentes; un archivo key no sustituye el contexto.
- [X] Script de regeneración y versiones documentados en docs/c4/README.md.
- [X] Encontrar y revisar el PDF entregado. Está en `../uni-2026-2-sw708-20224085D-equipo4-informe-p2.pdf`: 23 páginas, declara dfdb81d. No es el informe de referencia del docente.
- [X] Confirmar la figura vieja Portal ORCE / Intranet en la página 8 y preparar sustitución por Contexto.png.
- [ ] Aplicar sustituciones en la fuente editable y reexportar el informe. No se encontró esa fuente; el PDF original se conserva intacto. Correcciones preparadas en docs/informe/revision-entrega-1.md.

## 3. ADR

- [X] ADR-001: alcance operativo, alternativas reales de esta revisión, precedencia entorno/caché/Gist y errata vive.
- [X] Resolver `.env.example`: existía localmente ignorado; excepción específica permite versionarlo sin incluir `.env` real.
- [X] ADR-003: capacidad y duplicados en dominio bajo bloqueo, commit/rollback, numeración histórica y evidencia actual de PostgreSQL.
- [X] Identificar rutas ADR incorrectas del PDF, páginas 11–12, y preparar tabla de sustitución con los nombres actuales.
- [ ] Aplicar esas rutas a la nueva edición del informe junto con el resto de correcciones editoriales.

## 4. Rodaja y verificación

- [X] Regla de capacidad y unicidad bajo el mismo bloqueo, compartida por reservar_turno y crear_turno.
- [X] Cobertura HTTP 409 sin publicación y pruebas de rollback.
- [X] Contratos ampliados para frameworks, adaptadores y shared. Se conserva el avance histórico de noviembre con builds rojo/verde en docs/arquitectura/evidencias-framework.
- [X] Suite final con PostgreSQL 18.4 real: **76 aprobadas, ninguna omitida, cuatro contratos cumplidos**. Cluster exclusivo iniciado en build, loopback, puerto libre y detenido al finalizar.
- [X] Verificación HTTP en proceso: 100 solicitudes por una ración dan 1 éxito y 99 conflictos; 20 del mismo estudiante dan 1 éxito y 19 conflictos. Se simulan sesión y publicación; hasta 16 reservas SQL compiten a la vez.
- [X] Evidencia y hashes conservados en docs/arquitectura/evidencias-reserva; script backend/scripts/verificar_reserva_postgres.ps1.
- [X] Workflow preparado con servicio PostgreSQL 15 y TEST_POSTGRES_DSN para no omitir integración en CI. Se verificó la configuración local; no se ejecutó remotamente.
- [ ] Ejecutar/checkear ese workflow con PostgreSQL 15 y Python 3.11 en remoto. La verificación local fue PostgreSQL 18.4 y Python 3.14.0.
- [ ] Obtener del equipo el motivo real del revert #20 del PR #19. No inferirlo del historial.

## 5. README, trazabilidad e informe

- [X] README usa Compose real, DB_PORT=5433, requisitos por entorno, limitaciones móviles y comandos de pruebas/contratos.
- [X] Reubicados 146 enlaces académicos a historico; recursos e índice actual corregidos. Se verificaron 198 enlaces locales en ese avance.
- [X] Trazabilidad sustituye rutas/extractos antiguos por flujo vigente, secuencia y evidencia. El router espera publish; no es fire-and-forget.
- [X] Se usa docs/arquitectura/README.md, sin inventar un documento duplicado para mantener la referencia equivocada.
- [X] PDF revisado por página: contradicción de conexión en página 21, rutas ADR, figuras, redacción y tabla 6.2. Reconstrucción con periodo explícito en docs/informe/revision-entrega-1.md.
- [X] Tabla reconstruida para ancestros de dfdb81d desde 2026-09-01: 51 commits con merges, 30 sin merges, con mailmap. No confundir autoría Git con calidad de aportes.
- [X] Bitácora actualizada con el trabajo real de IA y límites de la evidencia.
- [ ] Arranque completo desde copia limpia: no hay Docker disponible; faltan Redis/RabbitMQ reales y flujo móvil con credenciales institucionales. Las pruebas PostgreSQL no sustituyen esa validación.
- [ ] Nueva edición del informe: insertar las correcciones y figuras, revisar coloquialismos e incisos, actualizar índice, exportar y verificar visualmente. Original fuera del workspace sin modificar.

## 6. Flujo Git

- [X] Commits nuevos descriptivos con prefijo, sin reescribir historial compartido.
- [ ] Confirmar flujo de develop y ramas por cambio con el remoto/equipo. No crear develop ni borrar ramas antiguas por suposición.
- [ ] Integrar mediante Squash and merge y solo con checks verdes del commit exacto.

## 7. Identidad

- [X] Mailmap preparado y comprobado; configuración local de Carlos con nombre completo y correo UNI verificada.
- [ ] Publicar e integrar mailmap.
- [ ] Confirmar configuración de máquinas y perfiles de Yazid, Franz y Jhostin. Mailmap no realiza esas acciones.
- [ ] Confirmar dueño de @admin-teaching; no atribuir autores de marzo a junio al equipo actual sin evidencia.

## 8. Reglas de negocio

- [X] Inventario con regla, archivo/función, prueba o sin prueba, actualizado con duplicados y evidencia real.
- [ ] Publicar e integrar junto con las correcciones, manteniendo coherencia si cambian reglas o cobertura.

## 9. PR #6 y cierre

- [X] Borrador build/revision-entrega-1/comentario-pr.md actualizado para responder todas las viñetas 1–9 con cambios reales, evidencia y pendientes. No publicado.
- [ ] Recuperar discusiones actuales, responder PR #6 y verificar su integración por squash cuando corresponda.
- [ ] Verificar el borrador contra el PR correcto, completar información del equipo o describir explícitamente su acción pendiente, y publicar solo afirmaciones verificadas.
- [ ] El PR de observaciones contendrá únicamente docs/revision/entrega-1-observaciones.md. Squash and merge, comprobar archivo en main y borrar su rama; no usar Close pull request.
- [ ] Verificar integración y CI de PR de correcciones.
- [ ] Eliminar este seguimiento solo cuando todo esté completo y confirmado.

## Datos solicitados al usuario

Se preguntó por acceso/URL, informe y confirmaciones del equipo. El PDF se encontró de forma independiente; siguen faltando la URL accesible o permisos y las confirmaciones de responsables, revert, identidad heredada y configuraciones personales.

## Cierre del PR de observaciones solicitado

Se publicó la respuesta completa a las secciones 1–9 como carlosfer3: https://github.com/francito69/ComedorUNI-GestionDeColas/pull/25#issuecomment-7080382916 . El usuario vio el texto antes de su publicación y pidió integrar el PR y borrar su rama. La rama del PR se actualizó con main porque los checks antiguos fallaban; su head actual es 295b879c9848932032d60b45bdbd5e195fcc39ef y sigue conteniendo únicamente docs/revision/entrega-1-observaciones.md. Las dos ejecuciones de build y las dos de contenedores terminaron en verde para ese head. PR #25 integrado mediante Squash and merge en 22286ab90e211fe62c1ee02a03801c8bfde7085c; verificado cerrado e integrado, archivo de observaciones presente en main y rama docs/24-observaciones-entrega-1 eliminada. No borrar este seguimiento: las correcciones aún no están publicadas ni hay informe nuevo ni confirmaciones completas del equipo.
Estado definitivo del PR de observaciones: CERRADO POR SQUASH, no por Close pull request. Registro verificable en build/revision-entrega-1/cierre-pr25.json. Las menciones anteriores a PR #25 abierto describen su estado antes de esta operación. Las correcciones técnicas locales y su merge preparado siguen sin commit/publicación; no se modificaron para cerrar el PR documental.

## Publicación de las correcciones

Por solicitud explícita del usuario, se creó el commit de conciliación `fb83c12e55e1b31118794b6804f68f90553cb07e` con el mensaje `fix(entrega-1): conciliar correcciones con docker y resiliencia`. Se publicó `fix/24-raciones-identidades` y se abrió el PR **#33**, hacia main: https://github.com/francito69/ComedorUNI-GestionDeColas/pull/33 . Se verificaron sus 45 archivos, incluidos .mailmap y docs/reglas-de-negocio.md; no contiene build, este seguimiento ni el ejemplo histórico no relacionado. El merge local preparado quedó registrado en ese commit, sin conflictos.

Al abrirlo, build del commit exacto estaba verde y contenedores seguía en ejecución. No se fusionó el PR #33: comprobar todos sus checks y su estado actual antes de integrar por squash. La evidencia local de 84 pruebas corresponde al contenido publicado. Los demás pendientes de informe, equipo y mediciones siguen abiertos; conservar este seguimiento.



PROBANDO EL GITHUB ACTIONS CONFIGURADO
