workspace "ComedorUNI" "Gestión de turnos del comedor universitario mediante colas virtuales" {

    model {
        estudiante = person "Estudiante" "Solicita turno para el comedor y hace seguimiento de su cola"
        administrador = person "Administrador del comedor" "Configura bloques horarios, raciones y menú; supervisa la cola"

        portalAlumnos = softwareSystem "Portal Alumnos UNI" "alumnos.uni.edu.pe — login institucional y fuente de identidad: datos personales, cursos y foto vigente del estudiante" "Externo"
        expoPush = softwareSystem "Expo Push Notification Service" "exp.host — entrega push notifications a los celulares de los estudiantes" "Externo"

        comedoruni = softwareSystem "ComedorUNI" "Gestión de turnos del comedor universitario mediante colas virtuales" {
            app_movil = container "Aplicación móvil" "Solicita turnos, confirma o cancela, verifica identidad por rostro y muestra el estado de la cola en tiempo real. Incluye un WebView embebido que navega Portal Alumnos UNI y extrae (scrapea) el HTML de login, cursos y datos personales" "TypeScript, React Native, Expo Router"

            backend = container "Backend (API + Workers)" "Expone los casos de uso de sesión, verificación biométrica, colas, turnos, menú y configuración. El worker de expiración y los consumers de notificaciones/seguimiento corren como tareas asíncronas dentro de este mismo proceso, no como servicios aparte" "Python, FastAPI, Uvicorn" {
                auth_comp = component "Autenticación y Sesión" "Recibe el HTML scrapeado del Portal Alumnos, lo parsea, valida identidad por rostro (DeepFace/Facenet) y administra la sesión por sid en Redis (no JWT)" "modules/identidad/router.py, service.py, redis_store.py, biometric.py"
                turnos_comp = component "Router y Servicio de Turnos" "Adapta HTTP y WebSocket, valida sid y delega la reserva al caso de uso; conserva consultas y operaciones de estado en el servicio" "modules/colas/router.py, service.py, manager.py"
                asignar_comp = component "AsignarTurno" "Reglas de capacidad y reserva única bajo bloqueo; calcula numeración histórica sin reutilizar cancelados" "modules/colas/domain/casos_uso.py"
                puerto_comp = component "RepositorioTurnos" "Puerto abstracto del dominio: bloqueo, turno existente, disponibilidad, último número y guardado" "modules/colas/domain/puertos.py" "Puerto"
                postgres_comp = component "RepositorioTurnosPostgres" "Implementa el puerto con FOR UPDATE, una conexión, commit y rollback" "modules/colas/infraestructura/adaptador_postgres.py"
                memoria_comp = component "RepositorioTurnosMemoria" "Implementa el puerto con RLock; sustituto para pruebas, no persistencia de producción" "modules/colas/infraestructura/adaptador_memoria.py" "Pruebas"
                ws_comp = component "Bus WebSocket" "Publica y escucha cambios entre procesos por Redis Pub/Sub; entrega mediante administradores locales" "shared/ws_bus.py"
                publicador_comp = component "Publicador RabbitMQ resiliente" "Timeout, reintentos de conexion y circuit breaker; respaldo Redis y tarea de reenvio de pendientes" "shared/rabbitmq.py; main.py"
                menu_http_comp = component "API de consulta de Menú" "GET /v1/menu: contrato HTTP, JWT, límite Redis, ETag y caché privada" "modules/oferta/menu/adaptadores/http.py, seguridad.py"
                menu_domain_comp = component "ConsultarMenu y puertos" "Consulta el menú mediante RepositorioMenu y publica MenuConsultado mediante PublicadorEventos" "modules/oferta/menu/domain/consulta.py, eventos.py"
                menu_postgres_comp = component "RepositorioMenuPostgres" "Implementa la consulta del menú con PostgreSQL" "modules/oferta/menu/adaptadores/postgres.py"
                menu_eventos_comp = component "PublicadorEventosMemoria" "Entrega síncrona de MenuConsultado en el proceso; sin broker ni persistencia durable" "shared/eventos_memoria.py"
                menu_historial_comp = component "HistorialConsultasMenu" "Registra consultas del menú en memoria mediante la suscripción configurada en la composición" "modules/seguimiento/consultas_menu.py; composicion_menu.py"
                config_comp = component "Router de Configuración y Menú" "Endpoints de administrador: horarios y raciones por tipo de turno, alta/edición del menú del día" "modules/oferta/config/router.py; modules/oferta/menu/router.py, service.py"
                worker_comp = component "Worker de Inactividad" "Tarea de fondo (asyncio, cada 60s) dentro del mismo proceso: cancela turnos LLAMADO sin confirmar en 3 min y dispara el auto-llamado del siguiente grupo" "modules/colas/worker.py"
                reasignacion_comp = component "Reasignación" "Calcula y llama al siguiente grupo de turnos en espera (FIFO por lotes) cuando se libera un cupo" "modules/colas/reasignacion.py"
                notificaciones_comp = component "Notificaciones (M4)" "Consume turno.llamado y turno.cancelado desde RabbitMQ y envía la push al estudiante" "modules/avisos/consumer.py; shared/push.py"
                seguimiento_comp = component "Seguimiento (M5)" "Consume turno.encolado y turno.atendido desde RabbitMQ y registra el historial/auditoría en PostgreSQL" "modules/seguimiento/consumer.py, service.py"
            }

            base_datos = container "Base de datos" "Estudiantes, turnos, bloques horarios, raciones y menú" "PostgreSQL 15" "Base de datos"
            cache_sesiones = container "Caché y sesiones" "Sesiones sid y limites; coordina WebSockets por Pub/Sub y guarda pendientes de eventos" "Redis 7" "Base de datos"
            bus_eventos = container "Bus de eventos" "Transporta eventos de encolado, atención, llamado y cancelación de forma asíncrona" "RabbitMQ 3"
        }

        # Nivel 1 — contexto
        estudiante -> comedoruni "Solicita turno, confirma o cancela, consulta el estado de su cola" "HTTPS / WebSocket"
        administrador -> comedoruni "Configura bloques, raciones y menú; supervisa la cola del servicio" "HTTPS"
        comedoruni -> portalAlumnos "El estudiante inicia sesión en un WebView embebido; la app extrae identidad, cursos y foto" "WebView / HTTPS"
        comedoruni -> expoPush "Envía eventos de turno (llamado / cancelado)" "API REST / HTTPS"
        expoPush -> estudiante "Entrega la notificación push" "Push"

        # Nivel 2 — contenedores
        estudiante -> app_movil "Usa" "App móvil"
        administrador -> app_movil "Usa" "App móvil"
        app_movil -> backend "Solicita turno, confirma, cancela, consulta estado, envía HTML scrapeado y foto para verificación biométrica" "JSON / HTTPS + WebSocket"
        app_movil -> portalAlumnos "Login del estudiante y lectura de su portal académico" "WebView / HTTPS"
        backend -> base_datos "Lee y escribe turnos, bloques, raciones y menú" "SQL"
        backend -> cache_sesiones "Guarda/lee la sesión por sid; publica y se suscribe a cambios de estado" "Redis Pub/Sub"
        backend -> bus_eventos "Publica y consume eventos de turno" "AMQP"
        backend -> expoPush "Envía la notificación push cuando procesa un evento de turno" "API REST / HTTPS"

        # Nivel 3 — componentes del Backend
        app_movil -> auth_comp "Envía HTML scrapeado del portal y foto para verificación biométrica" "JSON / HTTPS"
        app_movil -> turnos_comp "Solicita, confirma, cancela y consulta turnos" "JSON / HTTPS + WebSocket"
        app_movil -> config_comp "Configura horarios y raciones; consulta y edita el menú existente" "JSON / HTTPS"
        # API /v1/menu disponible; no se afirma consumo por la app móvil.
        menu_http_comp -> menu_domain_comp "Invoca ConsultarMenu" "Python"
        menu_http_comp -> cache_sesiones "Limita solicitudes" "Redis"
        menu_domain_comp -> menu_postgres_comp "Consulta mediante RepositorioMenu" "Puerto Python"
        menu_postgres_comp -> base_datos "Lee menú, comidas y platos" "SQL"
        menu_domain_comp -> menu_eventos_comp "Publica mediante PublicadorEventos" "Puerto Python"
        menu_eventos_comp -> menu_historial_comp "Entrega MenuConsultado en el mismo proceso" "Callback Python"

        auth_comp -> cache_sesiones "Crea y valida la sesión por sid" "Redis"
        auth_comp -> base_datos "Registra al estudiante (upsert)" "SQL"

        turnos_comp -> asignar_comp "Invoca reservar mediante reservar_turno" "Python"
        turnos_comp -> postgres_comp "Compone el caso de uso en service.reservar_turno" "Python"
        asignar_comp -> puerto_comp "Depende solo del contrato del repositorio" "Python"
        postgres_comp -> puerto_comp "Implementa" "Python / herencia"
        memoria_comp -> puerto_comp "Implementa para pruebas" "Python / herencia"
        postgres_comp -> base_datos "Bloquea turno_dia; comprueba, numera e inserta en una transacción" "SQL"
        turnos_comp -> base_datos "Consultas y cambios de estado restantes; reserva vía caso de uso" "SQL"
        turnos_comp -> ws_comp "Publica notificaciones de estado" "Python"
        worker_comp -> ws_comp "Publica cancelaciones, llamados y estado del servicio" "Python"
        ws_comp -> cache_sesiones "Publica y se suscribe a ws:session y ws:broadcast" "Redis Pub/Sub"
        ws_comp -> turnos_comp "Entrega al administrador local de conexiones" "Callback Python"
        turnos_comp -> cache_sesiones "Valida sid de cada petición" "Redis"
        turnos_comp -> publicador_comp "Espera intento protegido de publicar eventos" "Python async"
        turnos_comp -> reasignacion_comp "Invoca tras confirmar asistencia" "función interna"

        config_comp -> base_datos "Lee y escribe horarios, raciones y menú" "SQL"

        worker_comp -> base_datos "Lee turnos LLAMADO/ESPERANDO y cancela por inactividad" "SQL"
        worker_comp -> publicador_comp "Publica turno.cancelado / turno.llamado" "Python async"
        publicador_comp -> bus_eventos "Publica con confirmacion; reintenta conexiones" "AMQP"
        publicador_comp -> cache_sesiones "Guarda y extrae pendientes para reenvio; hasta 10000 eventos" "Redis listas"

        worker_comp -> reasignacion_comp "Invoca cada ciclo (60s) para auto-llamar al siguiente grupo" "función interna"

        reasignacion_comp -> base_datos "Actualiza turnos ESPERANDO → LLAMADO por lote" "SQL"

        bus_eventos -> notificaciones_comp "Entrega turno.llamado / turno.cancelado" "AMQP"
        notificaciones_comp -> expoPush "Envía la notificación push" "API REST / HTTPS"

        bus_eventos -> seguimiento_comp "Entrega turno.encolado / turno.atendido" "AMQP"
        seguimiento_comp -> base_datos "Registra el historial de eventos" "SQL"
    }

    views {
        systemContext comedoruni "Contexto" {
            include *
            autoLayout lr
        }

        container comedoruni "Contenedores" {
            include *
            autoLayout lr
        }

        component backend "Componentes" {
            include app_movil auth_comp turnos_comp config_comp worker_comp reasignacion_comp notificaciones_comp seguimiento_comp ws_comp publicador_comp base_datos cache_sesiones bus_eventos expoPush
            autoLayout tb
        }

        component backend "Reserva" "Detalle de reserva: caso de uso, puerto y adaptadores" {
            include app_movil turnos_comp asignar_comp puerto_comp postgres_comp memoria_comp base_datos
            autoLayout tb
        }

        component backend "Menu" "Detalle de consulta contractual y evento de menu en memoria" {
            include menu_http_comp menu_domain_comp menu_postgres_comp menu_eventos_comp menu_historial_comp base_datos cache_sesiones
            autoLayout tb
        }

        styles {
            element "Puerto" {
                background #fff2cc
                color #000000
            }
            element "Pruebas" {
                background #dddddd
                color #000000
            }
            element "Externo" {
                background #999999
                color #ffffff
            }
            element "Base de datos" {
                shape Cylinder
            }
        }
    }
}
