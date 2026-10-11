# Cuadro del costo del cambio

# Información del Equipo

* **Equipo:** Grupo 4 - ComedorUNI
* **Fecha:** 10 de octubre de 2026

## Integrantes

* Yazid Elio Fernandez Dueñas
* Carlos Benjamin Fernandez Iquise
* Franz Joe Inga Champi
* Jhostin Leonardo Rodriguez Neyra


## Versión A vs Versión B

| | Versión A, un solo paquete | Versión B, por capas |
|---|---|---|
| Minutos hasta la prueba en verde | **41:50.31** | **22:36.49** |
| Archivos tocados | **3 archivos**<br>• `Prestamo.java`<br>• `PrestamoService.java`<br>• `PrestamoServiceTest.java` | **5 archivos**<br>• `Prestamo.java`<br>• `PrestamoService.java`<br>• `ReglasDePrestamo.java`<br>• `PrestamoServiceTest.java`<br>• `RepositorioEnMemoriaTest.java` |
| Líneas agregadas y borradas | `3 files changed, 48 insertions(+), 11 deletions(-)` (Total: 59 líneas) | `5 files changed, 50 insertions(+), 19 deletions(-)` (Total: 69 líneas) |
| Pruebas que se rompieron | **4 pruebas** en `PrestamoServiceTest`:<br>• `presta_un_equipo_libre()`<br>• `no_presta_un_equipo_que_ya_esta_prestado()`<br>• `el_urgente_tambien_exige_quien_autoriza()`<br>• `al_devolver_el_equipo_queda_libre()` | **5 pruebas**:<br>• `RepositorioEnMemoriaTest`: `guarda_y_recupera_por_id()`<br>• `PrestamoServiceTest`: `presta_un_equipo_libre()`<br>• `PrestamoServiceTest`: `no_presta_un_equipo_que_ya_esta_prestado()`<br>• `PrestamoServiceTest`: `el_urgente_tambien_exige_quien_autoriza()`<br>• `PrestamoServiceTest`: `al_devolver_el_equipo_queda_libre()` |
| Lugares donde hubo que buscar | Tuvimos que buscar en la clase `Prestamo`, `PrestamoService` y `BaseDeDatos`. Nos costó más porque tuvimos que rastrear cómo se manejaban las listas de préstamos por alumno y luego duplicar la misma lógica de validación tanto en `prestar()` como en `prestarUrgente()`. | Tuvimos que entender la estructura de las clases involucradas y la separación por capas. Al estar más ordenado y modular, fuimos directo a `ReglasDePrestamo.java` para poner las validaciones y a `PrestamoService.java`, aplicándose el cambio a todos los tipos de préstamo en un solo lugar. |




## Análisis de los cambios realizados

### Código A

Para hacer incapié de lo que se visualizó a la hora de acoplar el código a los nuevos requisitos, para el primer punto que es **Tope de equipos por alumno**, se debió de entender que atributos poseía la clase Prestamo, luego se verificó la clase PrestamoService para comprender su lógica, la primera idea que se tuvo fue tener un atributo adicional llamado *cantidadPrestada* en la clase Prestamo, puesto que no se tenía una idea clara de cómo se manejaba la lógica de los préstamos, y se llegó a suponer que el préstamo iba relacionado con el alumno, lo cual es correcto puesto que uno de los atributos es codigoAlumno, pero no iba por ahí la idea correcta, por ende al revisar la clase PrestamoService, se visualizó que en el método prestar(), había un for que recorría con una instancia de préstamo, todos los préstamo realizados, la idea que se tuvo fue manejar la cantidad prestada con una variable *cantidadPrestada* inicializada en 0, y por cada préstamo realizado se iba sumando, pero nos dimos cuenta que no estábamos filtrando por alumno sino por todos los equipos prestados, entonces al revisar la lógica del código se pudo llegar a entender que se usaba una lista genérica con la clase Prestamo asociada a la clase BaseDeDatos, por ende se tuvo que analizar la clase BaseDeDatos, donde se encontró el método que devuelve la lista de préstamos por codigo de alumno (poAlumno()), entendiendose, fuimos directo a la clase PrestamoService, donde realizamos un bucle trayendo todos los equipos que fueron y siguen prestados por alumno, donde entendimos que aquí se debía de manejar la cantidad de equipos prestados, sumando a la variable *cantidadPrestada* en uno si es que el alumno tenía un equipo que no había devuelto, y si éste llega a 2, no se le podía prestar un equipo extra al alumno, devolviendo el error con un texto explicativo.

Para acoplar el segundo punto, **El motivo del préstamo**, como ya se tenía una noción de la lógica del código, fue más accesible realizarlo, se comprendió que se necesitaba un motivo para poder prestar, por ende en la clase Préstamo, se añadió un atributo public String *motivo*, y en la clase PrestamoService, se verificó en el método prestar(), se añadiera el parámetro String motivo, dentro, se realizó la validación correspondiente (el motivo no es null, y no está vació), con ello realizado, ya se podía realizar el préstamo.

Se comprende que como es una solución resuelta en un solo paquete (versión A), se tuvieron que colocar los mismos cambios realizados en el método prestar(), dentro del método prestarUrgente.

#### Evidencias - Código A

1. **Cronómetro**
![Cronómetro - Código A](assets/img/a-cron.jpeg)

2. **Test**
![Test - Código A](assets/img/a-test.jpeg)

3. **Test Final**
![Test Final - Código A](assets/img/a-test-final.jpeg)

4. **Git Status**
![Git Status - Código A](assets/img/a-status.jpeg)

5. **Git Diff**
![Git Diff - Código A](assets/img/a-diff.jpeg)


### Código B

De cierta manera, el código se encontraba mejor estructurado y más ordenado (limpio con buenas prácticas), y tomó menos tiempo entender su estructura, de igual manera como ya se tenía una noción del cambio debido a que se hizo primero el cambio del código A, interpretamos que el cambio se debía de realizar en las validaciones, entonces comenzando con **Tope de equipos por alumno**, en ReglasDePrestamo.java, se agregó un método que valida si el estudiante cuenta con más de dos equipos, puesto que en PrestamoService.java, existe un método que te devuelve los prestamos de un alumno, se colocó esa lista dentro del método para validar más de dos equipos, y siguiendo la misma lógica que en el código A, se inicia un contador sumando uno por cada equipo prestado por el alumno, esa fue la validación correspondiente.

Para el siguiente punto que es **El motivo del préstamo**, se comprendió que debía de ser atributo de la clase Prestamo, se añadió ese atributo, luego en ReglasDePrestamo.java, se creó el método validarMotivo, donde solo se verifica si es null o es un texto en blanco, y bota el correspondiente mensaje de error, puesto que las reglas de prestamo son usadas dentro del método registrar, y éste es llamado dentro de los diferentes préstamos (prestar, pretarUrgente), entonces solo se modificó en un solo lugar el cambio que es aplicado para los demás métodos.

#### Evidencias - Código B

1. **Cronómetro**
![Cronómetro - Código B](assets/img/b-cron.jpeg)

2. **Test**
![Test - Código B](assets/img/b-test.jpeg)

3. **Test Final**
![Test Final - Código B](assets/img/b-test-final.jpeg)

4. **Git Status**
![Git Status - Código B](assets/img/b-status.jpeg)

5. **Git Diff**
![Git Diff - Código B](assets/img/b-diff.jpeg)

