#!/usr/bin/env bash
# Regenera los PNG de docs/c4/*.puml a partir de la fuente versionada.
set -euo pipefail
cd "$(dirname "$0")"
jar="${PLANTUML_JAR:-plantuml.jar}"
if [ ! -f "$jar" ]; then
  echo "No se encontró $jar. Descárgalo con:" >&2
  echo "  curl -sL -o docs/c4/plantuml.jar https://github.com/plantuml/plantuml/releases/latest/download/plantuml.jar" >&2
  exit 1
fi
java -DRELATIVE_INCLUDE=. -jar "$jar" -tpng -o img contexto.puml contenedores.puml componentes.puml
echo "Generado en docs/c4/img/"
