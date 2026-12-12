# Arquitectura de ComedorUNI

Punto de entrada a la documentación de arquitectura. Resume cada decisión en una línea y enlaza al documento que la sostiene. La revisión de la Entrega 1 observó que este archivo no existía.

## El sistema en un párrafo

ComedorUNI digitaliza los turnos del comedor universitario de la UNI. El estudiante inicia sesión con el Portal Alumnos UNI, se verifica con su foto, pide turno para el almuerzo o la cena, sigue su posición por WebSocket y confirma cuando lo llaman. El sistema no asigna más turnos que raciones y no da dos turnos al mismo estudiante en el mismo servicio. Ficha completa: [ficha-del-sistema.md](ficha-del-sistema.md).

## Estilo y despliegue

- **Monolito modular** en un solo proceso FastAPI, con workers y consumidores como tareas `asyncio`: [ADR-002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md).
- **Varios workers de Uvicorn** coordinados por Redis: Pub/Sub para los WebSockets y lock para las tareas periódicas: [ADR-004](adr/ADR-004-websockets-y-tareas-entre-workers.md).
- **Un comando** levanta todo desde un clon limpio: `docker compose up --build` (backend con 4 workers, PostgreSQL, Redis y RabbitMQ). Ver el [README](../README.md).

## Módulos (Partición B)

| Módulo | Capacidad | Dónde está |
| --- | --- | --- |
| Identidad | Login por el portal, biometría y sesión en Redis | `backend/src/modules/identidad` |
| Colas | Reserva, posición, llamado, confirmación y vencimiento | `backend/src/modules/colas` |
| Oferta | Configuración de horarios y raciones; menú del día con API contractual | `backend/src/modules/oferta` |
| Avisos | Push al estudiante desde los eventos `turno.*` | `backend/src/modules/avisos` |
| Seguimiento | Historial y auditoría de turnos y consultas de menú | `backend/src/modules/seguimiento` |

Por qué esta partición y no la de carpetas heredadas: [particiones.md](particiones.md). Los módulos se declaran en `pyproject.toml`.

## Reglas que el build hace cumplir

`.importlinter`, cuatro contratos que corren en la CI:

1. `regla_dominio`: el dominio de Colas no importa framework, `shared` ni infraestructura.
2. `dominio_menu_independiente_de_adaptadores`: lo mismo para el dominio del Menú.
3. `fronteras_entre_modulos`: los cinco módulos son independientes; única excepción, Colas valida la sesión contra Identidad.
4. `shared_no_conoce_modulos`: `shared` no importa ningún módulo.

Evidencia del build en rojo y en verde: [arquitectura/README.md](arquitectura/README.md).

## Decisiones (ADR)

| ADR | Decisión |
| --- | --- |
| [001](adr/ADR-001-backend-url-configuration.md) | URL del backend por variables `EXPO_PUBLIC_*` con configuración remota |
| [002](adr/ADR-002-estilo-arquitectonico-monolito-modular.md) | Monolito modular; puertos y adaptadores solo donde hay reglas críticas (revisión del 12/12) |
| [003](adr/ADR-003-control-concurrencia-asignacion-turnos.md) | Reserva bajo `FOR UPDATE` del turno del día, con la regla en el dominio |
| [004](adr/ADR-004-websockets-y-tareas-entre-workers.md) | Redis Pub/Sub para WebSockets y lock de líder para tareas con varios workers |

## Calidad, contratos y evolución

| Tema | Documento |
| --- | --- |
| Escenarios de calidad, responsables y prioridad | [escenarios.md](escenarios.md) |
| Modelo C4 (generado desde `workspace.dsl`) | [c4/README.md](c4/README.md) |
| Rodaja vertical de la reserva | [rodaja-vertical-trazabilidad.md](rodaja-vertical-trazabilidad.md) |
| Contrato OpenAPI de `GET /v1/menu` y acta con el Equipo 2 | [api/README.md](api/README.md) |
| Eventos `turno.*` y `MenuConsultado` | [api/eventos.md](api/eventos.md) |
| Resiliencia ante caídas de RabbitMQ y PostgreSQL | [resiliencia.md](resiliencia.md) |
| Medición de carga y mejora a 4 workers | [mediciones/informe.md](mediciones/informe.md) |
| Deuda técnica y refactorización | [deuda.md](deuda.md) |
| Seguridad: CORS y auditoría de dependencias | [arquitectura/evidencias-seguridad/README.md](arquitectura/evidencias-seguridad/README.md) |
| Bitácora de uso de IA | [bitacora-ia.md](bitacora-ia.md) |
| Convención de ramas, commits y PR | [CONTRIBUTING.md](../CONTRIBUTING.md) |
