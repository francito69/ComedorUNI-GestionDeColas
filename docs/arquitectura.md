# El dominio no conoce el framework

## Objetivo y herramienta

Se amplió la regla de arquitectura existente con **import-linter**, la misma herramienta que ya utilizaba el proyecto. El build comprueba que los dominios de Colas y Menú no dependan del framework ni de los adaptadores.

La configuración se encuentra en [`.importlinter`](../.importlinter). Se mantiene `include_external_packages = True` para que las restricciones incluyan paquetes externos.

## Reglas ampliadas

| Regla | Paquete de dominio | Dependencias prohibidas |
| --- | --- | --- |
| `regla_dominio` | `backend.src.modules.colas.domain` | `backend.src.shared`, infraestructura de Colas, adaptadores de Menú y los paquetes externos de la lista siguiente. |
| `dominio_menu_independiente_de_adaptadores` | `backend.src.modules.oferta.menu.domain` | `backend.src.shared`, adaptadores de Menú y los mismos paquetes externos. |

Paquetes externos prohibidos, incluidos sus subpaquetes:

- `fastapi` y `starlette`: framework HTTP.
- `pydantic`: modelos y validación del adaptador.
- `uvicorn`: servidor de la aplicación.
- `psycopg2`, `redis` y `aio_pika`: persistencia y mensajería de infraestructura.

Las reglas existentes de independencia entre módulos y de dependencias de `shared` también siguen activas. La lógica de dominio utiliza entidades y puertos propios; las traducciones HTTP y los modelos generados permanecen en el adaptador.

Los dos dominios tampoco pueden importar `shared`, ni directamente ni a través de otros módulos. Los adaptadores pueden utilizar sus conexiones y clientes de infraestructura e implementar los puertos definidos en el dominio. Esta restricción complementa `shared_no_conoce_modulos`, que controla la dependencia en el sentido contrario.

## Ejecución local

Con un entorno virtual activo, desde la raíz del repositorio:

```powershell
python -m pip install -r backend/requirements-ci.txt
python -m pip install -e . --no-deps
lint-imports --no-cache
python -m pytest backend/tests/ -q
```

`requirements-ci.txt` instala las dependencias necesarias para las reglas y las pruebas. Las pruebas ordinarias sustituyen servicios externos; cuatro casos de reserva utilizan PostgreSQL real si se define `TEST_POSTGRES_DSN` y se omiten si no existe esa variable. Redis y RabbitMQ siguen simulados en esas pruebas y no se cargan componentes biométricos. Para ejecutar la aplicación completa se utiliza `backend/requirements.txt`.

## Integración continua

El workflow [`build`](../.github/workflows/ci.yml) se ejecuta con cada `push` y `pull_request`, usando Python 3.11. Esta revisión añade un servicio efímero PostgreSQL 15 con healthcheck y `TEST_POSTGRES_DSN` para ejecutar los cuatro casos de integración. Ese cambio está verificado por lectura del YAML, sin una corrida remota todavía. Realiza estos pasos:

1. Instala las dependencias de CI y el proyecto.
2. Ejecuta `lint-imports --no-cache`.
3. Si la arquitectura cumple las reglas, ejecuta las pruebas del backend.
4. Guarda los logs disponibles como artefactos, incluso si falla la arquitectura.

El fallo de import-linter se propaga al job. No se utiliza `continue-on-error` para permitir una infracción de arquitectura. Cuando la regla falla, el build queda rojo y las pruebas posteriores se omiten.

En las ramas cuyo nombre comienza con `test/arquitectura-`, el workflow instala Xvfb, xterm y scrot para guardar una captura del terminal real que ejecuta import-linter. El script [`verificar_arquitectura_ci.sh`](../backend/scripts/verificar_arquitectura_ci.sh) guarda la imagen antes de devolver el código de salida original. En entornos sin esas herramientas, ejecuta el mismo linter y guarda su salida textual.

## Demostración de que la regla falla

La demostración se realizó en la rama `test/arquitectura-framework-dominio`. Se añadió deliberadamente esta dependencia en ambos dominios:

```python
from fastapi import HTTPException
```

Los archivos modificados temporalmente fueron:

- `backend/src/modules/colas/domain/casos_uso.py`.
- `backend/src/modules/oferta/menu/domain/consulta.py`.

El resultado local mostró las dos reglas como `BROKEN`, identificó los imports de la línea 1 y devolvió código **1**. El build remoto falló en el paso de arquitectura por esas mismas dependencias.

Después se retiró la infracción mediante un commit de `git revert`, conservando en el historial tanto la prueba negativa como su reversión. El dominio final no contiene los imports deliberados.

## Evidencia

La verificación actual de concurrencia y fallos está en [evidencias-reserva](arquitectura/evidencias-reserva/README.md). Los registros siguientes conservan la demostración histórica de frameworks de noviembre; no son una ejecución remota de los cambios actuales.

Los archivos de evidencia se conservan en [`evidencias-framework/`](arquitectura/evidencias-framework/). Los logs locales incluyen el commit, el comando y el código de salida. Las capturas provienen del terminal de Ubuntu del runner de GitHub Actions; no son imágenes recreadas a partir de un resultado esperado.

| Estado | Commit | Resultado local | GitHub Actions |
| --- | --- | --- | --- |
| Rojo: imports deliberados de FastAPI | [`8dbed7b`](https://github.com/francito69/ComedorUNI-GestionDeColas/commit/8dbed7bda7023c2d7708955b9c82d28b40ca0b6a) | 2 reglas incumplidas; código 1. | [Build rojo](https://github.com/francito69/ComedorUNI-GestionDeColas/actions/runs/43383539928): arquitectura fallida y pruebas omitidas. |
| Verde: reversión de la infracción | [`4a01847`](https://github.com/francito69/ComedorUNI-GestionDeColas/commit/4a0184765f22c80c58cd7d341b34ff7e0748b7f6) | 4 reglas cumplidas; código 0; 44 pruebas aprobadas. | [Build verde](https://github.com/francito69/ComedorUNI-GestionDeColas/actions/runs/43383718780): arquitectura y 44 pruebas aprobadas. |

### Captura roja

![Terminal de CI: los dominios importan FastAPI, dos reglas BROKEN y código de salida 1](arquitectura/evidencias-framework/ci-rojo.png)

### Captura verde

![Terminal de CI: cuatro reglas KEPT y código de salida 0 después de revertir los imports](arquitectura/evidencias-framework/ci-verde.png)

### Logs y trazabilidad

- Local rojo: [salida de arquitectura](arquitectura/evidencias-framework/local-rojo-arquitectura.txt) y [metadatos del commit y código de salida](arquitectura/evidencias-framework/local-rojo.json).
- Local verde: [salida de arquitectura](arquitectura/evidencias-framework/local-verde-arquitectura.txt), [pruebas](arquitectura/evidencias-framework/local-verde-pruebas.txt) y [metadatos](arquitectura/evidencias-framework/local-verde.json).
- CI rojo: [salida de arquitectura](arquitectura/evidencias-framework/ci-rojo-arquitectura.txt), [log completo del job](arquitectura/evidencias-framework/ci-rojo-job.txt) y [estados de los pasos obtenidos de GitHub](arquitectura/evidencias-framework/ci-rojo-jobs.json).
- CI verde: [salida de arquitectura](arquitectura/evidencias-framework/ci-verde-arquitectura.txt), [resultado de las pruebas](arquitectura/evidencias-framework/ci-verde-pruebas.txt) y [estados de los pasos obtenidos de GitHub](arquitectura/evidencias-framework/ci-verde-jobs.json).

Los artefactos originales también están asociados a las ejecuciones: [rojo](https://github.com/francito69/ComedorUNI-GestionDeColas/actions/runs/43383539928/artifacts/14016769147) y [verde](https://github.com/francito69/ComedorUNI-GestionDeColas/actions/runs/43383718780/artifacts/14017891299). Se guardaron las copias anteriores en Git para conservar la evidencia cuando expiren los artefactos de Actions.

El historial conserva además un primer ciclo rojo/verde (`8db4fef` y `2aa6ef6`). Se repitió la demostración después de ajustar el tiempo de captura del terminal; las imágenes anteriores corresponden al segundo ciclo verificado.

## Reproducir la prueba negativa

Sobre una copia de trabajo limpia, con las dependencias anteriores instaladas:

```powershell
git switch --detach 8dbed7bda7023c2d7708955b9c82d28b40ca0b6a
lint-imports --no-cache
```

El comando debe terminar con código 1 y señalar los dos imports de FastAPI. Para volver al estado correcto de la rama:

```powershell
git switch test/arquitectura-framework-dominio
lint-imports --no-cache
python -m pytest backend/tests/ -q
```

La infracción solo se conserva en los commits de demostración; el estado final de la rama mantiene el framework fuera de ambos dominios.
