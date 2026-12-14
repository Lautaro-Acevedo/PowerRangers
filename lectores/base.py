# Clase base abstracta y lectura común de texto para todos los lectores.

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from modelos import ConsultaInvalida, ResultadoLectura


class LectorConsultas(ABC):
    # Clase base abstracta que define el contrato de lectura de consultas.

    @abstractmethod
    def leer(self, ruta_archivo: Path) -> list[ResultadoLectura]:
        # Lee el archivo indicado y devuelve la lista de consultas o errores de lectura.
        pass


def leer_texto_utf8(ruta_archivo: Path) -> tuple[str | None, ConsultaInvalida | None]:
    # Lee un archivo de texto UTF-8; si falla o está vacío devuelve ConsultaInvalida.
    # Usamos utf-8-sig para soportar archivos con o sin BOM (común en Windows/Excel).
    try:
        contenido = ruta_archivo.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        # Si el archivo no es UTF-8 válido, devolvemos un error de lectura sin frenar el lote.
        return None, ConsultaInvalida(
            id=ruta_archivo.stem,
            motivo=f"El archivo '{ruta_archivo.name}' no tiene codificación UTF-8 válida: {error}",
            archivo_origen=ruta_archivo.name,
        )
    except OSError as error:
        # Si hay error de permisos o disco al abrir el archivo, lo registramos como ConsultaInvalida.
        return None, ConsultaInvalida(
            id=ruta_archivo.stem,
            motivo=f"No se pudo abrir '{ruta_archivo.name}': {error}",
            archivo_origen=ruta_archivo.name,
        )

    # Si el archivo no tiene ningún carácter visible, lo marcamos como vacío.
    if not contenido.strip():
        return None, ConsultaInvalida(
            id=ruta_archivo.stem,
            motivo=f"El archivo '{ruta_archivo.name}' está vacío.",
            archivo_origen=ruta_archivo.name,
        )

    return contenido, None
