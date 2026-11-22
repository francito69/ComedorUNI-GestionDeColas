# Reglas de negocio actuales

Este inventario describe las reglas implementadas. «Sin prueba» indica que no existe una prueba automatizada específica identificada; no implica que la regla esté verificada.

| Regla | Archivo y función | Prueba |
|---|---|---|
| Solo se reserva una ración si los turnos no cancelados del turno del día son menos que su capacidad. La última reserva deja cero disponibles; las siguientes se rechazan. | `backend/src/modules/colas/domain/casos_uso.py`, `AsignarTurno.reservar` | `backend/tests/test_asignar_turno.py`: `test_ultima_racion_y_rechazo_sin_insertar`, `test_sin_capacidad_no_inserta` |
| Comprobar disponibilidad y guardar la reserva sucede bajo el mismo bloqueo y transacción del turno del día. Un error revierte la reserva. | `backend/src/modules/colas/infraestructura/adaptador_postgres.py`, `RepositorioTurnosPostgres.bloquear`; `AsignarTurno.reservar` | `backend/tests/test_reserva_postgres.py` verifica el orden SQL, commit y rollback con conexión simulada; `test_solicitudes_concurrentes_no_sobrevenden` verifica concurrencia en memoria. `backend/tests/test_reserva_postgres_integracion.py` permite verificarlo contra PostgreSQL real, con ejecución condicionada a `TEST_POSTGRES_DSN`. |
| Un turno cancelado deja de consumir ración. La numeración siguiente sigue al máximo histórico, incluidos los cancelados; no reutiliza números. Cada turno del día tiene su propia disponibilidad y numeración. | `AsignarTurno.reservar`; `RepositorioTurnosPostgres.obtener_disponibilidad`, `obtener_ultimo_numero` | `test_cancelado_libera_racion_sin_reutilizar_numero`, `test_raciones_independientes_por_turno_dia`, `test_asignar_turnos_consecutivos_en_memoria` |
| El agotamiento de raciones se comunica como conflicto HTTP 409 y no publica un encolamiento exitoso. | `backend/src/modules/colas/router.py`, `join_queue` | `backend/tests/test_reserva_endpoint.py`: `test_conflicto_responde_409_sin_publicar_encolamiento`. Usa el router real con reserva y servicios externos simulados; no verifica concurrencia en PostgreSQL. |
| Para unirse a la cola se exige una sesión válida y un estudiante registrado. | `backend/src/modules/colas/router.py`, `_require_session`, `join_queue` | Sin prueba. |
| Solo se admite un servicio habilitado para el día, activo y dentro de su horario de apertura y cierre. | `backend/src/modules/colas/service.py`, `get_turnos_dia_activos`, `get_turno_dia_id`; `join_queue` | Sin prueba. |
| Solo se reserva un turno no cancelado por estudiante y turno del día, incluido el estado ATENDIDO. La comprobación se realiza bajo el bloqueo de reserva; el duplicado devuelve HTTP 409 sin publicar. | `AsignarTurno.reservar`, `RepositorioTurnos.tiene_turno`, `join_queue` | `test_mismo_estudiante_concurrente_solo_reserva_una_vez`, `test_turno_no_cancelado_impide_otra_reserva`, `test_mismo_estudiante_puede_reservar_otro_bloque_o_tras_cancelar`, `test_duplicado_bajo_bloqueo_revierte_sin_insertar` y `test_conflicto_responde_409_sin_publicar_encolamiento`. Integración PostgreSQL y solicitudes HTTP en proceso ejecutadas; véase la evidencia de reserva. |
| La asignación por grupos usa un tamaño de grupo igual al techo de raciones máximas dividido entre diez, con mínimo uno. | `backend/src/modules/colas/service.py`, `calcular_turno_asignado` | `backend/tests/test_caracterizacion_queues.py` |

## Frontera y transacción de la reserva

`POST /queue/join` → `reservar_turno` → `AsignarTurno.reservar` → puerto `RepositorioTurnos` → adaptador PostgreSQL.

El dominio decide si quedan raciones. El adaptador adquiere `SELECT ... FOR UPDATE` sobre `turno_dia`, lee la capacidad efectiva (`COALESCE` de capacidad del día y configuración), cuenta los turnos no cancelados y guarda usando una sola conexión. El bloqueo se libera al confirmar o revertir la transacción. Los demás caminos que inserten turnos deben respetar este mismo bloqueo para conservar la garantía.

## Verificación con PostgreSQL real

`backend/tests/test_reserva_postgres_integracion.py` prueba solicitudes concurrentes, capacidad heredada de configuración y liberación por cancelación usando conexiones reales. Para ejecutarla, definir `TEST_POSTGRES_DSN` con la conexión a una base de pruebas y correr `python -m pytest backend/tests/test_reserva_postgres_integracion.py -q`. Crea un esquema exclusivo y lo elimina al terminar; requiere permisos para crear esquemas. Sin esa variable, la prueba se omite y no debe presentarse como validación realizada contra PostgreSQL.

Verificación ejecutada con PostgreSQL 18.4 en un cluster local nuevo y aislado. Incluye capacidad/cancelación, duplicados concurrentes y dos casos HTTP con sesión y publicación simuladas. Resultados y límites en [evidencias-reserva](arquitectura/evidencias-reserva/README.md). El workflow se prepara para PostgreSQL 15; no se afirma CI remota verde.
