"""Índice de Comodidad Urbana determinista, con factores y desglose visibles."""

from __future__ import annotations

import math
from typing import Any

from app.config import (
    CORE_COMFORT_CATEGORIES,
    CORE_COMFORT_WEIGHTS,
    SHADOW_DIFFUSE_RADIATION_FACTOR,
    SHADOW_DIRECT_RADIATION_FACTOR,
    SHADOW_UV_FACTOR,
)
from app import config as app_config


def _valor(clima: dict[str, Any], clave: str, defecto: float) -> float:
    valor = clima.get(clave, defecto)
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return defecto
    return numero if math.isfinite(numero) else defecto


def _limitar(valor: float, minimo: float = 0.0, maximo: float = 100.0) -> float:
    return max(minimo, min(maximo, valor))


def _puntajes(clima: dict[str, Any], en_sombra: bool) -> dict[str, Any]:
    temperatura = _valor(clima, "temperature_2m", 23.0)
    aparente = _valor(clima, "apparent_temperature", temperatura)
    humedad = _limitar(_valor(clima, "relative_humidity_2m", 72.0))
    viento = max(0.0, _valor(clima, "wind_speed_10m", 1.5))
    directa = max(0.0, _valor(clima, "direct_radiation", 0.0))
    difusa = max(0.0, _valor(clima, "diffuse_radiation", 0.0))
    global_horizontal = max(0.0, _valor(clima, "shortwave_radiation", directa + difusa))
    uv = max(0.0, _valor(clima, "uv_index", 0.0))
    lluvia = max(0.0, _valor(clima, "precipitation", 0.0))
    nubosidad = _limitar(_valor(clima, "cloud_cover", 55.0))
    es_de_noche = not bool(int(_valor(clima, "is_day", 1)))

    directa_efectiva = directa
    difusa_efectiva = difusa
    uv_efectiva = uv
    if es_de_noche:
        directa_efectiva = difusa_efectiva = uv_efectiva = 0.0
    elif en_sombra:
        directa_efectiva *= SHADOW_DIRECT_RADIATION_FACTOR
        difusa_efectiva *= SHADOW_DIFFUSE_RADIATION_FACTOR
        uv_efectiva *= SHADOW_UV_FACTOR

    radiacion_total = directa + difusa
    if radiacion_total <= 0.0:
        radiacion_total = global_horizontal
    radiacion_efectiva = directa_efectiva + difusa_efectiva
    if directa + difusa <= 0.0 and not es_de_noche:
        radiacion_efectiva = global_horizontal * (
            SHADOW_DIFFUSE_RADIATION_FACTOR if en_sombra else 1.0
        )

    puntaje_termico = _limitar(100.0 - max(0.0, aparente - 21.0) * 4.5)
    puntaje_radiacion = 100.0 if es_de_noche else _limitar(100.0 - radiacion_efectiva / 9.0)
    puntaje_uv = 100.0 if es_de_noche else _limitar(100.0 - uv_efectiva * 7.5)
    penalidad_humedad = max(0.0, humedad - 55.0) * 1.15 + max(0.0, 30.0 - humedad) * 0.35
    puntaje_humedad = _limitar(100.0 - penalidad_humedad - min(30.0, lluvia * 2.0))
    puntaje_viento = _limitar(100.0 - max(0.0, viento - 4.0) * 4.0 - max(0.0, 1.0 - viento) * 5.0)

    subindices = {
        "estres_termico": round(puntaje_termico, 1),
        "carga_radiacion": round(puntaje_radiacion, 1),
        "carga_uv": round(puntaje_uv, 1),
        "humedad": round(puntaje_humedad, 1),
        "viento": round(puntaje_viento, 1),
    }
    indice = sum(subindices[nombre] * CORE_COMFORT_WEIGHTS[nombre] for nombre in subindices)
    return {
        "indice": round(_limitar(indice), 1),
        "subindices": subindices,
        "uv_efectiva": round(uv_efectiva, 2),
        "radiacion_efectiva_w_m2": round(radiacion_efectiva, 1),
        "radiacion_sin_sombra_w_m2": round(radiacion_total, 1),
        "es_de_noche": es_de_noche,
        "nubosidad_pct": round(nubosidad, 1),
        "temperatura_aparente_c": round(aparente, 1),
    }


def calcular_indice_comodidad(
    clima: dict[str, Any],
    en_sombra: bool = False,
    *,
    calor_suelo_norm: float | None = None,
    cobertura_arbolada_norm: float | None = None,
    calor_suelo_c: float | None = None,
    cobertura_arbolada_pct: float | None = None,
    factor_solar: float = 1.0,
) -> dict[str, Any]:
    """Calcula el índice (0–100), factores y beneficio hipotético de la sombra.

    Las variables numéricas las calcula Python. A igual clima, una sombra solo
    reduce radiación directa/UV y conserva parcialmente la difusa; no empeora
    el índice. De noche se ignoran radiación y UV.
    """
    al_sol = _puntajes(clima, en_sombra=False)
    actual = _puntajes(clima, en_sombra=en_sombra)
    indice = actual["indice"]
    datos_superficie = calor_suelo_norm is not None or cobertura_arbolada_norm is not None
    try:
        factor_solar = float(factor_solar)
    except (TypeError, ValueError):
        factor_solar = 0.0
    factor_solar = max(0.0, min(1.0, factor_solar))
    if datos_superficie:
        # La LST es un patrón espacial de temperatura superficial de Landsat,
        # no una temperatura del aire. La radiación solar escala su influencia
        # desde cero de noche hasta el máximo diurno.
        pesos = getattr(app_config, "CORE_BIOMAP_STRESS_WEIGHTS", {})
        peso_superficie = max(0.0, min(1.0, float(pesos.get("superficie", 0.35)))) * factor_solar
        peso_arbolado = max(0.0, min(1.0, float(pesos.get("arbolado", 0.15)))) * factor_solar
        if calor_suelo_norm is None:
            peso_superficie = 0.0
        if cobertura_arbolada_norm is None:
            peso_arbolado = 0.0
        peso_aire = max(0.0, 1.0 - peso_superficie - peso_arbolado)
        suma_pesos = peso_aire + peso_superficie + peso_arbolado
        if suma_pesos <= 0:
            peso_aire, suma_pesos = 1.0, 1.0
        estres_aire = 100.0 - float(actual["subindices"]["estres_termico"])
        estres_superficie = max(0.0, min(1.0, float(calor_suelo_norm or 0.0))) * factor_solar * 100.0
        alivio_arbolado = max(0.0, min(1.0, float(cobertura_arbolada_norm or 0.0))) * factor_solar * 100.0
        estres_combinado = max(
            0.0,
            min(100.0, (peso_aire * estres_aire + peso_superficie * estres_superficie - peso_arbolado * alivio_arbolado) / suma_pesos),
        )
        subindices = dict(actual["subindices"])
        subindices["estres_termico"] = round(100.0 - estres_combinado, 1)
        indice = sum(subindices[nombre] * CORE_COMFORT_WEIGHTS[nombre] for nombre in subindices)
        indice = round(_limitar(indice), 1)
        actual = {**actual, "subindices": subindices}
    categoria, color = "Peligroso", "#C83E4D"
    for umbral, nombre, color_categoria in CORE_COMFORT_CATEGORIES:
        if indice >= umbral:
            categoria, color = nombre, color_categoria
            break

    ganancia_indice = max(0.0, round(actual["indice"] - al_sol["indice"], 1))
    uv_reducida = max(0.0, round(al_sol["uv_efectiva"] - actual["uv_efectiva"], 2))
    resultado = {
        "indice": indice,
        "categoria": categoria,
        "color": color,
        "desglose": {
            "subindices": actual["subindices"],
            "pesos": dict(CORE_COMFORT_WEIGHTS),
            "temperatura_aparente_c": actual["temperatura_aparente_c"],
            "radiacion_efectiva_w_m2": actual["radiacion_efectiva_w_m2"],
            "radiacion_sin_sombra_w_m2": actual["radiacion_sin_sombra_w_m2"],
            "uv_efectiva": actual["uv_efectiva"],
            "nubosidad_pct": actual["nubosidad_pct"],
            "es_de_noche": actual["es_de_noche"],
        },
        "en_sombra": bool(en_sombra),
        "es_de_noche": actual["es_de_noche"],
        "uv_efectiva": actual["uv_efectiva"],
        "calor_ahorrado": {
            "diferencia_indice": ganancia_indice,
            "uv_efectiva_reducida": uv_reducida,
            "radiacion_efectiva_reducida_w_m2": max(
                0.0,
                round(al_sol["radiacion_efectiva_w_m2"] - actual["radiacion_efectiva_w_m2"], 1),
            ),
        },
    }
    if datos_superficie:
        resultado.update({
            "calor_suelo_c": round(float(calor_suelo_c), 2) if calor_suelo_c is not None else None,
            "calor_suelo_norm": round(float(calor_suelo_norm), 4) if calor_suelo_norm is not None else None,
            "calor_superficial_es_estimacion_satelital": True,
            "temperatura_superficial_nota": "LST satelital Landsat de un paso matutino típico (~10:19); no es temperatura del aire ni medición a la hora consultada.",
            "cobertura_arbolada_pct": round(float(cobertura_arbolada_pct), 2) if cobertura_arbolada_pct is not None else None,
            "cobertura_arbolada_norm": round(float(cobertura_arbolada_norm), 4) if cobertura_arbolada_norm is not None else None,
            "factor_solar_superficial": round(factor_solar, 4),
        })
    return resultado
