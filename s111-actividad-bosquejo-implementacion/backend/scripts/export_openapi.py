"""Exporta el esquema OpenAPI de la app a backend/openapi.yaml.

Uso (desde la carpeta backend/):
    python -m scripts.export_openapi
"""
from pathlib import Path

import yaml

from src.main import app

OUTPUT = Path(__file__).resolve().parent.parent / "openapi.yaml"


def main() -> None:
    schema = app.openapi()
    with OUTPUT.open("w", encoding="utf-8") as f:
        yaml.safe_dump(schema, f, sort_keys=False, allow_unicode=True)
    print(f"OpenAPI exportado a {OUTPUT}")


if __name__ == "__main__":
    main()
