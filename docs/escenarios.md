Este documento define los escenarios de calidad para el sistema ComedorUNI estructurados según la norma **ISO/IEC 25010:2023**, especificando de forma explícita las seis partes requeridas para cada atributo crítico del sistema.

---

# Escenarios de Calidad — ComedorUNI

## 1. Adecuación Funcional (Corrección Funcional)

### Escenario 1: Asignación atómica de cupos en concurrencia masiva

* **Fuente:** Estudiantes concurrentes.
* **Estímulo:** 100 estudiantes envían una solicitud de turno simultáneamente cuando solo resta 1 ración disponible en el bloque actual.
* **Artefacto:** Módulo de asignación de turnos (`router.py`, `service.py`) y base de datos PostgreSQL.
* **Entorno:** Operación normal en hora pico durante la apertura del proceso de reserva de raciones.
* **Respuesta:** El sistema ejecuta la validación de capacidad y la reserva dentro de una transacción atómica con bloqueo de filas (`FOR UPDATE`), asignando el último turno a exactamente una solicitud y rechazando las 99 restantes con un código de estado HTTP `409 Conflict` o `422 Unprocessable Entity`.
* **Medida:** Exactamente 0 raciones asignadas por encima del límite máximo del servicio y 0 números de turno duplicados generados en la base de datos.

---

## 2. Fiabilidad (Tolerancia a Fallos)

### Escenario 2: Resiliencia del worker ante fallos en el broker de mensajería

* **Fuente:** Interrupción de infraestructura de red o caída del servicio RabbitMQ.
* **Estímulo:** RabbitMQ se detiene o pierde conexión en el instante en que el worker de inactividad intenta publicar un evento de cancelación por turno expirado.
* **Artefacto:** Worker de inactividad (`worker.py`) y componente de publicación de eventos (`publish()`).
* **Entorno:** Sistema en ejecución continua con base de datos PostgreSQL operativa y RabbitMQ no disponible.
* **Respuesta:** El backend no pierde el estado procesado en la base de datos, captura la excepción de red, registra el evento en una tabla de persistencia temporal (o cola local en memoria) y reintenta la publicación con un patrón de reintento exponencial hasta restablecer la comunicación.
* **Medida:** 0% de eventos de cancelación perdidos y reconexión automática garantizada en menos de 10 segundos tras la disponibilidad de RabbitMQ.

---

## 3. Seguridad (Integridad y Autenticación)

### Escenario 3: Prevención de turnos duplicados por un mismo estudiante

* **Fuente:** Estudiante autenticado o script malicioso.
* **Estímulo:** Envío de dos o más peticiones HTTP POST simultáneas utilizando el mismo token JWT para solicitar un turno en el mismo bloque diario.
* **Artefacto:** Base de datos PostgreSQL (índice único parcial sobre `estudiante_id` y `turno_dia_id`).
* **Entorno:** Sesión activa con credenciales válidas.
* **Respuesta:** La capa de persistencia intercepta el intento de inserción redundante mediante la restricción del índice único parcial, aborta la transacción secundaria y la API responde con un error explícito HTTP `409 Conflict`.
* **Medida:** 0 estudiantes registrados con más de 1 turno en estado activo (`ESPERANDO` o `LLAMADO`) para un mismo bloque diario.

---

## 4. Eficiencia de Desempeño (Escalabilidad y Comportamiento Temporal)

### Escenario 4: Propagación de notificaciones en tiempo real bajo escalamiento horizontal

* **Fuente:** Clientes móviles en espera de actualización del estado de la cola.
* **Estímulo:** 500 conexiones WebSocket concurrentes solicitan el estado del turno mientras el backend escala a 3 réplicas en paralelo.
* **Artefacto:** Administrador de WebSockets y coordinador Pub/Sub (Redis).
* **Entorno:** Backend distribuido tras un balanceador de carga durante el despacho activo de turnos.
* **Respuesta:** El evento de cambio de estado se publica a través del bus de mensajes Redis Pub/Sub, distribuyendo la notificación a la réplica del backend que sostiene la conexión del cliente final.
* **Medida:** Latencia de entrega de la notificación WebSocket a los clientes móviles menor a 500 ms desde el cambio de estado en la base de datos, con una tasa de éxito del 100%.

---

## 5. Portabilidad (Instalabilidad)

### Escenario 5: Despliegue orquestado y reproducible en entorno limpio

* **Fuente:** Desarrollador o Administrador de DevOps.
* **Estímulo:** Ejecución del comando de despliegue integral (`docker compose up --build`).
* **Artefacto:** Configuración de orquestación (`docker-compose.yml`, `Dockerfile` del backend, `Dockerfile` del frontend y `.env.example`).
* **Entorno:** Servidor host con Docker Engine recién instalado, sin software preinstalado excepto Docker y Git.
* **Respuesta:** Docker Compose construye la imagen del backend FastAPI, empaqueta el frontend, inicializa PostgreSQL con las migraciones SQL automáticas, levanta Redis y RabbitMQ, e interconecta los servicios mediante variables de entorno configuradas.
* **Medida:** Tiempo total de despliegue inicial menor a 3 minutos con 0 intervenciones manuales en el código fuente o cambios de puertos en caliente.

---

## 6. Mantenibilidad (Modificabilidad y Seguridad Operativa)

### Escenario 6: Endurecimiento de la configuración de red y gestión de dependencias

* **Fuente:** Auditoría de seguridad o pipeline de Integración Continua (CI/CD).
* **Estímulo:** Ejecución de escáneres estáticos de vulnerabilidades (`pip-audit`, `npm audit`) y pruebas de origen de solicitudes HTTP.
* **Artefacto:** Archivos `requirements.txt`, `package.json` y configuración CORS en `main.py`.
* **Entorno:** Entorno de staging/pre-producción.
* **Respuesta:** El backend restringe la política CORS especificando orígenes permitidos explícitos (eliminando `allow_origins=["*"]`), fija las versiones exactas de las librerías en `requirements.txt` y reemplaza la dirección ngrok hardcodeada en el frontend por una variable de entorno `API_URL`.
* **Medida:** 0 vulnerabilidades de severidad Alta o Crítica detectadas en dependencias y 100% de la configuración de red gestionada por variables de entorno.