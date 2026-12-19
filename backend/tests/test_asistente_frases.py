from types import SimpleNamespace

import pytest

from app.services import gemini_ai


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    gemini_ai._CACHE_INTENCION.clear()
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "")


@pytest.mark.parametrize("phrase,destination,mode,profiles", [
    ("voy con mi mamá al Parque Bolívar, hace mucho sol", "Parque Bolívar", "peaton", {"adulto_mayor", "calor"}),
    ("llévame a la Catedral en moto", "la Catedral", "moto", set()),
    ("necesito llegar rápido al hospital", "hospital", "peaton", {"prisa"}),
    ("quiero caminar de noche hasta la plaza sin pasar por calles oscuras", "la plaza", "peaton", {"noche"}),
])
def test_interpreta_frases_sin_clave(phrase, destination, mode, profiles):
    result = gemini_ai.interpretar_frase(phrase)
    assert result["destino_texto"].casefold() == destination.casefold()
    assert result["modo"] == mode
    assert profiles <= set(result["perfil"])
    assert result["fuente"] == "fallback"


def test_interpreta_vacia_amablemente():
    result = gemini_ai.interpretar_frase("   ")
    assert result["destino_texto"] == ""
    assert result["entendido"] == "Dime a dónde quieres ir"


def test_gemini_simulado_valida_y_cachea(monkeypatch):
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "fake")
    payload = {"destino_texto": "Parque Bolívar", "modo": "peaton", "perfil": ["calor"], "entendido": "Ruta al parque"}
    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kwargs: SimpleNamespace(text=__import__("json").dumps(payload))), close=lambda: None)
    import google.genai
    monkeypatch.setattr(google.genai, "Client", lambda **kwargs: fake_client)
    first = gemini_ai.interpretar_frase("voy al Parque Bolívar con calor")
    second = gemini_ai.interpretar_frase("voy al Parque Bolívar con calor")
    assert first["fuente"] == "gemini"
    assert second["cache_hit"] is True


def test_texto_gemini_vacio_o_invalido_usa_fallback(monkeypatch):
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "fake")
    import google.genai
    monkeypatch.setattr(google.genai, "Client", lambda **kwargs: SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kw: SimpleNamespace(text="{}")), close=lambda: None))
    result = gemini_ai.interpretar_frase("llévame a la Catedral en moto")
    assert result["fuente"] == "fallback"
    assert result["modo"] == "moto"
