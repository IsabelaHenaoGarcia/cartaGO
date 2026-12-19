"""Estado reciente y seguro de las llamadas a Gemini para health checks."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Any

_LOCK = threading.Lock()
_ULTIMA_LLAMADA: dict[str, Any] | None = None
_ULTIMA_EPOCH: float | None = None
_RECIENTE_SEGUNDOS = 15 * 60


def registrar_estado_gemini(
    estado: str,
    *,
    modelo_usado: str | None = None,
    motivo: str | None = None,
) -> None:
    """Registra `respondio` o `fallback`, sin guardar credenciales ni detalles privados."""
    global _ULTIMA_LLAMADA, _ULTIMA_EPOCH
    ahora = time.time()
    with _LOCK:
        _ULTIMA_EPOCH = ahora
        _ULTIMA_LLAMADA = {
            "estado": estado,
            "modelo_usado": modelo_usado,
            "motivo": motivo,
            "fecha": datetime.fromtimestamp(ahora, timezone.utc).isoformat(),
        }


def motivo_fallback_gemini(error: BaseException) -> str:
    """Reduce errores del proveedor a etiquetas cortas para salud y logs."""
    texto = str(error).casefold()
    status = getattr(error, "status_code", None) or getattr(error, "code", None)
    if status == 404 or "404" in texto or "not_found" in texto or "not found" in texto:
        return "modelo no disponible"
    if status == 429 or "429" in texto or "quota" in texto or "rate limit" in texto:
        return "cuota"
    if status in (401, 403) or "unauthorized" in texto or "permission denied" in texto:
        return "credenciales"
    return "servicio no disponible"


def obtener_estado_gemini() -> dict[str, Any] | None:
    """Entrega solo el resultado reciente; estados viejos se consideran desconocidos."""
    with _LOCK:
        if _ULTIMA_LLAMADA is None or _ULTIMA_EPOCH is None:
            return None
        if time.time() - _ULTIMA_EPOCH > _RECIENTE_SEGUNDOS:
            return None
        return {**_ULTIMA_LLAMADA, "reciente": True}


def limpiar_estado_gemini() -> None:
    """Limpia el estado en memoria para pruebas aisladas."""
    global _ULTIMA_LLAMADA, _ULTIMA_EPOCH
    with _LOCK:
        _ULTIMA_LLAMADA = None
        _ULTIMA_EPOCH = None
