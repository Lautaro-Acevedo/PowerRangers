# Procesador concurrente con pooling, control de tasa (RPM/TPM) y backoff adaptativo.
#
# Orquesta el flujo principal: carga configuración y estado, recolecta todas las
# entradas desde inbox/ mediante FabricaLectores, las envía mediante un pool de
# hilos controlado por RPM/TPM hacia n8n (donde el primer LLM clasifica ilegibles,
# no-preguntas y preguntas válidas para el segundo LLM) y persiste el estado de
# forma atómica sin validador estricto.

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from estado import ESTADOS_FINALES, cargar_estado, guardar_estado
from fabrica import FabricaLectores
from http_client import WebhookError, call_n8n
from lectores import MODOS_TXT_VALIDOS
from limitador import ControladorTasa, calcular_backoff, es_error_transitorio
from modelos import (
    ARCHIVO_ESTADO_POR_DEFECTO,
    BACKOFF_BASE_POR_DEFECTO,
    CARPETA_ENTRADA_POR_DEFECTO,
    CONCURRENCIA_POR_DEFECTO,
    GUARDAR_CADA_POR_DEFECTO,
    MAX_REINTENTOS_POR_DEFECTO,
    MAX_RPM_POR_DEFECTO,
    MAX_TPM_POR_DEFECTO,
    MODO_TXT_POR_DEFECTO,
    TIMEOUT_POR_DEFECTO,
    TOKENS_BASE_POR_DEFECTO,
    URL_WEBHOOK_POR_DEFECTO,
    Configuracion,
    Consulta,
    ConsultaInvalida,
    ErrorConfiguracion,
    ErrorProcesador,
    ResultadoLectura,
)

# Archivos de sistema o placeholder que nunca deben procesarse como consultas.
ARCHIVOS_IGNORADOS = frozenset({".gitkeep", ".DS_Store", "Thumbs.db"})


def recolectar_consultas(
    carpeta_entrada: Path,
    modo_txt: str = MODO_TXT_POR_DEFECTO,
) -> list[ResultadoLectura]:
    # Recorre inbox/ y recolecta todas las entradas usando FabricaLectores.
    # Verificamos que la carpeta inbox/ exista antes de intentar leerla.
    if not carpeta_entrada.exists() or not carpeta_entrada.is_dir():
        raise ErrorConfiguracion(f"La carpeta de entrada no existe: '{carpeta_entrada}'")

    extensiones_soportadas = FabricaLectores.extensiones_soportadas()
    consultas_recolectadas: list[ResultadoLectura] = []
    # Llevamos control de IDs para evitar que dos archivos pisen el mismo registro en state.json.
    archivo_por_id: dict[str, str] = {}

    # Recorremos los archivos de entrada en orden alfabético estable.
    archivos_ordenados = sorted(
        carpeta_entrada.iterdir(),
        key=lambda ruta_archivo: ruta_archivo.name.lower(),
    )
    for archivo_entrada in archivos_ordenados:
        if not archivo_entrada.is_file() or archivo_entrada.name in ARCHIVOS_IGNORADOS:
            continue
        if archivo_entrada.suffix.lower() not in extensiones_soportadas:
            print(
                f"[AVISO] Se omite '{archivo_entrada.name}': "
                f"extensión '{archivo_entrada.suffix}' no soportada."
            )
            continue

        # Pedimos a la fábrica el lector adecuado según la extensión (.txt, .csv, .xlsx, .json, .jsonl).
        lector_archivo = FabricaLectores.crear(archivo_entrada, modo_txt=modo_txt)
        for consulta_leida in lector_archivo.leer(archivo_entrada):
            if consulta_leida.id in archivo_por_id:
                raise ErrorConfiguracion(
                    f"Identificador duplicado '{consulta_leida.id}' en '{archivo_entrada.name}' "
                    f"(ya existía en '{archivo_por_id[consulta_leida.id]}')."
                )
            archivo_por_id[consulta_leida.id] = archivo_entrada.name
            consultas_recolectadas.append(consulta_leida)

    return consultas_recolectadas


def _crear_registro_error(id_consulta: str, motivo: str) -> dict[str, Any]:
    # Estructura uniforme cuando Python o la lectura local registra un error técnico.
    return {
        "id": id_consulta,
        "category": None,
        "status": "error",
        "answer": None,
        "reason": motivo,
        "sources": [],
    }


def _estimar_tokens(consulta: Consulta, tokens_base: int) -> int:
    # Aproximación conservadora (~4 caracteres por token) sumada al costo base del prompt.
    return tokens_base + max(1, len(consulta.pregunta) // 4)


def _procesar_consulta_con_backoff(
    consulta: Consulta,
    config: Configuracion,
    limitador: ControladorTasa,
    enviador: Callable[[str, dict[str, Any], int], dict[str, Any]],
    esperar: Callable[[float], None],
) -> tuple[str, dict[str, Any] | None]:
    # Ejecuta el envío de una entrada respetando RPM/TPM y con reintentos acotados.
    tokens_estimados = _estimar_tokens(consulta, config.tokens_base_consulta)

    # Reintentamos solo errores transitorios hasta un máximo acotado (nunca ciclo infinito).
    for numero_intento in range(config.max_reintentos + 1):
        # Pedimos turno al limitador antes de disparar la petición HTTP hacia n8n.
        limitador.adquirir(tokens_estimados)
        try:
            respuesta_n8n = enviador(
                config.webhook_url,
                {"id": consulta.id, "question": consulta.pregunta},
                config.timeout_segundos,
            )
            estado_respuesta = str(respuesta_n8n.get("status", ""))
            # Si el flujo devuelve 'no_registro', no se persiste en state.json.
            if estado_respuesta == "no_registro":
                return "no_registro", None

            # Conservamos la respuesta de n8n tal cual viene (sin validador estricto en Python).
            registro_guardar = dict(respuesta_n8n)
            registro_guardar.setdefault("id", consulta.id)
            return estado_respuesta, registro_guardar
        except WebhookError as error_webhook:
            mensaje_error = str(error_webhook)
            es_limite_de_tasa = "HTTP 429" in mensaje_error
            if es_error_transitorio(mensaje_error) and numero_intento < config.max_reintentos:
                segundos_espera = calcular_backoff(
                    config.backoff_base,
                    numero_intento,
                    es_rate_limit=es_limite_de_tasa,
                )
                # Ante 429 o 503 avisamos al limitador global para frenar a todos los hilos juntos.
                if es_limite_de_tasa or "HTTP 503" in mensaje_error:
                    limitador.notificar_saturacion(segundos_espera)
                esperar(segundos_espera)
                continue
            return "error", _crear_registro_error(consulta.id, mensaje_error)

    return "error", _crear_registro_error(consulta.id, "Se agotaron los reintentos.")


def procesar_bandeja(
    config: Configuracion,
    enviador: Callable[[str, dict[str, Any], int], dict[str, Any]] = call_n8n,
    esperar: Callable[[float], None] = time.sleep,
    reloj: Callable[[], float] = time.monotonic,
) -> dict[str, int]:
    # Ejecuta el flujo completo con pool concurrente, rate limiting y persistencia segura.
    # 1. Cargamos el estado previo (si está corrupto, lanza error visible y detiene el proceso).
    estado_consultas = cargar_estado(config.state_file)
    # 2. Recolectamos todas las entradas de inbox/ usando la Factory de lectores.
    entradas_recolectadas = recolectar_consultas(config.inbox_dir, modo_txt=config.modo_txt)
    resumen_ejecucion = {
        "resolved": 0,
        "needs_review": 0,
        "error": 0,
        "no_registro": 0,
        "otros": 0,
        "omitidas": 0,
    }

    if not entradas_recolectadas:
        print("[INFO] La bandeja de entrada está vacía; no se enviaron consultas.")
        return resumen_ejecucion

    # 3. Filtramos lo ya finalizado y guardamos localmente archivos vacíos/corruptos.
    consultas_pendientes: list[Consulta] = []
    hubo_errores_locales = False

    for consulta_actual in entradas_recolectadas:
        estado_previo = estado_consultas.get(consulta_actual.id)
        # No volvemos a enviar consultas ya resueltas o derivadas anteriormente.
        if isinstance(estado_previo, dict) and estado_previo.get("status") in ESTADOS_FINALES:
            resumen_ejecucion["omitidas"] += 1
            print(f"[OMITIDA] '{consulta_actual.id}' ya tiene estado '{estado_previo['status']}'.")
            continue

        # Si el archivo/fila no pudo leerse físicamente, registramos error local sin llamar a n8n.
        if isinstance(consulta_actual, ConsultaInvalida):
            print(f"[ARCHIVO INVÁLIDO] '{consulta_actual.id}': {consulta_actual.motivo}")
            estado_consultas[consulta_actual.id] = _crear_registro_error(
                consulta_actual.id, consulta_actual.motivo
            )
            resumen_ejecucion["error"] += 1
            hubo_errores_locales = True
            continue

        consultas_pendientes.append(consulta_actual)

    if hubo_errores_locales:
        guardar_estado(config.state_file, estado_consultas)

    if not consultas_pendientes:
        print("[INFO] No hay consultas pendientes para enviar a n8n.")
        return resumen_ejecucion

    # 4. Preparamos el pool de hilos y el limitador compartido de RPM/TPM.
    cantidad_hilos = min(config.concurrencia, len(consultas_pendientes))
    controlador_tasa = ControladorTasa(
        max_rpm=config.max_rpm,
        max_tpm=config.max_tpm,
        reloj=reloj,
        esperar=esperar,
    )
    print(
        f"[POOL] Despachando {len(consultas_pendientes)} entrada(s) con {cantidad_hilos} worker(s) "
        f"(límite: {config.max_rpm or 'sin'} RPM, {config.max_tpm or 'sin'} TPM)..."
    )

    # Lock para proteger actualizaciones al diccionario 'estado_consultas' y al archivo en disco.
    candado_estado = threading.Lock()
    respuestas_sin_guardar = 0

    try:
        with ThreadPoolExecutor(max_workers=cantidad_hilos) as pool_hilos:
            # Enviamos todas las tareas al pool; cada hilo espera su turno en ControladorTasa.
            tareas_en_ejecucion = {
                pool_hilos.submit(
                    _procesar_consulta_con_backoff,
                    consulta_pendiente,
                    config,
                    controlador_tasa,
                    enviador,
                    esperar,
                ): consulta_pendiente
                for consulta_pendiente in consultas_pendientes
            }

            # A medida que cada consulta responde, actualizamos el resumen y guardamos por lotes.
            for tarea_terminada in as_completed(tareas_en_ejecucion):
                consulta_terminada = tareas_en_ejecucion[tarea_terminada]
                estado_respuesta, registro_resultado = tarea_terminada.result()

                with candado_estado:
                    if estado_respuesta == "no_registro" or registro_resultado is None:
                        resumen_ejecucion["no_registro"] += 1
                        print(f"  [NO REGISTRO] '{consulta_terminada.id}' omitida sin guardar.")
                        continue

                    estado_consultas[consulta_terminada.id] = registro_resultado
                    respuestas_sin_guardar += 1

                    if estado_respuesta in resumen_ejecucion:
                        resumen_ejecucion[estado_respuesta] += 1
                    else:
                        resumen_ejecucion["otros"] += 1

                    if estado_respuesta == "resolved":
                        print(
                            f"  [OK] '{consulta_terminada.id}' -> resuelta "
                            f"({registro_resultado.get('category')})"
                        )
                    elif estado_respuesta == "needs_review":
                        print(
                            f"  [DERIVADA] '{consulta_terminada.id}' -> revisión humana "
                            f"({registro_resultado.get('reason')})"
                        )
                    elif estado_respuesta == "error":
                        print(
                            f"  [ERROR] '{consulta_terminada.id}': {registro_resultado.get('reason')}"
                        )
                    else:
                        print(
                            f"  [GUARDADA] '{consulta_terminada.id}' -> status={estado_respuesta!r}"
                        )

                    # Persistimos cada N respuestas para no perder el avance si el proceso se corta.
                    if respuestas_sin_guardar >= config.guardar_cada:
                        guardar_estado(config.state_file, estado_consultas)
                        respuestas_sin_guardar = 0
    finally:
        # Aseguramos guardar los últimos resultados pendientes incluso si ocurre una interrupción.
        if respuestas_sin_guardar > 0:
            guardar_estado(config.state_file, estado_consultas)

    return resumen_ejecucion


def _parsear_entero_minimo(valor: Any, nombre_campo: str, minimo: int) -> int:
    # Verificamos explícitamente 'not isinstance(valor, bool)' porque en Python bool hereda de int.
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < minimo:
        raise ErrorConfiguracion(
            f"'{nombre_campo}' debe ser un entero >= {minimo} (recibido: {valor!r})."
        )
    return valor


def _parsear_numero_no_negativo(valor: Any, nombre_campo: str) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor < 0:
        raise ErrorConfiguracion(
            f"'{nombre_campo}' debe ser un número >= 0 (recibido: {valor!r})."
        )
    return float(valor)


def cargar_configuracion(ruta_config: Path | None = None) -> Configuracion:
    # Carga configuración desde JSON (config.json o config.example.json) o valores por defecto.
    # Prioridad: --config explícito > config.json local > config.example.json > defaults de modelos.py.
    archivo_configuracion = ruta_config
    if archivo_configuracion is None:
        if Path("config.json").exists():
            archivo_configuracion = Path("config.json")
        elif Path("config.example.json").exists():
            archivo_configuracion = Path("config.example.json")

    valores_configuracion: dict[str, Any] = {}
    if archivo_configuracion is not None:
        if not archivo_configuracion.exists():
            raise ErrorConfiguracion(
                f"No existe el archivo de configuración: '{archivo_configuracion}'"
            )
        try:
            json_configuracion = json.loads(archivo_configuracion.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error_lectura:
            raise ErrorConfiguracion(
                f"No se pudo leer '{archivo_configuracion}': {error_lectura}"
            ) from error_lectura
        if not isinstance(json_configuracion, dict):
            raise ErrorConfiguracion(f"'{archivo_configuracion}' debe contener un objeto JSON.")
        valores_configuracion = json_configuracion

    # Construimos la configuración usando los valores de modelos.py como respaldo si falta alguna clave.
    configuracion = Configuracion(
        webhook_url=str(valores_configuracion.get("webhook_url", URL_WEBHOOK_POR_DEFECTO)),
        inbox_dir=Path(valores_configuracion.get("inbox_dir", CARPETA_ENTRADA_POR_DEFECTO)),
        state_file=Path(valores_configuracion.get("state_file", ARCHIVO_ESTADO_POR_DEFECTO)),
        modo_txt=str(valores_configuracion.get("modo_txt", MODO_TXT_POR_DEFECTO)),
        concurrencia=_parsear_entero_minimo(
            valores_configuracion.get("concurrencia", CONCURRENCIA_POR_DEFECTO),
            "concurrencia",
            1,
        ),
        max_rpm=_parsear_entero_minimo(
            valores_configuracion.get("max_rpm", MAX_RPM_POR_DEFECTO), "max_rpm", 0
        ),
        max_tpm=_parsear_entero_minimo(
            valores_configuracion.get("max_tpm", MAX_TPM_POR_DEFECTO), "max_tpm", 0
        ),
        tokens_base_consulta=_parsear_entero_minimo(
            valores_configuracion.get("tokens_base_consulta", TOKENS_BASE_POR_DEFECTO),
            "tokens_base_consulta",
            1,
        ),
        max_reintentos=_parsear_entero_minimo(
            valores_configuracion.get("max_reintentos", MAX_REINTENTOS_POR_DEFECTO),
            "max_reintentos",
            0,
        ),
        backoff_base=_parsear_numero_no_negativo(
            valores_configuracion.get("backoff_base", BACKOFF_BASE_POR_DEFECTO),
            "backoff_base",
        ),
        guardar_cada=_parsear_entero_minimo(
            valores_configuracion.get("guardar_cada", GUARDAR_CADA_POR_DEFECTO),
            "guardar_cada",
            1,
        ),
        timeout_segundos=_parsear_entero_minimo(
            valores_configuracion.get("timeout_segundos", TIMEOUT_POR_DEFECTO),
            "timeout_segundos",
            1,
        ),
    )
    validar_configuracion(configuracion)
    return configuracion


def validar_configuracion(config: Configuracion) -> None:
    # Valida URL del webhook, modo de lectura y parámetros de concurrencia/tasa.
    url_analizada = urlparse(config.webhook_url)
    if url_analizada.scheme not in {"http", "https"} or not url_analizada.netloc:
        raise ErrorConfiguracion(f"URL de webhook inválida: '{config.webhook_url}'")
    if config.modo_txt not in MODOS_TXT_VALIDOS:
        raise ErrorConfiguracion(f"Modo .txt inválido: '{config.modo_txt}'.")
    _parsear_entero_minimo(config.concurrencia, "concurrencia", 1)
    _parsear_entero_minimo(config.max_rpm, "max_rpm", 0)
    _parsear_entero_minimo(config.max_tpm, "max_tpm", 0)
    _parsear_entero_minimo(config.tokens_base_consulta, "tokens_base_consulta", 1)
    _parsear_entero_minimo(config.max_reintentos, "max_reintentos", 0)
    _parsear_numero_no_negativo(config.backoff_base, "backoff_base")
    _parsear_entero_minimo(config.guardar_cada, "guardar_cada", 1)
    _parsear_entero_minimo(config.timeout_segundos, "timeout_segundos", 1)


def main(argv: list[str] | None = None) -> int:
    # Punto de entrada por línea de comandos.
    # Definimos los argumentos opcionales para poder sobreescribir config.json desde la terminal.
    parser_cli = argparse.ArgumentParser(
        description="Procesa consultas de inbox/ con pool concurrente y control RPM/TPM."
    )
    parser_cli.add_argument("--config", type=Path, default=None, help="Archivo JSON de configuración.")
    parser_cli.add_argument("--entrada", type=Path, default=None, help="Carpeta de consultas (inbox).")
    parser_cli.add_argument("--estado", type=Path, default=None, help="Archivo JSON de estado.")
    parser_cli.add_argument("--webhook-url", type=str, default=None, help="URL del webhook de n8n.")
    parser_cli.add_argument(
        "--modo-txt",
        choices=tuple(sorted(MODOS_TXT_VALIDOS)),
        default=None,
        help="Lectura de .txt: 'auto', 'individual' o 'multiple'.",
    )
    parser_cli.add_argument(
        "--concurrencia",
        type=int,
        default=None,
        help="Cantidad de workers concurrentes en el pool.",
    )
    parser_cli.add_argument(
        "--max-rpm",
        type=int,
        default=None,
        help="Límite de requests por minuto al webhook/LLM (0 = sin límite).",
    )
    parser_cli.add_argument(
        "--max-tpm",
        type=int,
        default=None,
        help="Límite estimado de tokens por minuto (0 = sin límite).",
    )
    argumentos_cli = parser_cli.parse_args(argv)

    try:
        # Cargamos la configuración base y aplicamos encima las flags pasadas por CLI.
        config_base = cargar_configuracion(argumentos_cli.config)
        configuracion_final = Configuracion(
            webhook_url=(
                argumentos_cli.webhook_url
                if argumentos_cli.webhook_url is not None
                else config_base.webhook_url
            ),
            inbox_dir=(
                argumentos_cli.entrada
                if argumentos_cli.entrada is not None
                else config_base.inbox_dir
            ),
            state_file=(
                argumentos_cli.estado
                if argumentos_cli.estado is not None
                else config_base.state_file
            ),
            modo_txt=(
                argumentos_cli.modo_txt
                if argumentos_cli.modo_txt is not None
                else config_base.modo_txt
            ),
            concurrencia=(
                argumentos_cli.concurrencia
                if argumentos_cli.concurrencia is not None
                else config_base.concurrencia
            ),
            max_rpm=(
                argumentos_cli.max_rpm
                if argumentos_cli.max_rpm is not None
                else config_base.max_rpm
            ),
            max_tpm=(
                argumentos_cli.max_tpm
                if argumentos_cli.max_tpm is not None
                else config_base.max_tpm
            ),
            tokens_base_consulta=config_base.tokens_base_consulta,
            max_reintentos=config_base.max_reintentos,
            backoff_base=config_base.backoff_base,
            guardar_cada=config_base.guardar_cada,
            timeout_segundos=config_base.timeout_segundos,
        )
        validar_configuracion(configuracion_final)
        resumen_ejecucion = procesar_bandeja(configuracion_final)
    except ErrorProcesador as error_procesador:
        # Errores fatales (ej. estado corrupto o configuración inválida) salen por stderr con código 2.
        print(f"[ERROR FATAL] {error_procesador}", file=sys.stderr)
        return 2

    print(
        f"\nResumen: resueltas={resumen_ejecucion['resolved']}, "
        f"derivadas={resumen_ejecucion['needs_review']}, "
        f"errores={resumen_ejecucion['error']}, "
        f"no_registro={resumen_ejecucion['no_registro']}, "
        f"omitidas={resumen_ejecucion['omitidas']}"
    )
    # Código 1 si hubo al menos una consulta con error, 0 si todas terminaron sin errores.
    return 1 if resumen_ejecucion["error"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
