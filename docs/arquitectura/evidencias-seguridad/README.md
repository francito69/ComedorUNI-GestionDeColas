# Evidencia del escenario 5: orígenes y dependencias

Ejecución del 12 de diciembre de 2026 sobre la rama `fix/45-cerrar-pendientes-p4`, en Windows 11 con Python 3.12, pip-audit 2.10.1, Node 24.19.0 y npm 11.17.0.

## CORS

`backend/src/shared/cors.py` reemplaza el comodín `allow_origins=["*"]`. La lista sale de `CORS_ORIGINS` (separada por comas); sin la variable solo se permite `http://localhost:8081`, el origen de Expo web en desarrollo. Un `*` en la variable detiene el arranque. La app móvil usa `fetch` nativo y no envía `Origin`, así que no le afecta.

`backend/tests/test_cors.py`, 6 pruebas con `TestClient`:

| Caso | Resultado esperado |
| --- | --- |
| GET desde el origen permitido | `Access-Control-Allow-Origin` igual al origen |
| GET desde un origen ajeno | Sin `Access-Control-Allow-Origin` |
| Preflight ajeno | 400 y sin la cabecera |
| Preflight permitido | 200 con la cabecera |
| `CORS_ORIGINS` con dos orígenes, o vacía | Lista limpia, o el origen de desarrollo |
| `CORS_ORIGINS=*` | `ValueError` |

## Dependencias

| Comando | Resultado | Archivo |
| --- | --- | --- |
| `pip-audit -r backend/requirements.txt --format json` | 79 paquetes resueltos, **0 vulnerabilidades conocidas** | [pip-audit.json](pip-audit.json) |
| `npm audit --json` (en `frontend/src`) | 50 hallazgos: **2 críticos, 18 altos**, 30 moderados | [npm-audit.json](npm-audit.json) |

Ninguno de los 20 hallazgos altos o críticos del frontend está en una dependencia directa salvo `expo-router`. Todos vienen del árbol de Expo y React Native (`cross-spawn`, `shell-quote`, `tar`, `ws`, `postcss`, entre otros). Para varios, `npm audit` solo propone cambios de versión mayor que no corresponden al SDK 54 en uso (`expo-router` 58.x en lugar de 6.x, o bajar `expo` a 52.x).

**Decisión:** no se aplicó `npm audit fix --force` antes de la demostración de P4, porque cambiar versiones mayores del SDK sin probar la app en un dispositivo puede romper el cliente que se va a mostrar. La medida del escenario («cero hallazgos altos o críticos») se cumple en el backend y **no se cumple en el frontend**. Queda como deuda de seguridad con responsable: actualizar el SDK de Expo y repetir `npm audit`.
