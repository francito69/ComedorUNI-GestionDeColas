# Rodaja vertical: reserva de turno de extremo a extremo

- Sistema: ComedorUNI, Grupo 4 — SW708U.
- Revisión contra el código: 22 de noviembre de 2026.
- Operación: `POST /queue/join`.
- Escenarios: integridad de capacidad y reserva única, definidos en [escenarios 1 y 2](escenarios.md).
- Decisiones: [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) y [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md).

Esta revisión describe el recorrido implementado en la rama actual. Se verificaron la concurrencia en PostgreSQL y 100 solicitudes HTTP en proceso; la sesión y la publicación de esas pruebas están simuladas. No equivalen a una ejecución móvil completa ni a medir el rendimiento de un despliegue real.

## Matriz de trazabilidad

| Paso | Capa | Archivo | Función y responsabilidad |
| --- | --- | --- | --- |
| 1 | Presentación | [home.tsx](../frontend/src/app/home.tsx) | `handleJoinQueue` envía `{sid, tipo}` a `/queue/join`, procesa errores y navega a `/ticket` cuando la respuesta es exitosa. |
| 2 | Adaptador HTTP | [colas/router.py](../backend/src/modules/colas/router.py) | `join_queue` ejecuta `_unirse_a_la_cola` en un hilo; el ayudante valida precondiciones, reserva y traduce conflictos a HTTP 409. Así se conserva el aislamiento del event loop. |
| 3 | Sesión | [identidad/redis_store.py](../backend/src/modules/identidad/redis_store.py) | `get_session` lee `session:{sid}` en Redis y devuelve la sesión. Colas no usa JWT para esta operación. |
| 4 | Composición | [colas/service.py](../backend/src/modules/colas/service.py) | `reservar_turno` construye `AsignarTurno(RepositorioTurnosPostgres(conn))`; `crear_turno` también delega en ese recorrido. |
| 5 | Dominio | [domain/casos_uso.py](../backend/src/modules/colas/domain/casos_uso.py) | `AsignarTurno.reservar` comprueba reserva única y capacidad bajo bloqueo, calcula el siguiente número y devuelve `ReservaTurno`. |
| 6 | Puerto | [domain/puertos.py](../backend/src/modules/colas/domain/puertos.py) | `RepositorioTurnos` define bloqueo, turno existente, disponibilidad, máximo histórico y guardado. |
| 7 | Adaptador PostgreSQL | [adaptador_postgres.py](../backend/src/modules/colas/infraestructura/adaptador_postgres.py) | `RepositorioTurnosPostgres` bloquea la fila de `turno_dia`, realiza las consultas e inserta con una sola conexión; hace commit o rollback. |
| 8 | Integridad relacional | [001_init.sql](../backend/migrations/001_init.sql) | Índices únicos de número por turno del día y de estudiante por turno del día para estados no cancelados. |
| 9 | Publicación | [shared/rabbitmq.py](../backend/src/shared/rabbitmq.py) | El router espera `publish("turno.encolado", payload)` después de la reserva y de consultar posición. El cliente publica en el exchange `comedor`. |
| 10 | Consumidor M5 | [seguimiento/consumer.py](../backend/src/modules/seguimiento/consumer.py) y [service.py](../backend/src/modules/seguimiento/service.py) | `_handle` consume `turno.encolado` en `m5.seguimiento`; `registrar_encolamiento` inserta en `historial_encolamiento`. |
| 11 | Respuesta y ticket | [colas/schemas.py](../backend/src/modules/colas/schemas.py), [home.tsx](../frontend/src/app/home.tsx) y [ticket.tsx](../frontend/src/app/ticket.tsx) | El backend devuelve número, tipo, posición, raciones restantes y mensaje; la app guarda el resultado y abre el ticket. |

## Dependencias y frontera transaccional

El [detalle C4 de Reserva](c4/img/Reserva.png) muestra el caso de uso, el puerto y sus dos adaptadores. En ejecución, el servicio selecciona PostgreSQL. [RepositorioTurnosMemoria](../backend/src/modules/colas/infraestructura/adaptador_memoria.py) es un sustituto de pruebas con `RLock`, sin persistencia PostgreSQL.

El dominio depende del puerto. El adaptador PostgreSQL implementa ese contrato y utiliza `shared.db`; el dominio no conoce FastAPI, Redis, RabbitMQ ni la conexión SQL. Los [contratos de arquitectura](arquitectura/README.md) hacen cumplir esas restricciones. Otras consultas y cambios de estado todavía permanecen en `colas/service.py`: esta rodaja no acredita que todo el módulo ya tenga la misma separación.

```mermaid
sequenceDiagram
    participant App as App móvil
    participant HTTP as Router de Colas
    participant Redis as Redis sesión
    participant Caso as AsignarTurno
    participant Repo as RepositorioTurnosPostgres
    participant PG as PostgreSQL
    participant MQ as RabbitMQ
    participant M5 as Seguimiento M5
    App->>HTTP: POST /queue/join {sid, tipo}
    HTTP->>Redis: get_session(sid)
    Redis-->>HTTP: Sesión o ausencia
    HTTP->>PG: Consultar servicio, estudiante y turno del día
    Note over HTTP,PG: Estas precondiciones ocurren antes del bloqueo de reserva
    Note over HTTP,Caso: _unirse_a_la_cola corre mediante asyncio.to_thread
    HTTP->>Caso: reservar_turno → reservar
    Caso->>Repo: bloquear(turno_dia_id)
    Repo->>PG: SELECT turno_dia FOR UPDATE
    Caso->>Repo: tiene_turno(estudiante, turno_dia)
    Repo->>PG: Buscar turno no cancelado
    alt Ya tiene turno
        Caso-->>Repo: TurnoDuplicado al salir del contexto
        Repo->>PG: ROLLBACK
        Caso-->>HTTP: TurnoDuplicado
        HTTP-->>App: 409 sin publicar
    else No tiene turno
        Caso->>Repo: obtener_disponibilidad
        Repo->>PG: Capacidad efectiva y COUNT no cancelados
        alt Capacidad agotada
            Caso-->>Repo: RacionesAgotadas al salir del contexto
            Repo->>PG: ROLLBACK
            Caso-->>HTTP: RacionesAgotadas
            HTTP-->>App: 409 sin publicar
        else Queda capacidad
            Caso->>Repo: obtener_ultimo_numero; guardar(max + 1)
            Repo->>PG: MAX histórico e INSERT
            Repo->>PG: COMMIT
            Caso-->>HTTP: ReservaTurno
            HTTP->>PG: Consultar posición
            HTTP->>MQ: await publish(turno.encolado)
            Note over HTTP,MQ: Fallo: intenta respaldo Redis; no revierte la reserva
            HTTP-->>App: 200 con datos de reserva
            App->>App: Guardar resultado y abrir ticket
            MQ-->>M5: Entrega cuando el mensaje esté disponible
            M5->>PG: INSERT historial_encolamiento
        end
    end
```

La entrega a M5 puede ocurrir antes o después de que el cliente reciba HTTP 200; el router no espera a que M5 persista. El diagrama coloca ese tramo al final para separarlo de la transacción de reserva, sin establecer un orden de finalización garantizado entre ambos.

## Reglas implementadas en la reserva

El siguiente fragmento corresponde a `AsignarTurno.reservar`; los enlaces a archivos son la fuente vigente y evitan depender de números de línea o extractos antiguos:

```python
def reservar(self, estudiante_id: int, turno_dia_id: int) -> ReservaTurno:
    with self.repositorio.bloquear(turno_dia_id):
        if self.repositorio.tiene_turno(estudiante_id, turno_dia_id):
            raise TurnoDuplicado("Ya tienes un turno no cancelado para este servicio")
        maximas, usadas = self.repositorio.obtener_disponibilidad(turno_dia_id)
        if usadas >= maximas:
            raise RacionesAgotadas("Se agotaron las raciones para este turno")
        ultimo = self.repositorio.obtener_ultimo_numero(turno_dia_id)
        numero = self.repositorio.guardar(estudiante_id, turno_dia_id, ultimo + 1)
        return ReservaTurno(numero, maximas - usadas - 1)
```

La capacidad efectiva se obtiene con `COALESCE(td.raciones_max, tc.raciones_max)`. Todos los estados distintos de `CANCELADO` consumen ración, incluido `ATENDIDO`. La misma condición define la reserva única del estudiante por turno del día. El siguiente número usa el máximo histórico, incluidos cancelados: cancelar permite volver a reservar sin reutilizar números anteriores.

El contexto de bloqueo confirma al terminar correctamente. Ante excepciones hace rollback; cierra la conexión si la creó y deja abierta una conexión externa. En ambos casos, la transacción de reserva termina antes de la publicación. Los índices de la migración actúan como protección adicional y deben estar aplicados en la base usada.

La capacidad queda protegida frente a reservas que sigan este bloqueo. Modificaciones externas de capacidad, cancelaciones y escrituras que no respeten el protocolo requieren su propia revisión; no se extiende automáticamente la garantía a cualquier escritor SQL.

## Respuestas y efectos observables

| Condición | Respuesta del endpoint | Reserva y evento |
| --- | --- | --- |
| Sesión ausente o expirada | HTTP 401 | No se intenta reservar ni publicar. |
| Servicio no activo en el horario | HTTP 400 | No se intenta reservar ni publicar. |
| Estudiante no registrado | HTTP 404 | No se intenta reservar ni publicar. |
| Turno del día no habilitado | HTTP 503 | No se intenta reservar ni publicar. |
| Estudiante con turno no cancelado | HTTP 409 por `TurnoDuplicado` | Rollback, sin inserción ni publicación. |
| Sin raciones | HTTP 409 por `RacionesAgotadas` | Rollback, sin inserción ni publicación. |
| Reserva válida y consulta posterior correcta | HTTP 200 tras esperar el intento de publicación | Reserva confirmada; M5 depende de la entrega del evento. |

Las filas de precondiciones describen el código; no se presentan como pruebas automatizadas específicas ya ejecutadas. FastAPI también valida el cuerpo antes de entrar al recorrido.

## Mensajería y límites de fiabilidad

El router conserva `asyncio.to_thread` para ejecutar las operaciones SQL fuera del event loop. Después usa `await publish`: espera el intento protegido al broker y, si falla, el intento de respaldo Redis. M5 sigue desacoplado. No se ha medido en esta sesión la latencia total de ese recorrido conciliado.

`shared/rabbitmq.py` conserva el exchange durable y el mensaje persistente, y añade las defensas de main: timeout, reintentos de conexión, circuit breaker y lista Redis de pendientes con reenvío periódico. No se reintenta inmediatamente la publicación sin confirmación: podría haberse entregado. El respaldo no es una tabla de salida transaccional. Persisten ventanas entre commit y respaldo, pérdida si Redis falla o excede su tope y riesgo al caer después de RPOP. Los reenvíos pueden duplicar entregas; no se promete exactamente una vez. Los reintentos de consumidores siguen siendo independientes.

La consulta de posición también ocurre después del commit. Si falla, la reserva puede existir aunque el cliente no reciba el resultado esperado. No se implementa una clave de idempotencia que reproduzca automáticamente la respuesta original.

M5 ejecuta su persistencia en un hilo, inserta con `ON CONFLICT DO NOTHING` y commit en una conexión independiente. Su consumidor captura errores dentro de `message.process()` sin volver a lanzarlos; no se debe afirmar recuperación garantizada del procesamiento fallido. Una inserción duplicada puede quedar ignorada por las restricciones de la tabla, pero eso no equivale a una garantía integral de entrega exactamente una vez.

Los cambios posteriores del ticket emplean el [bus WebSocket](../backend/src/shared/ws_bus.py) sobre Redis Pub/Sub. El evento `turno.encolado` de RabbitMQ corresponde a Seguimiento y no sustituye ese recorrido. Tampoco debe confundirse con `MenuConsultado`, que se entrega en memoria en otro caso de uso.

## Evidencia de verificación

| Evidencia | Qué comprueba | Límite |
| --- | --- | --- |
| [test_asignar_turno.py](../backend/tests/test_asignar_turno.py) | Última ración, rechazo sin insertar, cancelación, numeración histórica, bloques independientes, duplicados por estado y concurrencia en memoria. | No ejecuta SQL ni HTTP concurrente. |
| [test_reserva_postgres.py](../backend/tests/test_reserva_postgres.py) | Orden de bloqueo, búsqueda de duplicados, capacidad, numeración, inserción, commit y rollback. | Conexión simulada. |
| [test_reserva_endpoint.py](../backend/tests/test_reserva_endpoint.py) | HTTP 409 ante agotamiento o duplicado y ausencia de publicación. | Router real con reserva, sesión y consultas simuladas; no verifica el éxito completo. |
| [test_reserva_postgres_integracion.py](../backend/tests/test_reserva_postgres_integracion.py) | Cuatro casos ejecutados: capacidad y cancelación, mismo estudiante, 100 solicitudes HTTP por una ración y 20 del mismo estudiante. | PostgreSQL 18.4 real; HTTP en proceso, máximo 16 reservas SQL en curso, sesión y publicación simuladas. |
| [test_rabbitmq_fallos.py](../backend/tests/test_rabbitmq_fallos.py) | Respaldo Redis del evento, diagnóstico de pérdida si también falla Redis y continuación del worker. | Fallo del broker y cancelación de negocio simulados; no es caída de infraestructura real. |
| [test_ws_bus.py](../backend/tests/test_ws_bus.py) | Entrega local dirigida y difusión al administrador de estado del servicio. | Redis y sockets simulados; no mide réplicas ni 500 conexiones. |
| [Contratos de import-linter](../.importlinter) | Dominio sin frameworks, adaptadores ni `shared`; fronteras entre módulos. | Análisis de dependencias; no prueba comportamiento ni rendimiento. |

La [evidencia actual](arquitectura/evidencias-reserva/README.md) conserva la suite ejecutada con PostgreSQL real y los cuatro contratos. Consultar [README](../README.md) e [instrucciones de arquitectura](arquitectura/README.md) para reproducirla. Sin `TEST_POSTGRES_DSN`, los cuatro casos PostgreSQL se omiten; el resultado local no acredita CI remota.

Quedan pendientes la ejecución completa con app móvil, Redis, RabbitMQ y M5; las mediciones por red del despliegue completo y las pruebas de caída de infraestructura real. La verificación de reservas PostgreSQL y conflictos HTTP en proceso está realizada. El arranque completo desde copia limpia requiere los servicios y credenciales que faltan en este entorno.

## Diagramas anteriores

Los dibujos [estructural](assets/img/diagrama-arquitectonico.drawio.png) y [de secuencia](assets/img/end-to-end-arqui.drawio.png), con sus fuentes en [assets/diagrams](assets/diagrams), se conservan como antecedentes. Pueden reflejar nombres o lógica anteriores y no se usan como evidencia del flujo actual. La secuencia vigente es la de este documento y el detalle estructural vigente es [C4 Reserva](c4/img/Reserva.png).
