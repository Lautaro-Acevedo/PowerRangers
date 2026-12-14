# Paquete de lectores de consultas por formato.

from lectores.base import LectorConsultas
from lectores.lector_csv import LectorCsv
from lectores.lector_excel import LectorExcel
from lectores.lector_json import LectorJson, LectorJsonl
from lectores.lector_txt import MODOS_TXT_VALIDOS, LectorTxt

__all__ = [
    "LectorConsultas",
    "LectorTxt",
    "LectorCsv",
    "LectorExcel",
    "LectorJson",
    "LectorJsonl",
    "MODOS_TXT_VALIDOS",
]
