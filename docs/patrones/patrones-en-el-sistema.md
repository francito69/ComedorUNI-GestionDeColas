# Anexo — patrones que ya existen en ComedorUNI (Semana 07)

Complemento de los pasos 1 y 2, que trabajan sobre los fragmentos del
profesor. Aquí se aplicó el mismo lente al sistema propio: qué patrones **ya
están presentes** en el código, leyendo los módulos reales. Esto es lo que
encontramos, archivo por archivo.

## 1. Singleton
**Dónde:** `backend/src/shared/db.py` (pool de conexiones Postgres) y el
cliente Redis compartido.
**Por qué es Singleton:** una sola instancia global (`_pool`), creada de forma
perezosa la primera vez que se necesita, protegida con un lock de doble
verificación (`_pool_init_lock`) para que dos threads no creen dos pools
distintos al mismo tiempo (bug real que tuvimos y corregimos antes de esta
semana).

## 2. Proxy
**Dónde:** `_PooledConnectionProxy` en `shared/db.py`.
**Por qué es Proxy:** envuelve la conexión real de `psycopg2` y intercepta
`close()` para devolver la conexión al pool en vez de cerrarla físicamente.
El resto del código la usa como si fuera la conexión real (mismo `cursor()`,
mismo `commit()`), sin saber que hay una capa intermedia.

## 3. Command
**Dónde:** `backend/src/modules/queues/domain/casos_uso.py`, clase
`AsignarTurno`.
**Por qué es Command:** encapsula una acción completa como un objeto — recibe
su dependencia (`RepositorioTurnos`) en el constructor y expone un único
método `ejecutar()` que la dispara. Es la forma clásica del patrón (una
acción convertida en objeto con `execute()`), aunque en el mundo de Clean
Architecture se lo llame "caso de uso" en vez de "Command" — es el mismo
molde con otro nombre.

## 4. Strategy (vía Ports & Adapters)
**Dónde:** `backend/src/modules/queues/domain/puertos.py` define la interfaz
abstracta `RepositorioTurnos`; `infraestructura/adaptador_postgres.py` la
implementa contra la base real.
**Por qué es Strategy:** `AsignarTurno` no sabe ni le importa qué
implementación de `RepositorioTurnos` recibe — el mismo caso de uso funciona
con Postgres o con una implementación en memoria para tests, sin cambiar una
línea. Es exactamente el comportamiento intercambiable detrás de una interfaz
común que define Strategy; aquí llega envuelto en el nombre de "arquitectura
hexagonal", pero el mecanismo de fondo es el mismo patrón.

## 5. Observer / Pub-Sub (distribuido)
**Dónde:** `backend/src/shared/ws_bus.py`.
**Por qué es Observer:** los workers de background publican eventos a un
canal de Redis (`publish_to_session`, `publish_broadcast`); cada proceso
uvicorn suscrito reacciona reenviando el mensaje a sus WebSockets locales.
Es Observer igual que la versión clásica (sujeto que notifica, observadores
que reaccionan), solo que los "observadores" son procesos distintos en vez
de objetos en la misma memoria — necesario porque corremos con varios
workers (`WORKERS>1`) y cada uno tiene su propio diccionario de conexiones
WebSocket.

## 6. Lo que NO es un patrón (y por poco lo confundimos con Command)
**Dónde:** `backend/src/modules/notifications/consumer.py`, diccionario
`MENSAJES`.
**Discusión real del equipo:** al principio alguien dijo "esto también es
Command, cada entrada del diccionario es una acción". Revisándolo con cuidado,
no lo es: cada valor de `MENSAJES` es una tupla de datos (`title`, `body`),
no un objeto con un método ejecutable. Es una tabla de despacho simple
(`evento -> datos`), prima de Strategy pero sin comportamiento encapsulado.
La conclusión del equipo fue dejarlo así tal cual está — convertirlo en
Command real (una clase por tipo de notificación) sería una abstracción sin
beneficio para dos líneas de texto por evento.

## Conclusión del equipo
El código ya tiene más patrones de los que esperábamos antes de mirar con
este lente: no fueron elegidos leyendo el libro de GoF primero y después
buscando dónde encajarlos, sino que aparecieron naturalmente resolviendo
problemas reales (pool de conexiones, múltiples workers de WebSocket,
dominio desacoplado de infraestructura). Eso es justo lo que el paso 2 de
esta semana pide confirmar con los fragmentos nuevos: aplicar un patrón
porque el problema ya lo pide, no al revés.
