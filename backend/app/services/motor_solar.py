"""Posición solar diaria y horaria para Cartago, calculada con pvlib."""

from __future__ import annotations

import logging
import threading
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import pvlib

from app import config

logger = logging.getLogger(__name__)
ZONA_HORARIA = ZoneInfo("America/Bogota")

_LOCK = threading.RLock()
_cache_diario: dict[str, dict[str, Any]] = {}
_MAX_DIAS_CACHE = 32


def _normalizar_instante(instante: datetime | str) -> datetime:
    if isinstance(instante, str):
        try:
            valor = datetime.fromisoformat(instante.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("La fecha y hora debe usar un formato ISO 8601 válido.") from exc
    elif isinstance(instante, datetime):
        valor = instante
    else:
        raise TypeError("El instante debe ser datetime o texto ISO 8601.")

    if valor.tzinfo is None:
        return valor.replace(tzinfo=ZONA_HORARIA)
    return valor.astimezone(ZONA_HORARIA)


def _a_iso(valor: Any) -> str | None:
    if valor is None or pd.isna(valor):
        return None
    if isinstance(valor, pd.Timestamp):
        return valor.isoformat()
    if isinstance(valor, datetime):
        return valor.isoformat()
    return str(valor)


def _datos_diarios(fecha: date) -> dict[str, Any]:
    clave = fecha.isoformat()
    with _LOCK:
        cache = _cache_diario.get(clave)
        if cache is not None:
            return cache

    lat, lon = getattr(config, "CARTAGO_CENTRO", (4.7464, -75.9117))
    inicio = pd.Timestamp(fecha.isoformat(), tz=ZONA_HORARIA.key)
    momentos = pd.date_range(start=inicio, periods=288, freq="5min")
    posiciones_dia = pvlib.solarposition.get_solarposition(momentos, latitude=lat, longitude=lon)
    elevaciones = posiciones_dia["apparent_elevation"]
    maximo = elevaciones.idxmax()

    eventos = pvlib.solarposition.sun_rise_set_transit_spa(
        pd.DatetimeIndex([inicio]), latitude=lat, longitude=lon
    ).iloc[0]
    resultado = {
        "amanecer": _a_iso(eventos.get("sunrise")),
        "atardecer": _a_iso(eventos.get("sunset")),
        "mediodia_solar": _a_iso(eventos.get("transit")),
        "hora_maxima_exposicion": _a_iso(maximo),
        "elevacion_maxima_grados": round(float(elevaciones.loc[maximo]), 3),
    }

    with _LOCK:
        _cache_diario[clave] = resultado
        if len(_cache_diario) > _MAX_DIAS_CACHE:
            primer_dia = next(iter(_cache_diario))
            _cache_diario.pop(primer_dia, None)
    return resultado


def limpiar_cache_solar() -> None:
    """Vacía las efemérides diarias memorizadas."""
    with _LOCK:
        _cache_diario.clear()


def calcular_posicion_solar(instante: datetime | str) -> dict[str, Any]:
    """Calcula elevación/azimut y eventos solares locales para un instante.

    El azimut solar sigue la convención de pvlib: grados desde el norte en
    sentido horario. La dirección de sombra queda 180 grados opuesta y no se
    entrega cuando el Sol está bajo el horizonte.
    """
    local = _normalizar_instante(instante)
    lat, lon = getattr(config, "CARTAGO_CENTRO", (4.7464, -75.9117))
    posicion = pvlib.solarposition.get_solarposition(
        pd.DatetimeIndex([pd.Timestamp(local)]), latitude=lat, longitude=lon
    ).iloc[0]
    elevacion = float(posicion["apparent_elevation"])
    azimut = float(posicion["azimuth"])
    de_dia = elevacion > 0.0
    diario = _datos_diarios(local.date())

    return {
        "fecha_local": local.date().isoformat(),
        "hora_local": local.isoformat(),
        "lat": float(lat),
        "lon": float(lon),
        "elevacion_deg": round(elevacion, 3),
        "azimut_deg": round(azimut % 360.0, 3),
        "elevacion_grados": round(elevacion, 3),
        "azimut_grados": round(azimut % 360.0, 3),
        "azimut_sombra_grados": round((azimut + 180.0) % 360.0, 3) if de_dia else None,
        "es_de_noche": not de_dia,
        "amanecer": diario["amanecer"],
        "atardecer": diario["atardecer"],
        "mediodia_solar": diario["mediodia_solar"],
        "hora_maxima_exposicion": diario["hora_maxima_exposicion"],
        "elevacion_maxima_grados": diario["elevacion_maxima_grados"],
        "fuente": "pvlib",
        "es_demo": False,
    }
