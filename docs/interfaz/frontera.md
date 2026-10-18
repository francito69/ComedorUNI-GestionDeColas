# Interfaz — flujos, boceto y frontera (Semana 07)

## Nota honesta sobre los pasos 1, 4 y 5

Los pasos 1 (discusión en equipo sin computadora), 4 (bocetos **a mano, en
papel**, sin herramientas de diseño) y 5 (recorrido cognitivo con **otro
equipo real**) son actividades presenciales/humanas por diseño del laboratorio.
No los resolví yo por el equipo: no hay forma honesta de simular una discusión
que no pasó, dibujar "a mano" desde una IA, o inventar el acta de un recorrido
que otro equipo nunca hizo. Esta parte del archivo deja listo el material para
que el equipo haga esos tres pasos en la próxima sesión presencial (o los haga
ahora, con esto como punto de partida), y documenta en serio lo que sí se puede
resolver sin estar en el aula: el paso 6 (frontera interfaz/dominio) sobre los
flujos reales de ComedorUNI.

## Los tres flujos (listos para bocetar en papel)

### Flujo 1 — Unirse a la cola
1. El estudiante inicia sesión: la app abre un WebView hacia el Portal Alumnos
   UNI, scrapea el HTML y lo manda al backend (`POST /parse-data`).
2. Toca "Unirse a la cola" en `home.tsx`, que llama `POST /queue/join` con su
   `sid`.
3. El backend valida la sesión, verifica cupos y asigna el turno, devolviendo
   el número y la posición en la cola.

### Flujo 2 — Verificación biométrica
1. El estudiante llega al comedor y abre la pantalla de verificación.
2. La app captura una foto y la envía a `POST /verify-biometric` junto con su
   `sid`.
3. El backend compara la foto contra la foto vigente del Portal Alumnos
   (DeepFace/Facenet) y confirma o rechaza la identidad.

### Flujo 3 — Ser llamado y confirmar presencia
1. El estudiante mantiene abierto el WebSocket `/queue/ws/{sid}` mientras
   espera.
2. Cuando le toca, el worker de inactividad marca su turno `LLAMADO` y le
   envía un mensaje por WebSocket (más push si la app está cerrada).
3. El estudiante confirma presencia dentro de 3 minutos, o el turno se
   cancela automáticamente y se reasigna.

Para el boceto en papel: una pantalla por paso, con el estado visible en cada
una (qué ve el estudiante, qué puede tocar, qué pasa si no responde a tiempo).

## Frontera: qué valida la interfaz, qué valida el dominio

Prueba aplicada a cada fila: si se llama al caso de uso saltando la pantalla
(por ejemplo desde una prueba automatizada), ¿el sistema sigue siendo
correcto? Si la respuesta es no, la regla estaba mal puesta en la interfaz.

| Lo valida la interfaz (forma) | Lo valida el dominio (significado) |
|---|---|
| Que el `sid` no esté vacío y la foto tenga formato válido (base64). | Que el `sid` corresponda a una sesión activa en Redis y la foto coincida biométricamente con la registrada en el Portal Alumnos. |
| Que el tipo de turno solicitado (`ALMUERZO`/`CENA`) sea uno de los valores permitidos. | Que ese turno esté realmente activo en el horario actual y tenga raciones disponibles. |
| Que los campos del formulario de configuración (horarios, raciones, menú) no estén vacíos. | Que el estudiante no tenga ya un turno activo en ese bloque (índice único parcial en PostgreSQL) y que las raciones usadas no superen el máximo configurado. |
| Que el botón "Unirse a la cola" solo aparezca si hay un `activeService` cargado (evita el POST si la pantalla ya sabe que no hay turno abierto). | Que, aunque la interfaz falle en ocultarlo o alguien llame al endpoint directo, `GET /queue/active-service` y `POST /queue/join` vuelvan a chequear el horario real contra `turno_dia` — la interfaz es comodidad, no es la única barrera. |

La última fila es la que más importa de esta semana: confirma algo que ya
quedó resuelto en una sesión anterior del proyecto (ver bitácora) — el backend
rechaza `POST /queue/join` fuera de horario aunque alguien se salte la app y
llame a la API directo, exactamente porque esa regla vive en el dominio
(`get_turnos_dia_activos`), no en el botón.
