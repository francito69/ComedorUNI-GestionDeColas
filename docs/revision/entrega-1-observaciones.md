# Observaciones del docente: Entrega 1

Revisión del 20 de octubre de 2026 sobre el commit `dfdb81d` (el merge del pull request #19), el que declara el informe y el que tiene la corrida de CI en verde que citan. Con los cuatro equipos usé el mismo criterio: se revisa el commit que cada equipo declara en la primera página del informe. Por eso no se consideraron los commits posteriores en `main` (el revert del 17 de octubre y los documentos del 17 al 19).

La nota ya está en UNIVIRTUAL. Este archivo es el detalle de por qué, y sirve para la entrega final.

**Cómo se cierra.** Respondan en un comentario de este pull request qué van a hacer con cada viñeta de las secciones 1 a 9. Lo que decidan no hacer también vale, siempre que quede escrito el porqué. Cuando hayan respondido todas, intégrenlo con **Squash and merge** (no con *Close pull request*) y borren la rama, como vimos en el taller: así este archivo queda en `docs/revision/` y el issue se cierra solo.

## Lo que está bien hecho

- **El ADR-003 es muy sólido.** Comparan cinco formas reales de controlar la concurrencia (el bloqueo que eligieron, contador atómico, control optimista, cola en RabbitMQ y PL/pgSQL), cada una con su costo, y tienen la honestidad de escribir que el código aún no cumple la decisión.
- **La estructura de la rodaja va por buen camino.** `POST /queue/join` llega a `AsignarTurno` y a `RepositorioTurnosPostgres`, el dominio no importa infraestructura y la misma prueba corre contra los dos adaptadores.
- **La CI quedó en verde en `dfdb81d`**, con pytest y la regla de import-linter.
- **El ADR-002 se apoya en una medición propia** del costo del cambio.

## 1. Escenarios de calidad

- **Hay atributos mal rotulados.** El escenario 5 dice Mantenibilidad pero mide seguridad (vulnerabilidades y CORS), y el 2 dice Seguridad pero mide la integridad de una regla de negocio.
- **Hay instrumentos sin decidir**: «k6 o Locust», «k6 o Artillery». Elijan uno.
- **Los responsables no existen**: «equipo de QA» o «equipo de rendimiento», en un equipo de cuatro. Pongan el nombre de quien lo corre.
- Los escenarios 3 y 4 no tienen una decisión que los atienda.

## 2. Modelo C4

- **La figura de contexto del informe no sale de `workspace.dsl`.** Es una imagen del 21 de junio, del curso anterior, que dice «Portal ORCE / Intranet UNI», y el DSL dice «Portal Alumnos UNI».
- **`Contexto-dark.png` no está en el repositorio**, y `docs/c4/leyenda.md` cita imágenes con nombres que no existen.
- **El nivel de componentes no muestra el puerto ni los adaptadores de la rodaja.**

## 3. Decisiones de arquitectura

- **El ADR-001 es una decisión de configuración menor** (la URL del backend por variables de entorno). En el repositorio no tiene sección de alternativas, y la que aparece en el informe, «mantener la URL hardcodeada», es de relleno.
- **La decisión del ADR-003 no se cumple todavía**: la verificación de raciones sigue en `router.py`, fuera del bloqueo, y responde 400 en lugar de 409.
- **El informe cita rutas de ADR que no existen** (`docs/adr/0001-...`); los archivos se llaman `ADR-001-backend-url-configuration.md` y similares.

## 4. Rodaja vertical

- **El dominio no tiene reglas: solo delega.** `AsignarTurno.ejecutar` llama al repositorio y nada más. La regla de raciones del escenario 1 sigue en `router.py`, con otra conexión y fuera del bloqueo. Llévenla al caso de uso y pruébenla ahí.
- **La prueba de dominio no prueba una regla**: solo comprueba la numeración. Y el adaptador de PostgreSQL se prueba con un cursor falso, no contra una base real.
- **La regla de import-linter es mínima**: solo cubre `domain -> infraestructura` del módulo `queues`, no los frameworks ni `shared/`.
- **El 17 de octubre revirtieron el pull request #19 (con el #20)**, que es justo el que conecta la rodaja al flujo real, y la CI de `main` quedó en rojo. El revert también quitó `psycopg2-binary` del `pip install` de `ci.yml`, y por eso falla `test_caracterizacion_queues.py`. Revísenlo pronto y expliquen en un comentario de este pull request por qué lo revirtieron.

## 5. Informe y repositorio

- **Siguiendo el README tal como está, el sistema no se levanta**: pide un `docker-compose.yml` y un `.env.example` en rutas que no existen (el compose real está en `backend/docker-compose.yml`) y enlaza carpetas que no están en la raíz. No dice cómo correr las pruebas ni la regla.
- **El informe contradice al código**: dice que la rodaja no está conectada, y en `dfdb81d` sí lo está.
- **La tabla 6.2 de commits no coincide con git.**
- No existe `docs/arquitectura.md` en el commit revisado.
- El informe usa raya larga en el texto en español y algunos coloquialismos («al toque»), y el ADR-001 tiene «live» por «vive».

## 6. Git, con lo que vimos en el taller

Aquí es donde más tienen que mejorar:

- **En este ciclo, solo 4 de sus 30 commits usan prefijo.** Mensajes como «correccion», «falla arqui» o «actividad semana 5» no explican nada.
- **Las ramas no siguen la convención**: «ramita», «branch-ejemplo», «adrs» o «feat-implementacion-de-docs/escenarios.md», y cinco pull requests seguidos salieron de la misma rama «ramita». Cada cambio va en su propia rama `tipo/numero-de-issue-descripcion` (como `feature/12-reserva-de-cupos`), que se borra al integrarse.
- No hay rama `develop`, como pide la Guía de Git (sección 3), y los pull requests entran con merge y no con squash.
- **Integraron el revert del PR #19 (el PR #20) con la CI en rojo**, y `main` sigue en rojo hasta hoy. Antes de integrar, la CI tiene que estar en verde.

## 7. Identidad unificada

Cada usuario de GitHub, a quién pertenece y cómo aparece hoy en el historial:

| Integrante | Usuario de GitHub | Cómo aparece en los commits | Qué corregir |
|---|---|---|---|
| Fernández Dueñas, Yazid Elio | @Y2605 | «Y2605», «Y_2605», «YF2605» y «Yazid Fernandez» | Un solo nombre, el completo |
| Fernández Iquise, Carlos Benjamín | @carlosfer3 | «Carlos», «cxrlos» y «carlosfer3» | Un solo nombre, el completo |
| Inga Champi, Franz Joe | @francito69 | «Franz Inga» y «franz» | Un solo nombre, el completo |
| Rodríguez Neyra, Jhostin Leonardo | @xleao | «Jhostin Leonardo Rodriguez Neyra» | En los commits, nada: así debe verse. Falta poner su nombre en su perfil de GitHub |

Los seis commits de @admin-teaching (firmados «admin-fiis» y «admin-teaching») y los 105 de @Farid-ZS son de marzo a junio de 2026, del curso anterior; el informe ya declara que el proyecto viene de SW603. Confirmen en un comentario de este pull request de quién es la cuenta @admin-teaching.

Cada integrante, en su máquina, con su nombre completo y su correo @uni.pe:

```bash
git config --global user.name "Nombres Apellidos"
git config --global user.email "su.correo@uni.pe"
```

En GitHub, pongan ese mismo nombre en su perfil (los merges hechos desde la web toman el nombre del perfil) y agreguen su correo @uni.pe en *Settings > Emails*, para que sus próximos commits queden enlazados a su cuenta.

Para juntar lo que ya está en el historial, agreguen un archivo `.mailmap` en la raíz, con una línea por cada identidad vieja:

```text
Nombres Apellidos <su.correo@uni.pe> Nombre-viejo <correo-viejo>
```

Eso ordena `git log` y `git shortlog`; la web de GitHub sigue mostrando el nombre original de cada commit.

## 8. Sus reglas de negocio actuales

Agreguen `docs/reglas-de-negocio.md` con las reglas de negocio que el sistema cumple hoy. Para cada una: qué dice la regla, dónde vive en el código (archivo y función) y qué prueba la verifica, o «sin prueba». Empiecen por la de raciones, que hoy está en el router.

## 9. El pull request #6 sigue abierto

El pull request #6, con mis observaciones de la semana 3, solo tiene una respuesta, sobre el índice único de turnos. Respondan ahí los demás puntos e intégrenlo con **Squash and merge**.

## Prioridad sugerida

| Orden | Punto | Por qué primero |
|---|---|---|
| 1 | Resolver el revert del PR #19 y dejar `main` en verde (4) | Hoy la rodaja no está conectada en `main` |
| 2 | Llevar la regla de raciones al dominio, dentro del bloqueo (4 y 3) | Es el escenario de mayor prioridad |
| 3 | `docs/reglas-de-negocio.md` (8) | Es la base de la revisión de la entrega final |
| 4 | Convención de commits y ramas, e identidad unificada (6 y 7) | Es lo más débil del repositorio |
| 5 | README con el que se pueda levantar el sistema, y figura de contexto desde el DSL (5 y 2) | Cualquiera tiene que poder levantar el sistema |
