# Paquete de lectores de consultas por formato.

from lectores.base import LectorConsultas
from lectores.lector_txt import MODOS_TXT_VALIDOS, LectorTxt

__all__ = [
    "LectorConsultas",
    "LectorTxt",
    "MODOS_TXT_VALIDOS",
]
