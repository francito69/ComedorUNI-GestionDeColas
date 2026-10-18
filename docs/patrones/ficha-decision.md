# Fichas de decisión — patrones de diseño (Semana 07)

Los fragmentos del profesor (sw708.elionavarrete.com/proyecto) quedan detrás de un
login de un solo uso que no pudimos completar a tiempo para esta sesión. En su lugar
usamos **tres fragmentos reales de nuestro propio sistema** — el ejercicio pide
exactamente lo mismo que pide el paso 3 (acoplamiento): mirar el sistema del equipo,
no un caso de laboratorio. Si el profesor quiere los tres fragmentos originales
también resueltos, los agregamos como ficha D–E–F en cuanto tengamos el acceso.

Regla seguida: primero el problema, después el patrón. Un fragmento sin patrón
aplicado lleva ficha igual, con el motivo escrito.

---

## Ficha de decisión, Fragmento A

**Archivo:** `backend/src/modules/queues/service.py`

## Problema que se repite
El mismo bloque se repite **13 veces** en un solo archivo (contado con
`grep -c "conn = get_db_conn()"`):

```python
conn = get_db_conn()
try:
    with conn.cursor() as cur:
        cur.execute(...)
    conn.commit()  # si escribe
finally:
    conn.close()
```

Cada función nueva que toca la base de datos copia este boilerplate otra vez.

## Patrón evaluado
Context manager — pero no uno nuevo: `shared/db.py` ya define `db_conn()`
(`@contextmanager`) exactamente para esto, y casi nadie lo usa en `queues/service.py`.

## Decisión
**SE APLICA**, y ya existe: reemplazar las 13 repeticiones por
`with db_conn() as conn:`. No hay que escribir código nuevo, solo dejar de
reinventar a mano lo que el proyecto ya resolvió una vez.

## Qué se pierde al aplicarlo
Nada medible. Es un cambio mecánico (buscar y reemplazar con cuidado en los
`return` tempranos), sin impacto en el comportamiento.

## Patrones descartados (propuestos por la IA, sección siguiente)
- **Decorator `@with_connection`** que inyecte `conn` como argumento.
- **Unit of Work** (DDD) para coordinar varias escrituras en una transacción.
- **Repository genérico** (una clase con todos los métodos de `turnos`).

---

## Ficha de decisión, Fragmento B

**Archivos:** `backend/src/modules/notifications/consumer.py` (M4) y
`backend/src/modules/tracking/consumer.py` (M5)

## Problema que se repite
Dos módulos casi gemelos: mismo *shape* de imports, mismo `_handle(message)` con
`async with message.process(): try: ... except Exception`, mismo `start()`. Cada
uno habla con un "proveedor" distinto — M4 con Expo Push, M5 con PostgreSQL — y
cada uno interpreta sus propios `evento` de RabbitMQ.

## Patrón evaluado
Template Method con una clase base `ConsumerBase` que defina `_handle` como
abstracto, o Strategy con un `dict` evento → función (M4 ya hace algo parecido
con su `dict MENSAJES`).

## Decisión
**NO SE APLICA** ningún patrón por ahora.

## Motivo
Solo hay **dos** consumers, no tres o más. La regla de tres dice que una
abstracción se justifica cuando el patrón se repite al menos tres veces; con dos
casos, cualquier clase base es una apuesta a que van a aparecer más consumers
iguales, y eso no está pedido todavía. Además M4 y M5 difieren en lo importante:
M4 no toca la base de datos (solo llama a `send_push`), M5 sí y además ramifica
en dos eventos en vez de uno. Forzarlos a una misma clase base taparía esa
diferencia real en vez de expresarla.

## Qué se pierde al no aplicar nada
Si aparece un M6, hay que copiar el boilerplate una tercera vez (~20 líneas). Se
acepta ese costo porque construir la abstracción equivocada ahora costaría más
que copiar 20 líneas una vez más después.

## Patrones descartados (propuestos por la IA)
- **Template Method (`ConsumerBase`)** — descartado por el motivo de arriba (solo
  2 casos).
- **Factory de consumers** — descartado: no hay creación dinámica ni configuración
  en runtime de qué consumer levantar; los dos arrancan siempre juntos en
  `main.py`. Un Factory no resuelve ningún problema que tengamos hoy.

---

## Ficha de decisión, Fragmento C

**Archivo:** `backend/src/modules/queues/service.py`, función `calcular_turno_asignado`

```python
def calcular_turno_asignado(numero_turno: int, raciones_max: int) -> int:
    """Turno grupo al que pertenece una posición dada (1–10)."""
    batch_size = max(1, math.ceil(raciones_max / 10))
    return math.ceil(numero_turno / batch_size)
```

## Problema que se repite
Ninguno. Función pura, 3 líneas, sin dependencias externas, con 3 pruebas de
caracterización que ya pasan (`backend/tests/test_caracterizacion_queues.py`), y
nadie la tocó desde que se escribió.

## Decisión
**NO SE APLICA** ningún patrón.

## Motivo
No hay una familia de algoritmos intercambiables que pida Strategy (hoy existe
una sola fórmula), no hay estado que encapsular más allá de los dos enteros que
ya recibe, y la función es más corta que cualquier patrón que se le quiera
aplicar.

## Patrones descartados (propuestos por la IA)
- **Value Object `TurnoAsignado`** envolviendo el entero con validación en el
  constructor — descartado: el único consumidor (`queues/router.py`) solo
  necesita el entero para la respuesta HTTP; envolver sería indirección sin
  beneficio.
- **Strategy para el tamaño de lote** (`ceil(raciones_max / 10)`) — descartado:
  hoy existe una sola fórmula y no hay pedido de negocio para otras.
