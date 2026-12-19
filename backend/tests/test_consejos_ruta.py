import json

from app.services import gemini_ai


def test_consejos_ruta_gemini_valida_json(monkeypatch):
    class Response:
        text = json.dumps({"consejos": ["Lleva agua durante el recorrido."]})
    class Models:
        def generate_content(self, **kwargs): return Response()
    class Client:
        models = Models()
        def __init__(self, **kwargs): pass
        def close(self): pass
    class Types:
        class HttpOptions:
            def __init__(self, **kwargs): pass
        class GenerateContentConfig:
            def __init__(self, **kwargs): pass
    class Genai:
        Client = Client
    import sys, types
    monkeypatch.setitem(sys.modules, "google", types.SimpleNamespace(genai=Genai, __path__=[]))
    monkeypatch.setitem(sys.modules, "google.genai", Genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", Types)
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "simulada")
    monkeypatch.setattr(gemini_ai, "generar_con_modelos_respaldo", lambda cliente, **kwargs: cliente.models.generate_content())
    gemini_ai._CACHE_CONSEJOS_RUTA.clear()
    result = gemini_ai.consejos_ruta({"hitos": [], "modo": "peaton", "hora": "12:30"})
    assert result["fuente"] == "gemini" and result["generado_por_ia"]
    assert len(result["consejos"]) == 1


def test_consejos_ruta_sin_clave_vacio(monkeypatch):
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "")
    gemini_ai._CACHE_CONSEJOS_RUTA.clear()
    result = gemini_ai.consejos_ruta({"hitos": [], "modo": "peaton"})
    assert result["consejos"] == [] and result["fuente"] == "fallback"
    assert result["generado_por_ia"] is False


def test_consejos_excesivos_se_rechazan_y_usan_fallback(monkeypatch):
    monkeypatch.setattr(gemini_ai, "GEMINI_API_KEY", "simulada")
    monkeypatch.setattr(gemini_ai, "GEMINI_RETRIES", 0)
    class Response:
        text = json.dumps({"consejos": ["uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince"]})
    class Models:
        def generate_content(self, **kwargs): return Response()
    class Client:
        models = Models()
        def __init__(self, **kwargs): pass
        def close(self): pass
    class Types:
        class HttpOptions:
            def __init__(self, **kwargs): pass
        class GenerateContentConfig:
            def __init__(self, **kwargs): pass
    import sys, types
    Genai = types.SimpleNamespace(Client=Client)
    monkeypatch.setitem(sys.modules, "google", types.SimpleNamespace(genai=Genai, __path__=[]))
    monkeypatch.setitem(sys.modules, "google.genai", Genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", Types)
    monkeypatch.setattr(gemini_ai, "generar_con_modelos_respaldo", lambda cliente, **kwargs: cliente.models.generate_content())
    gemini_ai._CACHE_CONSEJOS_RUTA.clear()
    result = gemini_ai.consejos_ruta({"hitos": [], "modo": "peaton", "hora": "16:00"})
    assert result["consejos"] == [] and result["fuente"] == "fallback"
