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

- Existen múltiples puntos (puerta 3 y 5)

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

# 3. REQUISITOS FUNCIONALES

## 3.1 Módulos (3 integrantes)

| Módulo | Responsable |
|---|---|
| Gestión de turnos | Integrante 1 |
| Reservas de estudiantes | Integrante 2 |
| Atención y validación | Integrante 3 |

## 3.2 Casos de uso

### CU-01: Reservar turno

- **Actor:** Estudiante

- **Objetivo:** Obtener turno

- **Precondición:** Turnos disponibles

**Flujo principal:**

1. Ver turnos

2. Seleccionar horario

3. Confirmar

4. Sistema asigna turno

**Flujo alternativo:**

- Sin cupo: mostrar mensaje

**Postcondición:** Turno registrado

### CU-02: Validar turno

- **Actor:** Personal

**Flujo:**

1. Solicitar turno

2. Verificar en sistema

3. Autorizar ingreso

### CU-03: Gestionar turnos

- **Actor:** Administrador

**Flujo:**

1. Crear turnos

2. Definir capacidad

3. Publicar

---

# 4. REQUISITOS NO FUNCIONALES

**Rendimiento**

- Respuesta menor a 2 segundos

**Disponibilidad**

- 99% en horario de comedor

**Escalabilidad**

- 500 usuarios concurrentes

**Seguridad**

- Login por roles

- Control de acceso

**Usabilidad**

- Reserva en máximo 3 pasos

## Restricciones

- Conectividad variable

- Uso de dispositivos móviles

---

# 5. PROTOTIPO DE INTERFACES

## Estudiante

- **P1: Ver turnos** - lista de horarios

- **P2: Reservar** - seleccionar turno

- **P3: Confirmación** - ver turno asignado

## Personal

- **P4: Validar turno** - verificar estudiante

## Administrador

- **P5: Crear turnos** - definir horarios

## Notas

- Alta concurrencia en consulta de turnos

- La validación requiere rapidez
