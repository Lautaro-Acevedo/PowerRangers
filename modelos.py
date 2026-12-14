# Modelos de dominio, configuración y excepciones del procesador de consultas.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# Valores de respaldo usados si no hay config.json o si falta alguna clave.
URL_WEBHOOK_POR_DEFECTO = "http://127.0.0.1:5678/webhook/consultas"
CARPETA_ENTRADA_POR_DEFECTO = "inbox"
ARCHIVO_ESTADO_POR_DEFECTO = "data/state.json"
TIMEOUT_POR_DEFECTO = 90
MODO_TXT_POR_DEFECTO = "auto"

# Parámetros por defecto del pool concurrente, limitador RPM/TPM y guardado parcial.
CONCURRENCIA_POR_DEFECTO = 8
MAX_RPM_POR_DEFECTO = 60
MAX_TPM_POR_DEFECTO = 200_000
TOKENS_BASE_POR_DEFECTO = 2_000
MAX_REINTENTOS_POR_DEFECTO = 2
BACKOFF_BASE_POR_DEFECTO = 2.0
GUARDAR_CADA_POR_DEFECTO = 5


class ErrorProcesador(Exception):
    # Error base del procesador de consultas.
    pass


class ErrorEstadoCorrupto(ErrorProcesador):
    # El archivo de estado existe pero está vacío o tiene datos inválidos.
    pass


class ErrorConfiguracion(ErrorProcesador):
    # La configuración o la carpeta de entrada es inválida.
    pass


@dataclass(frozen=True)
class Consulta:
    # Entrada con texto lista para enviarse al flujo de n8n.

    # Identificador único de la consulta (se usa como clave en state.json).
    id: str
    # Texto de la consulta que se envía al webhook de n8n.
    pregunta: str
    # Nombre del archivo de origen en inbox/ (solo informativo para logs).
    archivo_origen: str


@dataclass(frozen=True)
class ConsultaInvalida:
    # Archivo o estructura físicamente ilegible/vacía que no contiene texto para enviar.

    # Identificador asignado a la entrada fallida.
    id: str
    # Descripción del problema físico de lectura (ej. archivo vacío o corrupto).
    motivo: str
    # Nombre del archivo de origen.
    archivo_origen: str


# Tipo unión que puede devolver cualquier lector de consultas.
ResultadoLectura = Consulta | ConsultaInvalida


@dataclass(frozen=True)
class Configuracion:
    # Parámetros de ejecución, concurrencia y control de tasa (RPM/TPM).

    # URL del webhook de producción de n8n.
    webhook_url: str = URL_WEBHOOK_POR_DEFECTO
    # Carpeta donde se buscan los archivos de entrada.
    inbox_dir: Path = Path(CARPETA_ENTRADA_POR_DEFECTO)
    # Ruta del archivo JSON donde se persiste el estado de cada consulta.
    state_file: Path = Path(ARCHIVO_ESTADO_POR_DEFECTO)
    # Cómo leer archivos .txt ('auto', 'individual' o 'multiple').
    modo_txt: str = MODO_TXT_POR_DEFECTO
    # Cantidad máxima de hilos enviando al mismo tiempo en el pool.
    concurrencia: int = CONCURRENCIA_POR_DEFECTO
    # Límite de solicitudes HTTP por minuto (0 desactiva el tope).
    max_rpm: int = MAX_RPM_POR_DEFECTO
    # Límite estimado de tokens por minuto (0 desactiva el tope).
    max_tpm: int = MAX_TPM_POR_DEFECTO
    # Estimación base de tokens por llamada (prompt del sistema + contexto).
    tokens_base_consulta: int = TOKENS_BASE_POR_DEFECTO
    # Reintentos acotados dentro de la misma corrida ante errores transitorios.
    max_reintentos: int = MAX_REINTENTOS_POR_DEFECTO
    # Segundos base para la espera exponencial entre reintentos.
    backoff_base: float = BACKOFF_BASE_POR_DEFECTO
    # Cada cuántas respuestas nuevas se vuelca state.json a disco.
    guardar_cada: int = GUARDAR_CADA_POR_DEFECTO
    # Timeout HTTP en segundos para cada llamada a n8n.
    timeout_segundos: int = TIMEOUT_POR_DEFECTO
