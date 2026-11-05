# Particiones del sistema — ComedorUNI

Dos formas de partir el backend en módulos, confrontadas con los cinco escenarios de [`escenarios.md`](escenarios.md). **Elegida: Partición B.**

## Partición A — la obvia

Sigue las carpetas que ya existían en `backend/src/modules`. Original en papel: [`particion-a.jpeg`](assets/img/particion-a.jpeg).

| Módulo | Contiene | Tablas |
|---|---|---|
| Auth | Login, biometría, sesión | `estudiantes` |
| Config | Horarios, raciones | `turnos_config` |
| Menu | Menú del día | `menu_dia`, `menu_platos` |
| Queues | Pedir, confirmar, salir, worker | `turnos`, `turno_dia`, `estudiantes`, `turnos_config` |
| Reassignment | Llamar al siguiente | `turnos`, `turno_dia`, `estudiantes`, `turnos_config` |
| Notifications | Push | — |
| Tracking | Historial | `historial_*` |
| Shared | Redis, db, RabbitMQ | — |

## Partición B — por capacidades del negocio

Original en papel: [`particion-b.jpg`](assets/img/particion-b.jpg).

| Módulo | Contiene | Tablas |
|---|---|---|
| Identidad | `auth` | `estudiantes` |
| Colas | Pedir, confirmar, salir, llamar al siguiente | `turnos`, `turno_dia` |
| Oferta | `config` + `menu` | `turnos_config`, `menu_*` |
| Avisos | `notifications` | — |
| Seguimiento | `tracking` | `historial_*` |

B corta distinto de A en dos puntos: junta `queues` con `reassignment`, y junta `config` con `menu`. `shared` sigue existiendo como infraestructura común, sin lógica de negocio.

### Rastros que sustentan B

| Rastro | Qué se encontró |
|---|---|
| La palabra cambia | "Turno" significa tres cosas: el bloque que define el comedor (`turnos_config`), su apertura en una fecha (`turno_dia`) y el lugar de un estudiante en la cola (`turnos`). Las dos últimas son de Colas; la primera es de Oferta. |
| Cambian juntas | En `git log -n 30`, el commit `b189c5f` modifica juntos `manager.py`, `router.py`, `service.py` y `worker.py` de `queues`. La evidencia es débil para el resto: el historial reciente casi no toca otros módulos. |
| Dueño distinto | Horarios, raciones y menú los define la administración del comedor. La cola la usan los estudiantes durante el servicio. |
| Ciclos distintos | `turnos` cambia sin parar en hora pico. `turnos_config` y el menú cambian rara vez. |

Refuerzo desde el código: `queues` importaba `reassignment.service` desde `router.py` y `worker.py`, y ambos escriben en `turnos`. `config/router.py` importaba `menu`. Esas dos dependencias quedan dentro de un módulo en B.

## Confrontación con los escenarios

Preguntas: **P1** ¿cuántos módulos toca cumplirlo? · **P2** ¿necesita datos del otro lado? · **P3** ¿el módulo puede escalar solo? · **P4** ¿se puede probar sin levantar todo?

| Escenario | Pregunta | Partición A | Partición B |
|---|---|---|---|
| **E1** Asignación atómica de cupos | P1 | 1 (Queues) | 1 (Colas) |
| | P2 | Sí: lee `turnos_config` por SQL directo | Sí: igual, lee `turnos_config` de Oferta |
| | P3 | Sí, Queues recibe la carga | Sí, Colas recibe la carga |
| | P4 | Sí: puerto y adaptador en memoria | Sí: puerto y adaptador en memoria |
| **E2** Turnos duplicados | P1 | 1 (Queues) | 1 (Colas) |
| | P2 | Sí: busca el id en `estudiantes` | Sí: igual, y aquí `estudiantes` es de Identidad |
| | P3 | Sí | Sí |
| | P4 | Parcial: el índice único exige PostgreSQL | Parcial: igual |
| **E3** Worker ante caída de RabbitMQ | P1 | 2 (Queues y Reassignment) | 1 (Colas) |
| | P2 | Sí: ambos escriben `turnos` | No: `turnos` queda en un solo módulo; Avisos y Seguimiento reciben eventos |
| | P3 | No: la carga cae en dos módulos | Sí |
| | P4 | Sí, con doble de `publish` | Sí, con doble de `publish` |
| **E4** Notificaciones con 3 réplicas | P1 | 2 (Queues y Reassignment, que produce el cambio de estado) | 1 (Colas), más `shared/ws_bus` |
| | P2 | No | No |
| | P3 | Parcial: los WebSockets viven en Queues | Parcial: viven en Colas y escalan junto con la asignación |
| | P4 | Sí, con doble del bus | Sí, con doble del bus |
| **E5** CORS y dependencias | P1 | 0: está en `main.py` y `requirements.txt` | 0: igual |
| | P2 | No | No |
| | P3 | No aplica | No aplica |
| | P4 | Sí | Sí |

**Lectura del cuadro:** E1, E2 y E5 no separan las particiones. La diferencia está en E3 y E4: A reparte el flujo de "llamar al siguiente" en dos módulos y B lo deja en uno. En ambas, E1 y E2 siguen leyendo tablas ajenas por SQL.

### Señales de monolito distribuido

| Señal | A | B |
|---|---|---|
| Módulos que siempre se despliegan juntos | Queues y Reassignment | No entre módulos de negocio |
| Cadenas de llamadas síncronas entre módulos | Queues → Reassignment en cada llamado | Solo Colas → Identidad para validar la sesión |
| Base de datos compartida | Sí, y Queues y Reassignment escriben la misma tabla | Sí, pero cada tabla tiene un único módulo que la escribe, salvo `push_token` en `estudiantes` |
| Cambios coordinados entre módulos | Sí, el ciclo de vida del turno cruza dos módulos | No en el ciclo de vida del turno |

A provoca las cuatro señales. B conserva la base compartida: se acepta porque ADR-002 mantiene un monolito modular con un solo despliegue. Si un módulo se separara como servicio, esa señal pasaría a ser un problema real.

## Elección: Partición B

**Por qué se descarta A.** Separa en dos módulos una sola capacidad: Queues y Reassignment escriben `turnos`, y ninguno puede cambiar el ciclo de vida del turno sin el otro. La frontera corta por el medio en E3 y E4, y un contrato entre ambos solo formalizaría ese acoplamiento.

**Qué gana.**
- El ciclo de vida del turno vive en un módulo, y E3 y E4 se cumplen sin cruzar fronteras.
- De cinco módulos, solo queda una dependencia directa: Colas → Identidad, declarada en `.importlinter`.
- Lo que cambia poco (Oferta) queda separado de lo que cambia mucho (Colas).

**Qué pierde.**
- Colas queda más grande: la asignación y el llamado ya no pueden evolucionar por separado.
- Los WebSockets escalan junto con la asignación, no por su cuenta.
- La frontera todavía no cubre los datos: Colas lee `turnos_config` y `estudiantes` por SQL y escribe `estudiantes.push_token`. `import-linter` no detecta eso.
- Oferta junta `config` y `menu`, que no siempre cambiarán por las mismas razones.

**Qué tendría que pasar para cambiar de idea.**
- Que la reasignación necesite otro ritmo de despliegue o de escalado que la asignación, por ejemplo si la prueba de E4 no llega a 500 ms con Colas completo: se separaría el llamado o los WebSockets.
- Que `config` y `menu` pasen a tener dueños distintos: Oferta se dividiría.
- Que el sistema pase a varios despliegues: habría que dar a cada módulo sus propias tablas antes de partir nada.

## Cómo quedó en el build

| Pieza | Dónde |
|---|---|
| Módulos declarados | [`pyproject.toml`](../pyproject.toml) |
| Fronteras | [`.importlinter`](../.importlinter): `regla_dominio`, `fronteras_entre_modulos`, `shared_no_conoce_modulos` |
| Código | `backend/src/modules/{identidad,colas,oferta,avisos,seguimiento}` |
| Build en rojo con import prohibido | [`build-rojo-frontera.png`](assets/img/build-rojo-frontera.png) |
| Build en verde sin él | [`build-verde-frontera.png`](assets/img/build-verde-frontera.png) |

`reassignment/service.py` pasó a `colas/reasignacion.py`. La carpeta `shifts` se eliminó porque solo tenía un `__init__.py` vacío.
