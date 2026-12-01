# ComedorUNI

Sistema de turnos del comedor universitario: reserva de raciones, consulta de cola, confirmación, cancelación y notificaciones. Backend FastAPI, PostgreSQL, Redis, RabbitMQ y app React Native/Expo.

## Código y documentación

| Ruta | Contenido |
| --- | --- |
| [backend](backend) | API, dominio, adaptadores, migraciones, consumidores y pruebas. |
| [frontend/src](frontend/src) | Proyecto Expo: package.json, app.json y configuración de la app. |
| [compose.yaml](compose.yaml) y [Dockerfile](Dockerfile) | Arranque completo desde la raíz e imagen de varias etapas sin privilegios. |
| [Arquitectura](docs/arquitectura/README.md) | Contratos, comandos de pruebas y evidencias. |
| [C4](docs/c4/README.md) | Modelo DSL, figuras actuales y regeneración. |
| [ADR](docs/adr) | Configuración, monolito modular y reserva transaccional. |
| [Escenarios](docs/escenarios.md) | Criterios de aceptación y límites de la evidencia. |
| [Reglas](docs/reglas-de-negocio.md) | Regla, función y prueba o ausencia de cobertura. |
| [Rodaja vertical](docs/rodaja-vertical-trazabilidad.md) | Reserva desde HTTP hasta PostgreSQL y Seguimiento. |
| [Resiliencia](docs/resiliencia.md) | Timeout, reintentos, circuit breakers y experimento del equipo. |
| [Revisión del informe](docs/informe/revision-entrega-1.md) | Correcciones por página y tabla histórica de commits reproducible. |
| [Contrato de Menú](docs/api/openapi.yaml) | `/v1/menu`, separado de las rutas de Colas. |
| [historico](historico) y [recursos históricos](historico/resources) | Capítulos académicos y versiones anteriores. |

## Arranque con contenedores

Requisitos: Git y Docker Engine/Desktop con Compose disponible e iniciado. Desde la raíz de un clon:

```powershell
docker compose config --quiet
docker compose up --build --detach --wait --wait-timeout 300
docker compose ps
Invoke-RestMethod http://localhost:8000/ping
Invoke-RestMethod http://localhost:8000/health
```

No se necesita `.env` para el arranque de desarrollo: `compose.yaml` tiene valores predeterminados. El [ejemplo de raíz](.env.example) permite cambiar puertos y configuración si se copia a `.env`; ese archivo real se mantiene fuera de Git. Es distinto de `frontend/src/.env`.

| Servicio | Acceso predeterminado desde el anfitrión | Desarrollo |
| --- | --- | --- |
| API | `http://localhost:8000` | Swagger en `/docs`. |
| PostgreSQL 15 | `localhost:5433` | Base `comedor_uni`, usuario `postgres`, contraseña `dev`. |
| Redis 7 | `localhost:6379` | Sin contraseña en este Compose. |
| RabbitMQ 3 | `localhost:5672` | Usuario y contraseña `dev`. |
| UI de RabbitMQ | `http://localhost:15672` | Las mismas credenciales de desarrollo. |

Los valores son para desarrollo. El Dockerfile de raíz construye las dependencias en una etapa y ejecuta como usuario sin privilegios en la imagen final. No se utiliza `backend/Dockerfile`, que fue retirado.

El Compose incluye healthchecks y espera las dependencias antes del backend. `/ping` indica que la API responde; `/health` informa del circuito RabbitMQ y sus pendientes, sin comprobar integralmente todas las dependencias. Para diagnósticos:

```powershell
docker compose logs --tail 100 backend
docker compose exec -T postgres pg_isready -U postgres -d comedor_uni
docker compose exec -T redis redis-cli ping
docker compose exec -T rabbitmq rabbitmq-diagnostics -q check_port_connectivity
```

Para detener sin eliminar datos persistidos:

```powershell
docker compose down
```

Las migraciones [001_init.sql](backend/migrations/001_init.sql) y [002_menu_contrato.sql](backend/migrations/002_menu_contrato.sql) se montan en el directorio de inicialización de PostgreSQL. Se ejecutan al crear un volumen vacío. Un volumen existente no aplica cambios automáticamente; revisar sus migraciones sin borrar datos ni volver a ejecutar los datos iniciales de 001 a ciegas.

La imagen no contiene la app móvil. Las reservas requieren estudiante registrado, sesión `sid` en Redis y servicio abierto en su horario. `ensure_turno_dia_hoy` habilita las instancias diarias; el login institucional y la biometría requieren sus datos y servicios.

`/v1/menu` usa JWT y limitación Redis, mientras Colas usa `sid`. Para utilizar el contrato de Menú, definir `MENU_JWT_KEY` en la configuración Compose; se pasa al backend junto con `MENU_JWT_ALGORITHM` (HS256 por defecto). La clave debe coincidir con el emisor; esta API no emite JWT.

### Variante de producción

[backend/docker-compose.prod.yml](backend/docker-compose.prod.yml) utiliza el mismo Dockerfile de raíz, pide credenciales explícitas y permite varios procesos mediante `WEB_CONCURRENCY`. Preparar `backend/.env.prod` desde [su ejemplo](backend/.env.prod.example), reemplazar sus valores y añadir `MENU_JWT_KEY` si se usará Menú:

```powershell
docker compose --env-file backend/.env.prod -f backend/docker-compose.prod.yml config --quiet
docker compose --env-file backend/.env.prod -f backend/docker-compose.prod.yml up -d --build
```

Esta variante y el Compose de desarrollo publican la API en 8000 por defecto: usar uno a la vez o configurar puertos diferentes. Tienen proyectos y volúmenes separados. El nombre `prod` no acredita que estén resueltas las auditorías de seguridad ni el CORS permisivo.

## Desarrollo nativo del backend

Los bloques usan PowerShell y parten de la raíz. Se necesita Python 3.11 o 3.12 para la app completa; CI usa 3.11 y Docker 3.12. La validación local de pruebas con Python 3.14 no acredita compatibilidad del stack biométrico completo con esa versión.

Se puede levantar únicamente la infraestructura, manteniendo libre el puerto de la API:

```powershell
docker compose up --detach --wait postgres redis rabbitmq
py -3.11 -m venv .venv
./.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
$env:DB_HOST = 'localhost'
$env:DB_PORT = '5433'
$env:DB_NAME = 'comedor_uni'
$env:DB_USER = 'postgres'
$env:DB_PASSWORD = 'dev'
$env:REDIS_HOST = 'localhost'
$env:REDIS_PORT = '6379'
$env:RABBITMQ_HOST = 'localhost'
$env:RABBITMQ_PORT = '5672'
$env:RABBITMQ_USER = 'dev'
$env:RABBITMQ_PASS = 'dev'
$env:WORKERS = '1'
Set-Location backend
../.venv/Scripts/python.exe run.py
```

Ajustar credenciales y puertos si se cambiaron en Compose. El puerto de PostgreSQL desde el anfitrión es 5433; dentro de Compose es 5432. `run.py` se ejecuta desde `backend` para resolver `src.main:app`. `requirements-ci.txt` no sustituye las dependencias biométricas de `requirements.txt`.

## Frontend

El proyecto declara Expo SDK 54, que requiere una versión compatible de Node.js; la [tabla oficial](https://docs.expo.dev/versions/v56.0.0/) indica un mínimo de 20.19.x para SDK 54. Desde la raíz, en otra terminal:

```powershell
Set-Location frontend/src
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm ci
npm start
```

[frontend/src/.env.example](frontend/src/.env.example) define `EXPO_PUBLIC_API_URL` y `EXPO_PUBLIC_WS_URL`. En teléfono físico, localhost apunta al propio teléfono: usar una dirección del backend accesible por su red y recargar Expo tras modificar variables.

**Precedencia real:** la caché SecureStore y el Gist de `constants/api.ts` pueden reemplazar los valores iniciales del `.env`. Comprobar el destino efectivo antes de probar un backend concreto; [ADR-001](docs/adr/ADR-001-backend-url-configuration.md) documenta el orden y los pendientes.

`npm start` inicia Metro, sin acreditar un build nativo ni el flujo completo. `npm run android` compila e instala mediante `expo run:android` y requiere JDK, Android SDK, dispositivo/emulador y el `google-services.json` correspondiente a `app.json`. Las notificaciones push remotas en Android requieren build propio desde SDK 53, según [Expo](https://docs.expo.dev/versions/latest/sdk/notifications/); no se declara el flujo completo compatible únicamente con Expo Go o la vista web.

## Reserva y resiliencia

La capacidad y la reserva única se validan en `AsignarTurno.reservar` bajo el bloqueo de PostgreSQL; los conflictos devuelven HTTP 409 sin publicar éxito. El router conserva `asyncio.to_thread` para no ejecutar psycopg2 en el event loop.

Tras el commit se espera el intento protegido de publicación. RabbitMQ mantiene timeout, reintentos de conexión y circuit breaker; si falla, se intenta guardar el evento en Redis para reenvío. Hay un máximo de pendientes y una ventana entre commit y respaldo: no es una outbox transaccional ni garantía de cero pérdida. Los detalles, parámetros y mediciones históricas están en [resiliencia](docs/resiliencia.md).

## Pruebas y contratos

Desde la raíz, con un entorno existente funcional o creando uno separado:

```powershell
py -3.11 -m venv .venv-contract
./.venv-contract/Scripts/python.exe -m pip install -r backend/requirements-ci.txt
./.venv-contract/Scripts/python.exe -m pip install -e . --no-deps
./.venv-contract/Scripts/lint-imports.exe --no-cache
./.venv-contract/Scripts/python.exe -m pytest backend/tests/ -q
git diff --check
```

Los [contratos](docs/arquitectura/README.md) impiden dominio -> frameworks, adaptadores o shared y controlan fronteras entre módulos. La [CI](.github/workflows/ci.yml) conserva el job de arranque completo y añade PostgreSQL 15 al job de pruebas. Un resultado local no equivale a CI remota del commit conciliado.

Cuatro casos de `test_reserva_postgres_integracion.py` usan PostgreSQL real y se omiten sin `TEST_POSTGRES_DSN`. Contra una base exclusiva de pruebas existente y con permisos para crear esquemas:

```powershell
$env:TEST_POSTGRES_DSN = 'host=localhost port=5433 dbname=comedor_test user=postgres password=dev'
./.venv-contract/Scripts/python.exe -m pytest backend/tests/test_reserva_postgres_integracion.py -q
Remove-Item Env:TEST_POSTGRES_DSN
```

La base `comedor_test` debe crearse antes; Compose solo crea `comedor_uni` por defecto. Los tests crean y eliminan esquemas exclusivos; no usar una base de producción.

En Windows con PostgreSQL instalado, el [script](backend/scripts/verificar_reserva_postgres.ps1) crea un cluster exclusivo en build, escucha solo en loopback con puerto libre y lo detiene al terminar, sin usar instancias existentes:

```powershell
./backend/scripts/verificar_reserva_postgres.ps1 -PostgresBin 'C:/Program Files/PostgreSQL/18/bin'
```

Acepta `-Python` y `-Linter` para otras rutas. Los archivos de la instancia de pruebas se conservan para inspección. Resultados y límites en [evidencias de reserva](docs/arquitectura/evidencias-reserva/README.md).

## Verificación y antecedentes

La conciliación toma como base remota `c21828c`, cuyos checks estaban verdes al consultarlos. Esos checks no corresponden a los cambios locales actuales. El arranque completo del código conciliado sigue pendiente de ejecución: no hay Docker disponible en este entorno. Las mediciones del Lab 11 se conservan como evidencia histórica de su versión, sin presentarlas como repetidas en esta sesión.

Los capítulos 0–17 siguientes son material histórico. Para describir el código actual, consultar docs y el commit de la entrega correspondiente.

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
