# Fichas de decisión

Una ficha por fragmento, los tres. Las notas de origen están en `notas-discusion.md`. Los patrones que propuso la IA y el motivo de cada rechazo están en `../bitacora-ia.md`, sección Semana 07.

Cada decisión se justifica con el criterio de la teoría (“Cuándo el patrón sobra”) y con el principio SOLID que el patrón protege, leído como principio de acoplamiento: que un cambio no se propague.

## Ficha de decisión, Fragmento A

### Problema que se repite

Cada tipo nuevo de comprobante obliga a editar el mismo método y sumar otra rama al `if` encadenado, y cada edición puede romper ramas que ya funcionaban.

### Patrón evaluado

Strategy: una interfaz `Comprobante` con una implementación por tipo, elegida según el tipo del comprobante. Alternativa mirada: una tabla de funciones indexada por tipo (un `dict` de tipo a función).

### Decisión

SE APLICA

### Motivo, en una frase

Cumple dos filas de «sí lo aplicas si»: el `if` encadenado crece con cada tipo nuevo, y el cambio ya lo pide el negocio, no es imaginado.

### Principio SOLID que protege

Abierto y cerrado (O): un tipo nuevo se agrega con una clase nueva, sin editar el código que ya funciona. Protege también S, porque cada tipo tiene una sola razón para cambiar: sus propias reglas.

### Qué se pierde al aplicarlo

Un archivo por tipo más la interfaz, y un salto de indirección. Para leer qué hace un tipo de comprobante ya no basta con un método, hay que ir a su clase. Si las ramas fueran de una o dos líneas sin estado, la tabla de funciones daría el mismo beneficio con menos archivos. Elegimos Strategy porque cada tipo tiene lógica propia que no cabe en una función suelta.

## Ficha de decisión, Fragmento B

### Problema que se repite

Dos clases casi iguales hacen la misma operación de negocio contra dos proveedores distintos, cada una con su propio formato. El código que las usa tiene que saber con cuál está tratando, y la diferencia de formato se filtra hacia quien las llama.

### Patrón evaluado

Adapter: una interfaz propia del sistema (el puerto) con lo que el negocio necesita, y un adaptador por proveedor que traduce a su formato. Alternativa mirada: una clase base abstracta con lo común y dos subclases (Template Method).

### Decisión

SE APLICA

### Motivo, en una frase

Cumple dos filas de «sí lo aplicas si»: ya hay dos casos vivos (dos proveedores reales, no uno imaginado), y con el puerto se puede probar el dominio con un adaptador falso, sin infraestructura.

### Principio SOLID que protege

Inversión de dependencias (D): el dominio define el puerto y cada proveedor lo implementa en infraestructura. Es la misma regla que ya rompe el build desde la semana 6 (`.importlinter`). Protege también L, porque cualquiera de los dos adaptadores tiene que servir donde se espera el puerto.

### Qué se pierde al aplicarlo

Una interfaz más y una capa de traducción por proveedor. Cada campo pasa por un mapeo, y cuando un proveedor cambia su formato hay que actualizar el adaptador además del cliente. Descartamos la herencia porque comparte código interno pero no oculta el formato externo: quien llama seguiría eligiendo subclase y conociendo detalles de cada proveedor.

## Ficha de decisión, Fragmento C

### Problema que se repite

Ninguno. Son cuarenta líneas que funcionan, que nadie toca hace un año y que nadie prevé cambiar. No hay segunda implementación ni cambio pedido.

### Patrón evaluado

Ninguno aplicado. Miramos Strategy y Template Method (por la forma del código) y una extracción en funciones más pequeñas.

### Decisión

NO SE APLICA

### Motivo, en una frase

Cumple tres filas de «no lo apliques si»: hay una sola implementación y nadie prevé otra, el cambio que el patrón absorbería nunca fue pedido, y la única justificación sería «por si acaso» o «es buena práctica».

### Principio SOLID que protege

Ninguno está en riesgo. Las cuarenta líneas tienen una sola razón para cambiar, y esa razón no apareció en un año.

### Qué se pierde al aplicarlo

Se perdería estabilidad a cambio de nada. Tocar código que funciona hace un año introduce riesgo de regresión, y con un patrón encima habría que abrir varios archivos para entender cuarenta líneas (otra fila de «no lo apliques si»). Si mañana aparece el cambio, se decide entonces, con el caso real en la mano.

Siguen pendientes los puntos de antes: que “lógica propia” en A coincida con el fragmento impreso, que `.importlinter` exista como se describe y que el enlace a las notas apunte al nombre real del archivo.
