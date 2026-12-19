from datetime import datetime, timedelta, timezone

from app.services.riesgo import calcular_riesgo


def test_calcular_riesgo_retorna_rango_nivel_y_explicacion():
    ahora = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    r = calcular_riesgo({"categoria": "bache", "urgencia": "alta", "confirmaciones": 2,
                         "creado_en": ahora - timedelta(days=3)}, ahora)
    assert 0 <= r["puntaje"] <= 100
    assert r["nivel"] in {"bajo", "medio", "alto", "critico"}
    assert r["explicacion"] and r["desglose"]["confirmaciones"] > 0


def test_alumbrado_tiene_mas_riesgo_de_noche():
    reporte = {"categoria": "alumbrado", "urgencia": "media", "confirmaciones": 0}
    dia = calcular_riesgo(reporte, datetime(2026, 12, 14, 12, tzinfo=timezone.utc))
    noche = calcular_riesgo(reporte, datetime(2026, 12, 14, 22, tzinfo=timezone.utc))
    assert noche["puntaje"] > dia["puntaje"]
    assert noche["desglose"]["alumbrado_nocturno"] > 0


def test_riesgo_monotono_con_confirmaciones_y_antiguedad():
    ahora = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    base = {"categoria": "bache", "urgencia": "media", "confirmaciones": 0, "creado_en": ahora}
    mayor = {**base, "confirmaciones": 4, "creado_en": ahora - timedelta(days=5)}
    assert calcular_riesgo(mayor, ahora)["puntaje"] >= calcular_riesgo(base, ahora)["puntaje"]
