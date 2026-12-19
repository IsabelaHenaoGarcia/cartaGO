from datetime import datetime, timedelta, timezone

from app.services.riesgo import calcular_riesgo


def etiquetas(resultado):
    return {factor["etiqueta"] for factor in resultado["factores"]}


def test_factores_solo_incluyen_aportes_reales_y_pesos_suman_cien():
    ahora = datetime(2026, 12, 14, 22, tzinfo=timezone.utc)
    reporte = {
        "categoria": "alumbrado",
        "urgencia": "alta",
        "confirmaciones": 3,
        "creado_en": ahora - timedelta(days=12),
    }
    resultado = calcular_riesgo(reporte, ahora)
    factores = resultado["factores"]

    assert {"Hora nocturna", "3 personas lo confirmaron", "Lleva 12 días sin arreglo"} <= etiquetas(resultado)
    assert all(factor["peso"] > 0 for factor in factores)
    assert sum(factor["porcentaje"] for factor in factores) in range(99, 102)
    assert resultado["puntaje"] == sum(resultado["desglose"].values())


def test_factor_hora_nocturna_solo_aparece_para_alumbrado_de_noche():
    reporte = {"categoria": "alumbrado", "urgencia": "media", "confirmaciones": 0}
    dia = calcular_riesgo(reporte, datetime(2026, 12, 14, 12, tzinfo=timezone.utc))
    noche = calcular_riesgo(reporte, datetime(2026, 12, 14, 20, tzinfo=timezone.utc))

    assert "Hora nocturna" not in etiquetas(dia)
    assert "Hora nocturna" in etiquetas(noche)


def test_sin_confirmaciones_ni_antiguedad_no_inventa_factores():
    ahora = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
    resultado = calcular_riesgo(
        {"categoria": "bache", "urgencia": "baja", "confirmaciones": 0, "creado_en": ahora},
        ahora,
    )

    assert "0 personas lo confirmaron" not in etiquetas(resultado)
    assert not any("días sin arreglo" in texto for texto in etiquetas(resultado))
    assert all(factor["porcentaje"] >= 0 for factor in resultado["factores"])
