# Factory extensible para instanciar el lector de consultas según la extensión.

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from lectores import (
    MODOS_TXT_VALIDOS,
    LectorConsultas,
    LectorTxt,
)
from modelos import ErrorConfiguracion, MODO_TXT_POR_DEFECTO

# Firma esperada para los constructores registrados en la fábrica.
ConstructorLector = Callable[[str], LectorConsultas]


class FabricaLectores:
    # Fábrica extensible de lectores de consultas por extensión de archivo.

    # Tabla que asocia cada extensión soportada con la clase lectora correspondiente.
    _constructores: dict[str, ConstructorLector] = {
        ".txt": lambda modo_txt: LectorTxt(modo=modo_txt),
    }

    @classmethod
    def registrar(cls, extension: str, constructor: ConstructorLector) -> None:
        # Registra un nuevo constructor de lector para una extensión dada.
        # Normalizamos la extensión para que siempre empiece con punto y en minúsculas.
        extension_normalizada = (
            extension.lower() if extension.startswith(".") else f".{extension.lower()}"
        )
        cls._constructores[extension_normalizada] = constructor

    @classmethod
    def extensiones_soportadas(cls) -> frozenset[str]:
        # Devuelve el conjunto de extensiones registradas en la fábrica.
        return frozenset(cls._constructores.keys())

    @classmethod
    def crear(
        cls,
        ruta_archivo: Path,
        modo_txt: str = MODO_TXT_POR_DEFECTO,
    ) -> LectorConsultas:
        # Instancia el lector correspondiente a la extensión del archivo.
        # Validamos el modo de lectura para archivos .txt antes de instanciar.
        if modo_txt not in MODOS_TXT_VALIDOS:
            modos_validos_texto = ", ".join(sorted(MODOS_TXT_VALIDOS))
            raise ErrorConfiguracion(
                f"Modo .txt inválido: '{modo_txt}'. Use: {modos_validos_texto}."
            )

        # Buscamos el constructor según la extensión del archivo en minúsculas.
        extension_archivo = ruta_archivo.suffix.lower()
        constructor_lector = cls._constructores.get(extension_archivo)
        if constructor_lector is None:
            raise ErrorConfiguracion(f"Extensión no soportada: '{ruta_archivo.name}'.")
        return constructor_lector(modo_txt)
