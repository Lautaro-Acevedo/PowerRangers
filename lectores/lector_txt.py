# Lector de archivos de texto plano (.txt).

from __future__ import annotations

from pathlib import Path

from lectores.base import LectorConsultas, leer_texto_utf8
from modelos import Consulta, ConsultaInvalida, ResultadoLectura

# Modos válidos para interpretar archivos .txt.
MODOS_TXT_VALIDOS = frozenset({"auto", "individual", "multiple"})


class LectorTxt(LectorConsultas):
    # Lee consultas desde archivos .txt en modo 'auto', 'individual' o 'multiple'.

    def __init__(self, modo: str = "auto") -> None:
        # Validamos que el modo elegido sea uno de los tres soportados.
        if modo not in MODOS_TXT_VALIDOS:
            raise ValueError(f"Modo .txt inválido: '{modo}'.")
        self.modo = modo

    def leer(self, ruta_archivo: Path) -> list[ResultadoLectura]:
        # Leemos el contenido completo verificando codificación y que no esté vacío.
        contenido_archivo, error_lectura = leer_texto_utf8(ruta_archivo)
        if error_lectura is not None:
            return [error_lectura]
        assert contenido_archivo is not None

        # En modo 'individual', todo el archivo cuenta como una sola consulta (id = nombre del archivo).
        if self.modo == "individual":
            return [
                Consulta(
                    id=ruta_archivo.stem,
                    pregunta=contenido_archivo.strip(),
                    archivo_origen=ruta_archivo.name,
                )
            ]

        # En 'auto' o 'multiple', separamos por saltos de línea y descartamos líneas en blanco.
        lineas_no_vacias = [
            texto_linea.strip()
            for texto_linea in contenido_archivo.splitlines()
            if texto_linea.strip()
        ]
        if not lineas_no_vacias:
            return [
                ConsultaInvalida(
                    id=ruta_archivo.stem,
                    motivo=f"El archivo '{ruta_archivo.name}' está vacío.",
                    archivo_origen=ruta_archivo.name,
                )
            ]

        # En modo 'auto', si el archivo tiene una sola línea conserva el nombre sin extensión como id.
        if self.modo == "auto" and len(lineas_no_vacias) == 1:
            return [
                Consulta(
                    id=ruta_archivo.stem,
                    pregunta=lineas_no_vacias[0],
                    archivo_origen=ruta_archivo.name,
                )
            ]

        # Si hay múltiples líneas, cada una recibe un id correlativo (_1, _2, ...).
        consultas_leidas: list[ResultadoLectura] = []
        for numero_linea, texto_linea in enumerate(lineas_no_vacias, start=1):
            consultas_leidas.append(
                Consulta(
                    id=f"{ruta_archivo.stem}_{numero_linea}",
                    pregunta=texto_linea,
                    archivo_origen=ruta_archivo.name,
                )
            )
        return consultas_leidas
