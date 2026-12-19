"""Helpers puros para resumir rutas con reportes y paradas."""

from __future__ import annotations

import math
from typing import Any


def limpiar_nombre(valor: Any, tipo_por_defecto: str | None = None) -> str | None:
    """Normaliza nombres y sustituye valores ausentes o NaN por un tipo útil."""
    if valor is None:
        return tipo_por_defecto
    try:
        if isinstance(valor, float) and math.isnan(valor):
            return tipo_por_defecto
    except (TypeError, ValueError):
        pass
    texto = " ".join(str(valor).split())
    if not texto or texto.casefold() == "nan":
        return tipo_por_defecto
    return texto


def plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def contar_por_nivel(hitos: list[dict[str, Any]]) -> dict[str, int]:
    niveles = {nivel: 0 for nivel in ("critico", "alto", "medio", "bajo")}
    for hito in hitos:
        if hito.get("tipo") != "reporte":
            continue
        nivel = str(hito.get("nivel") or "").casefold()
        if nivel in niveles:
            niveles[nivel] += 1
    return {**niveles, "total": sum(niveles.values())}


def construir_hitos(
    ruta_metros_total: float,
    reportes: list[dict[str, Any]],
    paradas: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    total = float(ruta_metros_total or 0)
    salida: list[dict[str, Any]] = []
    paradas_cercanas = sorted(paradas, key=lambda item: float(item.get("metros_desde_inicio") or 0))[:2]
    grupos = [("reporte", reportes, None), ("parada", paradas_cercanas, "Parque")]
    for tipo, elementos, nombre_defecto in grupos:
        for elemento in elementos:
            nombre = limpiar_nombre(elemento.get("nombre"), nombre_defecto)
            calle = limpiar_nombre(elemento.get("calle"), "Calle sin nombre")
            categoria = limpiar_nombre(elemento.get("categoria"), "Zona verde" if tipo == "parada" else None)
            if nombre is None and categoria is None:
                continue
            metros = float(elemento.get("metros_desde_inicio") or 0)
            hito = {
                "fraccion": min(1.0, max(0.0, metros / total)) if total > 0 else 0.0,
                "metros_desde_inicio": metros,
                "tipo": tipo,
                "categoria": categoria,
                "nivel": limpiar_nombre(elemento.get("nivel")),
                "calle": calle,
                "nombre": nombre or categoria,
                "id": elemento.get("id"),
                "lat": elemento.get("lat"),
                "lon": elemento.get("lon"),
                "es_demo": bool(elemento.get("es_demo", False)),
            }
            salida.append(hito)
    return sorted(salida, key=lambda hito: hito["metros_desde_inicio"])


def titular(conteo: dict[str, int], evitados: int) -> str:
    if evitados > 0:
        return f"Esta ruta evita {plural(evitados, 'problema', 'problemas')}"
    total = int(conteo.get("total", 0) or 0)
    if total > 0:
        return f"Hay {plural(total, 'alerta', 'alertas')} en tu camino"
    return "Camino despejado"


def comparar_rutas(ruta_a: dict[str, Any], ruta_b: dict[str, Any]) -> dict[str, Any]:
    conteo_a = ruta_a.get("conteo") or {}
    conteo_b = ruta_b.get("conteo") or {}
    orden = ("critico", "alto", "medio")
    problemas_a = sum(int(conteo_a.get(nivel, 0) or 0) for nivel in orden)
    problemas_b = sum(int(conteo_b.get(nivel, 0) or 0) for nivel in orden)
    resultado = {
        "minutos_extra": float(ruta_a.get("minutos", 0) or 0) - float(ruta_b.get("minutos", 0) or 0),
        "metros_extra": float(ruta_a.get("metros", 0) or 0) - float(ruta_b.get("metros", 0) or 0),
        "problemas_evitados": max(0, problemas_b - problemas_a),
    }
    if resultado["problemas_evitados"] == 0:
        resultado["mensaje"] = "Es la mejor opción: no hay una ruta con menos problemas"
    return resultado


def peso_penalizacion(nivel: str, categoria: str, modo: str) -> float:
    from app import config

    pesos = config.PENALIZACION_REPORTES
    nivel = {"critica": "critico", "alta": "alto", "media": "medio", "baja": "bajo"}.get(str(nivel).casefold(), str(nivel).casefold())
    return float(pesos["nivel"].get(str(nivel).casefold(), 0.0)) * float(
        pesos["categoria"].get(str(categoria).casefold(), 0.0)
    ) * float(pesos["modo"].get(str(modo).casefold(), 1.0))


def costo_arista(
    longitud: float,
    penalizaciones: list[dict[str, Any]] | list[float],
    calor_norm: float = 0,
    es_noche: bool = False,
    oscuridad: float = 0,
    modo: str = "peaton",
) -> float:
    from app import config

    reportes = sum(
        float(item) if isinstance(item, (int, float)) else peso_penalizacion(
            item.get("nivel", "bajo"), item.get("categoria", ""), modo
        )
        for item in penalizaciones
        if not (isinstance(item, dict) and item.get("estado") == "resuelto")
    )
    termico = 0.0 if es_noche else float(config.PESO_CALOR_RUTA) * max(0.0, float(calor_norm))
    luz = float(config.PESO_OSCURIDAD_RUTA) * max(0.0, float(oscuridad)) if es_noche else 0.0
    return float(longitud) * (1.0 + reportes + termico + luz)


def dos_rutas(grafo, origen, destino, penal_por_arista, tope_desvio=None):
    import networkx as nx
    from app import config

    tope = float(config.TOPE_DESVIO if tope_desvio is None else tope_desvio)
    rapida_nodos = nx.shortest_path(grafo, origen, destino, weight="longitud")

    def distancia(nodos):
        return sum(float(grafo[a][b].get("longitud", 1.0)) for a, b in zip(nodos, nodos[1:]))

    metros_rapida = distancia(rapida_nodos)
    escala = 1.0
    despejada_nodos = rapida_nodos
    while escala > 1 / 128:
        def peso(a, b, attrs):
            key = (a, b)
            penalties = penal_por_arista.get(key, [])
            adjusted = [float(x) * escala if isinstance(x, (int, float)) else {**x, "nivel": _nivel_ajustado(x.get("nivel"), escala)} for x in penalties]
            return costo_arista(attrs.get("longitud", 1.0), adjusted, attrs.get("calor_norm", 0), attrs.get("es_noche", False), attrs.get("oscuridad", 0), attrs.get("modo", "peaton"))

        candidato = nx.shortest_path(grafo, origen, destino, weight=peso)
        if distancia(candidato) <= metros_rapida * (1 + tope):
            despejada_nodos = candidato
            break
        escala /= 2
    metros_despejada = distancia(despejada_nodos)
    misma = despejada_nodos == rapida_nodos or sum(len(penal_por_arista.get((a, b), [])) for a, b in zip(rapida_nodos, rapida_nodos[1:])) <= sum(len(penal_por_arista.get((a, b), [])) for a, b in zip(despejada_nodos, despejada_nodos[1:]))
    if misma:
        despejada_nodos, metros_despejada = rapida_nodos, metros_rapida
    return {"rapida": {"nodos": rapida_nodos, "metros": metros_rapida}, "despejada": {"nodos": despejada_nodos, "metros": metros_despejada}, "misma": misma}


def _nivel_ajustado(nivel: str, escala: float) -> str:
    # La reducción conserva orden y proporcionalidad usando niveles discretos aproximados.
    niveles = {"critico": (8.0, "alto"), "alto": (4.0, "medio"), "medio": (1.5, "bajo"), "bajo": (0.5, "bajo")}
    peso, resultado = niveles.get(str(nivel).casefold(), (0.0, "bajo"))
    if peso * escala >= 4:
        return "alto"
    if peso * escala >= 1.5:
        return "medio"
    return resultado
