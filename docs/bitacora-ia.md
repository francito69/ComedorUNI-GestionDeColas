# Bitácora de uso de IA — Semana 02

Registro del uso de IA en el paso 5 del laboratorio ("Corregir y priorizar"), donde se usó como abogada del diablo sobre los cinco escenarios de `docs/escenarios.md`. La regla del curso es escribir los escenarios a mano primero y recién en este paso pasarlos por la IA, así que este documento cubre solo esa parte final.

**Herramienta usada:** Claude (Claude Code).
**Fecha:** 16 de setiembre de 2026.

## Qué se le pidió

Se le pasó cada uno de los cinco escenarios (ya corregidos con las observaciones de la crítica cruzada) y se le pidió, uno por uno, que hiciera la misma pregunta que usó el equipo revisor: **¿con qué instrumento concreto se mide esto, y quién lo va a correr?** También se le pidió construir la tabla de priorización con impacto y dificultad, y ordenar los escenarios con una justificación escrita.

## Qué preguntó / qué encontró

- **Escenario 1 (asignación atómica):** confirmó que el instrumento ya estaba nombrado (script de carga tipo `k6`/`locust` + conteo en PostgreSQL). No pidió cambios.
- **Escenario 2 (prevención de turnos duplicados):** confirmó que el instrumento (consulta SQL de conteo agrupada) era suficiente y verificable sin ambigüedad. No pidió cambios.
- **Escenario 3 (resiliencia RabbitMQ):** señaló que "0% de eventos perdidos" no decía cómo se comprobaba eso ni contra qué se compara. Propuso `toxiproxy` (o simplemente parar el contenedor) más una tabla de auditoría de eventos.
- **Escenario 4 (WebSockets a escala):** confirmó que el instrumento (prueba de carga con timestamps) era suficiente. No pidió cambios.
- **Escenario 5 (CORS y dependencias):** confirmó que `pip-audit` y `npm audit` corriendo en CI eran instrumento suficiente. No pidió cambios.
- **Sobre tener seis escenarios en vez de cinco:** al revisar el set completo, hizo notar que el escenario de Portabilidad (despliegue con Docker Compose) era el de menor impacto real frente a los otros cinco, mientras que Seguridad (turnos duplicados) ataca la misma regla de negocio central que Adecuación Funcional. Se decidió mantener Seguridad y sacar Portabilidad para quedar en los cinco que pide la guía.
- **Priorización:** al pedirle que ordenara los cinco, insistió en separar impacto de dificultad en columnas distintas en vez de mezclar ambos criterios en una sola frase, y en escribir explícitamente por qué el primero es el primero, no solo la tabla.

## Qué se aceptó

- El ajuste de instrumento de medición del Escenario 3 (resiliencia RabbitMQ): se incorporó tal cual a `docs/escenarios.md`, porque era una pregunta real que el equipo tampoco supo responder de inmediato.
- El cambio de Portabilidad por Seguridad para quedar en cinco escenarios, por el argumento de impacto vs. costo de arreglo.
- La estructura de la tabla de priorización (impacto | dificultad | prioridad) y el párrafo de justificación del orden.

## Qué se descartó

- Ninguna sugerencia se descartó por completo; en los escenarios 1, 2, 4 y 5 la IA no encontró nada que corregir y el equipo no le pidió alternativas para algo que ya funcionaba.
- No se le pidió que redactara los escenarios desde cero ni que opinara sobre qué sistema elegir: esa parte, según la regla del laboratorio, se hizo a mano y sin IA.
