1. 📌 DESCRIPCIÓN DEL PROCESO
________________________________________
🧠 1.1 **Contexto**
El proceso del comedor universitario pertenece al área de bienestar estudiantil de la Universidad Nacional de Ingeniería. Su función es brindar alimentación a los estudiantes mediante un sistema de turnos presenciales distribuidos en dos puntos de atención: puerta 3 y puerta 5.

Actualmente, el proceso se realiza de forma manual, sin soporte digital.
________________________________________
🎯 1.2 Propósito del proceso
Organizar la atención de estudiantes para el servicio de alimentación.
👉 Valor generado:
•	acceso a alimentación 
•	distribución de estudiantes por horarios 
•	control básico de flujo 
________________________________________
🔲 1.3 Alcance
Inicio:
Asignación de turnos presenciales
Fin:
Entrega del alimento al estudiante
Fuera del alcance:
•	preparación de alimentos 
•	logística de insumos 
________________________________________
📥 1.4 Entradas
•	estudiantes 
•	horarios de atención 
•	capacidad del comedor 
•	menú diario 
________________________________________
📤 1.5 Salidas
•	estudiantes atendidos 
•	consumo diario 
•	ocupación por turno 
________________________________________
👥 1.6 Actores
Actor	Rol
Estudiante	Solicita turno y recibe atención
Personal comedor	Entrega turnos y atiende
Administrador	Define horarios y capacidad
________________________________________
📜 1.7 Reglas de negocio
•	Los turnos se asignan presencialmente 
•	Existen múltiples puntos (puerta 3 y 5) 
•	Cada turno corresponde a un intervalo de tiempo 
•	Un estudiante puede acceder dentro de su turno 
•	Si no asiste, otro puede ocupar su lugar 
________________________________________
🚨 1.8 Problemas actuales
•	Falta de centralización (puertas independientes) 
•	No hay visibilidad de turnos disponibles 
•	Incertidumbre en tiempos de espera 
•	No existe control digital 
•	Proceso manual 
________________________________________
📊 1.9 KPIs
•	Tiempo promedio de espera 
•	Número de estudiantes atendidos por turno 
•	Porcentaje de inasistencia 
•	Nivel de saturación por horario 
________________________________________
2. 🔄 DIAGRAMACIÓN DEL PROCESO
________________________________________
🧠 2.1 Modelo TO-BE
1.	Administrador define turnos (horarios) 
2.	Estudiante consulta disponibilidad 
3.	Estudiante reserva turno digital 
4.	Sistema asigna cupo 
5.	Estudiante asiste en horario 
6.	Personal valida turno 
7.	Se entrega alimento 
8.	Sistema registra atención 
________________________________________
📋 2.2 Tabla de actividades
ID	Actividad	Responsable	Entrada	Salida
A1	Definir turnos	Admin	Horarios	Turnos
A2	Consultar turnos	Estudiante	Sistema	Opciones
A3	Reservar turno	Estudiante	Selección	Turno asignado
A4	Validar turno	Personal	Estudiante	Validación
A5	Atender	Personal	Turno	Registro
________________________________________
📖 2.3 Glosario
•	Turno: intervalo de tiempo asignado 
•	Reserva: solicitud de turno 
•	Capacidad: límite por turno 
•	No-show: estudiante que no asiste 
________________________________________
3. ⚙️ REQUISITOS FUNCIONALES
________________________________________
🧩 3.1 Módulos (3 integrantes)
Módulo	Responsable
Gestión de turnos	Integrante 1
Reservas de estudiantes	Integrante 2
Atención y validación	Integrante 3
________________________________________
📌 3.2 Casos de uso
________________________________________
CU-01: Reservar turno
•	Actor: Estudiante 
•	Objetivo: Obtener turno 
Precondición: Turnos disponibles
Flujo principal:
1.	Ver turnos 
2.	Seleccionar horario 
3.	Confirmar 
4.	Sistema asigna turno 
Flujo alternativo:
•	Sin cupo → mensaje 
Postcondición: Turno registrado
________________________________________
CU-02: Validar turno
•	Actor: Personal 
Flujo:
1.	Solicitar turno 
2.	Verificar en sistema 
3.	Autorizar ingreso 
________________________________________
CU-03: Gestionar turnos
•	Actor: Administrador 
Flujo:
1.	Crear turnos 
2.	Definir capacidad 
3.	Publicar 
________________________________________
4. ⚙️ REQUISITOS NO FUNCIONALES
________________________________________
⚡ Rendimiento
•	Respuesta < 2 segundos 
📡 Disponibilidad
•	99% en horario de comedor 
📈 Escalabilidad
•	500 usuarios concurrentes 
🔐 Seguridad
•	Login por roles 
•	control de acceso 
🧠 Usabilidad
•	Reserva en máximo 3 pasos 
________________________________________
⚠️ Restricciones
•	conectividad variable 
•	uso de dispositivos móviles 
________________________________________
5. 📱 PROTOTIPO DE INTERFACES
________________________________________
🧑‍🎓 Estudiante
P1: Ver turnos
•	lista de horarios 
P2: Reservar
•	seleccionar turno 
P3: Confirmación
•	ver turno asignado 
________________________________________
👨‍🍳 Personal
P4: Validar turno
•	verificar estudiante 
________________________________________
🧑‍💼 Admin
P5: Crear turnos
•	definir horarios 
________________________________________
🧠 Notas
•	alta concurrencia en consulta de turnos 
•	validación requiere rapidez

