# Notas de la discusión — los tres fragmentos (Semana 07, paso 1)

Discusión en equipo, sin computadora, sobre los tres fragmentos que entregó el
profesor. Regla del paso: primero el problema, después el patrón. Estas notas
pasan a la ficha del paso 2 (`ficha-decision.md`).

Criterio usado (teoría de la semana 7, "Cuándo el patrón sobra"):

| No lo apliques si | Sí lo aplicas si |
|---|---|
| Hay una sola implementación y nadie prevé otra | Ya hay dos o tres casos vivos, no imaginados |
| El cambio que promete absorber nunca fue pedido | El `if` encadenado crece con cada tipo nuevo |
| Se justifica con «por si acaso» o «es buena práctica» | Un escenario de calidad propio lo exige |
| Para entender tres líneas hay que abrir cinco archivos | Permite probar el dominio sin infraestructura |
| Lo propuso una herramienta y nadie lo discutió | El equipo puede decir qué se pierde al aplicarlo |

«No aplica ningún patrón, y este es el motivo» vale lo mismo que aplicar el
correcto.

## Fragmento A — `if` encadenado por tipo de comprobante

**Qué se repite / qué cambia:** cada vez que el negocio agrega un tipo de
comprobante (boleta, factura, nota de crédito...), alguien abre el mismo método
y agrega otra rama al `if`. El cambio no es hipotético: ya pasó varias veces,
por eso el `if` creció.

**Problema en una frase:** el mismo método se edita por cada tipo nuevo, y
cada edición arriesga romper las ramas que ya funcionaban.

## Fragmento B — dos clases casi iguales, dos proveedores

**Qué se repite / qué cambia:** las dos clases hacen lo mismo para el negocio
(enviar/consultar algo a un proveedor externo), pero cada una habla el formato
de su proveedor. El código que las usa tiene que saber con cuál de las dos
está hablando.

**Problema en una frase:** el sistema depende de dos interfaces externas
distintas para una misma operación, y esa diferencia de formato se filtra
hacia el código que las llama.

## Fragmento C — cuarenta líneas estables

**Qué se repite / qué cambia:** nada. Funcionan, nadie las tocó en un año y
nadie prevé cambiarlas. No hay segunda implementación ni cambio pedido.

**Problema en una frase:** no tiene problema; es código feo pero estable, y
el único riesgo real sería tocarlo sin necesidad.

## Trampas que revisamos antes de cerrar cada problema

- **A:** decir "aquí va un Factory". El problema no es *crear* el objeto
  correcto, es que el *comportamiento* de cada tipo vive en un mismo método.
- **B:** decir "una clase base con lo común". El problema que nombramos es
  que hay dos formatos externos distintos, no código duplicado interno; la
  herencia queda como alternativa a mirar en la ficha, no como respuesta.
- **C:** "ya que estamos, lo limpiamos". Si la única razón es "por si acaso",
  el patrón sobra.
