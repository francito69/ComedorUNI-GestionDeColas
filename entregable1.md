# 1. DESCRIPCIÓN DEL PROCESO

## 1.1 Contexto

El proceso del comedor universitario pertenece al área de bienestar estudiantil de la Universidad Nacional de Ingeniería. Su función es brindar alimentación a los estudiantes mediante un sistema de turnos presenciales distribuidos en dos puntos de atención: puerta 4 y puerta 5.

Actualmente, el proceso se realiza de forma manual, sin soporte digital.

## 1.2 Propósito del proceso

Organizar la atención de estudiantes para el servicio de alimentación.

Valor generado:

- Acceso a alimentación

- Distribución de estudiantes por horarios

- Control básico de flujo

## 1.3 Alcance

**Inicio:** Asignación de turnos presenciales

**Fin:** Entrega del alimento al estudiante

**Fuera del alcance:**

- Preparación de alimentos

- Logística de insumos

## 1.4 Entradas

- Estudiantes

- Horarios de atención

- Capacidad del comedor

- Menú diario

## 1.5 Salidas

- Estudiantes atendidos

- Consumo diario

- Ocupación por turno

## 1.6 Actores

| Actor | Rol |
|---|---|
| Estudiante | Solicita turno y recibe atención |
| Personal comedor | Entrega turnos y atiende |
| Administrador | Define horarios y capacidad |

## 1.7 Reglas de negocio

- Los turnos se asignan presencialmente

- Existen múltiples puntos (puerta 4 y 5)

- Cada turno corresponde a un intervalo de tiempo

- Un estudiante puede acceder dentro de su turno

- Si no asiste, otro puede ocupar su lugar

## 1.8 Problemas actuales

- Falta de centralización (puertas independientes)

- No hay visibilidad de turnos disponibles

- Incertidumbre en tiempos de espera

- No existe control digital

- Proceso manual

## 1.9 KPIs

- Tiempo promedio de espera

- Número de estudiantes atendidos por turno

- Porcentaje de inasistencia

- Nivel de saturación por horario

---

# 2. DIAGRAMACIÓN DEL PROCESO

## 2.1 Modelo TO-BE

1. Administrador define turnos (horarios)

2. Estudiante consulta disponibilidad

3. Estudiante reserva turno digital

4. Sistema asigna cupo

5. Estudiante asiste en horario

6. Personal valida turno

7. Se entrega alimento

8. Sistema registra atención

## 2.2 Tabla de actividades

| ID | Actividad | Responsable | Entrada | Salida |
|---|---|---|---|---|
| A1 | Definir turnos | Admin | Horarios | Turnos |
| A2 | Consultar turnos | Estudiante | Sistema | Opciones |
| A3 | Reservar turno | Estudiante | Selección | Turno asignado |
| A4 | Validar turno | Personal | Estudiante | Validación |
| A5 | Atender | Personal | Turno | Registro |

## 2.3 Glosario

- **Turno:** intervalo de tiempo asignado

- **Reserva:** solicitud de turno

- **Capacidad:** límite por turno

- **No-show:** estudiante que no asiste

---

# 3. ESPECIFICACIÓN DE REQUISITOS FUNCIONALES

## 3.1 Módulos del Sistema y Asignación de Integrantes (3 integrantes)

| Módulo                                     | Integrante   | Funcionalidades principales                                                                                     |
|--------------------------------------------|--------------|-----------------------------------------------------------------------------------------------------------------|
| Módulo 1: Autenticación + Cola Virtual     | Integrante 1 | Login Google, validación de dominio, gestión FIFO, posiciones, tiempos estimados, reordenamiento, evitar duplicados |
| Módulo 2: Asignación de Turnos + Confirmación + Turno Carroña | Integrante 2 | Liberación de cupos (X, Y), generación de QR, notificaciones, confirmación en 90s, acumulación de perdidos, creación y gestión del Carroña |
| Módulo 3: Validación + Administración + Monitoreo | Integrante 3 | Escaneo QR, validación con foto, marcado de uso, configuración X e Y, activar/desactivar sistema, estadísticas, control de fraude, manejo de no-show |

---

## 3.2 Casos de Uso por Módulo

### Módulo 1: Autenticación + Cola Virtual (Integrante 1)

**Caso de Uso 1: Iniciar sesión en el sistema**  
- **Actor:** Estudiante  
- **Objetivo:** Acceder al sistema de cola virtual  
- **Precondición:** Estudiante tiene cuenta @uni.pe o @uni.edu.pe  
- **Disparador:** Estudiante ingresa a la aplicación y hace clic en "Login"  

**Flujo principal:**  
1. El estudiante hace clic en "Login con Google"  
2. El sistema redirige a la pantalla de autenticación de Google  
3. El estudiante selecciona su cuenta institucional  
4. El sistema valida que el dominio sea @uni.pe o @uni.edu.pe  
5. El sistema concede acceso  

**Flujo alternativo:** Dominio inválido → mensaje "Acceso denegado"  
**Postcondición:** Estudiante autenticado en el sistema  
**Excepción:** Error de conexión → mensaje "Error de red, reintentar"  

---

**Caso de Uso 2: Ingresar a la cola virtual**  
- **Actor:** Estudiante  
- **Objetivo:** Obtener un lugar en la fila para el comedor  
- **Precondición:** Estudiante autenticado y sin turno activo  
- **Disparador:** Estudiante presiona "Ingresar a cola"  

**Flujo principal:**  
1. El sistema verifica que el estudiante no esté ya en cola  
2. El sistema agrega al estudiante al final de la cola FIFO  
3. El sistema asigna una posición numérica única  
4. El sistema muestra la posición y el tiempo estimado de espera  

**Flujo alternativo:** Ya está en cola → mensaje "Ya tienes un turno pendiente"  
**Postcondición:** Estudiante en cola esperando su turno  
**Excepción:** Sistema desactivado → mensaje "Sistema fuera de servicio"  

---

**Caso de Uso 3: Ver posición y tiempo estimado**  
- **Actor:** Estudiante  
- **Objetivo:** Conocer cuánto falta para su turno  
- **Precondición:** Estudiante en cola  
- **Disparador:** Estudiante abre la aplicación  

**Flujo principal:**  
1. El sistema obtiene la posición actual del estudiante  
2. El sistema calcula el tiempo estimado basado en el historial  
3. El sistema muestra la información en pantalla  
4. El sistema actualiza los datos cada 10 segundos (WebSocket)  

**Postcondición:** Estudiante informado de su estado  
**Excepción:** Pérdida de conexión → mostrar mensaje "Reconectando..."  

---

### Módulo 2: Asignación de Turnos + Confirmación + Turno Carroña (Integrante 2)

**Caso de Uso 4: Liberar cupos por turno**  
- **Actor:** Sistema (Scheduler)  
- **Objetivo:** Liberar Y cupos cada X minutos para los estudiantes  
- **Precondición:** Sistema activo y estudiantes en cola  
- **Disparador:** Timer cada X minutos  

**Flujo principal:**  
1. El sistema verifica la configuración X e Y  
2. El sistema toma los primeros Y estudiantes de la cola  
3. El sistema asigna el turno actual (T1 a T10 según horario)  
4. El sistema genera un QR único para cada estudiante  
5. El sistema envía notificación a cada estudiante  

**Postcondición:** Y estudiantes tienen turno asignado  
**Excepción:** No hay Y estudiantes en cola → se asignan los disponibles  

---

**Caso de Uso 5: Confirmar turno**  
- **Actor:** Estudiante  
- **Objetivo:** Aceptar el turno asignado para asegurar el cupo  
- **Precondición:** Estudiante recibió notificación de turno  
- **Disparador:** Estudiante presiona "Confirmar" en la notificación  

**Flujo principal:**  
1. El sistema muestra pantalla de confirmación con contador de 90 segundos  
2. El estudiante presiona "Confirmar"  
3. El sistema reserva el turno  
4. El sistema muestra el QR y tiempo límite para llegar (20 min)  

**Flujo alternativo:** No confirma en 90s → el sistema libera el cupo y lo contabiliza como perdido  
**Postcondición:** Turno reservado o cupo perdido  
**Excepción:** Error de red → reintentar confirmación  

---

**Caso de Uso 6: Activar Turno Carroña**  
- **Actor:** Sistema  
- **Objetivo:** Aprovechar los cupos no utilizados del ciclo  
- **Precondición:** Han finalizado los 10 turnos del ciclo  
- **Disparador:** Fin del ciclo T1-T10  

**Flujo principal:**  
1. El sistema suma todos los cupos perdidos del ciclo  
2. El sistema crea un Turno Carroña con capacidad = total perdido  
3. El sistema asigna los cupos a los primeros estudiantes de la cola (FIFO)  
4. El sistema genera QR y notifica a los estudiantes  
5. El sistema gestiona la confirmación (90s) y validación  

**Flujo alternativo:** No hay cupos perdidos → no se crea Turno Carroña  
**Postcondición:** Cupos del Carroña asignados y validados  

---

### Módulo 3: Validación + Administración + Monitoreo (Integrante 3)

**Caso de Uso 7: Validar ingreso al comedor**  
- **Actor:** Personal del comedor  
- **Objetivo:** Verificar la identidad del estudiante y permitir el ingreso  
- **Precondición:** Estudiante tiene turno reservado (normal o carroña)  
- **Disparador:** Estudiante presenta QR en el comedor  

**Flujo principal:**  
1. El personal escanea el QR del estudiante  
2. El sistema muestra los datos y la foto del estudiante  
3. El personal compara la foto con el rostro real  
4. El personal presiona "Validar ingreso"  
5. El sistema marca el turno como usado  
6. El estudiante ingresa al comedor  

**Flujo alternativo:** Foto no coincide → acceso denegado  
**Postcondición:** Estudiante registrado como atendido  
**Excepción:** QR inválido o expirado → mensaje "QR no válido"  

---

**Caso de Uso 8: Configurar parámetros del sistema**  
- **Actor:** Administrador  
- **Objetivo:** Definir X (intervalo entre turnos) e Y (cupos por turno)  
- **Precondición:** Administrador autenticado  
- **Disparador:** Administrador accede al panel de configuración  

**Flujo principal:**  
1. El administrador ingresa el valor de X (minutos)  
2. El administrador ingresa el valor de Y (cupos)  
3. El administrador guarda la configuración  
4. El sistema actualiza los parámetros  

**Flujo alternativo:** Valores inválidos → mensaje de error  
**Postcondición:** Sistema opera con nueva configuración  
**Excepción:** Error de guardado → mensaje "Error al guardar"  

---

**Caso de Uso 9: Activar/Desactivar el sistema**  
- **Actor:** Administrador  
- **Objetivo:** Habilitar o deshabilitar el acceso a la cola virtual  
- **Precondición:** Administrador autenticado  
- **Disparador:** Administrador cambia el estado del sistema  

**Flujo principal:**  
1. El administrador selecciona "Activar" o "Desactivar"  
2. El sistema cambia el estado global  
3. Si está desactivado, no permite nuevos ingresos a cola  

**Postcondición:** Sistema activo o inactivo según selección  

---

**Caso de Uso 10: Visualizar monitoreo y estadísticas**  
- **Actor:** Administrador  
- **Objetivo:** Ver el estado de la cola y métricas de uso  
- **Precondición:** Administrador autenticado  
- **Disparador:** Administrador accede al dashboard  

**Flujo principal:**  
1. El sistema muestra la cola en tiempo real  
2. El sistema muestra estadísticas de uso (estudiantes atendidos, cupos perdidos, etc.)  
3. El sistema actualiza los datos automáticamente  

**Postcondición:** Administrador informado del estado del sistema  

---

# 4. ESPECIFICACIÓN DE REQUISITOS NO FUNCIONALES

## 4.1 Atributos de Calidad

| Atributo       | Descripción                                             | Criterio medible                                                                                 |
|----------------|---------------------------------------------------------|-------------------------------------------------------------------------------------------------|
| Rendimiento    | El sistema debe responder rápidamente a las acciones de los usuarios | - Mostrar posición en menos de 1 segundo  <br>- Notificación entregada en menos de 3 segundos  <br>- Escaneo QR procesado en menos de 2 segundos |
| Disponibilidad | El sistema debe estar operativo durante el horario del comedor | - Disponibilidad del 99.5% en horario crítico (7:00-17:00)  <br>- Tolerancia a fallos con réplica de base de datos |
| Escalabilidad  | El sistema debe soportar picos de demanda                | - Soporte para 500 estudiantes concurrentes  <br>- Soporte para 200 ingresos a cola por minuto  <br>- Arquitectura horizontalmente escalable |
| Seguridad      | El sistema debe proteger los datos y prevenir fraudes    | - Autenticación solo con dominio institucional  <br>- Foto biométrica almacenada encriptada  <br>- Registro de auditoría para cada validación  <br>- Detección de múltiples cuentas por fingerprint |
| Usabilidad     | El sistema debe ser fácil de usar para todos los perfiles | - Ingreso a cola en menos de 3 clics  <br>- Pantallas adaptadas a móviles y tablets  <br>- Contador visual de 90 segundos en confirmación |

---

## 4.2 Restricciones Técnicas y Normativas

| Tipo       | Restricción               | Descripción                                                     |
|------------|--------------------------|-----------------------------------------------------------------|
| Técnica    | Integración con Google   | El sistema debe usar Google OAuth para autenticación            |
| Técnica    | Compatibilidad de navegadores | Funcionar en Chrome, Firefox, Safari (últimas 2 versiones)   |
| Técnica    | Infraestructura          | Debe funcionar en servidores institucionales o cloud            |
| Normativa  | Protección de datos      | Cumplir con Ley de Protección de Datos Personales (fotos biométricas) |
| Normativa  | Registro de auditoría    | Mantener logs de accesos y validaciones por 6 meses             |
