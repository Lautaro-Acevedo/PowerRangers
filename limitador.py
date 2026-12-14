# Control de tasa (RPM/TPM) y backoff exponencial para evitar saturar el LLM.

from __future__ import annotations

import random
import threading
import time
from collections import deque
from collections.abc import Callable

# Códigos HTTP que representan saturación o caída momentánea y admiten reintento.
CODIGOS_TRANSITORIOS = ("HTTP 429", "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504")


def es_error_transitorio(mensaje_error: str) -> bool:
    # Determina si un fallo de webhook amerita reintento acotado.
    # Reintentamos si es un error HTTP temporal (429/5xx) o corte de red/timeout.
    if any(codigo_http in mensaje_error for codigo_http in CODIGOS_TRANSITORIOS):
        return True
    return mensaje_error.startswith("No se pudo leer la respuesta del Webhook:")


def calcular_backoff(
    backoff_base: float,
    intento: int,
    es_rate_limit: bool = False,
    jitter: float | None = None,
) -> float:
    # Calcula espera exponencial con jitter; duplica la base si hubo HTTP 429.
    # Si el error fue 429 (rate limit), aplicamos el doble de espera inicial.
    multiplicador = 2.0 if es_rate_limit else 1.0
    # Sumamos un pequeño ruido aleatorio para que los hilos no reintenten todos juntos.
    variacion_aleatoria = random.uniform(0.0, 0.5) if jitter is None else jitter
    return (backoff_base * multiplicador * (2**intento)) + variacion_aleatoria


class ControladorTasa:
    # Limitador thread-safe por ventana deslizante de RPM, TPM y cooldown compartido.

    def __init__(
        self,
        max_rpm: int,
        max_tpm: int,
        ventana_segundos: float = 60.0,
        reloj: Callable[[], float] = time.monotonic,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        self.max_rpm = max_rpm
        self.max_tpm = max_tpm
        self.ventana_segundos = ventana_segundos
        # Funciones inyectables de reloj y espera (facilitan pruebas sin dormir tiempo real).
        self._reloj = reloj
        self._esperar = esperar
        # Lock para sincronizar todos los hilos del pool al consultar o actualizar la ventana.
        self._lock = threading.Lock()
        # Colas con las marcas de tiempo de las solicitudes y tokens usados en los últimos 60s.
        self._solicitudes: deque[float] = deque()
        self._tokens: deque[tuple[float, int]] = deque()
        self._tokens_en_ventana = 0
        # Marca de tiempo hasta la cual todos los hilos deben frenar tras un 429/503.
        self._cooldown_hasta = 0.0

    def notificar_saturacion(self, segundos: float) -> None:
        # Extiende un cooldown global para que todo el pool frene ante 429/503.
        if segundos <= 0:
            return
        with self._lock:
            nuevo_fin_pausa = self._reloj() + segundos
            # Solo extendemos la pausa global si supera a la ya vigente.
            if nuevo_fin_pausa > self._cooldown_hasta:
                self._cooldown_hasta = nuevo_fin_pausa

    def _limpiar_expirados(self, tiempo_actual: float) -> None:
        # Descartamos de la ventana los registros más viejos que ventana_segundos (60s).
        tiempo_limite_ventana = tiempo_actual - self.ventana_segundos
        while self._solicitudes and self._solicitudes[0] <= tiempo_limite_ventana:
            self._solicitudes.popleft()
        while self._tokens and self._tokens[0][0] <= tiempo_limite_ventana:
            _, tokens_vencidos = self._tokens.popleft()
            self._tokens_en_ventana -= tokens_vencidos

    def adquirir(self, tokens_estimados: int) -> None:
        # Bloquea solo el tiempo necesario hasta tener cupo RPM/TPM y sin cooldown.
        tokens_solicitados = max(1, tokens_estimados)
        while True:
            segundos_de_espera = 0.0
            with self._lock:
                tiempo_actual = self._reloj()
                # 1. Si hay una pausa global activa por saturación previa, esperamos a que termine.
                if tiempo_actual < self._cooldown_hasta:
                    segundos_de_espera = self._cooldown_hasta - tiempo_actual
                else:
                    # 2. Limpiamos eventos viejos fuera de la ventana de 60 segundos.
                    self._limpiar_expirados(tiempo_actual)

                    # 3. Verificamos si sumar esta solicitud supera el máximo de RPM o TPM.
                    excede_rpm = self.max_rpm > 0 and len(self._solicitudes) >= self.max_rpm
                    excede_tpm = (
                        self.max_tpm > 0
                        and len(self._tokens) > 0
                        and (self._tokens_en_ventana + tokens_solicitados) > self.max_tpm
                    )

                    # Si hay cupo disponible, registramos la solicitud y dejamos pasar al hilo.
                    if not excede_rpm and not excede_tpm:
                        self._solicitudes.append(tiempo_actual)
                        self._tokens.append((tiempo_actual, tokens_solicitados))
                        self._tokens_en_ventana += tokens_solicitados
                        return

                    # 4. Si no hay cupo, calculamos cuánto falta para que expire el evento más viejo.
                    segundos_espera_rpm = (
                        (self._solicitudes[0] + self.ventana_segundos - tiempo_actual)
                        if excede_rpm
                        else 0.0
                    )
                    segundos_espera_tpm = (
                        (self._tokens[0][0] + self.ventana_segundos - tiempo_actual)
                        if excede_tpm
                        else 0.0
                    )
                    segundos_de_espera = max(
                        0.01, max(segundos_espera_rpm, segundos_espera_tpm) + 0.02
                    )

            # Dormimos fuera del lock para no bloquear a otros hilos que quieran consultar o notificar.
            self._esperar(segundos_de_espera)
