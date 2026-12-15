# Presentación y Demostración — Sistema Inteligente de Gestión de Consultas

**Equipo:** PowerRangers  
**Proyecto:** Gestión automática de consultas institucionales — Centro Horizonte  

---

## 1. Acceso a la presentación

* **Enlace a las diapositivas: [Presentación en Canva](https://canva.link/t16dgy5nn0dm3sl)** 

---

## 2. Instrucciones para la demostración

### Requisitos previos 
1. **Servicios activos:** Verificar que el contenedor de n8n esté corriendo (`docker compose up -d`) y que el workflow (`workflow.json`) se encuentre **publicado/activo**.
2. **Configuración local:** Confirmar que exista el archivo `config.json` en la raíz del proyecto apuntando a la URL de producción del webhook (`/webhook/consultas`).
3. **Pestañas abiertas para mostrar en vivo:**
   * Terminal ubicada en la raíz del proyecto.
   * Interfaz web de **n8n** en la pestaña **Executions**.
   * Bandeja de entrada de **Gmail** configurada para recibir las derivaciones.

---

### Paso 1: Ejecución inicial del procesador (Procesamiento por lotes)
En la terminal, ejecutar:

```bash
python3 processor.py
```

**Qué observar y explicar durante este paso:**
* **En consola:** El procesador lee los archivos de consulta en `inbox/` usando el nombre de archivo sin extensión como `id`, captura posibles excepciones (archivos vacíos o errores de codificación distinta a UTF-8) y envía las consultas válidas a n8n.
* **En n8n (`Executions`):** Mostrar el recorrido de dos etapas:
  1. **Etapa 1 (Triaje en 3 vías):** `AI Agent1` (`gemini-2.5-flash-lite`) y `Code in JavaScript2` clasifican la entrada en `pregunta`, `no_pregunta` (derivación temprana) o `ilegible` (error temprano).
  2. **Etapa 2 (Resolución y notificación):** Las preguntas válidas pasan al agente resolutor con acceso a la documentación institucional; los nodos de JavaScript garantizan el contrato JSON y, si el estado es `needs_review`, se envía una alerta HTML por **Gmail**.
* **En `data/`:** Abrir el archivo JSON de estado generado para mostrar el diccionario indexado por `id` con ejemplos de `resolved` (con respuesta y fuentes en `sources`), `needs_review` (con `answer: null` y motivo en `reason`) y `error`.

---

### Paso 2: Segunda ejecución (Demostración de idempotencia y reintentos)
Sin borrar el archivo generado en `data/`, volver a ejecutar en la terminal:

```bash
python3 processor.py
```

**Qué observar y explicar durante este paso:**
* **Idempotencia:** El procesador consulta el diccionario de estados en `data/` y **omite automáticamente** todas las consultas que ya finalizaron (`resolved` o `needs_review`), evitando llamadas redundantes a la API y correos duplicados.
* **Reintento selectivo:** Únicamente las consultas que quedaron en estado `error` vuelven a ser evaluadas en esta segunda corrida.

---

### Paso 3: Verificación de casos borde (Opcional / Si el tribunal lo solicita)
* **Consulta vacía o codificación inválida:** Al incluir un archivo vacío o con codificación corrupta en `inbox/`, Python captura la excepción, registra `status: "error"` con un motivo claro y continúa procesando el resto del lote sin interrumpirse.
* **Archivo de estado corrupto:** Si el JSON en `data/` contiene sintaxis inválida, `processor.py` informa el error en consola y detiene la ejecución preservando el archivo intacto sin sobrescribirlo.
* **Entrada no interrogativa o en otro idioma:** Es filtrada por el workflow de n8n y registrada como `needs_review` con `answer: null`.
