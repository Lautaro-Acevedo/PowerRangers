# Registro de pruebas

## Entorno y procedimiento

- **Fecha**: 2026-12-14
- **Entorno**: Windows, Python 3.14, webhook local en `http://127.0.0.1:5678/webhook/consultas` (configurado en `config.json`, sin claves registradas).
- **Datos de entrada**: 12 archivos individuales (`inbox/consulta_001.txt` a `inbox/consulta_012.txt`) y `inbox/lote_150_pruebas.txt` (162 consultas en total).
- **Cómo repetir**:
  1. Procesar el lote completo:
     ```powershell
     python processor.py
     ```
  2. Resumir resultados persistidos en `data/state.json`:
     ```powershell
     python -c "import json, collections; d=json.load(open('data/state.json', encoding='utf-8')); print('total:', len(d), collections.Counter(v.get('status') for v in d.values()))"
     ```

## Casos y resultados

| Caso o identificador | Entrada o condición | Comportamiento esperado antes de ejecutar | Resultado observado | Fuentes y evidencia | Conclusión y acción |
|---|---|---|---|---|---|
| `consulta_001` | "¿Necesito saber programar para inscribirme en Programación Inicial?" (`inbox/consulta_001.txt`) | `status: resolved`, respuesta basada en documentación de cursos. | `status: resolved`, `category: cursos`. Responde que no se necesitan conocimientos previos. | `data/state.json` (`sources: ["cursos"]`) | Correcto. Sin cambios. |
| `consulta_002` | Consulta sobre horarios/días de dictado futuros (`inbox/consulta_002.txt`) | `status: needs_review` si la documentación no cubre fechas futuras. | `status: needs_review`, `category: horarios`, `answer: null`, motivo explícito de falta de información. | `data/state.json` (`sources: []`) | Derivación correcta. Sin cambios. |
| `consulta_003` | Consulta sobre requisitos de inscripción (`inbox/consulta_003.txt`) | `status: resolved` con requisitos de edad, correo y formulario. | `status: resolved`, `category: inscripciones`. Indica edad mínima (16 años), correo y formulario en período de calendario. | `data/state.json` (`sources: ["inscripciones", "calendario"]`) | Correcto. Sin cambios. |
| `consulta_004` | Consulta sobre costo de Programación Inicial (`inbox/consulta_004.txt`) | `status: resolved` indicando gratuidad. | `status: resolved`, `category: cursos`. Responde que el curso es gratuito. | `data/state.json` (`sources: ["cursos"]`) | Correcto. Sin cambios. |
| Lote completo (`inbox/`) | 162 consultas (`consulta_001`–`012` + `lote_150_pruebas.txt`) | Todas las consultas procesadas y persistidas en `data/state.json`. | 162 registradas: `resolved: 78`, `needs_review: 72`, `error: 12`. | `data/state.json` | Revisar los 12 casos con `status: error` y reintentar. |

## Comparación de una mejora

- **Línea base actual (conjunto completo de 162 consultas en `inbox/`)**:
  - `resolved`: 78
  - `needs_review`: 72
  - `error`: 12
- **Cambio propuesto**: revisar y reintentar las 12 consultas con `status: error` (`category: null`) en `data/state.json` para reducir errores de ejecución sin alterar las derivaciones válidas (`needs_review`).
- **Resultado después del cambio**: ejecutar `python processor.py` sobre el mismo conjunto de `inbox/` y comparar los conteos de `data/state.json` contra la línea base (`78 / 72 / 12`).

## Limitaciones

- **Problemas técnicos**:
  - Se registraron 12 consultas con `status: error` (`category: null`) en `data/state.json`.
- **Respuestas no fundamentadas**: no se observaron en los casos `resolved` muestreados (`consulta_001`, `003`, `004`), todos citan fuentes (`cursos`, `inscripciones`, `calendario`).
- **Decisiones de derivación**: en `consulta_002` la derivación a `needs_review` fue correcta ante ausencia de fechas futuras en la base de conocimiento.
