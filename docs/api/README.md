# Probar la API de Menú en Swagger UI

Esta guía permite levantar el backend local y ejecutar `GET /v1/menu` desde el navegador. El contrato de referencia es [openapi.yaml](openapi.yaml); Swagger UI es la interfaz para enviar las peticiones y ver sus respuestas.

Los comandos están escritos para **PowerShell en Windows**, empezando desde la raíz del repositorio. La prueba utiliza los servicios de desarrollo de `backend/docker-compose.yml`.

## 1. Requisitos

- Docker Desktop iniciado, con Docker Compose disponible.
- Python 3.12 instalado y disponible mediante `py -3.12`.
- Puertos libres: 8000 para el backend, 5433 para PostgreSQL, 6379 para Redis y 5672 para RabbitMQ.

El backend completo importa también los componentes de reconocimiento facial. Por eso se instalan sus dependencias aunque la consulta del menú no los utilice. Para esta guía se recomienda Python 3.12, que coincide con el Dockerfile del backend.

No hace falta regenerar las interfaces para ejecutar esta prueba: los modelos y la interfaz ya están incorporados al adaptador.

## 2. Levantar los servicios

En una primera terminal, desde la raíz del repositorio:

```powershell
docker compose -f backend/docker-compose.yml up -d postgres redis rabbitmq
docker compose -f backend/docker-compose.yml ps
```

Espera a que los servicios estén listos. Puedes comprobar PostgreSQL y Redis con:

```powershell
docker compose -f backend/docker-compose.yml exec -T postgres pg_isready -U postgres -d comedor_uni
docker compose -f backend/docker-compose.yml exec -T redis redis-cli ping
```

Las respuestas esperadas son `accepting connections` y `PONG`.

### Comprobar la migración

Si el volumen de PostgreSQL es nuevo, el contenedor ejecuta automáticamente `001_init.sql` y `002_menu_contrato.sql`. Si el volumen ya existía, Docker no vuelve a ejecutar los scripts de inicialización.

Comprueba si la segunda migración ya fue aplicada:

```powershell
docker compose -f backend/docker-compose.yml exec -T postgres psql -U postgres -d comedor_uni -c "SELECT to_regclass('public.menu_publicacion') AS tabla_menu_publicacion;"
```

Si aparece `menu_publicacion`, continúa con el siguiente paso. Si el resultado está vacío y la base ya tiene las tablas de `001_init.sql`, aplica la migración una sola vez:

```powershell
docker compose -f backend/docker-compose.yml cp backend/migrations/002_menu_contrato.sql postgres:/tmp/002_menu_contrato.sql
docker compose -f backend/docker-compose.yml exec -T postgres psql -U postgres -d comedor_uni -v ON_ERROR_STOP=1 -f /tmp/002_menu_contrato.sql
```

La migración no es idempotente: no la repitas si ya fue aplicada. No es necesario eliminar el volumen ni los datos existentes.

## 3. Preparar Python

Desde la raíz del repositorio:

```powershell
py -3.12 -m venv backend/.venv
& ./backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
```

Si `backend/.venv` ya es un entorno válido con Python 3.12, puedes omitir su creación. Los comandos usan directamente su ejecutable y no requieren activar scripts de PowerShell.

## 4. Configurar el backend y crear un JWT local

En la misma terminal:

```powershell
$env:DB_HOST = "localhost"
$env:DB_PORT = "5433"
$env:DB_NAME = "comedor_uni"
$env:DB_USER = "postgres"
$env:DB_PASSWORD = "postgres"
$env:REDIS_HOST = "localhost"
$env:REDIS_PORT = "6379"
$env:REDIS_DB = "0"
$env:RABBITMQ_HOST = "localhost"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_USER = "guest"
$env:RABBITMQ_PASS = "guest"
$env:WORKERS = "1"
$env:MENU_JWT_ALGORITHM = "HS256"
$env:MENU_JWT_KEY = "clave-local-de-demostracion-menu-uni-2099-no-produccion"
```

Estos valores corresponden al Compose de desarrollo. Las variables se aplican a esta terminal y a los procesos que se inicien desde ella. Si utilizas una base con otras credenciales, ajusta las variables de conexión.

Genera un token válido durante una hora:

```powershell
$jwtPrueba = & ./backend/.venv/Scripts/python.exe -c "import os,jwt; from datetime import datetime,timedelta,timezone; print(jwt.encode({'sub':'prueba-swagger','exp':datetime.now(timezone.utc)+timedelta(hours=1)},os.environ['MENU_JWT_KEY'],algorithm=os.environ['MENU_JWT_ALGORITHM']))"
Write-Output $jwtPrueba
```

Copia el token que aparece. La clave anterior y la emisión manual son exclusivamente para esta demostración local. En la integración real se configura la clave y el algoritmo acordados con el sistema de turnos, que es quien emite y renueva los JWT.

## 5. Iniciar el backend

En esa misma terminal:

```powershell
Set-Location backend
& ./.venv/Scripts/python.exe run.py
```

Mantén la terminal abierta. Espera a que Uvicorn indique que la aplicación está lista; el primer arranque puede tardar por la carga de dependencias de reconocimiento facial.

Abre:

- Swagger UI: <http://localhost:8000/docs>
- Esquema OpenAPI generado por FastAPI: <http://localhost:8000/openapi.json>
- Comprobación básica del backend: <http://localhost:8000/ping>

`/ping` confirma que el backend responde, pero no comprueba por sí solo PostgreSQL, Redis ni el endpoint del menú. El esquema de `/openapi.json` describe toda la aplicación; el contrato específico de esta actividad sigue siendo `docs/api/openapi.yaml`.

## 6. Preparar un menú para obtener 200

Para no depender de la fecha en la que se inicializó la base, crea un menú de demostración mediante la ruta de escritura existente. En una **segunda terminal**, desde la raíz del repositorio:

```powershell
$fechaPrueba = "2099-01-15"
$cuerpoPrueba = @{
    fecha = $fechaPrueba
    comidas = @(
        @{
            tipo_comida = "DESAYUNO"
            energia_kcal = 420.0
            lipidos_g = 0.0
            proteinas_g = 15.0
            carbohidratos_g = 62.5
            platos = @(
                @{ nombre = "Pan con huevo de prueba"; es_refresco = $false }
            )
        }
    )
} | ConvertTo-Json -Depth 6

Invoke-RestMethod -Method Post -Uri "http://localhost:8000/menu" -ContentType "application/json" -Body $cuerpoPrueba
```

Esta petición agrega datos de demostración a la base local. Si devuelve 409, ya existe un menú en esa fecha: elige otra fecha para la prueba. No sobrescribas datos existentes.

Se utiliza un desayuno completo porque el contrato admite entre una y tres comidas. Para publicar almuerzo o cena también debe existir un plato marcado con `es_refresco: true`. Un menú con nutrientes incompletos, negativos o sin los platos requeridos responde como `menu_no_publicado` en la consulta versionada.

## 7. Ejecutar la consulta en Swagger UI

1. Entra a <http://localhost:8000/docs>.
2. Pulsa **Authorize**.
3. Busca **BearerAuth**, pega el JWT del paso 4 y confirma con **Authorize**. Pega únicamente el token; Swagger agrega el prefijo `Bearer`.
4. Cierra el diálogo y busca **GET /v1/menu**, dentro de la etiqueta `menu`.
5. Pulsa **Try it out**.
6. En `fecha`, escribe `2099-01-15` o la fecha que usaste para crear el menú.
7. Deja `If-None-Match` vacío y pulsa **Execute**.

Prueba la ruta **`/v1/menu`**. La ruta anterior `/menu` también aparece en la aplicación, pero no es el endpoint del contrato corregido.

Deberías ver:

- Código **200** en la respuesta ejecutada.
- Un cuerpo con `fecha`, `actualizado_en` y `comidas`.
- `tipo_comida` en minúsculas y `lipidos_g` igual a `0.0` en el ejemplo.
- Cabeceras `etag` y `cache-control: private, max-age=300`.

Para probar la fecha por defecto, elimina `fecha` y ejecuta nuevamente. Se consultará el día actual en hora de Perú; obtendrás 200 o 404 según los datos disponibles para ese día.

## 8. Probar las otras respuestas

Mantén un token válido para estas pruebas, excepto cuando pruebes el 401. La autenticación y el límite se comprueban antes de consultar el menú.

| Prueba | Acción en Swagger UI | Resultado esperado |
| --- | --- | --- |
| Menú sin cambios | Copia el `etag` del 200, incluidas las comillas, en `If-None-Match`; conserva la misma fecha. | **304**, sin cuerpo. |
| Fecha inválida | Limpia `If-None-Match` y usa `hola`, `2026-02-30` o `2026-11-07T10:00:00`. | **422**, con `detail` como lista. |
| Menú no publicado | Consulta una fecha sin menú y sin marca de día sin servicio. | **404**, con `code: menu_no_publicado`. |
| Sin credencial | En **Authorize**, pulsa **Logout** para BearerAuth y ejecuta. | **401**, con `code: no_autorizado`. |
| Credencial inválida | Autoriza con `token-invalido`. | **401**, con `code: no_autorizado`. |

Una vez probados los errores de autenticación, vuelve a autorizarte con el JWT válido.

### Día sin servicio

Para preparar este escenario, comprueba primero que la fecha reservada para la prueba esté libre:

```powershell
docker compose -f backend/docker-compose.yml exec -T postgres psql -U postgres -d comedor_uni -c "SELECT * FROM menu_publicacion WHERE fecha = '2099-12-25';"
```

Si no hay registros, agrega el día sin servicio:

```powershell
docker compose -f backend/docker-compose.yml exec -T postgres psql -U postgres -d comedor_uni -v ON_ERROR_STOP=1 -c "INSERT INTO menu_publicacion (fecha, sin_servicio) VALUES ('2099-12-25', TRUE);"
```

Consulta `fecha=2099-12-25` desde Swagger con un JWT válido. Debe responder **404** con `code: sin_servicio`. Si la fecha ya estaba registrada, utiliza otra fecha libre.

### Token expirado

En la segunda terminal, desde la raíz del repositorio, genera un token vencido con la misma clave de demostración:

```powershell
& ./backend/.venv/Scripts/python.exe -c "import jwt; from datetime import datetime,timedelta,timezone; print(jwt.encode({'sub':'prueba-swagger','exp':datetime.now(timezone.utc)-timedelta(minutes=1)},'clave-local-de-demostracion-menu-uni-2099-no-produccion',algorithm='HS256'))"
```

Autoriza Swagger con ese token y ejecuta `GET /v1/menu`. Debe responder **401** con `code: token_expirado`. Después restaura el token válido.

### Límite de consultas

El límite permite 60 llamadas por credencial durante una ventana de 60 segundos. Las llamadas anteriores con el mismo token también cuentan.

Para observar el 429, ejecuta suficientes consultas con el mismo token dentro de esa ventana. Puedes hacerlo desde Swagger; para enviarlas más rápido, también puedes usar la segunda terminal:

```powershell
$jwtPrueba = Read-Host "Pega el mismo JWT valido que utilizas en Swagger"
1..61 | ForEach-Object {
    curl.exe -s -o NUL -w "%{http_code}\n" "http://localhost:8000/v1/menu?fecha=2099-01-15" -H "Authorization: Bearer $jwtPrueba"
}
```

Si las llamadas se completan dentro de la misma ventana, aparecerá **429**. Ejecuta inmediatamente desde Swagger para inspeccionar el cuerpo con `code: limite_excedido` y la cabecera `Retry-After`. Espera los segundos indicados antes de continuar. Si las peticiones tardan más de 60 segundos en conjunto, esta prueba puede no agotar una misma ventana.

## 9. Problemas frecuentes

| Problema | Qué revisar |
| --- | --- |
| El navegador no abre `/docs` | Confirma que Uvicorn terminó de arrancar y que el puerto 8000 está disponible. |
| `py -3.12` no encuentra Python | Instala Python 3.12 o usa la ruta de su ejecutable para crear el entorno. |
| Error al instalar o importar DeepFace/TensorFlow | Verifica que usas el entorno Python 3.12 y que terminó la instalación de `backend/requirements.txt`. |
| Conexión rechazada a PostgreSQL | En esta prueba el backend corre en Windows: debe usar `localhost:5433`, no el puerto interno 5432. |
| Conexión rechazada a Redis | Comprueba `redis-cli ping`, el puerto 6379 y cualquier configuración previa de `REDIS_PASSWORD`. |
| Error `relation menu_publicacion does not exist` | Aplica la migración 002 siguiendo el paso 2. |
| Error `Configure MENU_JWT_KEY` | Define la variable en la misma terminal donde inicias el backend y reinícialo. |
| 401 con el token generado | Comprueba la clave, el algoritmo, la expiración y que no pegaste `Bearer` delante del token en Authorize. |
| 404 al dejar la fecha vacía | El menú de demostración está en 2099-01-15; omitir la fecha consulta hoy. |
| 404 para un menú que existe | Comprueba nutrientes, platos y la marca de refresco si incluye almuerzo o cena. |
| 429 durante otras pruebas | Espera los segundos de `Retry-After`. |

Las variables de PowerShell anteriores prevalecen sobre las cargadas mediante `python-dotenv`. Otras variables de configuración que ya existan en tu terminal o archivo `.env` pueden requerir ajustes para coincidir con los servicios de desarrollo.

## 10. Finalizar la sesión

Detén Uvicorn con **Ctrl+C** en la primera terminal. Desde la raíz del repositorio puedes detener los servicios con:

```powershell
docker compose -f backend/docker-compose.yml stop
```

Los datos de demostración quedan guardados en el volumen local para repetir las pruebas. Esta guía describe la ejecución manual con servicios reales; las pruebas automatizadas realizadas durante la implementación utilizaron dependencias sustituidas para HTTP y PostgreSQL embebido para verificar la persistencia.
