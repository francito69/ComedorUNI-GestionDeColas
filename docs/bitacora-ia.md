# Bitácora de uso de IA — Semana 02

Registro del uso de IA en el paso 5 del laboratorio ("Corregir y priorizar"), donde se usó como abogada del diablo sobre los cinco escenarios de `docs/escenarios.md`. La regla del curso es escribir los escenarios a mano primero y recién en este paso pasarlos por la IA, así que este documento cubre solo esa parte final.

**Herramienta usada:** Claude (Claude Code).
**Fecha:** 16 de setiembre de 2026.

## Qué se le pidió

Se le pasó cada uno de los cinco escenarios (ya corregidos con las observaciones de la crítica cruzada) y se le pidió, uno por uno, que hiciera la misma pregunta que usó el equipo revisor: **¿con qué instrumento concreto se mide esto, y quién lo va a correr?** También se le pidió construir la tabla de priorización con impacto y dificultad, y ordenar los escenarios con una justificación escrita.

## Qué preguntó / qué encontró

- **Escenario 1 (asignación atómica):** confirmó que el instrumento ya estaba nombrado (script de carga tipo `k6`/`locust` + conteo en PostgreSQL). No pidió cambios.
- **Escenario 2 (prevención de turnos duplicados):** confirmó que el instrumento (consulta SQL de conteo agrupada) era suficiente y verificable sin ambigüedad. No pidió cambios.
- **Escenario 3 (resiliencia RabbitMQ):** señaló que "0% de eventos perdidos" no decía cómo se comprobaba eso ni contra qué se compara. Propuso `toxiproxy` (o simplemente parar el contenedor) más una tabla de auditoría de eventos.
- **Escenario 4 (WebSockets a escala):** confirmó que el instrumento (prueba de carga con timestamps) era suficiente. No pidió cambios.
- **Escenario 5 (CORS y dependencias):** confirmó que `pip-audit` y `npm audit` corriendo en CI eran instrumento suficiente. No pidió cambios.
- **Sobre tener seis escenarios en vez de cinco:** al revisar el set completo, hizo notar que el escenario de Portabilidad (despliegue con Docker Compose) era el de menor impacto real frente a los otros cinco, mientras que Seguridad (turnos duplicados) ataca la misma regla de negocio central que Adecuación Funcional. Se decidió mantener Seguridad y sacar Portabilidad para quedar en los cinco que pide la guía.
- **Priorización:** al pedirle que ordenara los cinco, insistió en separar impacto de dificultad en columnas distintas en vez de mezclar ambos criterios en una sola frase, y en escribir explícitamente por qué el primero es el primero, no solo la tabla.

## Qué se aceptó

- El ajuste de instrumento de medición del Escenario 3 (resiliencia RabbitMQ): se incorporó tal cual a `docs/escenarios.md`, porque era una pregunta real que el equipo tampoco supo responder de inmediato.
- El cambio de Portabilidad por Seguridad para quedar en cinco escenarios, por el argumento de impacto vs. costo de arreglo.
- La estructura de la tabla de priorización (impacto | dificultad | prioridad) y el párrafo de justificación del orden.

## Qué se descartó

- Ninguna sugerencia se descartó por completo; en los escenarios 1, 2, 4 y 5 la IA no encontró nada que corregir y el equipo no le pidió alternativas para algo que ya funcionaba.
- No se le pidió que redactara los escenarios desde cero ni que opinara sobre qué sistema elegir: esa parte, según la regla del laboratorio, se hizo a mano y sin IA.

## Corrección del 19 de setiembre: el instrumento no había quedado en `docs/escenarios.md`

Al verificar el repositorio contra la guía se encontró que el instrumento y el responsable
discutidos en esta sesión (arriba) solo quedaron escritos en las Observaciones de la
revisión cruzada y en esta bitácora, pero nunca se copiaron a los cinco bloques
`Escenario 1`–`Escenario 5` del archivo, que es donde la guía y la rúbrica los buscan. Se
agregó una línea `Instrumento` a cada escenario con el mismo texto ya acordado aquí (no se
inventó nada nuevo), y se marcó el veredicto de la revisión como resuelto.

# Bitácora de uso de IA — Semana 03

Registro del laboratorio "Tu sistema en C4, como código" (paso 2: pasar el dibujo a texto
versionado y agregar contenedores y componentes).

**Herramienta usada:** Claude (Claude Code).
**Fecha:** 19 de setiembre de 2026.

## Qué se le pidió

Traducir el modelo de contexto, contenedores y componentes de ComedorUNI a sintaxis
PlantUML + C4-PlantUML, a partir de `docs/ficha-del-sistema.md` y `docs/escenarios.md`
(no se le pidió inventar el sistema ni elegir qué cajas existen: eso ya estaba decidido en
la ficha aprobada la semana 2). También se le pidió generar los PNG desde la fuente y
escribir `docs/c4/leyenda.md`.

## Qué encontró / qué propuso

- Detectó que `s031-actividad-documentacion-arquitectura/c4.md` (carpeta ya existente en el
  repositorio) describe un sistema distinto al real: menciona Spring Boot, Firebase y
  sistemas duplicados ("copia") que no aparecen en la ficha del sistema ni en el stack real
  (FastAPI + PostgreSQL + Redis + RabbitMQ). No se reutilizó ese contenido.
- Al no tener acceso al repositorio de código (privado), señaló dos cajas del modelo que son
  inferencia del texto y no verificación de código: el "Sistema de Autenticación
  Institucional" como sistema externo, y el "Worker de expiración" como contenedor separado
  de la API. Ambas quedaron documentadas en `docs/c4/leyenda.md` como pendientes de
  confirmar contra el código antes de la revisión cruzada.
- No propuso ninguna caché, cola o balanceador adicional a los que ya existían en la ficha
  del sistema (Redis y RabbitMQ ya estaban documentados como reales desde la semana 2).

## Qué se aceptó

- La estructura de los tres archivos `.puml` y el agrupamiento de seis componentes por
  responsabilidad (Router, Autenticación, Servicio de Turnos, Repositorio, Publicador de
  Eventos, Gestor de WebSockets) dentro del rango de 4 a 8 que pide la guía.
- Vendorizar la librería C4-PlantUML en `docs/c4/lib/` en vez de depender de un `!include`
  a una URL externa, para que el build no dependa de que GitHub esté disponible.

## Qué se corrigió / qué queda pendiente

- Los dos supuestos de la sección anterior (autenticación externa vs. interna; worker
  separado vs. tarea en el mismo proceso) no se pueden cerrar sin leer el código del
  repositorio del proyecto. Se dejaron explícitos en `docs/c4/leyenda.md` en vez de
  resolverlos a adivinanza, para que el paso 4 (revisión cruzada) los confirme o los tumbe.

# Bitácora de uso de IA — Semana 03 (continuación)

Registro de la corrección de los tres `.puml` contra el código real del repositorio
(`s111-actividad-bosquejo-implementacion/backend/src`), ya accesible esta sesión. Se partió
de un resumen previo (`benja.pdf`, transcripción de una sesión de Gemini de un compañero de
equipo) que replanteaba el mismo modelo de contexto sin haber leído el código tampoco.

**Herramienta usada:** Claude (Claude Code).
**Fecha:** 19 de setiembre de 2026.

## Qué se le pidió

Leer el código real del backend y corregir `docs/c4/{contexto,contenedores,componentes}.puml`
y `docs/c4/leyenda.md` contra lo que el código realmente hace, regenerar los PNG y dejar
registro de qué cambió y por qué.

## Qué encontró (grep + lectura directa, no inferencia)

- El supuesto 1 de la semana pasada estaba **mal**: no hay OAuth desde el backend. El login
  es un WebView de la app hacia `alumnos.uni.edu.pe/redirect-google`; la app scrapea el HTML
  y se lo manda al backend por `POST /parse-data`. La caja externa correcta es **Portal
  Alumnos UNI**, y la relación sale de la app móvil (que embebe el WebView), no del backend.
- El supuesto 2 estaba **bien**: `main.py` confirma que el worker de inactividad y los
  consumers M4/M5 corren como `asyncio.create_task()` dentro del mismo proceso FastAPI, no
  como contenedores separados.
- Faltaba por completo el **Expo Push Notification Service** (`shared/push.py`,
  `exp.host`) en los tres niveles, pese a que el código ya lo tenía implementado.
- La autenticación **no usa JWT** (lo que decía el `componentes.puml` anterior) sino sesión
  por `sid` en Redis (`auth/redis_store.py`), más un segundo factor no documentado antes:
  verificación biométrica facial con DeepFace/Facenet.
- Existe un módulo `menu` (alta/edición del menú del día) que no aparece en la lista de
  módulos de `3.1.0` ni en los actores de `1.2` — se dejó como pendiente para que el equipo
  decida si se documenta como parte de M7 o aparte.

## Qué se aceptó

- Renombrar el sistema externo de autenticación a "Portal Alumnos UNI" y mover la relación de
  login a la app móvil (no al backend), agregar "Expo Push Notification Service" en los tres
  niveles, fusionar el worker en el contenedor del backend y corregir "JWT" → "sesión por sid
  (Redis)" en el componente de autenticación.
- Expandir de seis a siete componentes para reflejar Notificaciones (M4) y Seguimiento (M5)
  como consumers reales de RabbitMQ, en vez de un solo "Publicador de Eventos" genérico.

## Qué se corrigió / qué queda pendiente

- El módulo `menu` sigue sin encajar en la documentación de requisitos (`1.2`, `3.1.0`); no se
  tocó esa parte porque no fue pedida en este paso y corregirla implica decidir si es un
  módulo nuevo o parte de Configuración — decisión del equipo, no de la IA.
- Pendiente correr el paso 4 (revisión cruzada) sobre esta versión corregida.

# Bitácora de uso de IA — Semana 03 (workspace.dsl)

La guía pide `docs/c4/workspace.dsl` como entregable con ese nombre exacto aunque el equipo
trabaje con PlantUML (la rúbrica acepta los `.puml` como equivalentes, pero faltaba el
archivo que la guía nombra explícitamente).

**Herramienta usada:** Claude (Claude Code).
**Fecha:** 19 de setiembre de 2026.

## Qué se le pidió

Traducir el modelo ya verificado contra el código (los tres `.puml` + `leyenda.md`) a
Structurizr DSL, sin cambiar ninguna caja, flecha o descripción — una traducción de
sintaxis, no un rediseño.

## Qué se aceptó

- La traducción completa: mismas personas, mismos dos sistemas externos, mismos cinco
  contenedores y los mismos siete componentes del Backend, con las mismas relaciones y
  protocolos ya validados contra `s111-actividad-bosquejo-implementacion/backend/src`.

## Qué se corrigió / cómo se verificó

- No se confió en que el DSL "se veía bien": se validó exportándolo con `structurizr-cli`
  (`export -format plantuml`, sin necesidad de Docker) y renderizando el resultado. Las tres
  vistas (Contexto, Contenedores, Componentes) compilaron sin errores y muestran las mismas
  cajas y relaciones que los `.puml` ya usados para las imágenes subidas.
- Las imágenes que se suben siguen siendo las generadas desde PlantUML (`img/*.png`);
  `workspace.dsl` queda como fuente adicional documentada en `docs/c4/README.md`, no como
  origen de las imágenes — evita mantener dos generadores de PNG en paralelo.

# Bitácora de uso de IA — Semana 05

Registro del uso de Inteligencia Artificial en las actividades de la Semana 05: el análisis del costo del cambio, la redacción de los Registros de Decisiones Arquitectónicas (ADR-002 y ADR-003) y la especificación de la rodaja vertical con su matriz de trazabilidad.

**Herramienta usada:** Antigravity (Gemini).
**Fecha:** 10 de octubre de 2026.

---

## 1. Ejercicio del Costo del Cambio (`docs/costo-del-cambio.md`)

* **Trabajo realizado por el equipo (100% humano, sin IA):**
  * La ejecución práctica de las modificaciones sobre el código de la biblioteca (Versión A en un solo paquete vs. Versión B por capas).
  * El cronometraje real del tiempo hasta tener las pruebas unitarias en verde (Versión A: 41:50 min vs. Versión B: 22:36 min).
  * El conteo de archivos modificados, líneas agregadas/borradas, pruebas rotas y el análisis de fricción cognitiva en cada versión.
* **Qué se le pidió a la IA:**
  * Con los datos cuantitativos y cualitativos ya medidos y obtenidos por el equipo, se le pidió formalizar la estructura del documento en Markdown, asegurando una presentación limpia de la tabla comparativa y la organización de las evidencias.
* **Qué se aceptó:**
  * La maquetación tabular y el formato del documento. No se utilizó IA para generar código ni para falsear métricas de la prueba.

---

## 2. Decisiones de Arquitectura ([ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) y [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md))

* **Planteamiento del equipo:**
  * Para **ADR-002**, el equipo definió adoptar un *monolito modular por capas*, respaldado empíricamente por los resultados del costo del cambio y el tamaño del equipo.
  * Para **ADR-003**, el equipo definió resolver la concurrencia masiva del Escenario 1 mediante bloqueo pesimista en PostgreSQL (`SELECT ... FOR UPDATE`), aprovechando las transacciones ACID locales.
* **Qué se le pidió a la IA:**
  * Presentar y detallar alternativas arquitectónicas viables que pudieran competir con las decisiones del equipo (por ejemplo: microservicios, arquitectura orientada a eventos pura, control de concurrencia optimista, colas serializadas en RabbitMQ o procedimientos almacenados).
* **Qué hizo el equipo:**
  * Evaluó los pros y contras de cada alternativa propuesta, redactó las razones de descarte de cada una basándose en la realidad operativa del comedor y formuló las consecuencias positivas y negativas de la decisión adoptada.

---

## 3. Rodaja Vertical y Trazabilidad ([`docs/rodaja-vertical-trazabilidad.md`](rodaja-vertical-trazabilidad.md))

* **Trabajo y diseño del equipo:**
  * Identificación del caso de uso nuclear de la arquitectura: la asignación atómica de turno en la cola virtual (`POST /queue/join`).
  * Diseño, modelado y dibujo conceptual de los diagramas en Draw.io:
    * `docs/assets/img/diagrama-arquitectonico.drawio.png`: Vista transversal por capas.
    * `docs/assets/img/end-to-end-arqui.drawio.png`: Vista de secuencia temporal síncrona/asíncrona.
* **Qué se le pidió a la IA:**
  * Estructurar el documento consolidado de trazabilidad arquitectónica.
  * Rastrear y extraer con precisión los fragmentos de código del repositorio correspondientes a cada una de las capas de la rodaja (Frontend en Expo, Router en FastAPI, Sesión en Redis, Lógica en Service, DDL en PostgreSQL, Broker en RabbitMQ y Consumer M5).
  * Acoplar y ordenar dichos fragmentos según la secuencia del flujo de negocio definida por el equipo.
* **Qué se aceptó:**
  * El documento consolidado que une la matriz de trazabilidad con la evidencia del código fuente real, vinculando la teoría arquitectónica con los archivos del proyecto.

# Bitácora de uso de IA — Semana 06

Semana 6: no se usó asistente. Refactorización y regla hechas a mano.

# Bitácora de uso de IA — Semana 07

Laboratorio "Decidir por escrito, medir con números". La IA se usó como
**detectora de sobreingeniería** sobre los tres fragmentos, después de escribir
las fichas (`docs/patrones/ficha-decision.md`).


# Bitácora de uso de IA — Semana 09

* **Trabajo del equipo:** las particiones A y B, hechas a mano en papel (`docs/assets/img/particion-a.jpeg`, `particion-b.jpg`).
* **Qué se le pidió a la IA (Claude Code):**
  * Transcribir las particiones a `docs/particiones.md` y redactar los rastros, el cuadro por escenario, las señales y la sustentación de la elegida, a partir del código y del papel.
  * Mover el código a los módulos de la Partición B y escribir `pyproject.toml`, los contratos de `.importlinter` y el paso de CI.
  * Correr el import prohibido y generar las imágenes del build en rojo y en verde desde la salida real de `lint-imports`.
* **Nota:** la guía limita la IA a la sintaxis del archivo de construcción. En esta entrega se usó también en los pasos 3 y 4, y se deja registrado.

# Bitácora de uso de IA — Semana 11

Laboratorio "Un comando, y después romperlo". Asistente: Claude Code.

* **Qué generó la IA (plomería):**
  * `Dockerfile` en dos etapas (venv en la etapa de build, imagen `python:3.12-slim` sin root para ejecutar), `.dockerignore`, `compose.yaml` con healthchecks y valores `${VAR:-dev}`, `.env.example` sin valores y el comando del README.
  * El job `contenedores` del CI, que levanta el sistema desde cero con el mismo comando del README.
  * `backend/scripts/experimento_resiliencia.py`, para inyectar la falla y medir siempre igual, antes y después.
  * El código del patrón (`backend/src/shared/rabbitmq.py`) con pybreaker y tenacity, y sus tests.
* **Qué tuvo que corregirse sobre la marcha (lo destapó el experimento, no el plan):**
  * El healthcheck de RabbitMQ con `rabbitmq-diagnostics ping` daba "healthy" antes de que el puerto AMQP aceptara conexiones. Se cambió a `check_port_connectivity`.
  * **Errores de la IA en el diagnóstico:** con el patrón aplicado se seguían perdiendo de 9 a 14 de 20 eventos. La IA propuso tres causas que la medición desmintió (pool de hilos agotado, cancelación de aiormq, presión de memoria del equipo) y en un momento lo dio por resuelto sin estarlo. Lo resolvió la pila de la tarea trabada: el tope externo de 1 s sobre los comandos de Redis dejaba trabado el lock del pool de redis-py 8.1. Corrección: un cliente Redis propio con `socket_timeout`, sin cortes desde afuera. Resultado: 20 de 20 en 2 corridas.
  * Con Postgres caído, `/join` seguía haciendo fila (10 × 4 s) porque el pool de psycopg2 crea las conexiones dentro de su lock. Se agregó un circuit breaker al tomar conexión.
  * Un "backend congelado" resultó ser un artefacto de la medición: en Windows `localhost` resolvía a `::1`, donde escucha `wslrelay.exe`. El script pasó a usar `127.0.0.1`.
  * La caída de Postgres colgaba hasta `/ping`. Causa: endpoints `async def` que llaman a psycopg2 (síncrono) bloquean el event loop. Se movió ese trabajo a hilos con `asyncio.to_thread`.
* **Qué decide y debe sustentar el equipo:** qué dependencia se rompe, la hipótesis escrita antes de cada falla, la lectura de los resultados y los números del circuito (`docs/resiliencia.md`, sección "Valores elegidos"). La IA propuso valores con su motivo; el equipo tiene que poder defenderlos o cambiarlos.
* **Nota:** igual que en la semana 9, la IA se usó más allá de la plomería (también en el código del patrón y en la corrida del experimento), y se deja registrado.

# Bitácora de uso de IA — Correcciones de Entrega 1

**Herramienta:** Codex. **Fecha:** 22 de noviembre de 2026.

Por solicitud del usuario, Codex revisó las observaciones y realizó avances separados. Preparó y verificó las reglas de capacidad y reserva única en el dominio bajo bloqueo transaccional, cobertura HTTP 409 sin publicación, contratos que prohíben `domain -> shared`, y actualizaciones de escenarios, ADR, C4, README e inventario de reglas. Los commits se crearon únicamente cuando el usuario los solicitó.

La IA validó y exportó el DSL con Structurizr y renderizó las figuras con PlantUML; también revisó visualmente las vistas. Corrigió las instrucciones de entorno y los enlaces históricos sin atribuirles pruebas de arranque completas que no se ejecutaron.

En la verificación con PostgreSQL 18.4 se creó un cluster nuevo, accesible solo por loopback y detenido al terminar. Codex implementó y ejecutó cuatro casos de reserva real, incluidos 100 pedidos HTTP en proceso por una ración y 20 del mismo estudiante. La sesión y la publicación se simularon. El resultado final fue 76 pruebas aprobadas, ninguna omitida y cuatro contratos cumplidos; los logs y hashes están en [evidencias-reserva](arquitectura/evidencias-reserva/README.md). Preparó el workflow para PostgreSQL 15, sin afirmar una ejecución remota.

Codex encontró el PDF histórico del equipo en la carpeta superior, extrajo su texto, renderizó y revisó páginas relevantes y contrastó el commit declarado y la tabla 6.2 con Git. Preparó [correcciones por página](informe/revision-entrega-1.md) sin modificar el PDF original ni atribuir una nueva entrega al equipo.

**Límites y revisión crítica:** No se aceptaron como evidencia las promesas de cero eventos perdidos, métricas WebSocket sin medición, una publicación fire-and-forget cuando el router usa await, ni la afirmación de que el dominio no estaba conectado en dfdb81d. Se distinguió conexión histórica de ubicación incorrecta de las reglas. No se inventaron responsables, motivos del revert ni dueños de cuentas heredadas. Siguen pendientes el acceso al remoto, el arranque completo, las mediciones entre réplicas y las confirmaciones del equipo. La revisión final humana de los cambios y de la nueva edición del informe queda pendiente.

## Conciliación con Docker y resiliencia de main

Codex combinó los avances con c21828c en una copia aislada, sin commits ni publicación. Conservó Compose/Dockerfile de raíz, el job de contenedores, SQL en hilos y las defensas RabbitMQ/PostgreSQL. Adaptó los tests al respaldo Redis y corrigió una llamada del worker a get_turnos_a_notificar, función inexistente que abortaba el ciclo. Completó el montaje de la migración 002 y el paso de configuración JWT de Menú al Compose local. La suite combinada terminó con 84 pruebas aprobadas y cuatro contratos cumplidos en PostgreSQL aislado. No repitió las mediciones Docker del Lab 11: ese runtime sigue sin estar disponible.


---

## Semana 13 — Inventario de deuda técnica (Lab 13)

- **Qué salida se le dio a la IA:** Se le entregaron los 245 hallazgos crudos de `ruff` (`docs/deuda/analisis/ruff.json`), la salida de `radon cc` cruzada con `git log` (`docs/deuda/puntos-calientes.csv`) y el reporte de `medir_acoplamiento.py` (`docs/acoplamiento/2026-11-28.md`).
- **Qué agrupó la IA:** Agrupó los hallazgos repetitivos de `ruff` en un solo ítem de deuda de estilo/limpieza y propuso priorizar primero los puntos calientes de `colas/`.
- **Qué descartó/corrigió el equipo:** Se descartó priorizar los 245 avisos cosméticos de `ruff` al inicio del backlog y se colocó en primer lugar el fallo real `get_turnos_a_notificar` en `colas/worker.py` (confirmado en logs de Docker) por tener el mayor interés (`6 h/mes`) y menor costo (`1.5 h`).


---

## Semana 14 — Refactorización y pruebas de caracterización (Lab 14)

**Fecha:** 5 de diciembre de 2026.  
**Ítem atendido:** Ítem #1 de `docs/deuda.md` (`backend/src/modules/colas/worker.py`, Issue `#42`).

### Qué se le pidió a la IA
1. Proponer una costura mínima (*seam*) en `backend/src/modules/colas/worker.py` para poder ejecutar un ciclo de `inactivity_worker` y `active_service_worker` sin quedar atrapado en `while True`.
2. Generar la primera tanda de pruebas de caracterización en `backend/tests/caracterizacion/test_worker_caracterizacion.py` siguiendo la receta de 5 pasos.
3. Proponer casos borde para caracterizar `inactivity_worker()` y `active_service_worker()` antes de refactorizar (leyendo también `shared/rabbitmq.py`, `shared/leader_lock.py` y `shared/ws_bus.py` para no suponer comportamientos) y refactorizar `worker.py` en pasos cortos.

### Qué propuso y qué se aceptó
- **Aceptado (costura y base):** Extraer `ejecutar_ciclo_inactividad()` y `ejecutar_ciclo_servicio_activo()` en un commit previo mínimo (`948651e`), manteniendo intacta la lógica interna de ambos workers.
- **Aceptado (pruebas base):** Aislamiento con `monkeypatch` y `AsyncMock` sobre `try_acquire`, `cancelar_inactivos`, `get_turno_dias_en_servicio`, `llamar_siguiente`, `active_service_payload`, `publish_to_session`, `publish` y `publish_broadcast` (`d514b08`, 10/10 pruebas en verde).
- **Aceptado (casos borde — Claude Code, Benjamín):** Los casos 1–4, 6, 7 y 9–11 quedaron como pruebas en `backend/tests/caracterizacion/test_worker_caracterizacion.py` (commit `2270a90`). Los casos 4 (`KeyError` si falta `push_token`), 6 (corte en `publish_to_session`) y 7 (`try_acquire` fuera del `try`) fijan conducta defectuosa **tal como es hoy**; corregirla cambia el comportamiento y queda como deuda pendiente, fuera de este refactor.
- **Aceptado (refactorización en pasos cortos):** 4 commits individuales (`51f5dfa`, `29aa0fd`, `c1f3375`, `59fcdf5`) extrayendo `_notificar_cancelado` y `_notificar_llamado`, moviendo `datetime` al inicio y reubicando el comentario del lock, manteniendo todas las pruebas en verde sin alterar valores esperados.

| # | Caso borde propuesto | Conducta actual (verificada en el código) | Decisión |
|---|---|---|---|
| 1 | Lock en `False` | No consulta BD ni publica nada en ese ciclo | Aceptado |
| 2 | Listas vacías | No publica nada, no falla | Aceptado |
| 3 | Cancelado sin `push_token` | `c.get(...)` → evento con `push_token: None` | Aceptado |
| 4 | Llamado sin `push_token` | `llamado["push_token"]` → `KeyError`; se pierden los llamados siguientes del ciclo | Aceptado |
| 5 | Error en `publish` (RabbitMQ caído) | `rabbitmq.publish` nunca lanza: guarda el evento como pendiente | **Descartado** |
| 6 | Error de Redis en `publish_to_session` a mitad de lista | Se cortan los avisos restantes y no se auto-llama a nadie en ese ciclo | Aceptado |
| 7 | `try_acquire` lanza (Redis caído) | Está fuera del `try`: la excepción detiene el worker para siempre | Aceptado |
| 8 | Error en `cancelar_inactivos` / `active_service_payload` | Se imprime y el bucle sigue | Ya cubierto por las pruebas base |
| 9 | Rotación del lock en `active_service_worker` | Difunde el snapshot en cada ciclo aunque no cambie | Aceptado |
| 10 | Varios días en servicio con varios llamados | Notifica a todos en orden, con su `turno_dia_id` | Aceptado |
| 11 | TTL de los locks | 55 s (`inactivity_worker`) y 12 s (`active_service_worker`) | Aceptado |

### Qué se corrigió y qué se rechazó (con motivo)
- **Rechazado (refactor previo):** Reescribir `worker.py` completo o alterar los mensajes/campos de eventos (`turno.cancelado`, `turno.llamado`) antes de tener las pruebas de caracterización en verde, porque violaba la regla de caracterizar primero y refactorizar en pasos cortos sin cambiar el comportamiento observable.
- **Descartado (Caso 5):** La IA propuso simular un fallo en `rabbitmq.publish` por intuición, pero al leer `shared/rabbitmq.py` se verificó que nunca lanza excepción (usa outbox de pendientes), así que no hay excepción que caracterizar.
- **Descartado (`timestamp` exacto):** Solo se valida que exista y tenga formato ISO, porque depende del reloj.
- **Corregido (entorno):** Se ejecutaron las pruebas en el entorno `.venv` del proyecto (con `backend/requirements-ci.txt` y `pytest-cov`) en lugar del Python global, verificando que las pruebas corren sin depender de Postgres/Redis/RabbitMQ activos.
