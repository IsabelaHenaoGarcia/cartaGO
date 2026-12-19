"""Pruebas unitarias de contexto ciudadano que se añade a MOVE."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import networkx as nx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Reporte
from app.services import gemini_ai, ruteador
from app.services.ruteador import PuntoMOVE
from app.routers import move as move_router
from app.schemas import PuntoRutaMOVE, RutaMOVERequest

TZ = ZoneInfo("America/Bogota")


@pytest.fixture
def session_move(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'move_value.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(ruteador, "SessionLocal", factory)
    yield factory
    engine.dispose()


def route_with_one_street(name="Calle 8", exposure=0.45):
    coords = [[-75.9117, 4.7464], [-75.9107, 4.7464]]
    return {
        "geometry": {"type": "LineString", "coordinates": coords},
        "segmentos": [{
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {"nombre": name, "distancia_m": 100, "duracion_s": 80,
                           "exposicion_termica": exposure, "exposicion_termica_base": 1.0,
                           "nivel_comodidad": round(100 * (1 - exposure))},
        }],
    }


def test_reportes_en_ruta_filtra_abiertos_y_relevancia_por_modo_hora(session_move):
    with session_move.begin() as session:
        session.add_all([
            Reporte(categoria="bache", urgencia="alta", estado="pendiente", descripcion="Hueco",
                    lat=4.7464, lon=-75.9113, riesgo_puntaje=80, riesgo_nivel="alto"),
            Reporte(categoria="alumbrado", urgencia="alta", estado="en_proceso", descripcion="Lámpara",
                    lat=4.7464, lon=-75.9110, riesgo_puntaje=80, riesgo_nivel="alto"),
            Reporte(categoria="basura", urgencia="baja", estado="resuelto", descripcion="Resuelto",
                    lat=4.7464, lon=-75.9108, riesgo_puntaje=10, riesgo_nivel="bajo"),
        ])
    route = route_with_one_street()
    walk_day = ruteador._reportes_en_camino(route, "peaton", False)
    walk_night = ruteador._reportes_en_camino(route, "peaton", True)
    moto_day = ruteador._reportes_en_camino(route, "moto", False)
    moto_night = ruteador._reportes_en_camino(route, "moto", True)
    assert {r["categoria"] for r in walk_day} == {"bache", "alumbrado"}
    assert all(r["calle"] == "Calle 8" and r["distancia_recorrida_m"] >= 0 for r in walk_day)
    day = {r["categoria"]: r["relevante"] for r in walk_day}
    night = {r["categoria"]: r["relevante"] for r in walk_night}
    moto = {r["categoria"]: r["relevante"] for r in moto_day}
    moto_after_dark = {r["categoria"]: r["relevante"] for r in moto_night}
    assert day == {"bache": True, "alumbrado": False}
    assert night == {"bache": True, "alumbrado": True}
    assert moto["bache"] is True
    assert moto_after_dark["alumbrado"] is True


def test_tramos_calientes_reparte_ruta_y_selecciona_dos_mas_calientes():
    route = route_with_one_street()
    # Repetir doce tramos cortos: los nombres y el nivel siguen la exposición de cada tramo.
    route["segmentos"] = []
    points = [[-75.9117 + index * 0.00008, 4.7464] for index in range(13)]
    for index in range(12):
        pair = points[index:index + 2]
        exposure = 0.8 if index in {4, 9} else 0.1
        route["segmentos"].append({"geometry": {"type": "LineString", "coordinates": pair},
            "properties": {"nombre": f"Calle {index}", "distancia_m": 90, "exposicion_termica": exposure}})
    route["geometry"]["coordinates"] = points
    segments, hot = ruteador._tramos_calor(route)
    assert 10 <= len(segments) <= 12
    assert len(hot) == 2
    assert {item["nivel_calor"] for item in hot} <= {"caliente", "muy_caliente"}


@pytest.mark.parametrize("solar,expected", [
    (lambda hour: max(0.1, 1 - (hour - 6) * 0.1), True),
    (lambda _hour: 0.5, False),
])
def test_mejor_hora_solo_si_reduce_al_menos_quince_por_ciento(monkeypatch, solar, expected):
    monkeypatch.setattr(ruteador, "_factor_solar", lambda instante: solar(instante.hour + instante.minute / 60))
    ruteador._MEJOR_HORA_CACHE.clear()
    result = ruteador._mejor_hora(route_with_one_street(), datetime(2026, 12, 14, 12, tzinfo=TZ))
    assert (result is not None) is expected
    if result:
        assert result["reduccion_pct"] >= 15
        assert result["hora"] >= "12:30" and result["hora"] < "19:00"


def test_resumen_simple_usa_texto_honesto_si_rutas_casi_iguales():
    route = {"exposicion_termica_promedio": 0.3, "duracion_min": 12, "distancia_m": 800}
    summary = ruteador._resumen_simple(route, {**route, "duracion_min": 12.2, "distancia_m": 810})
    assert summary["frase"] == "Es la mejor ruta ahora"
    assert "sombra" not in summary["frase"].lower()


def test_problema_de_riesgo_alto_que_queda_sobre_la_rapida_se_marca_evitado(session_move, monkeypatch):
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    nodes = {1: (-75.9117, 4.7464), 2: (-75.9107, 4.7464),
             3: (-75.9117, 4.7474), 4: (-75.9107, 4.7474)}
    for node, (lon, lat) in nodes.items():
        graph.add_node(node, x=lon, y=lat)
    for u, v, length in [(1, 2, 100), (2, 4, 100), (1, 3, 110), (3, 4, 110)]:
        graph.add_edge(u, v, length=length, highway="residential", name="Calle 8" if u in (1, 2) else "Calle 9")
    monkeypatch.setattr(ruteador, "_cargar_grafo", lambda _modo: graph)
    monkeypatch.setattr(ruteador, "obtener_clima", lambda _hora: {
        "is_day": 1, "es_demo": False, "shortwave_radiation": 600, "uv_index": 8,
        "temperature_2m": 31, "apparent_temperature": 34, "relative_humidity_2m": 65,
        "direct_radiation": 620, "diffuse_radiation": 140, "wind_speed_10m": 2, "precipitation": 0,
    })
    monkeypatch.setattr(ruteador, "fraccion_sombra_por_arista", lambda *_args, **_kwargs: {})
    thermal = {
        (1, 2, 0): {"calor_suelo_norm": .95, "cobertura_arbolada": .05, "construido_pct": .9, "calor_suelo_c": 39.0},
        (2, 4, 0): {"calor_suelo_norm": .95, "cobertura_arbolada": .05, "construido_pct": .9, "calor_suelo_c": 39.0},
        (1, 3, 0): {"calor_suelo_norm": .1, "cobertura_arbolada": .9, "construido_pct": .1, "calor_suelo_c": 31.0},
        (3, 4, 0): {"calor_suelo_norm": .1, "cobertura_arbolada": .9, "construido_pct": .1, "calor_suelo_c": 31.0},
    }
    monkeypatch.setattr(ruteador, "_atributos_termicos", lambda _graph: thermal)
    monkeypatch.setattr(ruteador, "_factor_solar", lambda _hora: 1.0)
    monkeypatch.setattr(ruteador, "oasis_cercanos", lambda *_args, **_kwargs: [])
    with session_move.begin() as session:
        session.add(Reporte(categoria="bache", urgencia="alta", estado="pendiente", descripcion="Hueco profundo",
                            lat=4.7464, lon=-75.9112, riesgo_puntaje=82, riesgo_nivel="alto"))
    ruteador.invalidar_cache_penalizaciones()
    result = ruteador.calcular_comparativo(
        PuntoMOVE(lat=4.7464, lon=-75.9117), PuntoMOVE(lat=4.7474, lon=-75.9107),
        "peaton", datetime(2026, 12, 14, 12, 30, tzinfo=TZ), .9,
    )
    assert result["ruta_rapida"]["alertas"]
    assert not result["ruta_recomendada"]["alertas"]
    assert result["problemas_evitados"]["total"] == 1
    assert result["problemas_evitados"]["reportes"][0]["calle"] == "Calle 8"


def test_guia_ruta_responde_con_fallback_sin_gemini(monkeypatch, tmp_path):
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "")
    monkeypatch.setattr(gemini_ai, "GEMINI_CACHE_DIR", tmp_path)
    gemini_ai._CACHE_GUIA.clear()
    facts = {"hora": "12:30", "temperatura_aparente": 32, "uv": 8, "sol_nivel": "alto",
             "tramos_calientes": [{"calle": "Calle 8", "distancia_m": 180}],
             "reportes_en_camino": [], "problemas_evitados": {"total": 0, "reportes": []},
             "mejor_hora": None, "paradas": [], "perfil_frase": None}
    result = gemini_ai.guia_ruta(facts)
    assert result["generado_por_ia"] is False
    assert result["titular"]
    assert len(result["titular"].split()) <= 12
    assert len(result["consejos"]) <= 3
    assert all(len(advice.split()) <= 18 for advice in result["consejos"])


def test_post_ruta_adjunta_guia_y_conserva_explicacion_compatible(monkeypatch, tmp_path):
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "")
    monkeypatch.setattr(gemini_ai, "GEMINI_CACHE_DIR", tmp_path)
    gemini_ai._CACHE_GUIA.clear()
    payload = {
        "hora_local": "2026-12-14T12:30:00-05:00",
        "condiciones_actuales": {"temperatura_aparente_c": 31, "uv": 7},
        "resumen_simple": {"sol_nivel": "alto"}, "tramos_calientes": [],
        "reportes_en_camino": [], "problemas_evitados": {"total": 0, "reportes": []},
        "mejor_hora": None, "paradas_en_camino": [],
    }
    monkeypatch.setattr(ruteador, "calcular_comparativo", lambda **_kwargs: dict(payload))
    monkeypatch.setattr(move_router, "_punto_servicio", lambda point: PuntoMOVE(lat=point.lat, lon=point.lon))
    request = RutaMOVERequest(
        origen=PuntoRutaMOVE(lat=4.7464, lon=-75.9117),
        destino=PuntoRutaMOVE(lat=4.7470, lon=-75.9100),
        preset="fresca", perfil_frase="con mi mamá",
    )
    result = move_router.calcular_ruta(request)
    assert result["guia_ruta"]["generado_por_ia"] is False
    assert result["explicacion"]["texto"].startswith(result["guia_ruta"]["titular"])
    assert len(result["guia_ruta"]["consejos"]) <= 3
