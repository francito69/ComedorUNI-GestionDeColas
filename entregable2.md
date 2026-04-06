# PARTE 1: ATRIBUTOS DE CALIDAD

## 1. Rendimiento

### Por qué es relevante

El sistema se usa en horas pico (almuerzo), con muchos estudiantes simultáneamente entrando a la cola.

### Riesgo si no se cumple

- lentitud → estudiantes pierden cupos
- caída → caos en el comedor

### Impacto en otros atributos

- mejorar rendimiento → puede reducir seguridad (menos validaciones)
- mejorar rendimiento → aumenta complejidad (↓ mantenibilidad)

### Tácticas

- uso de caché (posición en cola)
- procesamiento asíncrono (notificaciones)
- consultas optimizadas

---

## 2. Disponibilidad

### Por qué es relevante

El sistema debe estar activo justo en horas críticas (12:00–14:00)

### Riesgo

- si cae → vuelven filas físicas
- pérdida total del sistema

### Impacto

- alta disponibilidad → ↑ costo
- alta disponibilidad → ↑ complejidad

### Tácticas

- servidores redundantes
- fallback manual (QR alternativo o lista)

---

## 3. Seguridad

### Por qué es relevante

Evitar:

- suplantación (usar QR de otro)
- múltiples cuentas

### Riesgo

- fraude masivo
- pérdida de confianza

### Impacto

- más seguridad → menos usabilidad (fricción)
- más seguridad → más procesamiento

### Tácticas

- autenticación institucional
- QR único + expiración
- validación con foto

---

## 4. Usabilidad

### Por qué es relevante

Usuarios = estudiantes apurados, no van a "aprender" tu app

### Riesgo

- no entienden → no usan
- vuelven al sistema informal

### Impacto

- más simple → menos seguridad
- más simple → menos control

### Tácticas

- flujo de 1–2 pasos
- feedback claro ("estás en posición X")
- notificaciones simples

---

## 5. Escalabilidad

### Por qué es relevante

Puede crecer:

- más alumnos
- más facultades

### Riesgo

- sistema colapsa en picos
- mala experiencia

### Impacto

- escalabilidad → ↑ costo
- escalabilidad → ↑ complejidad

### Tácticas

- arquitectura modular
- separación backend/frontend
- colas de procesamiento

---

## 6. Mantenibilidad

### Por qué es relevante

El sistema va a cambiar:

- reglas de turnos
- cantidad de cupos
- políticas

### Riesgo

- cambios lentos
- errores al modificar

### Impacto

- más mantenible → más abstracción
- más mantenible → más diseño inicial

### Tácticas

- modularización (cola, turnos, validación)
- separación de lógica de negocio

---

# PARTE 2: ESCENARIOS DE CALIDAD

## RENDIMIENTO

| Campo     | Valor                                           |
| --------- | ----------------------------------------------- |
| Fuente    | Estudiantes                                     |
| Estímulo  | 300 usuarios ingresan simultáneamente a la cola |
| Artefacto | Módulo de cola virtual                          |
| Entorno   | Hora pico (12:00)                               |
| Respuesta | El sistema procesa las solicitudes sin errores  |
| Medida    | Tiempo de respuesta < 2 segundos (95%)          |

---

## DISPONIBILIDAD

| Campo     | Valor                                   |
| --------- | --------------------------------------- |
| Fuente    | Servidor                                |
| Estímulo  | Caída del servidor principal            |
| Artefacto | Backend del sistema                     |
| Entorno   | Hora pico                               |
| Respuesta | Cambio automático a servidor secundario |
| Medida    | Recuperación < 30 segundos              |

---

## SEGURIDAD

| Campo     | Valor                                 |
| --------- | ------------------------------------- |
| Fuente    | Usuario malicioso                     |
| Estímulo  | Intento de usar QR de otro estudiante |
| Artefacto | Módulo de validación                  |
| Entorno   | Entrada al comedor                    |
| Respuesta | Se bloquea acceso y registra intento  |
| Medida    | 100% de accesos inválidos rechazados  |

---

## USABILIDAD

| Campo     | Valor                             |
| --------- | --------------------------------- |
| Fuente    | Estudiante nuevo                  |
| Estímulo  | Uso por primera vez               |
| Artefacto | App móvil                         |
| Entorno   | Sin capacitación                  |
| Respuesta | El usuario logra entrar a la cola |
| Medida    | Flujo completado en ≤ 2 pasos     |

---

## ESCALABILIDAD

| Campo     | Valor                               |
| --------- | ----------------------------------- |
| Fuente    | Crecimiento del sistema             |
| Estímulo  | Duplicación de usuarios             |
| Artefacto | Infraestructura                     |
| Entorno   | Uso normal                          |
| Respuesta | Sistema mantiene rendimiento        |
| Medida    | Tiempo < 3 segundos con doble carga |

---

## MANTENIBILIDAD

| Campo     | Valor                               |
| --------- | ----------------------------------- |
| Fuente    | Administrador                       |
| Estímulo  | Cambio en número de turnos          |
| Artefacto | Módulo de configuración             |
| Entorno   | Operación normal                    |
| Respuesta | Se ajusta sin afectar otros módulos |
| Medida    | Cambio en < 2 horas sin errores     |
