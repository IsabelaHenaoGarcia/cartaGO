import json

import pytest

from app.services import vision


def clasificacion_base(**cambios):
    return {
        "foto_valida": True,
        "categoria": "alumbrado",
        "urgencia": "alta",
        "descripcion": "Poste sin luz",
        "confianza": 0.91,
        "motivo_urgencia": "La luminaria no emite luz",
        **cambios,
    }


def test_nuevo_esquema_acepta_etiquetas_y_razon_cortas():
    salida = vision._validar_clasificacion_json(json.dumps(clasificacion_base(
        elementos_detectados=["poste sin luz", "cable expuesto"],
        razon="La luminaria parece apagada y deja oscuro el paso.",
    )))

    assert salida["elementos_detectados"] == ["poste sin luz", "cable expuesto"]
    assert len(salida["razon"].split()) <= 14


def test_respuesta_antigua_se_adapta_sin_elementos_detectados():
    salida = vision._validar_clasificacion_json(json.dumps(clasificacion_base()))

    assert salida["elementos_detectados"] == []
    assert salida["razon"] == "La luminaria no emite luz"


@pytest.mark.parametrize("elementos,razon", [
    (["un elemento"], "válida"),
    (["uno", "dos", "tres", "cuatro", "cinco"], "válida"),
    (["una etiqueta con cuatro palabras", "otra etiqueta"], "válida"),
    (["una", "dos"], "Esta razón es demasiado extensa porque contiene más de catorce palabras para la salida de visión."),
])
def test_esquema_rechaza_etiquetas_o_razon_fuera_de_limite(elementos, razon):
    with pytest.raises(ValueError):
        vision._validar_clasificacion_json(json.dumps(clasificacion_base(
            elementos_detectados=elementos,
            razon=razon,
        )))


def test_fallback_sin_gemini_no_inventa_elementos(monkeypatch):
    monkeypatch.setattr(vision.config, "GEMINI_API_KEY", "")

    salida = vision.clasificar_imagen(b"imagen simulada")

    assert salida["elementos_detectados"] == []
    assert salida["razon"]
    assert salida["fuente"] == "fallback"


def test_clasificacion_gemini_simulada_devuelve_nuevo_esquema(monkeypatch):
    class Response:
        text = json.dumps(clasificacion_base(
            elementos_detectados=["poste sin luz", "acera oscura"],
            razon="El poste aparece apagado junto al paso peatonal.",
        ))

    class Models:
        def generate_content(self, **_kwargs):
            return Response()

    class Client:
        models = Models()

        def __init__(self, **_kwargs):
            pass

        def close(self):
            pass

    from google import genai

    monkeypatch.setattr(vision.config, "GEMINI_API_KEY", "simulada")
    monkeypatch.setattr(genai, "Client", Client)
    salida = vision.clasificar_imagen(b"imagen simulada")

    assert salida["fuente"] == "gemini"
    assert salida["elementos_detectados"] == ["poste sin luz", "acera oscura"]
    assert salida["razon"] == "El poste aparece apagado junto al paso peatonal."
