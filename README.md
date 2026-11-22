# ComedorUNI

Sistema de gestión de turnos del comedor universitario. Permite reservar raciones por servicio, consultar la cola, confirmar asistencia, cancelar turnos y recibir cambios de estado por WebSocket y notificaciones push.

## Código y documentación actuales

| Ruta | Contenido |
| --- | --- |
| [backend](backend) | API FastAPI, dominio, adaptadores, migraciones y tareas de fondo. |
| [frontend/src](frontend/src) | Aplicación React Native con Expo; aquí están `package.json`, `app.json` y `.env`. |
| [Arquitectura y verificación](docs/arquitectura/README.md) | Contratos de import-linter, instrucciones de pruebas y evidencias de CI históricas. |
| [Modelo C4](docs/c4/README.md) | Fuente DSL, imágenes actuales y regeneración. |
| [Decisiones de arquitectura](docs/adr) | ADR de configuración, estilo modular y concurrencia. |
| [Escenarios de calidad](docs/escenarios.md) | Criterios de aceptación, evidencia disponible y mediciones pendientes. |
| [Reglas de negocio](docs/reglas-de-negocio.md) | Comportamiento implementado y cobertura de pruebas. |
| [Rodaja vertical](docs/rodaja-vertical-trazabilidad.md) | Recorrido de `POST /queue/join` desde la app hasta persistencia y Seguimiento. |
| [Contrato de Menú](docs/api/openapi.yaml) | API contractual `/v1/menu`; es distinta de las rutas de Colas. |
| [historico](historico) | Documentación académica numerada y versiones previas. |
| [Recursos históricos](historico/resources) | Recursos visuales del material anterior. |

El backend usa PostgreSQL para persistencia, Redis para sesiones y Pub/Sub, RabbitMQ para eventos de turnos y Expo Push para notificaciones. Workers y consumidores corren como tareas del mismo proceso de la API. La consulta contractual de Menú utiliza además un evento en memoria; no se debe confundir con el flujo RabbitMQ.

## Desarrollo local

Los bloques siguientes usan PowerShell. Cada sección indica desde qué carpeta ejecutar los comandos; no es necesario activar el entorno virtual si se invoca su ejecutable directamente.

### Requisitos

- Git y Python 3.11 o 3.12. La CI declara Python 3.11 y el Dockerfile usa 3.12; no se presupone compatibilidad del stack biométrico con toda versión posterior de Python.
- Node.js compatible con Expo SDK 54. Como referencia, la [tabla oficial de Expo](https://docs.expo.dev/versions/v56.0.0/) indica Node 20.19.x como mínimo para SDK 54.
- Docker Engine o Docker Desktop iniciado, con `docker compose` disponible.
- Para compilar Android: JDK, Android SDK y un dispositivo o emulador configurados. El frontend incluye módulos nativos y la configuración de `app.json` referencia `google-services.json`; configurar ese archivo con el proyecto Firebase correspondiente para el build Android.

### 1. Infraestructura

Desde la raíz del repositorio:

```powershell
docker compose -f backend/docker-compose.yml config --quiet
docker compose -f backend/docker-compose.yml up -d
docker compose -f backend/docker-compose.yml ps
docker compose -f backend/docker-compose.yml exec -T postgres pg_isready -U postgres -d comedor_uni
docker compose -f backend/docker-compose.yml exec -T redis redis-cli ping
docker compose -f backend/docker-compose.yml exec -T rabbitmq rabbitmq-diagnostics -q ping
```

[backend/docker-compose.yml](backend/docker-compose.yml) inicia solo infraestructura, sin levantar la API:

| Servicio | Dirección desde la máquina anfitriona | Configuración de desarrollo |
| --- | --- | --- |
| PostgreSQL 15 | `localhost:5433` | Base `comedor_uni`, usuario y contraseña `postgres`. |
| Redis 7 | `localhost:6379` | Sin contraseña en este Compose local. |
| RabbitMQ 3 | `localhost:5672` | Usuario y contraseña `guest`. |
| Administración de RabbitMQ | `http://localhost:15672` | Las mismas credenciales locales. |

Las migraciones [001_init.sql](backend/migrations/001_init.sql) y [002_menu_contrato.sql](backend/migrations/002_menu_contrato.sql) se montan en el directorio de inicialización de PostgreSQL. Se ejecutan al crear un volumen de datos vacío. Un volumen existente no aplica automáticamente cambios de estos archivos; no volver a ejecutar `001_init.sql` a ciegas, porque incluye datos iniciales. Revisar y aplicar las migraciones faltantes según el estado de esa base, sin borrar datos para resolverlo.

### 2. Backend

Desde la raíz, crear un entorno dedicado con Python 3.11 (si se dispone del lanzador de Windows):

```powershell
py -3.11 -m venv .venv
./.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
```

El arranque completo requiere las dependencias biométricas de `requirements.txt`, incluidas DeepFace y TensorFlow a través de sus dependencias. `requirements-ci.txt` sirve para pruebas, pero no sustituye esa instalación.

En la misma terminal, configurar la conexión con la infraestructura local:

```powershell
$env:DB_HOST = 'localhost'
$env:DB_PORT = '5433'
$env:DB_NAME = 'comedor_uni'
$env:DB_USER = 'postgres'
$env:DB_PASSWORD = 'postgres'
$env:REDIS_HOST = 'localhost'
$env:REDIS_PORT = '6379'
$env:RABBITMQ_HOST = 'localhost'
$env:RABBITMQ_PORT = '5672'
$env:RABBITMQ_USER = 'guest'
$env:RABBITMQ_PASS = 'guest'
$env:WORKERS = '1'
Set-Location backend
../.venv/Scripts/python.exe run.py
```

El puerto de PostgreSQL debe ser **5433** desde el anfitrión: `shared/db.py` usa 5432 por defecto, que corresponde al puerto interno del contenedor. `run.py` se ejecuta desde `backend` para resolver `src.main:app`.

La API escucha en `http://localhost:8000`, con documentación en `http://localhost:8000/docs`. En otra terminal:

```powershell
Invoke-RestMethod http://localhost:8000/ping
Invoke-RestMethod http://localhost:8000/queue/active-service
```

`/ping` comprueba la respuesta HTTP de la API; no certifica por sí solo el estado de PostgreSQL, Redis o RabbitMQ. Revisar también los diagnósticos anteriores y los logs de arranque de los consumidores y del listener WebSocket.

Las reservas requieren un estudiante registrado, un `sid` válido en Redis y un servicio habilitado dentro de su horario. La migración incluye el tipo `PRUEBA`; `ensure_turno_dia_hoy` crea instancias diarias al arrancar. El login institucional y la comparación facial requieren sus datos y servicios reales: no se obtiene una sesión con solo ejecutar `/ping`.

`GET /v1/menu` valida JWT mediante `MENU_JWT_KEY` y, opcionalmente, `MENU_JWT_ALGORITHM` (por defecto HS256). Configurar la clave compartida con el emisor antes de utilizar ese contrato; esta API no emite el JWT. Colas utiliza sesiones `sid`, un mecanismo diferente.

### 3. Frontend

Desde la raíz, en otra terminal y sin sobrescribir un `.env` local existente:

```powershell
Set-Location frontend/src
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm ci
npm start
```

El [ejemplo de entorno](frontend/src/.env.example) define `EXPO_PUBLIC_API_URL` y `EXPO_PUBLIC_WS_URL`. En un teléfono físico, sustituir localhost por una dirección del backend accesible desde su red. Reiniciar Expo y recargar la app al modificar la configuración.

**Precedencia actual:** La caché de SecureStore y el Gist configurado en `constants/api.ts` pueden reemplazar las direcciones del `.env`. Antes de probar contra un backend concreto, comprobar el destino efectivo. El [ADR-001](docs/adr/ADR-001-backend-url-configuration.md) describe el orden y los pendientes de configuración remota y arranque.

`npm start` inicia Metro; no acredita un build nativo ni el flujo completo. El script `npm run android` ejecuta `expo run:android` para compilar e instalar Android con sus requisitos. Las notificaciones push remotas no funcionan en Expo Go para Android desde SDK 53; requieren un build propio, según la [documentación de Expo](https://docs.expo.dev/versions/latest/sdk/notifications/). No se declara que el flujo móvil completo pueda verificarse únicamente en la vista web.

### Compose con backend incluido

[backend/docker-compose.prod.yml](backend/docker-compose.prod.yml) también construye la API y espera a que los servicios estén saludables. Su configuración se basa en [backend/.env.prod.example](backend/.env.prod.example). Al usarlo, crear `backend/.env.prod`, sustituir los valores de ejemplo y añadir `MENU_JWT_KEY` si se utilizará `/v1/menu`.

Desde la raíz:

```powershell
docker compose --env-file backend/.env.prod -f backend/docker-compose.prod.yml config --quiet
docker compose --env-file backend/.env.prod -f backend/docker-compose.prod.yml up -d --build
```

Los dos Compose declaran los mismos nombres de contenedor, por lo que no deben levantarse simultáneamente en esta máquina. Sus nombres de proyecto y volúmenes son distintos. El archivo llamado `prod` no acredita endurecimiento de seguridad: siguen pendientes las medidas de CORS y auditoría indicadas en los escenarios.

## Pruebas y contratos de arquitectura

Desde la raíz, con un entorno de pruebas separado:

```powershell
py -3.11 -m venv .venv-contract
./.venv-contract/Scripts/python.exe -m pip install -r backend/requirements-ci.txt
./.venv-contract/Scripts/python.exe -m pip install -e . --no-deps
./.venv-contract/Scripts/lint-imports.exe --no-cache
./.venv-contract/Scripts/python.exe -m pytest backend/tests/ -q
git diff --check
```

Si el entorno ya existe y funciona, reutilizarlo. Los contratos impiden que los dominios dependan de frameworks, adaptadores o `shared`, y controlan fronteras entre módulos. Las [instrucciones de arquitectura](docs/arquitectura/README.md) describen las reglas y las evidencias de incumplimiento y corrección. La [CI](.github/workflows/ci.yml) ejecuta esos contratos y pruebas; los resultados locales no sustituyen los checks del commit remoto.

Las pruebas ordinarias simulan servicios externos. Las dos pruebas de `backend/tests/test_reserva_postgres_integracion.py` se omiten si no se configura `TEST_POSTGRES_DSN`. Para ejecutarlas contra una **base exclusiva de pruebas**, con permisos para crear esquemas:

```powershell
$env:TEST_POSTGRES_DSN = 'host=localhost port=5433 dbname=comedor_test user=postgres password=postgres'
./.venv-contract/Scripts/python.exe -m pytest backend/tests/test_reserva_postgres_integracion.py -q
Remove-Item Env:TEST_POSTGRES_DSN
```

La base `comedor_test` debe existir previamente; no la crea el test ni la inicializa el Compose. Cada prueba crea y elimina su propio esquema. No apuntar esta variable a una base de producción.

## Alcance de la verificación de esta revisión

Se comprobaron enlaces locales, rutas de código, configuración Compose por lectura y pruebas y contratos locales. El arranque completo desde una copia limpia queda pendiente: este entorno no dispone de `docker` y no se ejecutó el flujo móvil con credenciales institucionales. No se presentan esas comprobaciones como realizadas.

## Documentación académica histórica

Los capítulos numerados del 0 al 17 están en `historico`, junto con versiones y material de cursos anteriores. El índice siguiente conserva sus enlaces reubicados; para describir la implementación actual se deben consultar `docs` y el código de esta rama.

## Índice académico histórico

- [0. Acerca del Grupo](historico/0/0.md)
  - [0.1. Integrante 1](historico/0/0.1/0.1.md)
  - [0.2. Integrante 2](historico/0/0.2/0.2.md)
  - [0.3. Integrante 3](historico/0/0.3/0.3.md)
  - [0.4. Integrante 4](historico/0/0.4/0.4.md)
  - [0.5. Temas Individuales](historico/0/0.5/0.5.md)
    - [0.5.1. PC 1](historico/0/0.5/0.5.1/0.5.1.md)
      - [0.5.1.1. Integrante 1](historico/0/0.5/0.5.1/0.5.1.1/0.5.1.1.md)
      - [0.5.1.2. Integrante 2](historico/0/0.5/0.5.1/0.5.1.2/0.5.1.2.md)
      - [0.5.1.3. Integrante 3](historico/0/0.5/0.5.1/0.5.1.3/0.5.1.3.md)
      - [0.5.1.4. Integrante 4](historico/0/0.5/0.5.1/0.5.1.4/0.5.1.4.md)
    - [0.5.2. PC 2](historico/0/0.5/0.5.2/0.5.2.md)
      - [0.5.2.1. Integrante 1](historico/0/0.5/0.5.2/0.5.2.1/0.5.2.1.md)
      - [0.5.2.2. Integrante 2](historico/0/0.5/0.5.2/0.5.2.2/0.5.2.2.md)
      - [0.5.2.3. Integrante 3](historico/0/0.5/0.5.2/0.5.2.3/0.5.2.3.md)
      - [0.5.2.4. Integrante 4](historico/0/0.5/0.5.2/0.5.2.4/0.5.2.4.md)
    - [0.5.3. PC 3](historico/0/0.5/0.5.3/0.5.3.md)
      - [0.5.3.1. Integrante 1](historico/0/0.5/0.5.3/0.5.3.1/0.5.3.1.md)
      - [0.5.3.2. Integrante 2](historico/0/0.5/0.5.3/0.5.3.2/0.5.3.2.md)
      - [0.5.3.3. Integrante 3](historico/0/0.5/0.5.3/0.5.3.3/0.5.3.3.md)
      - [0.5.3.4. Integrante 4](historico/0/0.5/0.5.3/0.5.3.4/0.5.3.4.md)
    - [0.5.4. PC 4](historico/0/0.5/0.5.4/0.5.4.md)
      - [0.5.4.1. Integrante 1](historico/0/0.5/0.5.4/0.5.4.1/0.5.4.1.md)
      - [0.5.4.2. Integrante 2](historico/0/0.5/0.5.4/0.5.4.2/0.5.4.2.md)
      - [0.5.4.3. Integrante 3](historico/0/0.5/0.5.4/0.5.4.3/0.5.4.3.md)
      - [0.5.4.4. Integrante 4](historico/0/0.5/0.5.4/0.5.4.4/0.5.4.4.md)
- [1. Desarrollo del Tema Elegido](historico/1/1.md)
  - [1.1. Contexto](historico/1/1.1/1.1.md)
  - [1.2. Lista de Actores y Roles](historico/1/1.2/1.2.md)
  - [1.3. Lista de Reglas de Negocio](historico/1/1.3/1.3.md)
  - [1.4. Problemas y Oportunidades de Mejora](historico/1/1.4/1.4.md)
- [2. Especificación del Proceso de Negocio](historico/2/2.md)
  - [2.1. Diagrama del Proceso (TO-BE)](historico/2/2.1/2.1.md)
  - [2.2. Descripción de Actividades](historico/2/2.2/2.2.md)
  - [2.3. Glosario de Términos](historico/2/2.3/2.3.md)
- [3. Requisitos del Sistema](historico/3/3.md)
  - [3.1. Requisitos Funcionales por Módulo](historico/3/3.1/3.1.md)
    - [3.1.0. Listado de Módulos](historico/3/3.1/3.1.0/3.1.0.md)
    - [3.1.1. Módulo 1 / Integrante 1](historico/3/3.1/3.1.1/3.1.1.md)
    - [3.1.2. Módulo 2 / Integrante 2](historico/3/3.1/3.1.2/3.1.2.md)
    - [3.1.3. Módulo 3 / Integrante 3](historico/3/3.1/3.1.3/3.1.3.md)
    - [3.1.4. Módulo 4 / Integrante 4](historico/3/3.1/3.1.4/3.1.4.md)
    - [3.1.5. Listado Consolidado](historico/3/3.1/3.1.5/3.1.5.md)
    - [3.1.6. Prototipos de Interfaz](historico/3/3.1/3.1.6/3.1.6.md)
  - [3.2. Requisitos de Atributos de Calidad (Escenarios)](historico/3/3.2/3.2.md)
    - [3.2.1. Módulo 1 / Integrante 1](historico/3/3.2/3.2.1/3.2.1.md)
    - [3.2.2. Módulo 2 / Integrante 2](historico/3/3.2/3.2.2/3.2.2.md)
    - [3.2.3. Módulo 3 / Integrante 3](historico/3/3.2/3.2.3/3.2.3.md)
    - [3.2.4. Módulo 4 / Integrante 4](historico/3/3.2/3.2.4/3.2.4.md)
    - [3.2.5. Listado Consolidado](historico/3/3.2/3.2.5/3.2.5.md)
- [4. Documentación de Arquitectura (Modelo C4)](historico/4/4.md)
  - [4.1. Módulo 1 / Integrante 1](historico/4/4.1/4.1.md)
  - [4.2. Módulo 2 / Integrante 2](historico/4/4.2/4.2.md)
  - [4.3. Módulo 3 / Integrante 3](historico/4/4.3/4.3.md)
  - [4.4. Módulo 4 / Integrante 4](historico/4/4.4/4.4.md)
  - [4.5. Documentación Consolidada](historico/4/4.5/4.5.md)
    - [4.5.1. Contexto](historico/4/4.5/4.5.1/4.5.1.md)
    - [4.5.2. Contenedores](historico/4/4.5/4.5.2/4.5.2.md)
    - [4.5.3. Componentes](historico/4/4.5/4.5.3/4.5.3.md)
- [5. Decisiones de Diseño](historico/5/5.md)
  - [5.1. Módulo 1 / Integrante 1](historico/5/5.1/5.1.md)
  - [5.2. Módulo 2 / Integrante 2](historico/5/5.2/5.2.md)
  - [5.3. Módulo 3 / Integrante 3](historico/5/5.3/5.3.md)
  - [5.4. Módulo 4 / Integrante 4](historico/5/5.4/5.4.md)
  - [5.5. Listado Consolidado](historico/5/5.5/5.5.md)
- [6. Patrones de Arquitectura](historico/6/6.md)
  - [6.1. Módulo 1 / Integrante 1](historico/6/6.1/6.1.md)
  - [6.2. Módulo 2 / Integrante 2](historico/6/6.2/6.2.md)
  - [6.3. Módulo 3 / Integrante 3](historico/6/6.3/6.3.md)
  - [6.4. Módulo 4 / Integrante 4](historico/6/6.4/6.4.md)
  - [6.5. Listado Consolidado](historico/6/6.5/6.5.md)
- [7. Documentación de Arquitectura - Versión 2](historico/7/7.md)
  - [7.1. Módulo 1 / Integrante 1](historico/7/7.1/7.1.md)
  - [7.2. Módulo 2 / Integrante 2](historico/7/7.2/7.2.md)
  - [7.3. Módulo 3 / Integrante 3](historico/7/7.3/7.3.md)
  - [7.4. Módulo 4 / Integrante 4](historico/7/7.4/7.4.md)
  - [7.5. Documentación Consolidada](historico/7/7.5/7.5.md)
    - [7.5.1. Contexto](historico/7/7.5/7.5.1/7.5.1.md)
    - [7.5.2. Contenedores](historico/7/7.5/7.5.2/7.5.2.md)
    - [7.5.3. Componentes](historico/7/7.5/7.5.3/7.5.3.md)
- [8. Modelo de Dominio](historico/8/8.md)
  - [8.1. Módulo 1 / Integrante 1](historico/8/8.1/8.1.md)
  - [8.2. Módulo 2 / Integrante 2](historico/8/8.2/8.2.md)
  - [8.3. Módulo 3 / Integrante 3](historico/8/8.3/8.3.md)
  - [8.4. Módulo 4 / Integrante 4](historico/8/8.4/8.4.md)
  - [8.5. Diagrama Consolidado y Especificación](historico/8/8.5/8.5.md)
- [9. Decisiones de Modelo de Datos (Motores de Persistencia)](historico/9/9.md)
  - [9.1. Módulo 1 / Integrante 1](historico/9/9.1/9.1.md)
  - [9.2. Módulo 2 / Integrante 2](historico/9/9.2/9.2.md)
  - [9.3. Módulo 3 / Integrante 3](historico/9/9.3/9.3.md)
  - [9.4. Módulo 4 / Integrante 4](historico/9/9.4/9.4.md)
  - [9.5. Lista Consolidada de Decisiones](historico/9/9.5/9.5.md)
- [10. Modelo de Datos por Motor](historico/10/10.md)
  - [10.1. Módulo 1 / Integrante 1](historico/10/10.1/10.1.md)
  - [10.2. Módulo 2 / Integrante 2](historico/10/10.2/10.2.md)
  - [10.3. Módulo 3 / Integrante 3](historico/10/10.3/10.3.md)
  - [10.4. Módulo 4 / Integrante 4](historico/10/10.4/10.4.md)
  - [10.5. Diccionario de Datos Consolidado](historico/10/10.5/10.5.md)
  - [10.6. Estrategia de Poblamiento de Datos](historico/10/10.6/10.6.md)
- [11. Patrones de Diseño (GoF)](historico/11/11.md)
  - [11.1. Módulo 1 / Integrante 1](historico/11/11.1/11.1.md)
  - [11.2. Módulo 2 / Integrante 2](historico/11/11.2/11.2.md)
  - [11.3. Módulo 3 / Integrante 3](historico/11/11.3/11.3.md)
  - [11.4. Módulo 4 / Integrante 4](historico/11/11.4/11.4.md)
  - [11.5. Listado Consolidado](historico/11/11.5/11.5.md)
- [12. Diseño Orientado a Aspectos (AOP)](historico/12/12.md)
  - [12.1. Módulo 1 / Integrante 1](historico/12/12.1/12.1.md)
  - [12.2. Módulo 2 / Integrante 2](historico/12/12.2/12.2.md)
  - [12.3. Módulo 3 / Integrante 3](historico/12/12.3/12.3.md)
  - [12.4. Módulo 4 / Integrante 4](historico/12/12.4/12.4.md)
  - [12.5. Desarrollo Consolidado de Aspectos](historico/12/12.5/12.5.md)
- [13. Especificación de APIs](historico/13/13.md)
  - [13.1. Módulo 1 / Integrante 1](historico/13/13.1/13.1.md)
  - [13.2. Módulo 2 / Integrante 2](historico/13/13.2/13.2.md)
  - [13.3. Módulo 3 / Integrante 3](historico/13/13.3/13.3.md)
  - [13.4. Módulo 4 / Integrante 4](historico/13/13.4/13.4.md)
  - [13.5. Especificación OpenAPI Consolidada](historico/13/13.5/13.5.md)
- [14. Diseño para la Estabilidad y Continuidad](historico/14/14.md)
  - [14.1. Módulo 1 / Integrante 1](historico/14/14.1/14.1.md)
  - [14.2. Módulo 2 / Integrante 2](historico/14/14.2/14.2.md)
  - [14.3. Módulo 3 / Integrante 3](historico/14/14.3/14.3.md)
  - [14.4. Módulo 4 / Integrante 4](historico/14/14.4/14.4.md)
  - [14.5. Propuesta Consolidada](historico/14/14.5/14.5.md)
    - [14.5.1. Continuidad y Recuperación](historico/14/14.5/14.5.1/14.5.1.md)
    - [14.5.2. Escalabilidad, Rendimiento y Coordinación](historico/14/14.5/14.5.2/14.5.2.md)
    - [14.5.3. Seguridad, Control de Acceso y Protección de Datos](historico/14/14.5/14.5.3/14.5.3.md)
- [15. Documentación de Arquitectura C4 - Actualización y Despliegue](historico/15/15.md)
  - [15.1. Módulo 1 / Integrante 1](historico/15/15.1/15.1.md)
  - [15.2. Módulo 2 / Integrante 2](historico/15/15.2/15.2.md)
  - [15.3. Módulo 3 / Integrante 3](historico/15/15.3/15.3.md)
  - [15.4. Módulo 4 / Integrante 4](historico/15/15.4/15.4.md)
  - [15.5. Documentación Consolidada](historico/15/15.5/15.5.md)
    - [15.5.1. Contexto](historico/15/15.5/15.5.1/15.5.1.md)
    - [15.5.2. Contenedores](historico/15/15.5/15.5.2/15.5.2.md)
    - [15.5.3. Componentes](historico/15/15.5/15.5.3/15.5.3.md)
    - [15.5.4. Despliegue](historico/15/15.5/15.5.4/15.5.4.md)
- [16. Prototipo Ejecutable - Flujo Principal por Módulo](historico/16/16.md)
  - [16.1. Módulo 1 / Integrante 1](historico/16/16.1/16.1.md)
  - [16.2. Módulo 2 / Integrante 2](historico/16/16.2/16.2.md)
  - [16.3. Módulo 3 / Integrante 3](historico/16/16.3/16.3.md)
  - [16.4. Módulo 4 / Integrante 4](historico/16/16.4/16.4.md)
- [17. Prototipo Ejecutable - Escenarios de Calidad Abordados](historico/17/17.md)
  - [17.1. Módulo 1 / Integrante 1](historico/17/17.1/17.1.md)
  - [17.2. Módulo 2 / Integrante 2](historico/17/17.2/17.2.md)
  - [17.3. Módulo 3 / Integrante 3](historico/17/17.3/17.3.md)
  - [17.4. Módulo 4 / Integrante 4](historico/17/17.4/17.4.md)
