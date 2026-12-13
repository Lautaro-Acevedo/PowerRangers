# Diseño de la solución

## Problema y alcance

El prototipo con que se ha a desarrollar es un sistema inteligente de gestión de consultas. Estara definida para Centro Horizonte, una institución educativa ficticia que recibe consultas sobre cursos, inscripciones, horarios y constancias.

El sistema automatiza la atención mediante tres componentes integrados:

Entorno Local (Python): Lee las consultas entrantes desde archivos de texto .txt, gestiona la comunicación HTTP con el orquestador y mantiene la persistencia del estado de cada consulta entre ejecuciones.

Orquestador (n8n): Recibe las peticiones vía webhook, consulta la base de conocimiento institucional y gestiona el flujo de decisión y reintentos.

Modelo de Lenguaje (Gemini): Evalúa el contexto institucional para clasificar la consulta, redactar respuestas fundamentadas en evidencia o determinar si el caso requiere derivación a revisión humana.

El alcance del prototipo abarca el procesamiento por lotes de las consultas almacenadas en el directorio de entrada (`inbox/`), el registro estructurado de respuestas o derivaciones y la simulación de alertas hacia canales de atención humana.


## Recorrido de una consulta

El flujo de procesamiento se divide en tres carriles de responsabilidad, tal como se muestra en el diagrama:

![Diagrama de flujo](https://github.com/Lautaro-Acevedo/PowerRangers/blob/main/plantillas/Diagrama%20de%20flujo%20proyecto%20final.drawio.png)

### Responsabilidades por componente

**Entorno Local (Python - processor.py y http_client.py):**
  + Escanea la carpeta inbox/ en busca de archivos pendientes de procesar y verifica su estado previo para evitar duplicados.
  + Envía cada consulta pendiente mediante una petición POST hacia el webhook de n8n.
  + Recibe el JSON de respuesta, actualiza el estado local de la consulta y persiste los resultados.
**Orquestador (n8n - workflow.json):**
  - Expone un nodo Webhook Trigger que recibe la consulta desde Python.
  - Carga la documentación institucional desde knowledge/knowledge_base.md.
  - Coordina la evaluación con Gemini y aplica la lógica de control: si no encuentra respuesta en el primer intento, evalúa si la pregunta es legítima para ejecutar un segundo intento de búsqueda; si falla nuevamente o la consulta no es válida/no está cubierta, dispara la derivación humana y retorna el estado final mediante Respond to Webhook.
**Modelo de Lenguaje (Gemini):**
  ~ Contrasta el texto de la consulta exclusivamente contra el contenido de la base de conocimiento (knowledge_base.md).
  ~ Genera una respuesta con evidencia documental cuando existe respaldo suficiente, o indica ausencia de evidencia para activar las reglas de reintento o derivación.


## Decisiones
## Justifiquen estado, clasificación, fundamentación, persistencia y errores. Registren alternativas consideradas.


## Organización del trabajo

El desarrollo del proyecto se distribuyó de forma iterativa entre los integrantes del equipo PowerRangers, asegurando revisión cruzada (peer review) antes de integrar cambios en la rama main:

Procesador Python (processor.py): Lectura de inbox/, manejo de estados locales en data/ y integración con call_n8n. Pruebas unitarias, verificación contra el contrato definido en especificacion_tecnica.md. 

Workflow n8n y Prompts (workflow.json): Configuración del Webhook, lectura de knowledge_base.md, lógica de 2 intentos, prompts de Gemini y nodo de derivación. Ejecución de casos de prueba (consultas respondibles, ambiguas y fuera de dominio) y revisión de salidas JSON.

Documentación y Pruebas (docs/ y README.md): Redacción de diseño y registro en bitácora. Revisión cruzada entre todos los integrantes para asegurar coherencia entre el código, el diagrama y lo documentado. 