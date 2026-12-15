# Sistema Inteligente de Gestión de Consultas — Centro Horizonte

Prototipo de automatización para la atención y clasificación de consultas educativas del Centro Horizonte (cursos, inscripciones, horarios, calendario y certificaciones). El sistema combina un procesador local en Python, un orquestador en n8n y el modelo Gemini para responder consultas con respaldo documental o derivarlas a revisión humana.

## Equipo: PowerRangers

* **Lautaro Acevedo** — Desarrollo de procesador Python, pruebas, prompts de Gemini y persistencia de estados.
* **Nicolas Troupkos** — Diseño y configuración de workflow en n8n, validación de contrato JSON.
* **Flavia Duarte** — Documentación.

## Arquitectura y recorrido de una consulta

1. **Lectura y control de estado (`processor.py`):** Python lee los archivos `.txt` de `inbox/` (usando el nombre del archivo sin extensión como `id`) y consulta el registro JSON en `data/` para omitir consultas ya finalizadas (`resolved` o `needs_review`) y permitir el reintento de las que quedaron en `error`.
2. **Transporte HTTP (`http_client.py`):** Envía cada consulta pendiente mediante una petición `POST` con formato `{"id": "...", "question": "..."}` al webhook de producción de n8n.
3. **Orquestación y contexto (n8n - `workflow.json`):** n8n recibe la solicitud, lee la documentación institucional desde `/files/knowledge/knowledge_base.md` e inyecta su contenido completo en el prompt enviado a Gemini.
4. **Clasificación y fundamentación (Gemini):** Evalúa la consulta estrictamente frente a la base de conocimiento y devuelve un JSON ajustado al contrato:
   * **`resolved`:** Si toda la consulta puede responderse con evidencia explícita del documento (incluyendo al menos una sección en `sources`).
   * **`needs_review`:** Si falta información, la pregunta es ambigua, requiere gestión humana, está fuera de alcance (`fuera_de_alcance`) o contiene múltiples preguntas donde al menos una no puede responderse.
5. **Validación y persistencia:** Python verifica la estructura, tipos y coherencia del JSON recibido y actualiza el archivo de estados en `data/`.

## Requisitos previos
* **Python 3.11 o posterior en el equipo local. Se puede comprobar con python --version en Windows o python3 --version en Linux, macOS o WSL.**
* **Docker iniciado, con Compose v2 o posterior, o Docker Desktop con Compose** (para levantar la instancia local de n8n definida en compose.yaml)
* **API Key de Google Gemini, disponible en [Google AI Studio](https://aistudio.google.com/apikey). Modelo previsto: `gemini-3.5-flash-lite`** configurada como credencial dentro de n8n

En Windows utilizar PowerShell. Los comandos de Docker de esta guía también funcionan en Linux, macOS y WSL.

## Instalación y configuración

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/Lautaro-Acevedo/PowerRangers.git
   cd PowerRangers
   ```

2. **Levantar el entorno de n8n:**
   * Abrir una terminal en la carpeta que contiene compose.yaml. Ejecutar:
   ```bash
   docker compose up -d --wait
   docker compose ps
   ```
  
3. **Importar y activar el workflow en n8n:**
   * Acceder a la interfaz web de n8n (`http://localhost:5678`).
   * Importar el archivo `workflow.json` del repositorio.
   * Seleccionar o crear la credencial de **Google Gemini** en el nodo correspondiente.
   * **Publicar/Activar** el workflow y copiar la **URL de producción** del nodo *Webhook*.

4. **Configurar el procesador Python:**
   * Crear el archivo local `config.json` a partir de la plantilla `config.example.json`:
     ```bash
     cp config.example.json config.json
     ```
   * Editar `config.json` colocando la URL de producción del webhook de n8n y las rutas de entrada/salida correspondientes (sin incluir secretos ni claves API en el repositorio).

---


## Ejecución del procesador

Para procesar las consultas pendientes de la carpeta `inbox/`, ejecutar desde la raíz del proyecto:

```bash
python3 processor.py
```

### Comportamiento esperado entre ejecuciones
* **Primera ejecución:** Procesa todas las consultas válidas de `inbox/` y guarda los resultados en `data/`.
* **Ejecuciones posteriores:** Omite automáticamente los IDs con estado `resolved` o `needs_review`, y vuelve a intentar únicamente aquellos en estado `error`.
* **Casos borde contemplados:**
  * Si `inbox/` está vacío, finaliza sin realizar peticiones HTTP.
  * Si un archivo `.txt` está vacío, registra estado `error` localmente sin enviarlo a n8n.
  * Si falla la conexión o la respuesta incumple el contrato JSON, registra `error` conservando los resultados previos.
  * Si el archivo de estado en `data/` está corrupto, informa el error en consola y detiene la ejecución sin sobrescribirlo.

---

## Pruebas y evidencias

Para reproducir la batería de pruebas sobre las 12 consultas públicas (`inbox/consulta_001.txt` a `consulta_012.txt`) y verificar casos de error/reintento:

1. Asegurarse de que el workflow esté activo en n8n y que `data/` no contenga ejecuciones previas si se desea una prueba limpia.
2. Ejecutar `python3 processor.py`.
3. Inspeccionar el archivo JSON generado en `data/` para validar el cumplimiento del contrato (`id`, `category`, `status`, `answer`, `reason`, `sources`).

Las evidencias de ejecución, casos borde probados y resultados se encuentran documentados en [`docs/pruebas.md`](docs/pruebas.md).

---

## Documentación del proyecto

* **Diseño de la solución y decisiones técnicas:** [`docs/diseno.md`](docs/diseno.md)
* **Bitácora de trabajo y acuerdos del equipo:** [`docs/bitacora.md`](docs/bitacora.md)
* **Plan y evidencias de pruebas:** [`docs/pruebas.md`](docs/pruebas.md)
* **Presentación y demostración:** [`presentacion/README.md`](presentacion/README.md)

---

## Limitaciones conocidas

* **Ejecución por lotes:** El procesador se ejecuta bajo demanda (`python processor.py`) y no cuenta con un observador continuo de carpeta.
* **Cobertura de la base de conocimiento:** Las consultas sobre fechas futuras no publicadas, trámites personalizados o temas fuera de `knowledge/knowledge_base.md` se derivan a `needs_review` para atención humana.
* **Límites de cuota de la API:** El uso del nivel gratuito de Gemini está sujeto a límites de solicitudes por minuto (RPM/TPM), por lo que lotes grandes pueden requerir esperas o reintentos ante errores transitorios.
* **Alcance del prototipo:** No incluye interfaz gráfica, envío real de correos ni base de datos externa.
