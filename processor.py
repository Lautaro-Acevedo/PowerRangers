import json
import time
from pathlib import Path
from http_client import WebhookError, call_n8n

# Creamos la ruta hacia "config.json".
ruta_config = Path("config.json")

# Lee el contenido de (config.json) como texto UTF-8.
texto_config = ruta_config.read_text(encoding="utf-8")

# Convierte el texto JSON en un diccionario de Python.
configuracion = json.loads(texto_config)

# Definimos la ruta del archivo donde se guarda el estado de cada consulta.
ruta_estado = Path("data/state.json")

# Crea la carpeta (data) si no existe;
ruta_estado.parent.mkdir(parents=True, exist_ok=True)

# Comprueba si "data/state.json" ya existe.
if ruta_estado.exists():
    # Lee el contenido guardado.
    texto_estado = ruta_estado.read_text(encoding="utf-8")
    # Convierte el JSON guardado en un diccionario de Python.
    estado = json.loads(texto_estado)
else:
    # Si no existe todavía, inicia el estado como un diccionario vacío.
    estado = {}

# Definimos la carpeta donde estan las consulta.
carpeta_inbox = Path("inbox")

# Buscamos los archivos "consulta_*.txt".
archivos_consulta = sorted(carpeta_inbox.glob("consulta_*.txt"))

# URL del webhook.
url_webhook = configuracion["webhook_url"]

# Tamaño de tanda y pausa entre tandas.
if "tamano_tanda" in configuracion:
    tamano_tanda = configuracion["tamano_tanda"]
else:
    tamano_tanda = 3

if "pausa_tandas" in configuracion:
    pausa_tandas = configuracion["pausa_tandas"]
else:
    pausa_tandas = 5

# Diccionario auxiliar y arreglo donde se almacenan todas las consultas de los archivos.
diccionario_consultas = {}
consultas = []

# Recorremos uno por uno los archivos encontrados.
for archivo in archivos_consulta:
    # Obtiene el nombre del archivo sin ".txt" (id padre del archivo).
    id_consulta = archivo.stem

    # Lee el texto completo del archivo.
    texto_archivo = archivo.read_text(encoding="utf-8")

    # Separa el texto por cada salto de línea.
    lineas_crudas = texto_archivo.splitlines()

    # Recorremos cada línea para limpiar espacios y descartar líneas vacías.
    lineas_limpias = []
    for linea_cruda in lineas_crudas:
        linea_sin_espacios = linea_cruda.strip()
        if linea_sin_espacios != "":
            lineas_limpias.append(linea_sin_espacios)

    # Si el archivo no tiene líneas con contenido, pasamos al siguiente archivo.
    if len(lineas_limpias) == 0:
        continue

    # Si el archivo tiene una sola consulta, mantiene el id padre.
    if len(lineas_limpias) == 1:
        id_item = id_consulta
        pregunta = lineas_limpias[0]
        diccionario_consultas[id_item] = pregunta

        item_consulta = {
            "id": id_item,
            "question": pregunta,
        }
        consultas.append(item_consulta)
    else:
        # Si el archivo tiene más de una consulta, agrega el id padre más una diferencia (_1, _2).
        contador = 1
        for linea_pregunta in lineas_limpias:
            id_item = id_consulta + "_" + str(contador)
            pregunta = linea_pregunta
            diccionario_consultas[id_item] = pregunta

            item_consulta = {
                "id": id_item,
                "question": pregunta,
            }
            consultas.append(item_consulta)
            contador = contador + 1

# Filtramos las consultas que aún no fueron resueltas ni marcadas para revisión.
pendientes = []
for consulta in consultas:
    id_item = consulta["id"]

    if id_item in estado:
        estado_actual = estado[id_item]
    else:
        estado_actual = {}

    if "status" in estado_actual:
        estado_valor = estado_actual["status"]
    else:
        estado_valor = ""

    if estado_valor == "resolved":
        continue

    if estado_valor == "needs_review":
        continue

    pendientes.append(consulta)

# Enviamos las consultas pendientes en tandas.
total_pendientes = len(pendientes)
inicio = 0

while inicio < total_pendientes:
    fin = inicio + tamano_tanda
    tanda = pendientes[inicio:fin]

    for consulta in tanda:
        id_consulta = consulta["id"]
        pregunta = consulta["question"]

        # Armamos el diccionario con el ID y la pregunta que espera el webhook.
        payload = {
            "id": id_consulta,
            "question": pregunta,
        }

        # Enviamos la consulta.
        try:
            # Envía el payload a n8n y recibe directamente el diccionario ya parseado.
            resultado = call_n8n(url_webhook, payload)

            if "status" in resultado:
                estado_respuesta = resultado["status"]
            else:
                estado_respuesta = ""

            # Si es una línea hija sin pregunta válida ("no_registro"), no se guarda en estado.
            if estado_respuesta == "no_registro":
                continue

            # Guardamos el resultado de la consulta en el diccionario de estado.
            estado[id_consulta] = resultado
        # Si call_n8n lanza WebhookError por fallo HTTP, red o JSON no válido:
        except WebhookError as error:
            # Guarda el registro de error con el ID, estado "error" y el mensaje de WebhookError.
            estado[id_consulta] = {
                "id": id_consulta,
                "status": "error",
                "reason": str(error),
            }

    # Pausa entre tandas solo si quedan más consultas por enviar.
    if fin < total_pendientes:
        if pausa_tandas > 0:
            time.sleep(pausa_tandas)

    inicio = fin

# Convierte todo el diccionario "estado" a JSON.
json_final = json.dumps(estado, ensure_ascii=False, indent=2)

# Escribimos el JSON final en (data/state.json).
ruta_estado.write_text(json_final, encoding="utf-8")
