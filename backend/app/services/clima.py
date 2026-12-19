"""Consulta y normalización del clima horario de Cartago.

La fuente primaria es Open-Meteo. Un caché local de quince minutos limita las
peticiones y una climatología determinista mantiene disponibles los endpoints
si la red falla o la hora consultada queda fuera del pronóstico.
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app import config

logger = logging.getLogger(__name__)

ZONA_HORARIA = ZoneInfo("America/Bogota")
VARIABLES_HORARIAS: tuple[str, ...] = (
    "temperature_2m",
    "apparent_temperature",
    "relative_humidity_2m",
    "shortwave_radiation",
    "direct_radiation",
    "diffuse_radiation",
    "direct_normal_irradiance",
    "uv_index",
    "cloud_cover",
    "wind_speed_10m",
    "precipitation",
    "is_day",
)

_LOCK = threading.RLock()
_cache_memoria: tuple[float, dict[str, Any]] | None = None
_CACHE_PATH = Path(getattr(config, "OPEN_METEO_CACHE_DIR", Path("data/cache/clima"))) / "open_meteo_cartago.json"


def _ttl_segundos() -> int:
    return int(getattr(config, "OPEN_METEO_CACHE_TTL_SECONDS", 900))


def _normalizar_instante(instante: datetime | str | None) -> datetime:
    """Interpreta valores naive como hora de Cartago y devuelve hora local."""
    if instante is None:
        valor = datetime.now(ZONA_HORARIA)
    elif isinstance(instante, str):
        try:
            valor = datetime.fromisoformat(instante.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("La hora debe ser una fecha ISO 8601 válida.") from exc
    elif isinstance(instante, datetime):
        valor = instante
    else:
        raise TypeError("La hora debe ser datetime, texto ISO 8601 o None.")

    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=ZONA_HORARIA)
    else:
        valor = valor.astimezone(ZONA_HORARIA)
    return valor.replace(minute=0, second=0, microsecond=0)


def _parametros_open_meteo() -> dict[str, str]:
    lat, lon = getattr(config, "CARTAGO_CENTRO", (4.7464, -75.9117))
    variables = ",".join(VARIABLES_HORARIAS)
    dias = max(1, min(16, int(getattr(config, "OPEN_METEO_FORECAST_DAYS", 7))))
    return {
        "latitude": str(lat),
        "longitude": str(lon),
        "hourly": variables,
        "timezone": "America/Bogota",
        "wind_speed_unit": "ms",
        "forecast_days": str(dias),
        "past_days": "1",
    }


def _consultar_open_meteo(params: dict[str, str]) -> dict[str, Any]:
    """Obtiene el pronóstico bruto con timeout y reintentos acotados."""
    url = getattr(config, "OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")
    timeout = float(getattr(config, "OPEN_METEO_TIMEOUT_SECONDS", 8.0))
    reintentos = max(0, int(getattr(config, "OPEN_METEO_RETRIES", 2)))
    ultimo_error: Exception | None = None

    for intento in range(reintentos + 1):
        try:
            response = httpx.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            resultado = response.json()
            if not isinstance(resultado, dict):
                raise ValueError("Open-Meteo devolvió una respuesta con formato inesperado.")
            return resultado
        except (httpx.HTTPError, ValueError) as exc:
            ultimo_error = exc
            if intento < reintentos:
                espera = min(2 ** intento, 4)
                logger.warning(
                    "Error consultando Open-Meteo (intento %s/%s): %s; reintento en %ss",
                    intento + 1,
                    reintentos + 1,
                    exc,
                    espera,
                )
                time.sleep(espera)

    raise RuntimeError("No fue posible consultar el clima de Open-Meteo.") from ultimo_error


def _leer_cache() -> tuple[dict[str, Any] | None, bool]:
    """Devuelve el pronóstico en memoria o disco si aún está vigente."""
    global _cache_memoria
    ahora = time.time()
    ttl = _ttl_segundos()
    with _LOCK:
        if _cache_memoria is not None:
            guardado_en, payload = _cache_memoria
            if ahora - guardado_en < ttl:
                return payload, True
            _cache_memoria = None

        try:
            datos = json.loads(_CACHE_PATH.read_text(encoding="utf-8"))
            guardado_en = float(datos["guardado_en"])
            payload = datos["payload"]
            if ahora - guardado_en < ttl and isinstance(payload, dict):
                _cache_memoria = (guardado_en, payload)
                return payload, True
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
            pass
    return None, False


def _guardar_cache(payload: dict[str, Any]) -> None:
    global _cache_memoria
    guardado_en = time.time()
    with _LOCK:
        _cache_memoria = (guardado_en, payload)
        try:
            _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            temporal = _CACHE_PATH.with_suffix(".tmp")
            temporal.write_text(
                json.dumps({"guardado_en": guardado_en, "payload": payload}, ensure_ascii=False),
                encoding="utf-8",
            )
            temporal.replace(_CACHE_PATH)
        except OSError as exc:
            logger.warning("No se pudo guardar el caché de clima en disco: %s", exc)


def limpiar_cache_clima() -> None:
    """Limpia caché de memoria y disco; útil en pruebas o refrescos manuales."""
    global _cache_memoria
    with _LOCK:
        _cache_memoria = None
        try:
            _CACHE_PATH.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("No se pudo borrar el caché de clima: %s", exc)


def _obtener_pronostico() -> tuple[dict[str, Any], bool]:
    payload, cache_hit = _leer_cache()
    if payload is not None:
        return payload, cache_hit
    payload = _consultar_open_meteo(_parametros_open_meteo())
    _guardar_cache(payload)
    return payload, False


def _indice_hora(horas: list[Any], objetivo: str) -> int | None:
    try:
        return horas.index(objetivo)
    except ValueError:
        return None


def _clima_estimado(instante: datetime, motivo: str, *, cache_hit: bool = False) -> dict[str, Any]:
    """Climatología horaria simple de Cartago, marcada como estimación."""
    respaldo = getattr(config, "OPEN_METEO_FALLBACK", {})
    hora_decimal = instante.hour + instante.minute / 60
    fase = 2 * math.pi * (hora_decimal - 8) / 24
    temperatura = float(respaldo.get("temperature_2m", 23.0)) + 3.0 * math.sin(fase)
    aparente_base = float(respaldo.get("apparent_temperature", temperatura))
    humedad = max(48.0, min(91.0, float(respaldo.get("relative_humidity_2m", 72.0)) - 12.0 * math.sin(fase)))
    viento = float(respaldo.get("wind_speed_10m", 1.5)) + 0.4 * max(0.0, math.sin(fase))
    elevacion_proxy = max(0.0, math.sin(math.pi * (hora_decimal - 6) / 12))
    de_dia = 6 <= hora_decimal < 18
    radiacion_corta = round(float(respaldo.get("shortwave_radiation", 480.0)) * elevacion_proxy, 1) if de_dia else 0.0
    radiacion_directa = round(float(respaldo.get("direct_radiation", 230.0)) * elevacion_proxy, 1) if de_dia else 0.0
    radiacion_difusa = round(float(respaldo.get("diffuse_radiation", 250.0)) * elevacion_proxy, 1) if de_dia else 0.0
    dni = round(float(respaldo.get("direct_normal_irradiance", 430.0)) * elevacion_proxy, 1) if de_dia else 0.0
    uv = round(float(respaldo.get("uv_index", 7.0)) * elevacion_proxy, 1) if de_dia else 0.0
    aparente = aparente_base + (humedad - float(respaldo.get("relative_humidity_2m", 72.0))) * 0.018 + (temperatura - float(respaldo.get("temperature_2m", 23.0))) - viento * 0.1

    return {
        "hora_local": instante.isoformat(),
        "temperature_2m": round(temperatura, 1),
        "apparent_temperature": round(aparente, 1),
        "relative_humidity_2m": round(humedad),
        "shortwave_radiation": radiacion_corta,
        "direct_radiation": radiacion_directa,
        "diffuse_radiation": radiacion_difusa,
        "direct_normal_irradiance": dni,
        "uv_index": uv,
        "cloud_cover": respaldo.get("cloud_cover", 55.0),
        "wind_speed_10m": round(viento, 1),
        "precipitation": respaldo.get("precipitation", 0.0),
        "is_day": bool(respaldo.get("is_day", 1)) if de_dia else False,
        "fuente": "estimado",
        "es_demo": True,
        "cache_hit": cache_hit,
        "mensaje": motivo,
    }


def obtener_clima(instante: datetime | str | None = None) -> dict[str, Any]:
    """Devuelve el clima horario de Cartago, con caché y fallback determinista.

    Las horas sin zona se interpretan en ``America/Bogota``. Los minutos se
    ajustan a la hora de inicio correspondiente porque Open-Meteo entrega datos
    horarios. Si la hora no aparece en el pronóstico disponible, se devuelve
    una estimación explícita en vez de extrapolar valores observados.
    """
    hora = _normalizar_instante(instante)
    try:
        payload, cache_hit = _obtener_pronostico()
    except Exception as exc:
        logger.warning("Se usará clima estimado porque falló Open-Meteo: %s", exc)
        return _clima_estimado(hora, "Clima estimado: Open-Meteo no está disponible.")

    hourly = payload.get("hourly")
    horas = hourly.get("time") if isinstance(hourly, dict) else None
    if not isinstance(horas, list):
        logger.warning("Open-Meteo no incluyó la serie horaria esperada")
        return _clima_estimado(hora, "Clima estimado: respuesta horaria incompleta.", cache_hit=cache_hit)

    indice = _indice_hora(horas, hora.strftime("%Y-%m-%dT%H:00"))
    if indice is None:
        return _clima_estimado(
            hora,
            "Clima estimado: la hora queda fuera del pronóstico disponible.",
            cache_hit=cache_hit,
        )

    resultado: dict[str, Any] = {"hora_local": hora.isoformat()}
    incompleto = False
    for variable in VARIABLES_HORARIAS:
        valores = hourly.get(variable)
        valor = valores[indice] if isinstance(valores, list) and indice < len(valores) else None
        if valor is None:
            incompleto = True
        resultado[variable] = bool(valor) if variable == "is_day" and valor is not None else valor

    if incompleto:
        respaldo = _clima_estimado(hora, "Algunas variables del pronóstico fueron estimadas.", cache_hit=cache_hit)
        for variable in VARIABLES_HORARIAS:
            if resultado.get(variable) is None:
                resultado[variable] = respaldo[variable]

    resultado.update(
        {
            "fuente": "open_meteo",
            "es_demo": incompleto,
            "cache_hit": cache_hit,
        }
    )
    if incompleto:
        resultado["fuente"] = "mixto"
        resultado["mensaje"] = "Algunas variables se completaron con valores estimados."
    return resultado
