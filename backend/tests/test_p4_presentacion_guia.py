import pytest
from pydantic import ValidationError

from app.services import gemini_ai


def guia(**changes):
    payload = {
        "titular": "Ruta fresca por Calle 8",
        "consejos": ["Cruza por el parque central"],
        "aviso_reportes": None,
        "resaltar": ["Calle 8"],
    }
    payload.update(changes)
    return gemini_ai.GuiaMOVE.model_validate(payload)


def test_guia_presentacion_acepta_limites_y_fragmento_literal():
    result = guia()
    text = " ".join([result.titular, *result.consejos])
    assert len(result.titular.split()) <= 10
    assert len(result.consejos) <= 2
    assert all(len(item.split()) <= 14 for item in result.consejos)
    assert 1 <= len(result.resaltar) <= 3
    assert all(fragment in text for fragment in result.resaltar)


@pytest.mark.parametrize("changes", [
    {"titular": "Una dos tres cuatro cinco seis siete ocho nueve diez once"},
    {"consejos": ["uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince"]},
    {"resaltar": ["Calle 99"]},
    {"resaltar": []},
])
def test_guia_rechaza_texto_largo_o_resaltado_no_literal(changes):
    with pytest.raises(ValidationError):
        guia(**changes)


def test_fallback_de_guia_cumple_limites_y_resalta_texto_real(monkeypatch):
    gemini_ai._CACHE_GUIA.clear()
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "")
    result = gemini_ai.guia_ruta({
        "reportes_en_camino": [{
            "relevante": True,
            "calle": "Avenida de los fundadores principales",
            "categoria": "alumbrado",
            "riesgo_nivel": "alto",
        }],
        "tramos_calientes": [{"calle": "Carrera 5", "nivel_calor": "alto", "distancia_m": 140}],
    })
    combined = " ".join([result["titular"], *result["consejos"], result["aviso_reportes"] or ""])
    assert result["generado_por_ia"] is False
    assert len(result["titular"].split()) <= 10
    assert len(result["consejos"]) <= 2
    assert all(len(item.split()) <= 14 for item in result["consejos"])
    assert 1 <= len(result["resaltar"]) <= 3
    assert all(fragment in combined for fragment in result["resaltar"])
