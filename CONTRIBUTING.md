# Cómo trabajamos en el repositorio

Convención acordada tras la revisión de la Entrega 1, que observó commits sin prefijo, ramas sin convención y ausencia de una rama `develop`.

## Ramas

- `main` es la única rama larga: lo que está en `main` levanta con `docker compose up --build` y pasa la CI.
- Todo cambio sale de un issue y va en una rama `tipo/<número de issue>-descripcion-corta`, por ejemplo `fix/24-raciones-identidades` o `feature/42-pagar-primer-item-de-deuda`.
- Tipos de rama: `feature`, `fix`, `docs`, `test`, `refactor`, `ci` y `chore`. Solo los cambios de mantenimiento sin efecto en el sistema (`chore`, por ejemplo ignorar una carpeta) pueden ir sin issue.

**No usamos `develop`.** Somos cuatro, no hay versiones en paralelo que mantener y cada entrega se toma de `main` en un commit concreto. Una segunda rama larga solo agregaría merges de `develop` a `main` sin proteger nada que la CI no proteja ya. Lo que `develop` haría (integrar antes de publicar) lo hace el PR, con la CI corriendo sobre la rama.

Historial: hasta la semana 11 convivieron ramas como `ramita` o `semana7/entrega`. Desde el PR #33 todas llevan tipo, y las de funcionalidad, el número de issue.

## Commits

Prefijo de Conventional Commits con el módulo entre paréntesis cuando aplica:

```
feat(api): implementar consulta según contrato OpenAPI
fix(colas): impedir reservas duplicadas bajo bloqueo transaccional
refactor(colas): extraer _notificar_llamado en worker.py
test(caracterizacion): agregar casos borde de colas/worker.py
docs(adr): registrar ADR-004
ci(arquitectura): prohibir framework e infraestructura en los dominios
```

Un commit hace una sola cosa y deja la CI en verde. En una refactorización, cada paso es un commit aparte (Lab 14).

## Pull requests

- El PR cierra su issue (`Closes #N`) y explica qué cambia y cómo se verificó.
- Se integra cuando la CI está en verde: job `build` (contratos de import-linter y pruebas con PostgreSQL) y job `contenedores` (clon limpio con un solo comando).
- Se integra con **merge commit**, no con squash, para conservar los pasos pequeños que muestran cómo se hizo el cambio (por ejemplo, los cuatro pasos de la refactorización del PR #43).

## Antes de abrir el PR

```powershell
python -m pip install -r backend/requirements-ci.txt
python -m pip install -e . --no-deps
lint-imports --no-cache
python -m pytest backend/tests/ -q
```

Las decisiones de arquitectura nuevas van como ADR en `docs/adr/` (formato de Nygard). El índice de la documentación está en [docs/arquitectura.md](docs/arquitectura.md).
