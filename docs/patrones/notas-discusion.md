# Notas de la discusión: los tres fragmentos (semana 07, paso 1)

Discusión en equipo, sin computadora, sobre los tres fragmentos que entregó el profesor. Regla del paso: primero el problema, después el patrón.

Criterio usado (teoría de la semana 7, “Cuándo el patrón sobra”):

| No lo apliques si                                          | Sí lo aplicas si                                 |
| ---------------------------------------------------------- | ------------------------------------------------- |
| Hay una sola implementación y nadie prevé otra           | Ya hay dos o tres casos vivos, no imaginados      |
| El cambio que promete absorber nunca fue pedido            | El`if`encadenado crece con cada tipo nuevo      |
| Se justifica con «por si acaso» o «es buena práctica» | Un escenario de calidad propio lo exige           |
| Para entender tres líneas hay que abrir cinco archivos    | Permite probar el dominio sin infraestructura     |
| Lo propuso una herramienta y nadie lo discutió            | El equipo puede decir qué se pierde al aplicarlo |

«No aplica ningún patrón, y este es el motivo» vale lo mismo que aplicar el correcto.

### Fragmento A: `if` encadenado por tipo de comprobante

Cada vez que el negocio agrega un tipo de comprobante, hay que abrir el mismo método y sumar otra rama al `if`. Eso se repite con cada tipo nuevo, y es el negocio quien lo pide. El problema es que un mismo método se edita una y otra vez, y cada edición puede romper ramas que ya funcionaban.

### Fragmento B: dos clases casi iguales, dos proveedores

Las dos clases son casi iguales y hacen lo mismo para el negocio, pero cada una habla con un proveedor distinto y en su formato. Por eso el código que las usa tiene que saber con cuál de las dos está tratando. El problema es que una misma operación depende de dos interfaces externas, y la diferencia de formato se filtra hacia quien las llama.

### Fragmento C: cuarenta líneas estables

Aquí no hay nada que se repita ni que cambie. Las cuarenta líneas funcionan, nadie las toca hace un año y nadie prevé cambiarlas; tampoco hay segunda implementación ni cambio pedido. No tiene problema. El único riesgo es tocarlo sin necesidad.
