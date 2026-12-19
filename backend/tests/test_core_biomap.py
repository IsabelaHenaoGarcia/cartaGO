from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException

from app.routers import core
from app.services.comodidad import calcular_indice_comodidad


def test_parsear_instante_conserva_minutos():
    actual = core._parsear_instante("12:30")
    assert (actual.hour, actual.minute, actual.second) == (12, 30, 0)


def test_comodidad_incorpora_superficie_y_arbolado():
    clima = {"temperature_2m": 29, "apparent_temperature": 31, "is_day": 1,
             "direct_radiation": 500, "diffuse_radiation": 80, "uv_index": 8}
    calor = calcular_indice_comodidad(clima)
    calle_caliente = calcular_indice_comodidad(clima, calor_suelo_norm=0.95,
                                               cobertura_arbolada_norm=0.05,
                                               calor_suelo_c=44.2, cobertura_arbolada_pct=5,
                                               factor_solar=0.9)
    arbolada = calcular_indice_comodidad(clima, calor_suelo_norm=0.95,
                                        cobertura_arbolada_norm=0.95,
                                        calor_suelo_c=44.2, cobertura_arbolada_pct=95,
                                        factor_solar=0.9)
    assert calle_caliente["indice"] < calor["indice"]
    assert arbolada["indice"] > calle_caliente["indice"]
    assert arbolada["calor_superficial_es_estimacion_satelital"] is True
    assert "no es temperatura del aire" in arbolada["temperatura_superficial_nota"]


def test_datos_superficiales_no_aplican_penalizacion_de_noche():
    clima = {"temperature_2m": 29, "apparent_temperature": 31, "is_day": 0,
             "direct_radiation": 0, "diffuse_radiation": 0, "uv_index": 0}
    sin_raster = calcular_indice_comodidad(clima)
    con_raster = calcular_indice_comodidad(clima, calor_suelo_norm=1.0,
                                          cobertura_arbolada_norm=0.0,
                                          calor_suelo_c=45, factor_solar=0)
    assert con_raster["indice"] == sin_raster["indice"]
    assert con_raster["factor_solar_superficial"] == 0


def test_capa_rechaza_ids_no_permitidos():
    with pytest.raises(HTTPException) as exc:
        core.limites_capa("construido")
    assert exc.value.status_code == 404


def test_limites_incluyen_atribuciones(monkeypatch):
    monkeypatch.setattr(core, "_cargar_biomap", lambda: True)
    monkeypatch.setattr(core.biomap, "disponible", lambda capa: True)
    monkeypatch.setattr(core.biomap, "limites", lambda capa: [[4.688, -75.985], [4.795, -75.855]])
    respuesta = core.limites_capa("calor")
    assert respuesta["crs"] == "EPSG:4326"
    assert respuesta["limites"][0][1] == -75.985
    assert any("Landsat" in fuente for fuente in respuesta["atribuciones"])


def test_imagen_entrega_png(monkeypatch):
    monkeypatch.setattr(core, "_cargar_biomap", lambda: True)
    monkeypatch.setattr(core.biomap, "disponible", lambda capa: True)
    monkeypatch.setattr(core.biomap, "colorear_png", lambda capa, paleta: b"png-data")
    respuesta = core.imagen_capa("calor")
    assert respuesta.media_type == "image/png"
    assert respuesta.body == b"png-data"


def test_no_dato_biomap_conserva_calculo_previo(monkeypatch):
    monkeypatch.setattr(core, "_valor_biomap", lambda *_: None)
    monkeypatch.setattr(core, "obtener_clima", lambda *_: {"is_day": 1, "temperature_2m": 24,
                      "apparent_temperature": 25, "fuente": "prueba"})
    monkeypatch.setattr(core, "punto_en_sombra", lambda *_: {"en_sombra": False})
    monkeypatch.setattr(core, "calcular_posicion_solar", lambda *_: {"elevacion_deg": 30})
    instante = datetime(2026, 12, 14, 12, 30, tzinfo=ZoneInfo("America/Bogota"))
    _clima, resultado = core._clima_y_sombra(4.7464, -75.9117, instante)
    esperado = calcular_indice_comodidad(_clima, en_sombra=False)
    assert resultado["indice"] == esperado["indice"]
    assert resultado["fuente"] == "estimado"
    assert resultado["es_estimado"] is True
