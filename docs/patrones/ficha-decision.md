# Fichas de decisión — Semana 07

Una ficha por fragmento, los tres. Las notas de origen están en
[`notas-discusion.md`](notas-discusion.md); los patrones que propuso la IA y
el motivo de cada rechazo, en [`../bitacora-ia.md`](../bitacora-ia.md) (sección Semana 07).

Cada decisión se justifica con el criterio de la teoría ("Cuándo el patrón
sobra") y con el principio SOLID que el patrón protege, leído como principio
de acoplamiento: que un cambio no se propague.

---

# Ficha de decisión, Fragmento A

## Problema que se repite
Cada tipo nuevo de comprobante obliga a editar el mismo `if` encadenado, y
cada edición toca el método por el que pasan todos los tipos que ya
funcionaban.

## Patrón evaluado
Strategy: una interfaz `Comprobante` con una implementación por tipo,
elegida por el tipo del comprobante.
Alternativa mirada: tabla de funciones indexada por tipo (`dict` tipo → función).

## Decisión
SE APLICA

## Motivo, en una frase
Cumple dos filas de «sí lo aplicas si»: el `if` encadenado crece con cada
tipo nuevo, y ya hay varios tipos vivos (boleta, factura, nota de crédito),
no imaginados.

## Principio SOLID que protege
**O, abierto y cerrado:** un tipo nuevo se agrega con una clase nueva, sin
editar el código que ya funciona. También **S**: cada tipo tiene una sola
razón para cambiar, sus propias reglas.

## Qué se pierde al aplicarlo
Un archivo por tipo más la interfaz, y un salto de indirección: para leer qué
hace una factura ya no basta con leer un método, hay que ir a su clase. Si las
ramas fueran de una o dos líneas sin estado, la tabla de funciones daría el
mismo beneficio con menos archivos; elegimos Strategy porque cada tipo tiene
reglas propias (cálculo, formato, validación) que no caben en una función suelta.

---

# Ficha de decisión, Fragmento B

## Problema que se repite
Dos clases hacen la misma operación de negocio contra dos proveedores
distintos, cada una con su propio formato, y el código que las usa tiene que
saber con cuál está hablando.

## Patrón evaluado
Adapter: una interfaz propia del sistema (el puerto) con lo que el negocio
necesita, y un adaptador por proveedor que traduce a su formato.
Alternativa mirada: clase base abstracta con lo común y dos subclases
(Template Method).

## Decisión
SE APLICA

## Motivo, en una frase
Cumple dos filas de «sí lo aplicas si»: ya hay dos casos vivos (dos
proveedores reales, no uno imaginado), y con el puerto se puede probar el
dominio con un adaptador falso, sin infraestructura.

## Principio SOLID que protege
**D, inversión de dependencias:** el dominio define el puerto y cada
proveedor lo implementa en infraestructura. Es la misma regla que ya rompe el
build desde la semana 6 (`.importlinter`). También **L**: cualquiera de los
dos adaptadores tiene que servir donde se espera el puerto, sin sorpresas.

## Qué se pierde al aplicarlo
Una interfaz más y una capa de traducción por proveedor: cada campo pasa por
un mapeo, y cuando un proveedor cambia su formato hay que actualizar el
adaptador además del cliente. La herencia se descartó porque comparte código
interno pero no oculta el formato externo: el que llama seguiría eligiendo
subclase y conociendo detalles de cada proveedor.

---

# Ficha de decisión, Fragmento C

## Problema que se repite
Ninguno. Cuarenta líneas que funcionan, que nadie toca hace un año y que nadie
prevé cambiar.

## Patrón evaluado
Ninguno aplicado. Se miraron Strategy y Template Method (por la forma del
código) y una extracción en funciones más pequeñas.

## Decisión
NO SE APLICA

## Motivo, en una frase
Cumple tres filas de «no lo apliques si»: hay una sola implementación y nadie
prevé otra, el cambio que el patrón absorbería nunca fue pedido, y la única
justificación sería «por si acaso» o «es buena práctica».

## Principio SOLID que protege
Ninguno está en riesgo. Las 40 líneas tienen una sola razón para cambiar, y
esa razón no apareció en un año: no hay un cambio que se esté propagando.

## Qué se pierde al aplicarlo
Se perdería estabilidad a cambio de nada: tocar código que funciona hace un
año introduce riesgo de regresión, y con un patrón encima, para entender
cuarenta líneas habría que abrir varios archivos (otra fila de «no lo
apliques si»). Si mañana aparece el cambio, se decide entonces, con el caso
real en la mano.
