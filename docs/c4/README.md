# Modelo C4

[workspace.dsl](workspace.dsl) es la fuente de las cinco vistas actuales. Las imágenes se generan mediante exportación Structurizr a PlantUML y renderizado local; no se editan a mano. Las rutas de código del modelo son relativas a `backend/src`.

| Nivel | Vista | Imagen |
| --- | --- | --- |
| 1 | Contexto y sistemas externos | [Contexto](img/Contexto.png) |
| 2 | Contenedores | [Contenedores](img/Contenedores.png) |
| 3 | Componentes principales del backend | [Componentes](img/Componentes.png) |
| 3 | Reserva: dominio, puerto y adaptadores | [Reserva](img/Reserva.png) |
| 3 | Consulta de Menú y evento en memoria | [Menú](img/Menu.png) |

La separación de los detalles de Reserva y Menú evita concentrar todas las relaciones en una sola figura. Las tres vistas de componentes abren el mismo backend; no representan contenedores adicionales. La [leyenda](leyenda.md) explica responsabilidades, dependencias y límites.

## Regenerar desde la raíz del repositorio

Requisitos: Java, Structurizr CLI descomprimido y PlantUML JAR. En esta revisión se utilizaron Java 26.0.1, Structurizr CLI 2025.11.09 y PlantUML 1.2026.10. Las herramientas descargadas y la exportación intermedia se encuentran en `build`, sin formar parte del commit.

```powershell
./docs/c4/generar.ps1 `
  -StructurizrLib ./build/c4-tools/structurizr/lib `
  -PlantUmlJar ./build/c4-tools/plantuml.jar `
  -Java 'C:/Program Files/Java/jdk-26.0.1/bin/java.exe'
```

Para otras instalaciones, reemplazar las rutas. El script valida el DSL, exporta las vistas a `build/c4-export` y renderiza las cinco figuras en `docs/c4/img`. Ante un error devuelve un fallo en vez de copiar la imagen correspondiente. No requiere ejecutar el backend ni conectar servicios externos.

En esta máquina, la política de PowerShell impedía ejecutar archivos `.ps1`. La comprobación se realizó con autorización, mediante `powershell -NoProfile -ExecutionPolicy Bypass -File docs/c4/generar.ps1` y los mismos parámetros de herramientas, sin cambiar la política persistente del equipo.

Herramientas y documentación: [Structurizr CLI](https://github.com/structurizr/cli/releases/tag/v2025.11.09), [validación](https://docs.structurizr.com/cli/validate), [exportación a PlantUML](https://docs.structurizr.com/export) y [PlantUML](https://github.com/plantuml/plantuml/releases/tag/v1.2026.10).

## Verificación de esta revisión

Se validó el DSL con Structurizr y se renderizaron las vistas con PlantUML. La revisión visual comprueba nombres, dirección de dependencias y legibilidad. Esto verifica la documentación, sin acreditar pruebas de carga o despliegue de varias réplicas.

Las imágenes `*-dark.png` y `*-dark-key.png` son exportaciones previas, conservadas como antecedentes. Las figuras vigentes son las enlazadas arriba. `Contexto-dark-key.png` contiene una leyenda gráfica y no sustituye a Contexto.

Para el informe debe usarse `img/Contexto.png`, generado desde el DSL, y los detalles de componentes que correspondan. El PDF original se encontró fuera del repositorio y se revisó en [revisión del informe](../informe/revision-entrega-1.md). Falta insertar las figuras en la fuente editable y exportar la nueva edición.
