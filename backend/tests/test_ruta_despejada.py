from app.services.ruta_despejada import (
    construir_hitos,
    comparar_rutas,
    contar_por_nivel,
    limpiar_nombre,
    plural,
    titular,
)


def test_limpia_nombres_ausentes_nan_y_espacios():
    assert limpiar_nombre("nan", "Parque") == "Parque"
    assert limpiar_nombre(float("nan"), "Zona verde") == "Zona verde"
    assert limpiar_nombre("  Parque   Bolívar ", "Parque") == "Parque Bolívar"
    assert limpiar_nombre(None) is None


def test_plural_tiene_cero_singular_y_plural():
    assert plural(0, "problema", "problemas") == "0 problemas"
    assert plural(1, "problema", "problemas") == "1 problema"
    assert plural(2, "problema", "problemas") == "2 problemas"


def test_hitos_ordenados_con_maximo_dos_paradas_y_conteos():
    hitos = construir_hitos(
        1000,
        [
            {"id": 1, "nombre": "Hueco", "metros_desde_inicio": 500, "nivel": "alto", "categoria": "bache"},
            {"id": 2, "nombre": "nan", "metros_desde_inicio": 200, "nivel": "bajo", "categoria": "alumbrado"},
        ],
        [
            {"nombre": "Parque A", "metros_desde_inicio": 800},
            {"nombre": "Parque B", "metros_desde_inicio": 100},
            {"nombre": "Parque C", "metros_desde_inicio": 900},
        ],
    )
    assert [h["metros_desde_inicio"] for h in hitos] == [100, 200, 500, 800]
    assert sum(h["tipo"] == "parada" for h in hitos) == 2
    assert next(h for h in hitos if h["id"] == 2)["nombre"] == "alumbrado"
    assert contar_por_nivel(hitos) == {"critico": 0, "alto": 1, "medio": 0, "bajo": 1, "total": 2}


def test_titular_con_plural_correcto_en_tres_casos():
    assert titular({"total": 2}, 1) == "Esta ruta evita 1 problema"
    assert titular({"total": 2}, 0) == "Hay 2 alertas en tu camino"
    assert titular({"total": 0}, 0) == "Camino despejado"


def test_comparacion_sin_diferencia_util():
    ruta = {"minutos": 10, "metros": 700, "conteo": {"critico": 0, "alto": 1, "medio": 0}}
    resultado = comparar_rutas(ruta, ruta)
    assert resultado["problemas_evitados"] == 0
    assert resultado["mensaje"] == "Es la mejor opción: no hay una ruta con menos problemas"
