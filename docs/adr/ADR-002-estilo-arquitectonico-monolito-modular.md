# ADR-002 Elección del estilo arquitectónico, monolito modular por capas

Estado aceptado, 10 de octubre de 2026.

## Contexto

Teníamos que decidir qué estilo de arquitectura seguir en ComedorUNI. El backend ya existe, es una app en FastAPI que reparte turnos del comedor con colas virtuales. Tiene varios módulos (autenticación, turnos, configuración, menú, notificaciones, seguimiento y reasignación) y un worker que revisa inactividad. Todo corre en un mismo proceso, levantado desde `main.py`.

Para decidir nos sirvió mucho el ejercicio del costo del cambio con el caso de la biblioteca. Hacer el mismo cambio en la Versión A, con todo en un solo paquete, nos tomó **41 min 50 s**. En la Versión B, separada por capas, nos tomó **22 min 36 s**, casi la mitad. Y no fue solo el tiempo. En la A tuvimos que copiar la misma validación en `prestar()` y en `prestarUrgente()`, en cambio en la B la pusimos una sola vez en `ReglasDePrestamo.java` y ya funcionaba para todos los préstamos.

Somos 4 en el equipo y el sistema lo usan estudiantes de una sola universidad. No necesitamos escalar cada módulo por su lado ni desplegarlos por separado.

## Alternativas consideradas

### 1. Monolito modular por capas (la elegida)

Un solo proceso FastAPI, pero ordenado por dentro. Cada módulo (`auth/`, `queues/`, `notifications/`, `tracking/`, `config/`, `menu/`, `reassignment/`) tiene su `router.py` para las rutas, su `service.py` para la lógica y su acceso a datos. Los workers y los consumers de RabbitMQ corren como tareas en segundo plano dentro del mismo proceso.

### 2. Microservicios

Cada módulo sería un servicio aparte, con su propio contenedor, su propia base de datos y comunicación por HTTP o mensajes.

Lo descartamos por el trabajo que da mantenerlo. Serían 7 u 8 servicios, cada uno con su Dockerfile, su despliegue y sus logs, y para encontrar un error habría que seguirlo de servicio en servicio. Somos 4 personas que además llevamos otros cursos, y el volumen del comedor no lo justifica. Lo que más nos preocupaba escalar eran los WebSockets (escenario 4), y eso se resuelve con Redis Pub/Sub sin partir el sistema.

### 3. Todo en un solo paquete, sin separar

Es básicamente la Versión A del ejercicio. Ya vimos que cualquier cambio cuesta casi el doble y que se terminan duplicando reglas. Con 8 módulos sería peor.

### 4. Todo por eventos

Que los módulos solo se hablen mandando eventos por RabbitMQ, sin llamarse directamente.

El problema es pedir un turno. El estudiante toca el botón y espera saber en ese momento si alcanzó o no. Si eso pasara por eventos, la respuesta llegaría después y sería mucho más difícil asegurar que no se repartan más raciones de las que hay (ver ADR-003). Los eventos sí los usamos donde encajan, en notificaciones y seguimiento.

## Decisión

Usamos un **monolito modular por capas**. Cada parte del sistema vive en su carpeta dentro de `src/modules/`. El router solo recibe la petición, el service tiene las reglas y el acceso a datos va aparte. Los workers y consumers se lanzan con `asyncio.create_task()` dentro del mismo proceso.

## Consecuencias

### Lo que ganamos

Las reglas de turnos están en un solo sitio, si cambian no hay que andar buscando en todo el código como nos pasó en la Versión A.

Es un solo contenedor, así que desplegar es fácil.

Al compartir la misma base de datos podemos usar transacciones de PostgreSQL para que no se repartan raciones de más (ADR-003).

### Lo que perdemos o tenemos que cuidar

Si un worker revienta se puede caer todo, API incluida.

Cualquier cambio, aunque sea en notificaciones, obliga a redesplegar todo el backend, por ahora no nos afecta porque no desplegamos seguido.

Los módulos se pueden ir mezclando sin darnos cuenta, y de hecho ya pasa, `queues/router.py` llama directo a `reassignment.service`, `config/router.py` a `menu.service` y la validación de raciones quedó en el router cuando debería estar en `queues/service.py`.

No es grave todavía pero hay que cortarlo antes de que crezca, la idea es que la lógica vaya siempre en el `service.py` y revisarlo en los PR.

Si algún día hay que separar un módulo en su propio servicio no va a ser tan simple como mover la carpeta, justamente por esas llamadas entre módulos.

## Revisión del 12 de diciembre de 2026: alcance de puertos y adaptadores

La revisión de la Entrega 1 pidió extender puertos y adaptadores «al resto del sistema». Decidimos no hacerlo en todos los módulos y dejar escrito hasta dónde llega.

**Con dominio, puerto y adaptadores** (import-linter impide que el dominio importe framework, `shared` o infraestructura):

- La reserva de turnos en Colas: `AsignarTurno` en `domain/casos_uso.py`, el puerto `RepositorioTurnos` y sus adaptadores de PostgreSQL y memoria (ADR-003).
- La consulta contractual del menú en Oferta: `ConsultarMenu`, su puerto y los adaptadores HTTP, PostgreSQL y de seguridad (contrato OpenAPI v1.1.0).

Son las dos reglas donde un error cuesta caro: raciones sobrevendidas y un contrato que consume otro equipo.

**Sin puertos, por decisión:**

- Identidad, Avisos y Seguimiento. Casi todo su código es transporte: scraping del portal, biometría con una librería externa, envío de push y guardar historial. No hay una regla propia que proteger; un puerto agregaría una capa sin reducir el costo de un cambio.
- La configuración de horarios y raciones en Oferta: es un CRUD del administrador con validación de horas (`_validate_horas`), sin concurrencia ni consumidores externos.

**Pendiente, registrado como deuda:** el llamado por grupos (`reasignacion.py`), la confirmación y el vencimiento de 3 minutos siguen en `colas/service.py` como scripts de transacción, junto al dominio. Es el ítem 6 del [backlog de deuda](../deuda.md), con prioridad baja frente a los ítems 1 a 5. El patrón para pagarlo ya existe: un caso de uso nuevo que use `RepositorioTurnos`, con pruebas de caracterización antes, como en el Lab 14.

La regla para el código nuevo: si una regla de negocio necesita consistencia o la consume otro equipo, va en el dominio detrás de un puerto; si es transporte o CRUD, se queda en el `service.py` del módulo.
