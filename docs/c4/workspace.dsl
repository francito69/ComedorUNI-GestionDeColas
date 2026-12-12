workspace "ComedorUNI" "Turnos del comedor universitario con colas virtuales" {

    model {
        estudiante = person "Estudiante" "Pide y sigue su turno del comedor"
        administrador = person "Administrador del comedor" "Configura horarios, raciones y menú"

        portalAlumnos = softwareSystem "Portal Alumnos UNI" "Login institucional y datos del alumno" "Externo"
        expoPush = softwareSystem "Expo Push Notification Service" "Entrega notificaciones push" "Externo"

        comedoruni = softwareSystem "ComedorUNI" "Turnos del comedor con colas virtuales" {
            app_movil = container "Aplicación móvil" "Login por WebView, turno y cola en vivo" "TypeScript, React Native, Expo Router" "Móvil"

            backend = container "Backend (API + Workers)" "API REST/WebSocket; workers y consumers en el mismo proceso" "Python, FastAPI, Uvicorn" {
                auth_comp = component "Autenticación y Sesión" "Parsea el HTML del portal, verifica el rostro y maneja la sesión sid" "modules/identidad/router.py, service.py, redis_store.py, biometric.py, estudiante_repo.py"
                turnos_comp = component "Router y Servicio de Turnos" "Endpoints HTTP/WebSocket de la cola y estados del turno" "modules/colas/router.py, service.py, manager.py"
                asignar_comp = component "AsignarTurno" "Reserva un turno único si quedan raciones" "modules/colas/domain/casos_uso.py"
                puerto_comp = component "RepositorioTurnos" "Contrato del repositorio de turnos" "modules/colas/domain/puertos.py" "Puerto"
                postgres_comp = component "RepositorioTurnosPostgres" "Implementa el puerto con FOR UPDATE" "modules/colas/infraestructura/adaptador_postgres.py"
                memoria_comp = component "RepositorioTurnosMemoria" "Implementa el puerto en memoria (pruebas)" "modules/colas/infraestructura/adaptador_memoria.py" "Pruebas"
                ws_comp = component "Bus WebSocket" "Reparte mensajes WebSocket entre procesos" "shared/ws_bus.py"
                publicador_comp = component "Publicador RabbitMQ resiliente" "Publica eventos con reintentos, circuit breaker y respaldo" "shared/rabbitmq.py; main.py"
                menu_http_comp = component "API de consulta de Menú" "GET /v1/menu con JWT, límite y ETag" "modules/oferta/menu/adaptadores/http.py, seguridad.py"
                menu_domain_comp = component "ConsultarMenu y puertos" "Consulta el menú y emite MenuConsultado" "modules/oferta/menu/domain/consulta.py, eventos.py"
                menu_postgres_comp = component "RepositorioMenuPostgres" "Lee el menú desde PostgreSQL" "modules/oferta/menu/adaptadores/postgres.py"
                menu_eventos_comp = component "PublicadorEventosMemoria" "Entrega eventos en memoria, sin broker" "shared/eventos_memoria.py"
                menu_historial_comp = component "HistorialConsultasMenu" "Guarda en memoria las consultas del menú" "modules/seguimiento/consultas_menu.py; composicion_menu.py"
                config_comp = component "Router de Configuración y Menú" "Consulta y edita horarios, raciones y menú" "modules/oferta/config/router.py; modules/oferta/menu/router.py, service.py"
                worker_comp = component "Worker de Inactividad" "Vence llamados de 3 min, llama al siguiente y difunde el estado" "modules/colas/worker.py; shared/leader_lock.py"
                reasignacion_comp = component "Reasignación" "Llama al siguiente lote según cupos libres" "modules/colas/reasignacion.py"
                notificaciones_comp = component "Notificaciones (M4)" "Envía push de turno llamado o cancelado" "modules/avisos/consumer.py; shared/push.py"
                seguimiento_comp = component "Seguimiento (M5)" "Registra encolamientos y asistencias" "modules/seguimiento/consumer.py, service.py"
            }

            base_datos = container "Base de datos" "Estudiantes, turnos, horarios, menú e historial" "PostgreSQL 15" "Base de datos"
            cache_sesiones = container "Caché y sesiones" "Sesiones, límites, locks, Pub/Sub y pendientes" "Redis 7" "Base de datos"
            bus_eventos = container "Bus de eventos" "Eventos de turno asíncronos" "RabbitMQ 3" "Cola"
        }

        # Nivel 1 — contexto
        estudiante -> comedoruni "Pide, confirma o cancela su turno" "HTTPS / WebSocket"
        administrador -> comedoruni "Configura horarios, raciones y menú" "HTTPS"
        comedoruni -> portalAlumnos "Lee datos del alumno vía WebView" "WebView / HTTPS"
        comedoruni -> expoPush "Envía avisos de turno" "HTTPS"
        expoPush -> estudiante "Notifica al celular" "Push"

        # Nivel 2 — contenedores
        estudiante -> app_movil "Usa"
        administrador -> backend "Configura vía API /config" "JSON / HTTPS"
        app_movil -> backend "Login, verificación facial y turno" "JSON / HTTPS + WebSocket"
        app_movil -> portalAlumnos "Login y scraping de datos" "WebView / HTTPS"
        backend -> base_datos "Lee y escribe datos" "SQL"
        backend -> cache_sesiones "Sesiones, locks y Pub/Sub" "Redis"
        backend -> bus_eventos "Publica y consume eventos" "AMQP"
        backend -> expoPush "Envía push" "HTTPS"

        # Nivel 3 — componentes del Backend
        app_movil -> auth_comp "Envía HTML del portal y selfie" "JSON / HTTPS"
        app_movil -> turnos_comp "Gestiona su turno" "JSON / HTTPS + WebSocket"
        app_movil -> config_comp "Consulta el menú del día" "GET /menu"
        administrador -> config_comp "Configura horarios, raciones y menú" "JSON / HTTPS"
        # API /v1/menu disponible; la app todavía usa GET /menu.
        menu_http_comp -> menu_domain_comp "Invoca ConsultarMenu" "Python"
        menu_http_comp -> cache_sesiones "Limita solicitudes" "Redis"
        menu_domain_comp -> menu_postgres_comp "Consulta el menú" "Puerto Python"
        menu_postgres_comp -> base_datos "Lee menú y platos" "SQL"
        menu_domain_comp -> menu_eventos_comp "Publica MenuConsultado" "Puerto Python"
        menu_eventos_comp -> menu_historial_comp "Entrega el evento" "Callback Python"

        auth_comp -> cache_sesiones "Crea y valida sesiones" "Redis"
        auth_comp -> base_datos "Registra al estudiante" "SQL"

        turnos_comp -> asignar_comp "Reserva turno" "Python"
        turnos_comp -> postgres_comp "Inyecta el adaptador" "Python"
        asignar_comp -> puerto_comp "Usa" "Python"
        postgres_comp -> puerto_comp "Implementa" "Herencia"
        memoria_comp -> puerto_comp "Implementa" "Herencia"
        postgres_comp -> base_datos "Bloquea, numera e inserta" "SQL"
        turnos_comp -> base_datos "Consulta y cambia estados" "SQL"
        turnos_comp -> ws_comp "Publica avisos de estado" "Python"
        worker_comp -> ws_comp "Publica llamados y estado" "Python"
        ws_comp -> cache_sesiones "Publica y escucha canales ws" "Redis Pub/Sub"
        ws_comp -> turnos_comp "Entrega a sockets locales" "Callback Python"
        turnos_comp -> cache_sesiones "Valida el sid" "Redis"
        turnos_comp -> publicador_comp "Publica eventos de turno" "Python async"
        turnos_comp -> reasignacion_comp "Llama al siguiente al confirmar o salir" "Python"

        config_comp -> base_datos "Lee y escribe horarios y menú" "SQL"

        worker_comp -> base_datos "Cancela llamados vencidos" "SQL"
        worker_comp -> cache_sesiones "Toma el lock del ciclo" "Redis"
        worker_comp -> publicador_comp "Publica llamado y cancelado" "Python async"
        publicador_comp -> bus_eventos "Publica con confirmación" "AMQP"
        publicador_comp -> cache_sesiones "Respalda y reenvía pendientes" "Redis listas"

        worker_comp -> reasignacion_comp "Llama al siguiente cada 60 s" "Python"

        reasignacion_comp -> base_datos "Pasa ESPERANDO a LLAMADO" "SQL"

        bus_eventos -> notificaciones_comp "turno.llamado / turno.cancelado" "AMQP"
        notificaciones_comp -> expoPush "Envía push" "HTTPS"

        bus_eventos -> seguimiento_comp "turno.encolado / turno.atendido" "AMQP"
        seguimiento_comp -> base_datos "Guarda el historial" "SQL"
    }

    views {
        systemContext comedoruni "Contexto" {
            include *
            autoLayout lr
        }

        container comedoruni "Contenedores" {
            include *
            autoLayout lr 450 80
        }

        component backend "Componentes" {
            include administrador app_movil auth_comp turnos_comp config_comp worker_comp reasignacion_comp notificaciones_comp seguimiento_comp ws_comp publicador_comp base_datos cache_sesiones bus_eventos expoPush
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
            element "Element" {
                color #ffffff
            }
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Component" {
                background #85bbf0
                color #000000
            }
            element "Externo" {
                background #999999
                color #ffffff
            }
            element "Base de datos" {
                shape Cylinder
            }
            element "Cola" {
                shape Pipe
            }
            element "Móvil" {
                shape MobileDevicePortrait
            }
            element "Puerto" {
                background #fff2cc
                color #000000
            }
            element "Pruebas" {
                background #dddddd
                color #000000
                border dashed
            }
            relationship "Relationship" {
                thickness 2
                color #707070
                dashed false
            }
        }
    }
}
