from app.routers import move as move_router
from app.schemas import PuntoRutaMOVE, RutaMOVERequest
from app.services.ruteador import PuntoMOVE


def test_post_ruta_agrega_campos_sin_quitar_compatibilidad(monkeypatch):
    payload = {
        "ruta_rapida": {"distancia_m": 200, "duracion_min": 4, "segmentos": [], "alertas": [{"id": 1, "categoria": "bache", "riesgo_nivel": "alto", "descripcion": "Hueco", "es_demo": True}]},
        "ruta_recomendada": {"distancia_m": 250, "duracion_min": 5, "segmentos": [{"geometry": {"coordinates": [[-75.91, 4.74], [-75.90, 4.75]]}}], "alertas": []},
        "condiciones_actuales": {}, "resumen_simple": {}, "tramos_calientes": [], "reportes_en_camino": [], "problemas_evitados": {}, "paradas_en_camino": [],
    }
    monkeypatch.setattr(move_router.ruteador, "calcular_comparativo", lambda **_: dict(payload))
    monkeypatch.setattr(move_router, "_punto_servicio", lambda point: PuntoMOVE(point.lat, point.lon))
    monkeypatch.setattr(move_router, "guia_ruta", lambda _: {"titular": "Viaja atento", "consejos": [], "fuente": "fallback", "generado_por_ia": False})
    request = RutaMOVERequest(origen=PuntoRutaMOVE(lat=4.7464, lon=-75.9117), destino=PuntoRutaMOVE(lat=4.747, lon=-75.91), preset="fresca")
    result = move_router.calcular_ruta(request)
    assert len(result["rutas"]) == 2
    assert any(hito["tipo"] == "reporte" for ruta in result["rutas"] for hito in ruta["hitos"])
    assert result["recomendada"] == "despejada"
    assert result["diferencia"]["problemas_evitados"] == 1
    assert "ruta_rapida" in result and "ruta_recomendada" in result and "explicacion" in result


def test_rutas_iguales_exponen_una_sola_opcion(monkeypatch):
    route = {"distancia_m": 100, "duracion_min": 2, "segmentos": [], "alertas": []}
    monkeypatch.setattr(move_router, "_campos_rutas_nuevos", lambda _: {"rutas": [{"id": "despejada"}], "recomendada": "despejada", "diferencia": None, "titular": "Camino despejado", "mensaje": "Es la mejor opción"})
    result = move_router._campos_rutas_nuevos({"ruta_rapida": route, "ruta_recomendada": route})
    assert len(result["rutas"]) == 1
