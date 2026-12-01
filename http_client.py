"""Única ayuda Python proporcionada: transporte HTTP hacia el Webhook local."""

import json
from http.client import HTTPException
from urllib import error, request


class WebhookError(Exception):
    """Fallo técnico del Webhook o respuesta que no contiene un objeto JSON."""


def call_n8n(webhook_url: str, payload: dict, timeout: int = 90) -> dict:
    """Envía una consulta y devuelve un diccionario.

    La espera predeterminada supera el límite de ejecución de n8n (60 s).
    No clasifica, procesa archivos, valida estados ni realiza reintentos.
    El programa del equipo debe decidir cómo registrar y reintentar errores.
    """
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        status = exc.code
        exc.close()
        raise WebhookError(f"El Webhook devolvió HTTP {status}") from exc
    except (error.URLError, OSError, UnicodeError, HTTPException) as exc:
        raise WebhookError(f"No se pudo leer la respuesta del Webhook: {exc}") from exc

    try:
        result = json.loads(body)
    except json.JSONDecodeError as exc:
        raise WebhookError("El Webhook devolvió JSON inválido") from exc
    if not isinstance(result, dict):
        raise WebhookError("La respuesta del Webhook debe ser un objeto JSON")
    return result
