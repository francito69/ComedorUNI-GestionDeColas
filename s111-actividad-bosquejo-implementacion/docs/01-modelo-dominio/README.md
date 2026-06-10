**Modelo de Dominio**

**1. Introducción**  
El dominio del sistema se concentra en la gestión de estudiantes autenticados, su participación en la cola del comedor, la administración del menú diario y el registro operativo de los turnos. La revisión del código muestra que el comportamiento de negocio real está en los servicios de autenticación, menú y cola, mientras que varias tablas y componentes técnicos solo soportan persistencia, integración o trazabilidad. En consecuencia, el modelo de dominio debe representar solo los conceptos que tienen significado funcional y reglas propias dentro del negocio, evitando incorporar infraestructura como si fuera parte del dominio principal. La evidencia más clara está en service.py, service.py y service.py.

**2. Descripción de cada entidad**

- **Estudiante**  
  Es la entidad central del sistema. Se identifica por su código y concentra los datos persistentes del usuario: nombres, apellidos, correo, fotografía y token de notificaciones. El código lo usa como sujeto de autenticación, biometría, registro de sesión y operación de cola. Esto se observa en la persistencia de estudiante_repo.py y en las consultas de service.py.

- **Turno**  
  Representa la participación concreta de un estudiante en una cola de un día específico. Tiene identidad propia, estado y marcas de tiempo para su ciclo de vida: ingresado, llamado, confirmado, cancelado y último ping. La lógica de negocio lo crea y cambia de estado explícitamente en service.py y service.py.

- **TurnoDia**  
  Es la instancia operativa del servicio para una fecha determinada. Actúa como el contenedor diario de la cola y enlaza la configuración base con la operación real del día. La consulta del turno activo y la determinación de si el servicio está habilitado dependen de esta entidad en service.py.

- **MenuDia**  
  Modela el menú de una fecha concreta y de un tipo de comida. El servicio permite crearlo, actualizarlo y consultarlo, lo que le da comportamiento de dominio suficiente para ser una entidad. Se verifica en service.py, service.py y service.py.

- **MenuPlato**  
  No conviene tratarlo como entidad raíz. En el código aparece solo como detalle dependiente del menú diario, y su existencia carece de sentido fuera de un MenuDia. Por eso es mejor modelarlo como componente interno del agregado de menú, no como raíz independiente. La dependencia se ve en service.py.

**3. Agregados y raíces**

- **Agregado Estudiante**  
  Raíz: Estudiante.  
  Justificación: el estudiante es el centro de identidad del sistema; a partir de él se resuelven sesión, biometría, push token y participación en la cola. Aunque el código no expone un agregado anidado formal, el estudiante funciona como unidad de consistencia de sus datos base. Evidencia en router.py.

- **Agregado Turno**  
  Raíz: Turno.  
  Justificación: el turno tiene estado propio y transiciones de negocio propias. No es una simple fila de historial; el servicio lo crea, confirma, cancela y consulta como unidad autónoma. La lógica de estado está en service.py.

- **Agregado TurnoDia**  
  Raíz: TurnoDia.  
  Justificación: representa la unidad diaria de operación de la cola. Desde ahí se determina si el servicio está activo, cuántas raciones hay y qué turnos se llaman. La configuración base debe quedar fuera como catálogo técnico, no como parte del agregado.

- **Agregado MenuDia**  
  Raíz: MenuDia.  
  Justificación: el menú diario contiene la información funcional del día y sus platos. El código lo crea y modifica como una unidad completa, por lo que MenuPlato debe quedar como elemento interno del agregado, no como raíz separada.

**4. Value Objects**

Los value objects válidos son solo aquellos que pueden definirse por su valor y por un conjunto cerrado de opciones o restricciones ya presentes en el código.

- **TipoComida**  
  Es válido como value object porque el sistema solo admite DESAYUNO, ALMUERZO y CENA en 001_init.sql y 001_init.sql.

- **EstadoTurno**  
  Es válido como value object porque el dominio restringe explícitamente el estado a ESPERANDO, LLAMADO, ATENDIDO y CANCELADO en 001_init.sql.

Los demás campos como código, correo, fotografía, hora, fecha, número de turno o raciones máximas son primitivas con significado de negocio, pero el código no les da comportamiento propio ni invariantes de dominio suficientes como para elevarlos con rigor a value objects.

**5. Elementos que no forman parte del dominio principal**

- **Redis**  
  No pertenece al dominio principal porque se usa para almacenar sesiones efímeras y controlar expiración, no para modelar conceptos de negocio. El propio código lo trata como infraestructura en redis_store.py. La sesión es un mecanismo técnico para la app, no una entidad del negocio.

- **RabbitMQ**  
  Tampoco forma parte del dominio principal. Se utiliza para publicar y consumir eventos de integración y notificación, como turno llamado, atendido o cancelado. Eso lo deja claramente en la capa de infraestructura/eventos en rabbitmq.py, consumer.py y consumer.py.

- **Historiales**  
  Las tablas de historial de asistencia y encolamiento son proyecciones o registros derivados, no entidades de negocio con comportamiento propio. Solo se escriben desde consumidores asíncronos en service.py y service.py, alimentados por eventos. Eso los ubica en trazabilidad, no en el núcleo del dominio. La definición física está en 001_init.sql.

- **Configuraciones**  
  TurnosConfig es un catálogo de parametrización operativa. El código lo consulta para saber horarios, tipo de comida y raciones, pero no le asigna comportamiento de negocio independiente. Por eso debe excluirse del dominio principal y dejarse como configuración de soporte. La evidencia está en service.py.

**6. Diagrama y PlantUML**

![Diagrama](../../../resources/img/domain-model.png)

```plantuml
@startuml
skinparam classAttributeIconSize 0

class Estudiante {
  id: int
  codigo: string
  nombres: string
  apellido_paterno: string
  apellido_materno: string
  email: string
  foto_base64: text
  push_token: string
  created_at: timestamp
}

class Turno {
  id: int
  estudiante_id: int
  turno_dia_id: int
  numero_turno: int
  estado: string
  ingresado_at: timestamp
  llamado_at: timestamp
  confirmado_at: timestamp
  cancelado_at: timestamp
  ultimo_ping: timestamp
}

class TurnoDia {
  id: int
  config_id: int
  fecha: date
  raciones_max: int
  hora_apertura: time
  hora_cierre: time
  abierto: bool
  created_at: timestamp
}

class MenuDia {
  id: int
  fecha: date
  tipo_comida: string
  energia_kcal: decimal
  lipidos_g: decimal
  proteinas_g: decimal
  carbohidratos_g: decimal
  created_at: timestamp
}

class MenuPlato {
  id: int
  nombre: string
}

class TipoComida <<value object>>
class EstadoTurno <<value object>>

Estudiante "1" -- "0..*" Turno : participa en
TurnoDia "1" -- "0..*" Turno : agrupa
MenuDia "1" *-- "0..*" MenuPlato : contiene

Turno ..> EstadoTurno
MenuDia ..> TipoComida

@enduml
