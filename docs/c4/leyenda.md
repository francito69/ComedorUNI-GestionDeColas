# Leyenda — Modelo C4 de ComedorUNI

Revisión: 12 de diciembre de 2026 (versión 2: textos acortados y verificados contra el código, notación C4 estándar). La fuente de las vistas actuales es [workspace.dsl](workspace.dsl). Las rutas indicadas en las tecnologías son relativas a `backend/src`.

## Vistas actuales

- **Contexto:** [Contexto.png](img/Contexto.png). ComedorUNI, Estudiante, Administrador del comedor, Portal Alumnos UNI y Expo Push. Portal Alumnos UNI es la fuente del login institucional y del HTML que extrae la aplicación móvil mediante WebView; no se modela una llamada OAuth del backend al portal.
- **Contenedores:** [Contenedores.png](img/Contenedores.png). Aplicación móvil, Backend (API y tareas asíncronas), PostgreSQL, Redis y RabbitMQ. Los workers y consumidores se inician en el mismo proceso del backend mediante el `lifespan` de `main.py`. No representan despliegues independientes.
- **Componentes:** [Componentes.png](img/Componentes.png). Abre el backend para mostrar identidad, Colas, Oferta, Avisos, Seguimiento y el bus WebSocket. El detalle de [Reserva](img/Reserva.png) muestra el caso de uso, el puerto y los dos adaptadores; el detalle de [Menú](img/Menu.png) muestra la consulta contractual y su evento en memoria. Son tres vistas del mismo contenedor.

Las imágenes con sufijo `-dark` y `-dark-key` se conservan como exportaciones anteriores. No representan la revisión actual. Las leyendas vigentes son `Contexto-key.png`, `Contenedores-key.png`, `Componentes-key.png`, `Reserva-key.png` y `Menu-key.png`. Un archivo `*-key.png` es una leyenda gráfica, no el diagrama principal. No se referencia `Contexto-dark.png`, que no existe.

## Reserva de turnos y dirección de dependencias

`modules/colas/router.py` recibe la solicitud y traduce errores del dominio a HTTP. `service.reservar_turno` compone `AsignarTurno` con `RepositorioTurnosPostgres`.

- **AsignarTurno:** `modules/colas/domain/casos_uso.py`. Valida reserva única y capacidad dentro del bloqueo; calcula el siguiente número histórico.
- **RepositorioTurnos:** `modules/colas/domain/puertos.py`. Puerto abstracto que define bloqueo, búsqueda de turno existente, disponibilidad, numeración y guardado.
- **RepositorioTurnosPostgres:** `modules/colas/infraestructura/adaptador_postgres.py`. Implementa el puerto con `FOR UPDATE`, una conexión y commit o rollback; es el adaptador usado por la reserva real.
- **RepositorioTurnosMemoria:** `modules/colas/infraestructura/adaptador_memoria.py`. Implementa el puerto con `RLock`; se muestra como sustituto de pruebas, sin conexión a PostgreSQL y sin implicar selección en producción.

La flecha del caso de uso apunta al puerto. Las flechas de los adaptadores hacia el puerto indican implementación; el dominio no importa infraestructura ni `shared`. El diagrama conserva el acceso SQL de las otras operaciones del servicio: no presenta todo Colas como una refactorización ya completada. Véanse [ADR-003](../adr/ADR-003-control-concurrencia-asignacion-turnos.md) y [contratos de arquitectura](../arquitectura.md).

## Identidad, Oferta y eventos

- **Identidad:** `modules/identidad` administra sesiones `sid` en Redis para el flujo móvil de Colas y realiza comparación facial en `biometric.py`. La persistencia del estudiante está separada en `estudiante_repo.py`.
- **Configuración y menú existente:** `modules/oferta/config` y `modules/oferta/menu/router.py`, `service.py` mantienen horarios, raciones y operaciones de menú. La app móvil no tiene pantallas de administración: solo consume `GET /menu`; el administrador usa la API `/config` directamente.
- **API contractual de Menú:** `modules/oferta/menu/adaptadores/http.py` expone `/v1/menu`, valida JWT y limita solicitudes mediante Redis. Usa `ConsultarMenu`, `RepositorioMenuPostgres` y los puertos de `domain/consulta.py` y `eventos.py`. La existencia del contrato no acredita que la app móvil ya lo consuma.
- **MenuConsultado:** `composicion_menu.py` conecta `PublicadorEventosMemoria` con `HistorialConsultasMenu`. Es una entrega síncrona en el proceso y un historial en memoria; no viaja por RabbitMQ ni constituye auditoría durable.
- **Avisos (M4):** `modules/avisos/consumer.py` recibe eventos de RabbitMQ y usa `shared/push.py` para Expo Push.
- **Seguimiento (M5):** `modules/seguimiento/consumer.py`, `service.py` consume eventos de turnos y persiste su historial. Es distinto del historial de consultas de menú en memoria.
- **Reasignación:** `modules/colas/reasignacion.py` concentra `llamar_siguiente`, invocado desde el router y el worker; no es un módulo externo llamado `reassignment`.

## Tiempo real y límites de la vista

`shared/ws_bus.py` publica y escucha `ws:session` y `ws:broadcast` en Redis Pub/Sub. Cada proceso conserva sus administradores de sockets en `modules/colas/manager.py`; su listener entrega los mensajes a las conexiones locales. El worker de inactividad y el de estado del servicio se encuentran en `modules/colas/worker.py`; la coordinación de ciclos utiliza `shared/leader_lock.py`.

El modelo documenta mecanismos y dependencias, sin acreditar una prueba de 500 conexiones, tres réplicas o latencia menor a 500 ms. Redis Pub/Sub no recupera mensajes perdidos durante desconexiones. El publicador RabbitMQ ahora utiliza timeout, reintentos de conexión y circuit breaker; ante fallo guarda pendientes en Redis para reenvío. La lista no es una outbox transaccional y conserva ventanas de pérdida y posibles duplicados, descritos en `docs/resiliencia.md`. Véanse los [escenarios 3 y 4](../escenarios.md).

No se añade un balanceador al modelo de contenedores de la aplicación: el despliegue de la prueba entre réplicas sigue pendiente. Tampoco se añade una caché de resultados genérica. La configuración de URL se documenta fuera de C4: `frontend/src/constants/api.ts` usa variables de respaldo y puede reemplazarlas desde caché y un Gist fijo; no es correcto afirmar que toda la configuración ya depende solo del entorno.

## Verificación y entrega del informe

El procedimiento de validación y regeneración se encuentra en [README.md](README.md). La figura de contexto debe insertarse en el informe desde esta exportación del DSL. Se encontró el PDF entregado en la carpeta superior y se contrastaron sus figuras y afirmaciones en la [revisión del informe](../informe/revision-entrega-1.md); falta sustituirlas en la fuente editable y exportar la nueva edición. La revisión cruzada por otro equipo tampoco se presenta como realizada.
