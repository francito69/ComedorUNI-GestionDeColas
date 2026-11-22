# Evidencia local de reserva y fallos

Verificación de conciliación ejecutada el 22 de noviembre de 2026 sobre la combinación de la rama local (HEAD b1c4a03) y main remoto c21828c, sin crear un commit de integración. Los hashes SHA-256 de los archivos de prueba ejecutados se conservan en [resultado.json](resultado.json), junto con versiones y códigos de salida. No se atribuye este resultado a una ejecución remota.

## Resultado

- **84 pruebas aprobadas, ninguna omitida**, sin advertencias en esta ejecución.
- **Cuatro contratos de arquitectura cumplidos**, ninguno incumplido.
- PostgreSQL **18.4** y Python **3.14.0** locales. Las versiones exactas reportadas por los ejecutables constan en `resultado.json`.
- Cluster nuevo en un directorio único de `build`, escuchando solo en loopback y en un puerto libre. No se usaron bases existentes. El script detuvo el servidor al finalizar; cada prueba eliminó su esquema exclusivo.

Logs originales de herramientas, no resultados recreados: [pytest](pruebas.txt) y [import-linter](arquitectura.txt).

## Casos PostgreSQL ejecutados

| Caso | Estímulo | Resultado comprobado |
| --- | --- | --- |
| Capacidad y cancelación | 20 reservas de estudiantes distintos, hasta 10 hilos, capacidad 5 heredada de configuración. | Solo números 1 a 5; al cancelar el 2 se libera una ración y se reserva el número 6. |
| Reserva única | 20 intentos del mismo estudiante, hasta 10 hilos. | Una reserva y 19 rechazos por `TurnoDuplicado`; una sola fila del estudiante. |
| HTTP y última ración | 100 solicitudes arrancan desde una barrera; hasta 16 reservas SQL en curso, capacidad 1. | Un HTTP 200, 99 HTTP 409 por agotamiento, una fila y una publicación de éxito. |
| HTTP y mismo estudiante | 20 solicitudes arrancan desde una barrera; hasta 16 reservas SQL en curso, capacidad 20. | Un HTTP 200, 19 HTTP 409 por duplicado, una fila y una publicación de éxito. |

Fuente: [test_reserva_postgres_integracion.py](../../../backend/tests/test_reserva_postgres_integracion.py). El esquema mínimo no incluye índice único por estudiante: la exclusión de duplicados se comprueba mediante bloqueo y regla de dominio, sin depender de esa restricción adicional.

## Qué es real y qué está simulado

Son reales el router FastAPI en proceso, el servicio de reserva, el dominio, el adaptador SQL, la consulta de posición y las conexiones PostgreSQL. El transporte de las pruebas HTTP es `TestClient`, sin servidor TCP. Se simulan la sesión, la identificación del estudiante, la selección del servicio/día y la publicación a RabbitMQ. Se cuenta el intento de publicación; no se acredita recepción en un broker.

Los tests de [fallos RabbitMQ](../../../backend/tests/test_rabbitmq_fallos.py) comprueban respaldo Redis, diagnóstico de pérdida cuando broker y respaldo fallan y continuidad del worker mediante errores simulados. Se conservan además las pruebas de main de timeout, circuit breaker, reenvío y protección de PostgreSQL. Los de [WebSocket](../../../backend/tests/test_ws_bus.py) comprueban entrega local con Redis y administradores simulados. No prueban una caída real de infraestructura, persistencia de cancelación, tres réplicas, 500 sockets ni latencia inferior a 500 ms.

## Reproducción

Desde la raíz del repositorio, con el entorno de CI ya instalado y una instalación local de PostgreSQL:

```powershell
./backend/scripts/verificar_reserva_postgres.ps1 -PostgresBin 'C:/Program Files/PostgreSQL/18/bin'
```

El script acepta `-Python` y `-Linter` para otras rutas. En esta máquina se ejecutó con autorización en un proceso PowerShell con `-ExecutionPolicy Bypass`, sin modificar la política persistente. Usa autenticación de confianza solo en el cluster exclusivo de pruebas, accesible por loopback; no es una configuración de despliegue.

También pueden ejecutarse las pruebas contra una base exclusiva existente mediante `TEST_POSTGRES_DSN`, siguiendo el [README principal](../../../README.md). La CI se prepara con PostgreSQL **15** para coincidir con el Compose del proyecto, pero todavía no se ha ejecutado ni comprobado remotamente por falta de acceso al repositorio. La evidencia local de PostgreSQL 18 no acredita por sí sola el resultado de PostgreSQL 15.
