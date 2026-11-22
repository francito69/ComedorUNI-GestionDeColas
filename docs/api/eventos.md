# Eventos de la consulta del menú

## MenuConsultado

El caso de uso `ConsultarMenu`, del dominio de Oferta, emite este evento después de obtener un menú publicado y antes de devolverlo. No lo emite cuando falla con `MenuNoPublicado` o `SinServicio`. Una respuesta HTTP 304 sí lo emite, porque el caso de uso ya se ejecutó.

El evento lleva dos campos: `fecha`, la fecha del menú (`date`), y `consultado_en`, el instante de la consulta (`datetime` en UTC). Es inmutable y no incluye credenciales.

Se publica con `PublicadorEventos.publicar(evento)`, un puerto de salida del dominio. Lo consume `HistorialConsultasMenu`, del módulo Seguimiento, que agrega la fecha y el instante a un historial en memoria. Ese historial se consulta mediante `registros`.

Si el consumidor falla, el adaptador registra la excepción, sigue con los demás consumidores y deja que se devuelva el menú. Lo que el consumidor no alcanzó a registrar se pierde: no hay reintentos ni garantía de entrega.

`backend/src/composicion_menu.py` conecta el endpoint `GET /v1/menu`, el publicador en memoria y Seguimiento. Registrar otro consumidor no obliga a tocar el caso de uso.

La entrega es síncrona y local a cada proceso. El historial se pierde al reiniciar y no se comparte entre workers. No hay broker, persistencia, idempotencia ni garantía de orden.

`backend/tests/test_menu_eventos.py` prueba el recorrido desde el caso de uso y desde HTTP, los errores y el aislamiento entre consumidores. CI corre esas pruebas con el resto de la suite del backend y verifica import-linter.