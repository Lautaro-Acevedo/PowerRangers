# Diseño de la solución

## Problema y alcance

El prototipo con el que se trabajara es un sistema inteligente de gestión de consultas, lee consultas desde archivos de texto, las envía a un workflow de n8n y utiliza Gemini para clasificarlas, hay dos casos: responder con evidencia o derivarlas a revisión humana. Python conservará el estado de las consultas entre ejecuciones. 

Estara definida para Centro Horizonte, una institución educativa ficticia que recibe consultas sobre cursos, inscripciones, horarios y constancias.

## Recorrido de una consulta

Diagrama y las responsabilidades de Python, n8n y Gemini.

![Diagrama de flujo](https://github.com/Lautaro-Acevedo/PowerRangers/blob/main/plantillas/Diagrama%20de%20flujo%20proyecto%20final.drawio.png)

## Decisiones

Justifiquen estado, clasificación, fundamentación, persistencia y errores. Registren alternativas consideradas.

## Organización del trabajo

Relacionen actividades, responsabilidades y revisión entre integrantes.
