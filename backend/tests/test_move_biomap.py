from datetime import datetime
from zoneinfo import ZoneInfo

import networkx as nx

from app.services import ruteador


def test_exposicion_solar_es_cero_en_noche():
    assert ruteador._exposicion_termica(
        {"calor_suelo_norm": 0.9, "cobertura_arbolada": 0.1, "construido_pct": 0.9},
        0.0,
        0.0,
    )[0] == 0.0


def test_exposicion_no_inventa_si_todas_capas_sin_dato():
    assert ruteador._exposicion_termica({}, 0.0, 1.0)[0] is None


def test_pondera_solo_senales_disponibles():
    exp, sombra, soil = ruteador._exposicion_termica(
        {"calor_suelo_norm": 0.8, "cobertura_arbolada": 0.7, "construido_pct": None, "calor_suelo_c": 32.0},
        0.2,
        1.0,
    )
    assert exp is not None and exp > 0
    assert sombra == 0.7
    assert soil == 32.0


def test_factor_solar_noche_cero():
    instante = datetime(2026, 12, 14, 23, 0, tzinfo=ZoneInfo("America/Bogota"))
    assert ruteador._factor_solar(instante) == 0.0


def test_peso_rapido_no_cambia_por_termicas():
    g = nx.MultiDiGraph()
    g.add_edge(1, 2, length=100)
    sombras = {(1, 2, 0): 0.0}
    thermal = {(1, 2, 0): {"calor_suelo_norm": 1.0, "cobertura_arbolada": 0.0, "construido_pct": 1.0}}
    fast = ruteador._pesos_red(g, "peaton", 0.0, False, sombras, {}, 1.0, termicas=thermal, factor_solar=1.0)
    assert fast(1, 2, g[1][2]) == ruteador._tiempo_base_segundos(100, g[1][2][0], "peaton")


def test_ruta_fresca_reduce_exposicion_sin_superar_tope():
    g = nx.MultiDiGraph()
    g.add_edge("o", "a", length=100)
    g.add_edge("a", "d", length=100)
    g.add_edge("o", "b", length=120)
    g.add_edge("b", "d", length=120)
    thermal = {
        ("o", "a", 0): {"calor_suelo_norm": 0.95, "cobertura_arbolada": 0.0, "construido_pct": 0.9},
        ("a", "d", 0): {"calor_suelo_norm": 0.95, "cobertura_arbolada": 0.0, "construido_pct": 0.9},
        ("o", "b", 0): {"calor_suelo_norm": 0.2, "cobertura_arbolada": 0.8, "construido_pct": 0.2},
        ("b", "d", 0): {"calor_suelo_norm": 0.2, "cobertura_arbolada": 0.8, "construido_pct": 0.2},
    }
    shadows = {key: 0.0 for key in thermal}
    fast_path = ruteador._resolver_camino(g, "o", "d", ruteador._pesos_red(g, "peaton", 0, False, shadows, {}, 1, termicas=thermal, factor_solar=1))
    cool_path = ruteador._resolver_camino(g, "o", "d", ruteador._pesos_red(g, "peaton", 1, False, shadows, {}, 1, termicas=thermal, factor_solar=1))
    assert fast_path == ["o", "a", "d"]
    assert cool_path == ["o", "b", "d"]
    assert sum(g[u][v][0]["length"] for u, v in zip(cool_path, cool_path[1:])) <= 1.4 * sum(g[u][v][0]["length"] for u, v in zip(fast_path, fast_path[1:]))


def test_arista_paralela_resuelve_tiempo_segun_preferencia():
    g = nx.MultiDiGraph()
    g.add_edge(1, 2, key="rapida", length=100)
    g.add_edge(1, 2, key="fresca", length=130)
    sombras = {(1, 2, "rapida"): 0.0, (1, 2, "fresca"): 0.0}
    thermal = {
        (1, 2, "rapida"): {"calor_suelo_norm": 0.9, "cobertura_arbolada": 0.0, "construido_pct": 0.9},
        (1, 2, "fresca"): {"calor_suelo_norm": 0.1, "cobertura_arbolada": 0.9, "construido_pct": 0.1},
    }
    args = (g, 1, 2, "peaton", 0.0, False, sombras, {}, 1.0)
    rapido = ruteador._seleccionar_arista(*args, termicas=thermal, factor_solar=1.0)
    fresca = ruteador._seleccionar_arista(*args[:4], 1.0, *args[5:], termicas=thermal, factor_solar=1.0)
    assert rapido[0] == "rapida"
    assert fresca[0] == "fresca"


def test_comparativa_evalua_sombra_efectiva_y_conserva_legacy():
    base = {"alertas": [], "duracion_min": 10, "distancia_m": 500, "pct_sombra": 0,
            "sombra_efectiva_pct": 12, "uv_estimada": 1, "indice_comodidad_promedio": 70,
            "exposicion_termica_promedio": 0.7}
    recomendada = {**base, "sombra_efectiva_pct": 18, "exposicion_termica_promedio": 0.6}
    diff = ruteador._diferencias(base, recomendada)
    assert diff["puntos_porcentuales_sombra"] == 0
    assert diff["puntos_porcentuales_sombra_efectiva"] == 6
    assert diff["beneficio_sombra_relevante"] is True


def test_no_beneficio_o_empeora_tolera_conserva_ruta_rapida():
    rapida = {"exposicion_termica_promedio": 0.54}
    assert ruteador._sin_mejora_termica(rapida, {"exposicion_termica_promedio": 0.54}, 0.001)
    assert ruteador._sin_mejora_termica(rapida, {"exposicion_termica_promedio": 0.5406}, 0.001)
    assert not ruteador._sin_mejora_termica(rapida, {"exposicion_termica_promedio": 0.538}, 0.001)

