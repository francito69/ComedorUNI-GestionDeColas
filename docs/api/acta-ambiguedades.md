# Acta de ambigüedades: API de Menú

- **Fecha:** 2026-11-12
- **Levantada por:** Equipo 2
- **Responde:** Equipo 4
- **Contrato:** v1.0.0 pasa a v1.1.0 (`docs/api/openapi.yaml`)

El consumidor levantó 10 supuestos. Esta acta cierra los 10. No quedan pendientes.

Todos los cambios son aditivos para quien lee la respuesta: se agregan campos y cabeceras, y no se quita nada. La excepción es el punto 10: el endpoint es privado y desde la v1.1.0 exige un JWT en la cabecera `Authorization`.

---

## Resumen

| Punto | Tema | Decisión | Cambio en el contrato |
| :---: | :--- | :--- | :--- |
| **1** | Dos significados del 404 | Se mantiene el 404 y se agrega `code` | `ErrorResponse.code`, ejemplos nuevos |
| **2** | `detail` cambia de forma | Confirmado, queda garantizado en la v1 | Descripción de cada respuesta |
| **3** | Datetime en `fecha` | Solo `YYYY-MM-DD`, validación estricta | `pattern` y descripción |
| **4** | El menú puede cambiar | `actualizado_en`, `ETag` y 304 | Campo, cabeceras y respuesta 304 |
| **5** | Reintentos y límite | GET repetible, 60 por minuto | Descripción, 429 y `Retry-After` |
| **6** | Estabilidad de los `id` | Plato estable, comida única por fecha | Descripción de ambos `id` |
| **7** | Enteros y decimales | Siempre decimal con 1 decimal | `format: double`, ejemplos |
| **8** | Orden y cantidad | Orden fijo, de 1 a 3 comidas | `maxItems` y descripciones |
| **9** | Enum que puede crecer | Enum abierto | `x-extensible-enum` |
| **10** | Autenticación | Privado, con JWT del sistema de turnos | `securitySchemes`, `security`, 401 |

---

## Punto 1: Un 404 con dos significados

- **Supuesto del consumidor:** Un 404 puede querer decir que el menú aún no se publicó o que ese día no hay servicio, y la respuesta no permite distinguirlos salvo leyendo el texto de `detail`. Mientras tanto muestran "sin menú" en los dos casos y no reintentan.
- **Decisión:** Ambos casos siguen siendo 404. El cuerpo suma un campo `code`, que vale `menu_no_publicado` o `sin_servicio`. `detail` queda como texto para personas y puede cambiar. Solo conviene volver a consultar cuando `code` es `menu_no_publicado`.
- **Cambio en el contrato:**
  ```yaml
  ErrorResponse:
    required: [code, detail]
    properties:
      code:
        type: string
        x-extensible-enum: [no_autorizado, token_expirado, menu_no_publicado, sin_servicio, limite_excedido]
  ```
  La respuesta 404 pasa a tener dos ejemplos, uno por cada `code`.

---

## Punto 2: `detail` es texto en un error y lista en otro

- **Supuesto del consumidor:** Interpretan el cuerpo según el código HTTP, porque el 404 trae `detail` como string y el 422 como lista de objetos.
- **Decisión:** Lo dejamos así a propósito y no cambia dentro de la v1: 401, 404 y 429 devuelven `ErrorResponse`, y 422 devuelve `HTTPValidationError`. Si esa correspondencia cambia, sale una v2.
- **Cambio en el contrato:** La descripción de la operación y la de cada respuesta de error dicen qué esquema trae el cuerpo.

---

## Punto 3: Datetime en `fecha`

- **Supuesto del consumidor:** `2026-11-07T10:00:00` devuelve 422 y no se recorta a la fecha. El mensaje del ejemplo de 422 habla de "date or datetime", y eso les hizo dudar.
- **Decisión:** Confirmamos que `2026-11-07T10:00:00` devuelve 422. `fecha` solo acepta `YYYY-MM-DD`, y el servidor la valida con un patrón estricto, así que `2026-11-07T00:00:00` también falla. El texto de `msg` lo genera el validador y puede cambiar, por eso el cliente debe leer `loc` y `type`. Hay que cambiar la implementación.
- **Cambio en el contrato:**
  ```yaml
  - type: string
    format: date
    pattern: '^\d{4}-\d{2}-\d{2}$'
  ```
  La descripción del parámetro y la del 422 lo dicen de forma explícita.

---

## Punto 4: El menú publicado puede cambiar

- **Supuesto del consumidor:** Dos llamadas con la misma fecha devuelven lo mismo salvo que el menú se republique, y hoy no hay forma de enterarse de un cambio. No saben cuánto tiempo pueden cachear.
- **Decisión:** Un menú publicado puede corregirse, ya sea en los platos o en los valores nutricionales. Por eso la respuesta trae `actualizado_en`, un `ETag` y `Cache-Control: private, max-age=300`. Quien guarda una copia envía `If-None-Match` y recibe 304 si nada cambió. La caché es `private` porque la respuesta es solo para quien tiene credencial. Hay que cambiar la implementación.
- **Cambio en el contrato:** `actualizado_en` (`date-time`, obligatorio) en `MenuDiaResponse`; cabeceras `ETag` y `Cache-Control` en el 200; parámetro de cabecera `If-None-Match`; respuesta 304 sin cuerpo.

---

## Punto 5: Reintentos ante timeout y límite de llamadas

- **Supuesto del consumidor:** Pueden reintentar tras un timeout sin duplicar nada. No saben si hay un límite de llamadas.
- **Decisión:** La operación solo lee datos, así que repetirla es seguro. Ante un timeout o un error de conexión, el cliente espera un tiempo creciente y reintenta hasta 3 veces. Con `menu_no_publicado` conviene consultar más tarde; con `sin_servicio` o 422 no tiene sentido reintentar. Ante un 401 con `token_expirado`, el cliente pide un JWT nuevo y repite la llamada una vez. El límite es de 60 llamadas por minuto por credencial, y al superarlo la API responde 429 con `Retry-After`.
- **Cambio en el contrato:** Descripción de la operación con las reglas de reintento y el límite; respuesta 429 con `ErrorResponse` (`code: limite_excedido`) y la cabecera `Retry-After`.

---

## Punto 6: Estabilidad de los `id`

- **Supuesto del consumidor:** Los `id` de comidas y platos son estables entre llamadas, y un plato que se repite otro día conserva su `id`. Si no fuera así, no los usan como clave.
- **Decisión:** El `id` de un plato es el del catálogo: no cambia entre llamadas ni entre días, ni cuando se corrige el nombre. El `id` de una comida pertenece a esa fecha, dura mientras la comida exista y no se reutiliza en otra fecha. Para seguir una misma preparación a lo largo de los días hay que usar el `id` del plato.
- **Cambio en el contrato:** Se reescribe la descripción de `MenuComidaResponse.id` y `PlatoResponse.id`.

---

## Punto 7: Enteros y decimales

- **Supuesto del consumidor:** Los campos nutricionales son `number` y los ejemplos mezclaban 15 con 12.0, así que los leen todos como decimales.
- **Decisión:** Los cuatro campos se envían siempre como decimal, redondeados a 1 decimal y sin valores negativos. Corregimos los ejemplos para que no mezclen formas.
- **Cambio en el contrato:** `format: double` y `minimum: 0` en `energia_kcal`, `lipidos_g`, `proteinas_g` y `carbohidratos_g`; los ejemplos pasan a 420.0, 15.0, 850.0, etc.

---

## Punto 8: Orden y cantidad de comidas y platos

- **Supuesto del consumidor:** El orden no está garantizado y un día puede traer menos de tres comidas, así que ordenan ellos por `tipo_comida`.
- **Decisión:** `comidas` viene siempre en el orden desayuno, almuerzo, cena, sin repetir `tipo_comida`, y trae de una a tres porque un día puede no tener alguna. `platos` viene en orden de servicio (entrada, segundo, postre) con el refresco al final. La posición no dice qué rol tiene un plato, y un campo para eso queda fuera de esta acta.
- **Cambio en el contrato:** `maxItems: 3` en `comidas` y descripciones nuevas de comidas y platos.

---

## Punto 9: El enum de `tipo_comida` puede crecer

- **Supuesto del consumidor:** Pueden aparecer valores nuevos y los mostrarán tal cual en vez de fallar.
- **Decisión:** El enum puede crecer sin cambiar la versión, y el cliente debe aceptar los valores que no conoce. Lo mismo vale para `ErrorResponse.code`: un valor desconocido se trata como error genérico.
- **Cambio en el contrato:** `enum` se reemplaza por `x-extensible-enum` en `tipo_comida` y en `code`, con una descripción que obliga al cliente a tolerar valores nuevos.

---

## Punto 10: Autenticación

- **Supuesto del consumidor:** El contrato no declara seguridad, así que asumen que el endpoint es público.
- **Decisión:** El endpoint no es público: lo usa el sistema de gestión de turnos del comedor UNI. Cada llamada lleva un JWT en `Authorization: Bearer <jwt>`. El sistema de turnos emite y renueva ese JWT, y la API de Menú solo valida la firma y la vigencia. Sin JWT o con uno inválido responde 401 con `code: no_autorizado`, y con uno vencido, 401 con `code: token_expirado`. El límite del punto 5 se aplica por credencial.
- **Cambio en el contrato:**
  ```yaml
  security:
    - BearerAuth: []
  components:
    securitySchemes:
      BearerAuth:
        type: http
        scheme: bearer
        bearerFormat: JWT
  ```
  Se agrega la respuesta 401 con `ErrorResponse`, los valores `no_autorizado` y `token_expirado` en `code`, y una línea en la descripción de la operación.

---

## Las tres preguntas del contrato

### 1. ¿Qué pasa si este campo no viene?
- **En la petición:** El JWT en `Authorization: Bearer` es obligatorio: sin él la respuesta es 401. `fecha` es opcional: si se omite, se usa hoy en hora de Perú (UTC-5). `If-None-Match` también es opcional y sin él se recibe siempre el 200.
- **En la respuesta:** Ningún campo es opcional ni nulo: `fecha`, `actualizado_en`, `comidas` y todos los campos de cada comida y de cada plato vienen siempre.

### 2. ¿Qué código devuelve cuando falla y qué trae el cuerpo?

| Código | Cuándo | Cuerpo |
| :---: | :--- | :--- |
| **401** | Falta el JWT, no es válido o venció | `ErrorResponse` con `code` igual a `no_autorizado` o `token_expirado` |
| **404** | No hay menú para esa fecha | `ErrorResponse` con `code` igual a `menu_no_publicado` o `sin_servicio` |
| **422** | `fecha` no es `YYYY-MM-DD` | `HTTPValidationError`; leer `loc` y `type`, no `msg` |
| **429** | Más de 60 llamadas por minuto por credencial | `ErrorResponse` con `code: limite_excedido` y cabecera `Retry-After` |

### 3. ¿Se puede repetir la misma llamada sin romper nada?
Sí. La operación solo lee datos. Con la misma fecha se obtiene el mismo menú mientras no se corrija; `actualizado_en` y el `ETag` avisan si cambió. Las reglas de reintento están detalladas en el [Punto 5](#punto-5-reintentos-ante-timeout-y-límite-de-llamadas).

---

## Firmas

| Rol | Representante | Fecha |
| :--- | :--- | :--- |
| **Equipo consumidor (Equipo 2)** | Ricco Diddier Rashuaman Arigan (Grupo 2) | 2026-11-12 |
| **Equipo dueño de la API de Menú (Equipo 4)** | Carlos Benjamin Fernandez Iquise (Grupo 4) | 2026-11-12 |