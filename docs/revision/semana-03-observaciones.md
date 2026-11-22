# Observaciones del docente · Semana 03

Revisión hecha sobre `main` el sábado 19 de setiembre de 2026, leyendo el código, no solo la documentación.

Este archivo no se corrige solo: cada punto se atiende con un commit, y este pull request se cierra cuando el equipo responda acá mismo qué hizo con cada uno. Lo que decidan no hacer también vale, siempre que quede escrito el porqué.

## Lo que está bien hecho

- **Son el equipo más adelantado.** El modelo C4 quedó entregado el mismo sábado, con los tres niveles, el borrador a mano y la leyenda.
- **Usan ramas y pull requests de verdad.** Cinco pull requests, cada uno fusionado por alguien distinto del que lo escribió. Es el único equipo que revisa antes de juntar.
- **La leyenda está escrita contra el código.** Dice qué se dejó afuera y por qué: no dibujaron caché ni balanceador porque no existen, y no inventaron una capa de repositorio porque solo `auth` la tiene. Eso es exactamente lo que pide la guía.
- **Los cinco escenarios tienen medida numérica**, no adjetivos.
- La regla de «un turno activo por estudiante» sí está hecha cumplir en la base, con el índice único parcial `idx_turnos_activo`.

## 1. El escenario 1 hoy no se cumple

Es la observación importante. El escenario 1 promete:

> 0 raciones asignadas por encima del límite máximo del servicio y 0 números de turno duplicados generados en la base de datos.

El código todavía no puede garantizar ninguna de las dos cosas. En `backend/src/modules/queues/service.py`:

- `siguiente_numero()` calcula el número con `SELECT COALESCE(MAX(numero_turno), 0)` y devuelve el siguiente.
- `crear_turno()` hace el `INSERT` en **otra conexión y otra transacción**, sin ningún bloqueo de por medio.
- La tabla `turnos` **no tiene índice único** sobre `(turno_dia_id, numero_turno)`.

Dos estudiantes que piden turno en el mismo instante leen el mismo máximo y los dos insertan: dos personas con el mismo número. Con el tope de raciones pasa igual, porque el conteo y la inserción tampoco viajan en la misma transacción.

Es el caso clásico de leer, decidir y escribir sin bloqueo. No es un error de tipeo: es una decisión de estructura que no está tomada.

Tres caminos, y hay que elegir y sustentar:

1. Un índice único sobre `(turno_dia_id, numero_turno)`, para que la base rechace el duplicado aunque la lógica falle.
2. Contar e insertar dentro de **una sola transacción**, tomando primero la fila del día con `SELECT ... FROM turno_dia WHERE id = %s FOR UPDATE`.
3. Generar el número con una secuencia por día, en vez de calcularlo leyendo el máximo.

Para que cualquiera de las tres funcione hay que dejar de abrir y cerrar una conexión dentro de cada función: hoy cada una llama a `get_db_conn()` por su cuenta, y por eso no pueden compartir transacción.

**Esto es material directo para la semana 4:** es una decisión arquitectónica con alternativas y con costo, o sea un ADR.

## 2. Falta la prueba que mide ese escenario

No hay ninguna prueba automatizada en los 41 archivos de Python. Con una sola, que dispare varias solicitudes de turno a la vez y verifique que no hay números repetidos ni cupos por encima del máximo, el escenario 1 deja de ser una promesa y pasa a ser algo comprobable. Esa prueba es además el punto de partida de la rodaja vertical de la semana 5.

## 3. El README sigue siendo el del curso anterior

El `README.md` de la raíz es el índice de «Proyecto Grupal, Diseño de Software», con las secciones 0 a 17. Quien abre el repositorio no se entera de qué es ComedorUNI ni de cómo levantarlo.

Debe decir, en una pantalla: qué hace el sistema, con qué stack, cómo se levanta y dónde está cada cosa.

## 4. La raíz no se parece al diagrama

El diagrama de contenedores habla de una app móvil, un backend, PostgreSQL, Redis y RabbitMQ. El repositorio, en cambio, arranca con carpetas `0` a `17`, `resources/` con 16 MB, `benja.pdf`, `prototipos.md` y un `.DS_Store` versionado, y el código está enterrado en `s111-actividad-bosquejo-implementacion/`.

- Mover el histórico del curso anterior a `historico/`, o sacarlo (igual queda en el historial).
- Subir `backend/` y `frontend/` a la raíz.
- Agregar `.DS_Store` al `.gitignore`.

Cuando el árbol del repositorio y el diagrama dicen lo mismo, la revisión cruzada de la próxima semana toma minutos.

## 5. La URL de ngrok escrita a mano

`frontend/src/constants/api.ts` fija la URL del backend a un dominio de ngrok. Ustedes mismos lo anotaron en la leyenda como pendiente, así que solo queda cerrarlo: que salga de una variable de entorno y que el porqué quede en un ADR.

## 6. Convención de commits y de ramas

Hay una rama llamada `ramita` y un commit que dice «coreccion de link del link del github». Desde esta semana, la convención del curso:

- Commits: `tipo(alcance): descripción`, con `feat`, `fix`, `docs`, `refactor`, `test` o `chore`.
- Ramas: `tipo/nombre-corto`, y se borran al fusionar.

## 7. Un pull request sin revisar

El pull request #5, «Update contenedores.puml», sigue abierto. Ciérrenlo o fusiónenlo: un pull request abierto sin respuesta es trabajo que nadie está mirando.

## Prioridad sugerida

| Orden | Punto | Por qué primero |
|---|---|---|
| 1 | Concurrencia en la asignación de turnos (1) | Es el escenario que ustedes eligieron como el más importante |
| 2 | La prueba que lo mide (2) | Sin ella, el arreglo tampoco se puede demostrar |
| 3 | README y estructura (3 y 4) | Es lo que ve cualquiera que abra el repositorio |
| 4 | ngrok, convención y el PR abierto (5, 6 y 7) | Cuestan poco y ordenan el trabajo del resto del ciclo |

Los puntos 1 y 5 son candidatos naturales a dos de los tres ADR de la semana 4.

Elio Navarrete · SW708 Arquitectura de Soluciones de Software
