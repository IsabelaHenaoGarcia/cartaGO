"""Estimación transparente de exposición peatonal basada en la clase de vía OSM."""
from __future__ import annotations

from app import config


def estimar_personas(lat: float, lon: float, categoria: str) -> dict:
    """Devuelve un proxy diario por tipo de vía; nunca es un conteo medido."""
    highway = "default"
    fuente = "sin grafo local"
    try:
        from app.services.ruteador import _cargar_grafo
        import osmnx as ox

        grafo = _cargar_grafo("peaton")
        u, v, key = ox.distance.nearest_edges(grafo, X=float(lon), Y=float(lat))
        datos = grafo.get_edge_data(u, v, key) or {}
        raw = datos.get("highway", "default")
        highway = (raw[0] if isinstance(raw, (list, tuple)) and raw else str(raw)).split(",")[0]
        fuente = "clase highway de la arista OSM más cercana"
    except Exception:
        # Sin grafo disponible no se inventa una clase vial concreta.
        pass
    base = int(config.VISION_IMPACT_BY_HIGHWAY.get(highway, config.VISION_IMPACT_BY_HIGHWAY["default"]))
    personas = int(round(base / 10) * 10)
    franja = "esta noche" if categoria == "alumbrado" else "cada día"
    return {
        "personas_aprox": personas,
        "franja": franja,
        "es_estimacion": True,
        "metodo": f"Estimación por clase de vía ({highway}); {fuente}. No es medición de peatones.",
    }
