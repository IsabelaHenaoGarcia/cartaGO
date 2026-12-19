from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException

from app.services.comodidad import calcular_indice_comodidad
from app.services import gemini_ai
from app.services.motor_solar import calcular_posicion_solar
from app.services import sombras
from app.services.sombras import longitud_sombra
from shapely.geometry import Polygon


ZONA_CARTAGO = ZoneInfo("America/Bogota")


@pytest.fixture
def clima_service(monkeypatch: pytest.MonkeyPatch, tmp_path):
    from app.services import clima

    monkeypatch.setattr(clima, "_CACHE_PATH", tmp_path / "open_meteo_cartago.json")
    clima.limpiar_cache_clima()
    yield clima
    clima.limpiar_cache_clima()


def _clima_diurno(**cambios: object) -> dict[str, object]:
    clima: dict[str, object] = {
        "temperature_2m": 31.0,
        "apparent_temperature": 34.0,
        "relative_humidity_2m": 65.0,
        "shortwave_radiation": 760.0,
        "direct_radiation": 620.0,
        "diffuse_radiation": 140.0,
        "direct_normal_irradiance": 700.0,
        "uv_index": 10.0,
        "cloud_cover": 15.0,
        "wind_speed_10m": 4.0,
        "precipitation": 0.0,
        "is_day": 1,
    }
    clima.update(cambios)
    return clima


def test_sol_matutino_esta_al_este_y_el_tardio_al_oeste():
    manana = calcular_posicion_solar(datetime(2026, 3, 20, 7, 0, tzinfo=ZONA_CARTAGO))
    tarde = calcular_posicion_solar(datetime(2026, 3, 20, 16, 0, tzinfo=ZONA_CARTAGO))

    assert manana["elevacion_deg"] > 0
    assert tarde["elevacion_deg"] > 0
    assert 0 <= manana["azimut_deg"] < 180
    assert 180 < tarde["azimut_deg"] <= 360


def test_mediodia_cerca_del_ecuador_tiene_sol_alto_y_noche_no_proyecta_sombra():
    mediodia = calcular_posicion_solar(datetime(2026, 3, 20, 12, 0, tzinfo=ZONA_CARTAGO))
    noche = calcular_posicion_solar(datetime(2026, 3, 20, 23, 0, tzinfo=ZONA_CARTAGO))

    assert mediodia["elevacion_deg"] > 75
    assert noche["es_de_noche"] is True
    assert noche["elevacion_deg"] <= 0


def test_longitud_de_sombra_es_trigonometrica_y_tiene_tope():
    assert longitud_sombra(10.0, 45.0, max_m=50.0) == pytest.approx(10.0)
    assert longitud_sombra(10.0, 1.0, max_m=50.0) == pytest.approx(50.0)
    assert longitud_sombra(10.0, 0.0, max_m=50.0) == 0.0
    assert longitud_sombra(10.0, -4.0, max_m=50.0) == 0.0


def test_sombras_cambian_con_el_azimut_a_distintas_horas(monkeypatch, tmp_path):
    """La misma huella proyecta su sombra en direcciones distintas durante el día."""
    from app.services.sombras import _GeometriaBase

    monkeypatch.setattr(sombras.app_config, "SHADOW_CACHE_DIR", tmp_path)
    monkeypatch.setattr(sombras, "_base_geometrias", {
        "edificio": [_GeometriaBase(Polygon([(0, 0), (10, 0), (10, 10), (0, 10)]), {"altura_m": 12, "altura_fuente": "estimada"})],
        "arbol": [], "cubierta_permanente": [],
    })
    monkeypatch.setattr(sombras, "_capas_faltantes", [])
    solar = {"elevacion_deg": 45, "azimut_deg": 100, "es_de_noche": False}
    monkeypatch.setattr(sombras, "_buscar_posicion_solar", lambda instante: solar)
    manana = sombras.calcular_sombras(datetime(2026, 3, 20, 9, 0, tzinfo=ZONA_CARTAGO))
    solar["azimut_deg"] = 260
    tarde = sombras.calcular_sombras(datetime(2026, 3, 20, 16, 0, tzinfo=ZONA_CARTAGO))

    assert manana["features"] and tarde["features"]
    assert manana["features"][0]["geometry"] != tarde["features"][0]["geometry"]


def test_calor_y_uv_mayores_no_mejoran_el_indice():
    clima_normal = _clima_diurno()
    clima_mas_caliente = _clima_diurno(
        temperature_2m=38.0,
        apparent_temperature=43.0,
        uv_index=12.0,
        direct_radiation=850.0,
        shortwave_radiation=950.0,
    )

    normal = calcular_indice_comodidad(clima_normal, en_sombra=False)
    caliente = calcular_indice_comodidad(clima_mas_caliente, en_sombra=False)

    assert 0 <= normal["indice"] <= 100
    assert 0 <= caliente["indice"] <= 100
    assert caliente["indice"] <= normal["indice"]
    assert isinstance(normal["desglose"], dict)


def test_sombra_mejora_comodidad_y_reduce_uv_efectiva():
    clima = _clima_diurno()

    al_sol = calcular_indice_comodidad(clima, en_sombra=False)
    a_la_sombra = calcular_indice_comodidad(clima, en_sombra=True)

    assert a_la_sombra["indice"] >= al_sol["indice"]
    assert a_la_sombra["uv_efectiva"] < al_sol["uv_efectiva"]


def test_de_noche_radiacion_y_uv_no_cambian_el_indice():
    noche_base = _clima_diurno(
        temperature_2m=24.0,
        apparent_temperature=24.0,
        is_day=0,
        shortwave_radiation=0.0,
        direct_radiation=0.0,
        diffuse_radiation=0.0,
        direct_normal_irradiance=0.0,
        uv_index=0.0,
    )
    noche_con_radiacion_atipica = {
        **noche_base,
        "shortwave_radiation": 1000.0,
        "direct_radiation": 900.0,
        "diffuse_radiation": 100.0,
        "direct_normal_irradiance": 950.0,
        "uv_index": 11.0,
    }

    normal = calcular_indice_comodidad(noche_base, en_sombra=False)
    atipico = calcular_indice_comodidad(noche_con_radiacion_atipica, en_sombra=False)

    assert normal["indice"] == pytest.approx(atipico["indice"])
    assert normal["uv_efectiva"] == 0
    assert atipico["uv_efectiva"] == 0


def test_clima_sin_red_devuelve_fallback_estimado(monkeypatch: pytest.MonkeyPatch, clima_service):
    def sin_conexion(_: dict[str, str]) -> dict[str, object]:
        raise OSError("sin conexión de prueba")

    monkeypatch.setattr(clima_service, "_consultar_open_meteo", sin_conexion)
    resultado = clima_service.obtener_clima(datetime(2026, 3, 20, 12, 0, tzinfo=ZONA_CARTAGO))

    assert resultado["fuente"] == "estimado"
    assert resultado["es_demo"] is True
    assert resultado["temperature_2m"] is not None
    assert resultado["apparent_temperature"] is not None

def test_clima_cachea_la_misma_hora_sin_repetir_solicitud(monkeypatch: pytest.MonkeyPatch, clima_service):
    llamadas: list[dict[str, str]] = []

    def respuesta_open_meteo(params: dict[str, str]) -> dict[str, object]:
        llamadas.append(params)
        return {
            "hourly": {
                "time": ["2026-03-20T12:00"],
                "temperature_2m": [29.0],
                "apparent_temperature": [30.0],
                "relative_humidity_2m": [60.0],
                "shortwave_radiation": [400.0],
                "direct_radiation": [280.0],
                "diffuse_radiation": [120.0],
                "direct_normal_irradiance": [350.0],
                "uv_index": [5.0],
                "cloud_cover": [30.0],
                "wind_speed_10m": [5.0],
                "precipitation": [0.0],
                "is_day": [1],
            }
        }

    monkeypatch.setattr(clima_service, "_consultar_open_meteo", respuesta_open_meteo)
    instante = datetime(2026, 3, 20, 12, 0, tzinfo=ZONA_CARTAGO)
    primero = clima_service.obtener_clima(instante)
    segundo = clima_service.obtener_clima(instante)

    assert len(llamadas) == 1
    assert segundo["cache_hit"] is True
    assert segundo["temperature_2m"] == primero["temperature_2m"]


def test_endpoint_explicar_usa_fallback_sin_clave(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "")
    datos = gemini_ai.explicar_comodidad(
        {"es_demo": True, "apparent_temperature": 29.0},
        {"indice": 61.5, "categoria": "Calor moderado", "en_sombra": True},
    )
    assert datos["fuente"] == "fallback"
    assert datos["es_demo"] is True
    assert "61.5" in datos["texto"]


def test_core_rechaza_coordenadas_fuera_de_cartago(monkeypatch):
    from app.routers.core import _validar_punto
    with pytest.raises(HTTPException) as error:
        _validar_punto(3.5, -75.9)
    assert error.value.status_code == 422

