# Inventario de Deuda Técnica — ComedorUNI

Inventario levantado con 4 fuentes: análisis estático ([`docs/deuda/analisis/ruff.json`](deuda/analisis/ruff.json), 245 hallazgos), reglas de arquitectura (`lint-imports`: 4/4 en verde), complejidad ciclomática (`radon cc`) y puntos calientes ([`docs/deuda/puntos-calientes.csv`](deuda/puntos-calientes.csv)).

Ordenado por **interés** (costo extra por cada cambio o falla en producción) y relación interés/costo.

| # | Qué es | Interés (horas extra / mes) | Costo (horas de trabajo) | Riesgo y sustento |
|---|---|---|---|---|
| **1 ★ (Semana 14)** | **Nombre no definido `get_turnos_a_notificar` en `colas/worker.py`** (punto caliente: 3 commits, CC máx 7, índice de calor 21; el `NameError` ya había sido corregido en `04f409d`, pero los workers seguían sin pruebas y acoplados a efectos externos, cubiertos y refactorizados en pasos cortos). **(Atendido el 5/12/2026, PR #43)** | **6 h/mes** (depuración manual y notificaciones perdidas en cola) | **1.5 h** | **Alto.** El worker lanza `NameError` en producción cada pocos segundos, rompiendo el aviso automático a estudiantes. |
| **2** | **Alta complejidad ciclomática en `oferta/menu/adaptadores/postgres.py`** (CC máx 17, promedio 16.5). | **4 h/mes** (cada cambio de consulta o filtro exige pruebas manuales largas) | **4 h** | **Alto.** Un método con CC=17 concentra demasiadas ramas SQL y manejo de errores, propenso a regresiones. |
| **3** | **Concentración de lógica y rutas en `colas/router.py`** (punto caliente #1: 5 commits, CC máx 7, CC total 47, índice de calor 35). | **4 h/mes** (conflictos de merge y pruebas lentas al tocar endpoints de cola) | **5 h** | **Medio.** Es el archivo que más cambia; mantener lógica de negocio en el router acopla FastAPI con reglas de cola. |
| **4** | **Rechazos TCP (~2.92%) y handshake WebSocket `403` bajo 500 VUs** (detectado en Lab 12: `carga/escenario.js`). | **3 h/mes** (reintentos de clientes móviles en hora pico de almuerzo) | **4 h** | **Medio.** El `p95` ya cumple `< 500 ms` (`368 ms`), pero el arranque brusco de 500 conexiones aún rechaza ~2.9%. |
| **5** | **245 hallazgos de `ruff` acumulados en `backend/`** (imports sin usar, variables no utilizadas y formato). | **2 h/mes** (ruido en revisiones de PR y riesgo de errores ocultos) | **3 h** | **Bajo.** No rompe ejecución inmediata, pero dificulta detectar bugs reales en el código. |
| **6** | **Falta de índice/restricción de unicidad en flujo heredado de `colas/service.py`** (coexiste con `domain/casos_uso.py`). | **1.5 h/mes** (mantener dos caminos paralelos al cambiar reglas de turno) | **6 h** | **Bajo.** `lint-imports` protege el dominio, pero mantener `service.py` legado duplica esfuerzo. |

## Ítem seleccionado para pagar en la Semana 14
Se defiende el **Ítem #1 (`get_turnos_a_notificar` en `backend/src/modules/colas/worker.py`)** porque tiene el **interés más alto (`6 h/mes`)** con el **menor costo (`1.5 h`)** y un **riesgo Alto** verificado directamente en los logs de ejecución del contenedor (`[Queue] Error en worker: name 'get_turnos_a_notificar' is not defined`), además de ser el segundo punto más caliente del repositorio (`calor = 21`).
