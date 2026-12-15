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
<br>

## Decisiones
## Justifiquen estado, clasificación, fundamentación, persistencia y errores. Registren alternativas consideradas.
## Decisiones

### 1. Gestión de estados
* **Decisión:** Implementar tres estados finales/operativos explícitos e indexados por el identificador de la consulta (`id`): `resolved` y `needs_review` (devueltos por n8n) y `error` (registrado localmente por Python ante fallos técnicos).
* **Justificación:** Permite separar las decisiones de negocio (consulta resuelta con evidencia frente a derivación humana) de los fallos de infraestructura o validación. De este modo, Python garantiza **idempotencia** omitiendo las consultas finalizadas (`resolved` y `needs_review`) en ejecuciones posteriores y reintentando únicamente las marcadas como `error`.
* **Alternativas consideradas:**
  * *Reprocesar todo el directorio `inbox/` en cada corrida:* Descartado porque genera consumo innecesario de tokens y duplica alertas de correo electrónico.
  * *Mover o eliminar los archivos `.txt` procesados de `inbox/`:* Descartado para conservar intactos los insumos originales de auditoría y facilitar la reproducción de pruebas.

### 2. Clasificación y arquitectura multi-agente
* **Decisión:** Dividir el procesamiento en n8n en dos agentes especializados de Gemini (`AI Agent1` para triaje y normalización de entrada; `AI Agent` para clasificación temática y resolución) apoyados por nodos `Code` en JavaScript para validación determinista.
* **Justificación:** Separar el filtrado inicial (detectar si el texto realmente formula una pregunta antes de consultar la documentación) reduce el consumo de tokens y evita invocar herramientas innecesariamente ante saludos o texto sin sentido. Asimismo, combinar la comprensión semántica de Gemini con código JavaScript asegura que el contrato JSON (`category`, `status`, `answer`, `reason`, `sources`) y reglas duras —como derivar consultas multiparte incompletas o en idiomas distintos al español— se cumplan de forma estricta.
* **Alternativas consideradas:**
  * *Usar un único agente con un solo prompt monolítico:* Descartado porque incrementaba la tasa de errores de formato JSON y mezclaba el filtrado de entradas inválidas con la búsqueda documental.
  * *Dejar el formateo JSON exclusivamente a cargo del prompt sin limpieza en JavaScript:* Descartado porque el modelo ocasionalmente incluía bloques Markdown (` ```json `) o campos inconsistentes que rompían el contrato.

### 3. Fundamentación (Grounding) y derivación humana
* **Decisión:** Conectar la documentación institucional mediante la herramienta **Google Docs** al segundo agente, instruyéndolo a responder únicamente con hechos explícitos del documento y enviando una notificación HTML automática vía **Gmail** cada vez que una consulta cae en `needs_review`.
* **Justificación:** Restringir el contexto a la fuente oficial mitiga alucinaciones en datos sensibles (fechas, requisitos de inscripción o certificaciones). Ante falta de información, ambigüedad, trámites administrativos o disponibilidad futura no confirmada, el sistema prioriza derivar y notificar de inmediato al equipo humano con el motivo detallado.
* **Alternativas consideradas:**
  * *Permitir que Gemini responda apoyándose en su conocimiento general:* Descartado por el alto riesgo de entregar información falsa sobre políticas internas del Centro Horizonte.
  * *Registrar `needs_review` únicamente en el archivo JSON sin aviso externo:* Descartado porque en un entorno operativo real requiere alertar oportunamente al área administrativa.

### 4. Persistencia de datos
* **Decisión:** Persistir un diccionario JSON indexado por `id` en la carpeta `data/`, manteniendo la configuración local (URL del webhook y rutas) desacoplada en `config.json` (basado en `config.example.json`).
* **Justificación:** El formato JSON es ligero, legible para inspección manual durante las pruebas, nativo en Python y suficiente para el volumen de consultas del prototipo sin agregar dependencias de infraestructura externa. Además, ante un archivo de estado corrupto, el procesador detecta el fallo de lectura y detiene la ejecución preservando el archivo sin sobrescribirlo silenciosamente.
* **Alternativas consideradas:**
  * *Utilizar una base de datos relacional (SQLite o PostgreSQL):* Descartada por resultar innecesariamente compleja para el alcance y volumen de datos del prototipo.
  * *Sobrescribir automáticamente el archivo de estado si está corrupto:* Descartada porque provocaría la pérdida del historial de consultas ya procesadas y reenvíos duplicados.

### 5. Manejo de errores y resiliencia
* **Decisión:** Implementar tolerancia a fallos en dos niveles: en n8n mediante modelos de respaldo (*fallback* con segunda cuenta de Gemini) y reintentos (`maxTries: 2`), y en Python centralizando las peticiones en `http_client.py` con captura controlada de excepciones y validación de contrato.
* **Justificación:** Los límites de cuota o errores temporales de la API de Gemini se absorben automáticamente dentro de n8n gracias al *fallback*. Si aun así ocurre un fallo de red, timeout, consulta vacía o respuesta JSON inválida, `processor.py` registra el estado `error` con un motivo comprensible y continúa procesando el resto del lote sin interrumpir la ejecución completa.
* **Alternativas consideradas:**
  * *Configurar una sola cuenta/modelo de Gemini sin respaldo:* Descartada tras detectar bloqueos por cuota durante las pruebas por lotes.
  * *Detener toda la ejecución de `processor.py` ante el primer error HTTP:* Descartada porque una falla puntual bloquearía el procesamiento de las demás consultas válidas del `inbox/`.
<br>

## Organización del trabajo

El desarrollo del proyecto se distribuyó de forma iterativa entre los integrantes del equipo PowerRangers, asegurando revisión cruzada (peer review) antes de integrar cambios en la rama main:

Procesador Python (processor.py): Lectura de inbox/, manejo de estados locales en data/ y integración con call_n8n. Pruebas unitarias, verificación contra el contrato definido en especificacion_tecnica.md. 

Workflow n8n y Prompts (workflow.json): Configuración del Webhook, lectura de knowledge_base.md, lógica de 2 intentos, prompts de Gemini y nodo de derivación. Ejecución de casos de prueba (consultas respondibles, ambiguas y fuera de dominio) y revisión de salidas JSON.

Documentación y Pruebas (docs/ y README.md): Redacción de diseño y registro en bitácora. Revisión cruzada entre todos los integrantes para asegurar coherencia entre el código, el diagrama y lo documentado. 