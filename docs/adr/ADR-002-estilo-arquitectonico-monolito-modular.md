# ADR-002 — Elección del estilo arquitectónico: monolito modular por capas

- Estado: Aceptado
- Fecha: 2026-10-10

## Contexto

Necesitamos definir el estilo arquitectónico para ComedorUNI. El sistema ya existe como un backend en FastAPI que gestiona turnos del comedor universitario mediante colas virtuales, con módulos de autenticación, turnos, configuración, menú, notificaciones (M4), seguimiento (M5), reasignación y un worker de inactividad, todos corriendo como tareas `asyncio` dentro del mismo proceso (`main.py`).

El ejercicio de costo del cambio que realizamos con el caso de la biblioteca nos dio datos concretos: modificar un código con todo en un solo paquete (Versión A) nos tomó **41:50 min**, mientras que modificar un código organizado por capas con reglas de negocio separadas (Versión B) nos tomó **22:36 min** — casi la mitad del tiempo. Además, en la Versión A tuvimos que duplicar la misma validación en `prestar()` y `prestarUrgente()`, mientras que en la Versión B el cambio se hizo una sola vez en `ReglasDePrestamo.java` y aplicó para todos los métodos de préstamo.

El equipo es de 2 personas y el sistema atiende a estudiantes de una universidad — no necesitamos escalar cada módulo por separado ni desplegar microservicios independientes.

## Alternativas consideradas

### 1. Monolito modular por capas (elegida)

Un solo proceso FastAPI con módulos internos separados por responsabilidad (`auth/`, `queues/`, `notifications/`, `tracking/`, `config/`, `menu/`, `reassignment/`), cada uno con su `router.py`, `service.py` y acceso a datos. Los workers y consumers corren dentro del mismo proceso como tareas asíncronas.

### 2. Microservicios

Cada módulo se despliega como un servicio independiente con su propio contenedor Docker, su propia base de datos (o schema) y comunicación entre servicios por HTTP o mensajería.

**Descartada porque:** somos 2 personas. Mantener 7-8 servicios con su propio Dockerfile, su propio despliegue, logs distribuidos, red interna y trazabilidad es una complejidad operativa que no se justifica para el volumen de ComedorUNI. El escenario 4 (WebSockets a escala) se resuelve con Redis Pub/Sub sin necesidad de separar procesos.

### 3. Monolito sin separación (paquete plano)

Todo en un solo paquete sin separación por módulos ni capas. Es lo que era la Versión A del ejercicio de costo del cambio.

**Descartada porque:** el ejercicio nos demostró con números que cuesta casi el doble de tiempo hacer un cambio. Tuvimos que rastrear la lógica en `Prestamo`, `PrestamoService` y `BaseDeDatos`, y luego duplicar validaciones en `prestar()` y `prestarUrgente()`. En un sistema real como ComedorUNI, con 8 módulos, ese costo se multiplica.

### 4. Arquitectura orientada a eventos (event-driven pura)

Los módulos se comunican exclusivamente por eventos a través de RabbitMQ, sin llamadas directas entre componentes. Cada módulo reacciona a eventos publicados por otros.

**Descartada porque:** la asignación de turnos (escenario 1, prioridad máxima) necesita respuesta síncrona inmediata — el estudiante manda su solicitud y espera saber si le tocó turno o no. Forzar eso por eventos haría imposible garantizar la atomicidad de la asignación y complicaría el manejo de errores para el usuario.

## Decisión

Adoptamos el **monolito modular por capas**. Cada dominio del sistema vive en su propio módulo dentro de `src/modules/`, con separación clara de responsabilidades (router para HTTP, service para lógica de negocio, acceso a datos). Los workers de fondo y consumers de RabbitMQ corren como tareas `asyncio.create_task()` dentro del mismo proceso FastAPI.

## Consecuencias

### Positivas

- un cambio en las reglas de negocio de turnos se hace en un solo lugar (`queues/service.py`) sin tener que buscar y duplicar en otros módulos, tal como vimos en la Versión B del costo del cambio
- el despliegue es un solo contenedor Docker, lo cual es manejable para un equipo de 2 personas
- los módulos comparten la misma base de datos PostgreSQL con transacciones locales, lo que simplifica la atomicidad del escenario 1 (asignación de cupos)
- si en el futuro necesitamos extraer un módulo como servicio independiente (por ejemplo, notificaciones), la separación por carpetas hace que el corte sea más limpio

### Negativas

- si un módulo tiene un bug que revienta el proceso, se cae todo (workers, API, consumers) — no hay aislamiento de fallos entre módulos
- todos los módulos comparten las mismas dependencias y el mismo ciclo de despliegue: un cambio en `notifications/` obliga a redesplegar también `queues/`, aunque no se haya tocado
- la tentación de que un módulo llame directamente al `service.py` de otro módulo es alta, y si no se controla, se vuelve un monolito acoplado por dentro
