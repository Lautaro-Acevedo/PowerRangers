# Persistencia segura del estado de consultas en JSON.

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from modelos import ErrorEstadoCorrupto

# Estados considerados terminados: no se vuelven a enviar en ejecuciones futuras.
ESTADOS_FINALES = frozenset({"resolved", "needs_review"})


def cargar_estado(archivo_estado: Path) -> dict[str, dict[str, Any]]:
    # Carga el diccionario de estados desde JSON sin sobrescribir archivos corruptos.
    # Si todavía no existe el archivo (primera ejecución), arrancamos con diccionario vacío.
    if not archivo_estado.exists():
        return {}

    # Intentamos leer el archivo como texto UTF-8.
    try:
        texto_estado = archivo_estado.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error_lectura:
        raise ErrorEstadoCorrupto(
            f"No se pudo leer '{archivo_estado}': {error_lectura}"
        ) from error_lectura

    # Un archivo existente pero vacío se considera corrupto para evitar perder datos.
    if not texto_estado.strip():
        raise ErrorEstadoCorrupto(f"El archivo de estado '{archivo_estado}' está vacío.")

    # Parseamos el JSON; si está mal formado detenemos el programa sin pisarlo.
    try:
        estado_cargado = json.loads(texto_estado)
    except json.JSONDecodeError as error_json:
        raise ErrorEstadoCorrupto(
            f"JSON corrupto en '{archivo_estado}': {error_json.msg}"
        ) from error_json

    # Verificamos que la raíz sea un diccionario indexado por id (string -> dict).
    es_diccionario_valido = isinstance(estado_cargado, dict) and all(
        isinstance(id_consulta, str) and isinstance(registro_estado, dict)
        for id_consulta, registro_estado in estado_cargado.items()
    )
    if not es_diccionario_valido:
        raise ErrorEstadoCorrupto(
            f"El archivo '{archivo_estado}' debe contener un objeto JSON indexado por id."
        )
    return estado_cargado


def guardar_estado(archivo_estado: Path, estado: dict[str, dict[str, Any]]) -> None:
    # Guarda el estado en un archivo temporal y reemplaza el destino de forma atómica.
    # Creamos la carpeta destino (ej. data/) si todavía no existe.
    archivo_estado.parent.mkdir(parents=True, exist_ok=True)
    # Escribimos primero en un .tmp para que un corte repentino no deje el JSON a medio escribir.
    ruta_temporal = archivo_estado.with_suffix(archivo_estado.suffix + ".tmp")
    texto_json = json.dumps(estado, ensure_ascii=False, indent=2) + "\n"
    try:
        ruta_temporal.write_text(texto_json, encoding="utf-8")
        # os.replace reemplaza el archivo final de forma atómica.
        os.replace(ruta_temporal, archivo_estado)
    except BaseException:
        # Si algo falla al escribir o reemplazar, limpiamos el archivo temporal.
        ruta_temporal.unlink(missing_ok=True)
        raise
