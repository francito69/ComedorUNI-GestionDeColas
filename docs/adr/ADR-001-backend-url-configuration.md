# ADR-001 — Configuración de conexión del frontend

- Estado: decisión original aceptada; implementación ampliada con configuración remota y pendientes descritos abajo.
- Fecha original: 2026-09-20.
- Revisión contra el código: 2026-11-22.
- Alcance: configuración operativa de las conexiones HTTP y WebSocket de la aplicación Expo. No cambia la partición de módulos ni el modelo de dominio.

## Contexto

El frontend utilizaba una URL de ngrok fija para conectarse al backend. Cambiar de entorno exigía editar el código y el cierre del túnel invalidaba esa dirección. La decisión original introdujo variables de entorno como alternativa a esa dirección fija.

El código actual de [api.ts](../../frontend/src/constants/api.ts) incorpora además una caché de SecureStore y una consulta a un Gist cuya URL está escrita en el código. Por tanto, las variables de entorno son valores iniciales de respaldo, y no la única fuente de configuración. Esta revisión documenta ese comportamiento sin atribuir al equipo una aprobación histórica de las alternativas analizadas aquí.

## Alternativas evaluadas en esta revisión

| Alternativa | Ventaja | Coste o límite | Situación |
| --- | --- | --- | --- |
| Dirección del backend fija en el código | No requiere preparar configuración externa. | Cambiar el túnel o entorno exige modificar código y redistribuir la app. | Era el problema de partida; la URL de conexión ya no se define de esta forma. La dirección del Gist sí sigue fija. |
| Solo variables de entorno de Expo | Explicita los destinos por entorno y evita depender de un servicio de descubrimiento al arrancar. | Un cambio de destino requiere actualizar el valor incorporado al bundle; no resuelve por sí solo la rotación del túnel para apps ya distribuidas. | Es la decisión original y sigue siendo el respaldo inicial, pero no describe toda la implementación actual. |
| Variables de respaldo, caché y configuración remota | Permite actualizar la dirección del túnel sin editar cada consumidor de la URL y reutiliza el último destino guardado. | Introduce dependencia del Gist, caché potencialmente obsoleta, espera de red y necesidad de controlar la fuente de configuración. | Es el mecanismo implementado actualmente; su precedencia se detalla abajo. |
| Nombre DNS estable para el backend | Evita que la app tenga que descubrir cada dirección temporal. | Requiere disponer y operar un endpoint estable y su despliegue. | Alternativa futura si existe esa infraestructura; no se afirma que esté provisionada. |

La selección de configuración remota responde en el código a la rotación de túneles. Este ADR tiene alcance operativo limitado; las decisiones estructurales se documentan en [ADR-002](ADR-002-estilo-arquitectonico-monolito-modular.md) y [ADR-003](ADR-003-control-concurrencia-asignacion-turnos.md).

## Decisión original y comportamiento implementado

Se conservan `EXPO_PUBLIC_API_URL` y `EXPO_PUBLIC_WS_URL` como configuración inicial del frontend, con respaldo a `http://localhost:8000` y `ws://localhost:8000`. No se consideran secretos: la aplicación cliente necesita conocer estas direcciones.

La precedencia real de `initRemoteConfig` es la siguiente:

1. Al cargar `api.ts`, se inicializan `API_URL` y `WS_URL` desde las variables anteriores o sus valores de localhost, eliminando una barra final.
2. Se intenta leer `cached_backend_base_url` de SecureStore. Si contiene una dirección HTTP o HTTPS aceptada por `applyBaseUrl`, reemplaza `API_URL`; `WS_URL` se deriva de la misma base cambiando `http` por `ws`.
3. Se consulta el Gist indicado por `REMOTE_CONFIG_URL`, con un temporizador de aborto de 4000 ms. Si responde correctamente y su texto pasa la comprobación anterior, reemplaza las URL y se intenta guardar esa base en la caché.
4. Si la lectura remota falla o devuelve una dirección no aceptada, se conserva el último valor aplicado: caché válida o respaldo inicial. Un error al guardar la caché no deshace la URL remota ya aplicada.

En consecuencia, el destino remoto válido tiene prioridad sobre la caché y esta sobre las variables de respaldo. Cuando se aplica una base desde caché o red, también se reemplaza el valor inicial de `EXPO_PUBLIC_WS_URL`. El Gist no aporta una URL WebSocket independiente.

`API_URL` y `WS_URL` se exportan como variables reasignables. `NGROK_HEADERS`, en cambio, es un objeto construido al cargar el módulo: la condición que añade `ngrok-skip-browser-warning` no se recalcula cuando cambia la configuración remota.

## Configuración local reproducible

El proyecto Expo vive en `frontend/src`, donde se encuentran `package.json` y `app.json`. El archivo `.env` del frontend vive en `frontend/src/.env`; no se usa el `.env` de la raíz del repositorio para configurar esta app.

Desde la raíz del repositorio, si aún no existe la configuración local:

```powershell
Copy-Item frontend/src/.env.example frontend/src/.env
```

El [archivo de ejemplo](../../frontend/src/.env.example) contiene únicamente direcciones de desarrollo y se permite expresamente en `.gitignore`. El archivo `.env` real permanece ignorado. Ajustar estos valores al backend accesible desde el dispositivo:

```dotenv
EXPO_PUBLIC_API_URL=http://localhost:8000
EXPO_PUBLIC_WS_URL=ws://localhost:8000
```

En un teléfono físico, localhost se refiere al propio teléfono; para un backend en la computadora se necesita su dirección accesible desde la red del dispositivo. Después de cambiar variables, reiniciar Expo y recargar la aplicación para que use el bundle actualizado.

**Límite actual:** Copiar y editar `.env` no desactiva el Gist ni borra la caché. Este procedimiento establece el respaldo, sin garantizar que sea el destino final. El control explícito de configuración remota por entorno sigue pendiente.

## Consecuencias

- Los consumidores pueden utilizar `API_URL` y `WS_URL` sin incluir individualmente la dirección del túnel.
- Una respuesta remota válida puede actualizar el destino de una app distribuida; si no está disponible, puede mantenerse la última base guardada.
- La app depende de una fuente remota fija y de la vigencia de la caché. No existe una selección explícita de entornos para desactivar ese reemplazo.
- `applyBaseUrl` solo comprueba el prefijo HTTP o HTTPS; no restringe el destino a una lista de hosts ni exige HTTPS. La fuente remota y sus permisos determinan quién puede cambiar el destino de las solicitudes.
- El temporizador de 4000 ms corresponde al intento remoto; no demuestra un límite total medido del arranque ni de la lectura de SecureStore.
- Usar localhost como respaldo facilita el desarrollo en la misma máquina, sin constituir una configuración de producción ni una garantía de conectividad móvil.

## Verificación y pendientes

Esta revisión se verificó por lectura de `api.ts`, [app/_layout.tsx](../../frontend/src/app/_layout.tsx), `package.json`, `app.json` y las reglas de Git. No se ejecutó la aplicación móvil ni se comprobó el contenido actual del Gist.

`RootLayout` llama a `initRemoteConfig` desde un efecto y espera su resultado antes de ocultar el splash. Sin embargo, devuelve el árbol de navegación sin una condición de espera: no se acredita que todos los efectos de las pantallas esperen a la configuración. Los comentarios del código que prometen impedir cualquier solicitud anterior a su resolución no bastan como evidencia.

Quedan pendientes la selección explícita de configuración remota por entorno, las pruebas de precedencia y fallo, la coordinación efectiva del arranque y la actualización de cabeceras cuando cambia el destino. No se presentan como resueltos por este cambio documental.
