# Modelo C4 de ComedorUNI

Dos fuentes equivalentes del mismo modelo, como acepta la guía del laboratorio:

- **`workspace.dsl`** (Structurizr DSL, la herramienta recomendada por la guía).
- **`*.puml`** (PlantUML + C4-PlantUML) — es la que se usa para generar las imágenes en
  `img/`, porque el equipo no tenía Docker/Structurizr Lite a mano y PlantUML corre solo
  con Java.

Si editas el modelo, edita ambas fuentes: no hay conversión automática entre ellas.
`workspace.dsl` se validó exportándolo con `structurizr-cli` (`export -format plantuml`) y
comparando el resultado contra los `.puml` — mismas cajas, mismas flechas, mismos textos.

## Archivos

- `workspace.dsl` — modelo completo en Structurizr DSL: contexto, contenedores y los
  componentes del **Backend (API + Workers)**, con las tres vistas (`Contexto`,
  `Contenedores`, `Componentes`).
- `contexto.puml` / `img/contexto.png` — nivel 1.
- `contenedores.puml` / `img/contenedores.png` — nivel 2.
- `componentes.puml` / `img/componentes.png` — nivel 3, abre el contenedor **Backend
  (API + Workers)** completo (el que concentra las reglas de negocio: turnos, auth,
  configuración y menú viven todos en el mismo proceso FastAPI); los otros cuatro
  contenedores quedan cerrados.
- `lib/` — copia local de [C4-PlantUML](https://github.com/plantuml-stdlib/C4-PlantUML)
  (`C4.puml`, `C4_Context.puml`, `C4_Container.puml`, `C4_Component.puml`), fijada en este
  commit para que el build no dependa de que GitHub esté arriba ni de qué versión de la
  librería exista mañana.
- `leyenda.md` — qué muestra cada figura, qué se dejó afuera y las observaciones del equipo.
- `generar-diagramas.sh` — regenera los tres PNG desde los `.puml`.

## Regenerar los diagramas (PlantUML → PNG, lo que se sube)

Requisitos: Java 11+ (cualquier JDK sirve, PlantUML no necesita Graphviz para estos diagramas).

```bash
# si no tienes plantuml.jar todavía:
curl -sL -o docs/c4/plantuml.jar \
  https://github.com/plantuml/plantuml/releases/latest/download/plantuml.jar

./docs/c4/generar-diagramas.sh
```

Los PNG se guardan en `docs/c4/img/`. El commit revisado es el que tiene `.puml` y `.png`
sincronizados: si editas un `.puml`, corre el script antes de subir.

## Abrir workspace.dsl en Structurizr Lite (opcional, con Docker)

```bash
docker run -it --rm -p 8080:8080 -v "$PWD/docs/c4:/usr/local/structurizr" structurizr/lite
# luego, en el navegador:
http://localhost:8080
```

## Validar workspace.dsl sin Docker (structurizr-cli)

```bash
curl -sL -o structurizr-cli.zip \
  https://github.com/structurizr/cli/releases/latest/download/structurizr-cli.zip
unzip structurizr-cli.zip -d structurizr-cli
java -cp "structurizr-cli/lib/*" com.structurizr.cli.StructurizrCliApplication \
  export -workspace docs/c4/workspace.dsl -format plantuml -output /tmp/dsl-check
```

Si termina sin errores y escribe seis `.puml` (contexto, contenedores, componentes, cada
uno con su archivo `-key`), el DSL es válido.
