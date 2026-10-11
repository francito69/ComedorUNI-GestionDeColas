# Rodaja Vertical: Trazabilidad y Código de Extremo a Extremo (End-to-End)

**Sistema:** ComedorUNI — Gestión de turnos con colas virtuales  
**Equipo:** Grupo 4 — Arquitectura de Soluciones (SW708U)  
**Transacción Crítica:** Solicitud y Asignación Atómica de Turno (`POST /queue/join`)  
**Escenario de Calidad Principal:** Escenario 1 (Adecuación Funcional: Concurrencia masiva sin sobreasignación ni duplicados)  
**Decisiones Arquitectónicas Relacionadas:** [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) y [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md)  

---

## 1. Matriz de Trazabilidad Arquitectónica

Esta tabla mapea cada eslabón de la transacción de punta a punta, identificando la capa arquitectónica, el archivo exacto en el repositorio, la función responsable y su papel técnico en la ejecución de la rodaja vertical:

| Paso | Capa Arquitectónica | Componente / Archivo | Función / Artefacto | Responsabilidad en la Rodaja |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Presentación (UI)** | `frontend/src/app/home.tsx` | `handleJoinQueue()` | Captura la interacción del estudiante, toma el `sid` almacenado y envía la solicitud HTTP `POST /queue/join`. |
| **2** | **API & Transporte** | `backend/src/modules/queues/router.py` | `join_queue()` (`POST /join`) | Recibe la petición, coordina la validación de sesión, delega a dominio y publica eventos. |
| **3** | **Sesión & Caché** | `backend/src/modules/auth/redis_store.py` | `get_session(sid)` | Valida en $O(1)$ la existencia del token `sid` en Redis y recupera los datos del estudiante sin golpear PostgreSQL. |
| **4** | **Lógica de Dominio** | `backend/src/modules/queues/service.py` | `crear_turno()` / `raciones_usadas()` | Aplica reglas de negocio: valida raciones disponibles, unicidad de turno activo y calcula número FIFO. |
| **5** | **Persistencia & ACID** | `backend/migrations/001_init.sql` + PostgreSQL | Transacción `FOR UPDATE` + Índices | Ejecuta bloqueo pesimista de fila en `turno_dia`, previene sobreventa y garantiza unicidad con `idx_turnos_activo`. |
| **6** | **Mensajería Asíncrona**| `backend/src/shared/rabbitmq.py` | `publish("turno.encolado")` | Emite el evento a RabbitMQ de forma no bloqueante (*fire-and-forget*), permitiendo responder rápido al cliente. |
| **7** | **Worker de Fondo** | `backend/src/modules/tracking/consumer.py` | `_handle()` / `registrar_encolamiento()`| Consumidor M5 que procesa el evento en segundo plano para auditoría, métricas e historial. |
| **8** | **Retorno Cliente** | `frontend/src/app/ticket.tsx` | Pantalla de Ticket | El frontend recibe el `200 OK` con el número de turno asignado y navega a la vista de confirmación. |

---

## 2. Diagramas de la Rodaja Vertical

### 2.1. Vista Estructural: Diagrama Arquitectónico por Capas
Muestra cómo la transacción de asignación de turnos atraviesa transversalmente desde la interfaz de usuario en el cliente móvil hasta los servicios de persistencia y el broker de mensajería asíncrona, respetando el estilo de monolito modular ([ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md)):

![Diagrama Arquitectónico de la Rodaja Vertical](assets/img/diagrama-arquitectonico.drawio.png)

---

### 2.2. Vista Dinámica: Diagrama de Secuencia End-to-End
Detalla la cronología de mensajes y la separación entre la transacción síncrona con bloqueo pesimista en PostgreSQL ([ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md)) y el despacho de eventos desacoplado hacia RabbitMQ:

![Diagrama de Secuencia End-to-End](assets/img/end-to-end-arqui.drawio.png)

---

## 3. Código Fuente Integrado de la Rodaja Vertical (Capa por Capa)

A continuación se recopila el código real extraído de cada archivo del repositorio que hace posible esta transacción completa:

```
[1. UI Móvil] ➔ [2. Router FastAPI] ➔ [3. Redis Store] ➔ [4. Service Python] ➔ [5. PostgreSQL ACID] ➔ [6. RabbitMQ Broker] ➔ [7. Consumer M5]
```

---

### Capa 1: Presentación / Cliente Móvil (React Native + Expo)
**Archivo:** `frontend/src/app/home.tsx`  
**Responsabilidad:** El estudiante pulsa *"Unirse a la cola"*, se emite la petición con el `sid` de sesión y si la respuesta es exitosa se redirige a `ticket.tsx`.

```typescript
// frontend/src/app/home.tsx (Líneas 95 - 126)

  const handleJoinQueue = async () => {
    if (!user) return;
    if (!activeService?.tipo) {
      Alert.alert("Cola", "No hay un turno activo en este horario");
      return;
    }
    setJoiningQueue(true);
    try {
      const res = await fetch(`${API_URL}/queue/join`, {
        method: "POST",
        headers: NGROK_HEADERS,
        body: JSON.stringify({ sid: user.sid, tipo: activeService.tipo }),
      });
      const data = await res.json();
      if (res.ok) {
        setQueue({
          numero_turno: data.numero_turno,
          tipo: data.tipo,
          posicion: data.posicion,
          estado: "ESPERANDO",
          raciones_restantes: data.raciones_restantes,
        });
        router.push("/ticket");
      } else {
        Alert.alert("Cola", data.detail || "No se pudo unirse a la cola");
      }
    } catch {
      Alert.alert("Error", "No se pudo conectar al servidor");
    } finally {
      setJoiningQueue(false);
    }
  };
```

---

### Capa 2: Exposición API & Controlador (FastAPI Router)
**Archivo:** `backend/src/modules/queues/router.py`  
**Responsabilidad:** Expone el endpoint HTTP `POST /queue/join`. Orquesta la validación de sesión con Redis, comprueba cupos con el servicio de dominio, inserta el turno, despacha el evento asíncrono y responde con `JoinQueueResponse`.

```python
# backend/src/modules/queues/router.py (Líneas 40-44, 85-135)

def _require_session(sid: str) -> dict:
    session = get_session(sid)
    if not session:
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada")
    return session


@router.post("/join", response_model=JoinQueueResponse)
async def join_queue(data: JoinQueueRequest = Body(...)):
    # 1. Validación de sesión rápida en Redis
    session  = _require_session(data.sid)
    codigo   = session["codigo"]

    # 2. Comprobación del servicio activo para el tipo solicitado
    turno_dia = get_turno_dia_activo_por_tipo(data.tipo)
    if not turno_dia:
        raise HTTPException(status_code=400, detail=f"No hay turno '{data.tipo}' activo en este horario")

    estudiante_id = get_estudiante_id(codigo)
    if not estudiante_id:
        raise HTTPException(status_code=404, detail="Estudiante no registrado en la base de datos")

    turno_dia_id = get_turno_dia_id(turno_dia["config_id"])
    if not turno_dia_id:
        raise HTTPException(status_code=503, detail="El turno de hoy aún no fue habilitado por el administrador")

    # 3. Validación de unicidad de turno activo
    existente = turno_existente(estudiante_id, turno_dia_id)
    if existente:
        raise HTTPException(
            status_code=409,
            detail=f"Ya tienes el turno #{existente['numero_turno']} ({existente['estado']})"
        )

    # 4. Verificación de capacidad de raciones
    restantes = turno_dia["raciones_max"] - raciones_usadas(turno_dia_id)
    if restantes <= 0:
        raise HTTPException(status_code=400, detail="Se agotaron las raciones para este turno")

    # 5. Creación atómica del turno con bloqueo pesimista en PostgreSQL
    numero = crear_turno(estudiante_id, turno_dia_id)
    posicion = posicion_en_cola(turno_dia_id, numero)

    # 6. Despacho asíncrono de evento a RabbitMQ (Desacoplado)
    await publish("turno.encolado", {
        "evento":        "turno.encolado",
        "codigo":        codigo,
        "estudiante_id": estudiante_id,
        "turno_dia_id":  turno_dia_id,
        "numero_turno":  numero,
        "tipo_comida":   turno_dia["tipo"],
        "timestamp":     _now(),
    })

    # 7. Respuesta inmediata HTTP 200 al estudiante
    return JoinQueueResponse(
        numero_turno=numero,
        tipo=turno_dia["tipo"],
        posicion=posicion,
        raciones_restantes=restantes - 1,
        mensaje=f"Eres el número {numero} en la cola de {turno_dia['tipo'].lower()}",
    )
```

---

### Capa 3: Sesiones y Caché en Memoria (Redis Store)
**Archivo:** `backend/src/modules/auth/redis_store.py`  
**Responsabilidad:** Almacena y recupera el estado de la sesión (`sid`) en memoria con complejidad $O(1)$, evitando consultas lentas a disco en cada verificación de autenticación.

```python
# backend/src/modules/auth/redis_store.py (Líneas 11-19, 78-80)

def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            decode_responses=True,
        )
    return _client


def get_session(sid: str) -> dict | None:
    raw = get_redis().get(f"session:{sid}")
    return json.loads(raw) if raw else None
```

---

### Capa 4: Dominio y Concurrencia (Python Service)
**Archivo:** `backend/src/modules/queues/service.py`  
**Responsabilidad:** Implementa la transacción atómica de asignación de turnos. Ejecuta `SELECT ... FOR UPDATE` sobre la fila del bloque horario (`turno_dia`) para serializar el cálculo del correlativo `numero_turno`, cumpliendo la decisión arquitectónica [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md).

```python
# backend/src/modules/queues/service.py (Líneas 255 - 291)

def crear_turno(estudiante_id: int, turno_dia_id: int, conn=None) -> int:
    """Calcula y crea el siguiente turno dentro de una transacción mutex sobre turno_dia."""
    _conn = conn or get_db_conn()
    try:
        with _conn.cursor() as cur:
            # 1. Bloqueo pesimista a nivel de fila (ADR-003)
            cur.execute(
                "SELECT id FROM turno_dia WHERE id = %s FOR UPDATE",
                (turno_dia_id,),
            )
            if cur.fetchone() is None:
                raise ValueError(f"turno_dia_id {turno_dia_id} no existe")

            # 2. Conteo de turnos válidos activos para calcular el siguiente número correlativo
            cur.execute(
                """
                SELECT COUNT(*) + 1
                FROM turnos
                WHERE turno_dia_id = %s
                  AND estado NOT IN ('CANCELADO', 'ATENDIDO')
                """,
                (turno_dia_id,),
            )
            numero_generado = cur.fetchone()[0]

            # 3. Inserción del nuevo turno dentro de la misma transacción
            cur.execute(
                """
                INSERT INTO turnos (estudiante_id, turno_dia_id, numero_turno)
                VALUES (%s, %s, %s) RETURNING numero_turno
                """,
                (estudiante_id, turno_dia_id, numero_generado),
            )
            numero = cur.fetchone()[0]
        _conn.commit()
        return numero
    finally:
        if conn is None:
            _conn.close()
```

---

### Capa 5: Persistencia Relacional y Restricciones de Integridad (PostgreSQL DDL)
**Archivo:** `backend/migrations/001_init.sql`  
**Responsabilidad:** Define el esquema relacional y las restricciones de unicidad que actúan como salvaguarda a nivel de base de datos para impedir que un estudiante obtenga doble turno activo o que se repita un número de turno en el día.

```sql
-- backend/migrations/001_init.sql (Extracto de tabla turnos e índices)

CREATE TABLE IF NOT EXISTS turnos (
    id              SERIAL      PRIMARY KEY,
    estudiante_id   INTEGER     NOT NULL REFERENCES estudiantes(id),
    turno_dia_id    INTEGER     NOT NULL REFERENCES turno_dia(id),
    numero_turno    INTEGER     NOT NULL,
    estado          VARCHAR(20) NOT NULL DEFAULT 'ESPERANDO',
    ingresado_at    TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    llamado_at      TIMESTAMP,
    confirmado_at   TIMESTAMP,
    cancelado_at    TIMESTAMP,
    ultimo_ping     TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (estado IN ('ESPERANDO', 'LLAMADO', 'ATENDIDO', 'CANCELADO'))
);

-- Evita números de turno repetidos para el mismo servicio del día
CREATE UNIQUE INDEX IF NOT EXISTS idx_turnos_numero_turno_unico
ON turnos (turno_dia_id, numero_turno);

-- Regla de Negocio: Solo 1 turno activo por estudiante por día (Escenario 2 de Calidad)
CREATE UNIQUE INDEX IF NOT EXISTS idx_turnos_activo
ON turnos (estudiante_id, turno_dia_id)
WHERE estado != 'CANCELADO';
```

---

### Capa 6: Broker de Mensajería Asíncrona (RabbitMQ Client)
**Archivo:** `backend/src/shared/rabbitmq.py`  
**Responsabilidad:** Conecta con RabbitMQ usando AMQP (`aio_pika`). Declara el exchange de tipo `TOPIC` y publica el mensaje con persistencia de entrega (`DeliveryMode.PERSISTENT`) sin bloquear el hilo principal de la API.

```python
# backend/src/shared/rabbitmq.py (Líneas 26 - 41)

async def publish(routing_key: str, payload: dict) -> None:
    try:
        conn     = await aio_pika.connect_robust(RABBITMQ_URL)
        channel  = await conn.channel()
        exchange = await channel.declare_exchange(EXCHANGE_NAME, ExchangeType.TOPIC, durable=True)
        await exchange.publish(
            Message(
                body=json.dumps(payload).encode(),
                delivery_mode=DeliveryMode.PERSISTENT,
            ),
            routing_key=routing_key,
        )
        await conn.close()
    except Exception as e:
        print(f"[RabbitMQ] Error publicando '{routing_key}': {e}")
```

---

### Capa 7: Consumidor Asíncrono de Fondo (Worker M5 — Tracking)
**Archivo:** `backend/src/modules/tracking/consumer.py`  
**Responsabilidad:** Tarea en segundo plano suscrita a la cola `m5.seguimiento` de RabbitMQ. Recibe el evento `"turno.encolado"` de manera desacoplada y persiste el registro en las tablas de auditoría/seguimiento sin degradar el tiempo de respuesta del estudiante.

```python
# backend/src/modules/tracking/consumer.py (Líneas 12 - 36)

QUEUE_NAME   = "m5.seguimiento"
ROUTING_KEYS = ["turno.atendido", "turno.encolado"]

async def _handle(message: aio_pika.IncomingMessage) -> None:
    async with message.process():
        try:
            payload      = json.loads(message.body)
            evento       = payload.get("evento")
            est_id       = payload.get("estudiante_id")
            td_id        = payload.get("turno_dia_id")
            numero_turno = payload.get("numero_turno")
            tipo_comida  = payload.get("tipo_comida", "")

            if not all([est_id, td_id, numero_turno]):
                return

            if evento == "turno.encolado":
                registrar_encolamiento(est_id, td_id, numero_turno, tipo_comida)
                print(f"[M5] Encolamiento registrado — turno #{numero_turno} ({tipo_comida})")

        except Exception as e:
            print(f"[M5] Error procesando mensaje: {e}")
```

---

## 4. Justificación de Diseño y Cumplimiento Arquitectónico

1. **Cumplimiento del [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) (Monolito Modular):**
   * El código no es un monolito espagueti ni una constelación de microservicios inmanejables para un equipo pequeño.
   * `queue.router` maneja únicamente HTTP y orquestación; `queue.service` encapsula el dominio; `redis_store` resuelve sesiones; y `rabbitmq.py` es una utilidad compartida.
2. **Cumplimiento del [ADR-003](adr/ADR-003-control-concurrencia-asignacion-turnos.md) (Control de Concurrencia):**
   * `crear_turno()` utiliza `SELECT ... FOR UPDATE` sobre la fila del bloque en `turno_dia`. Esto garantiza que si 100 estudiantes compiten por el último cupo (Escenario 1 de Calidad), las solicitudes se serializan limpiamente en la base de datos, evitando que se superen las raciones máximas o se asignen números idénticos.
3. **Desacoplamiento Síncrono vs. Asíncrono:**
   * La respuesta al estudiante es síncrona y ultra rápida porque la asignación de cupo ocurre en milisegundos en la base de datos.
   * Tareas no críticas (auditoría M5 y notificaciones push M4) se envían a RabbitMQ como eventos asíncronos (*fire-and-forget*), evitando demoras innecesarias al usuario final.
