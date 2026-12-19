from app.routers import move


def test_asistente_resuelve_destino_y_entrega_ruta(monkeypatch):
    seen = {}
    monkeypatch.setattr(move, "interpretar_frase", lambda _: {"destino_texto":"Parque Bolívar", "origen_texto":None, "modo":"peaton", "perfil":["adulto_mayor"], "hora_sugerida":None, "entendido":"Vamos al parque", "fuente":"fallback"})
    monkeypatch.setattr(move.ruteador, "buscar_lugares", lambda *_a, **_k: [{"nombre":"Parque Bolívar", "lat":4.746, "lon":-75.912}])
    def fake_route(req):
        seen["request"] = req
        return {"ruta_recomendada":{"distancia_m":100}, "origen":{"lat":4.74,"lon":-75.91}, "destino":{"lat":4.746,"lon":-75.912}}
    monkeypatch.setattr(move, "calcular_ruta", fake_route)
    result=move.asistente_move(move.AsistenteMOVEIn(texto="voy con mi mamá al Parque Bolívar"))
    assert result["ruta_recomendada"]["distancia_m"] == 100
    assert result["entendido"]["destino"] == "Parque Bolívar"
    assert result["fuente_interpretacion"] == "fallback"
    assert result["fuente"] == "fallback"
    assert seen["request"].preferencia == 1.0 and seen["request"].preset == "fresca"


def test_asistente_devuelve_opciones_ambiguas_sin_calcular(monkeypatch):
    monkeypatch.setattr(move, "interpretar_frase", lambda _: {"destino_texto":"plaza", "modo":"peaton", "perfil":[], "entendido":"Ir a plaza", "fuente":"gemini"})
    monkeypatch.setattr(move.ruteador, "buscar_lugares", lambda *_a, **_k: [{"nombre":f"Plaza {i}"} for i in range(8)])
    result=move.asistente_move(move.AsistenteMOVEIn(texto="voy a la plaza"))
    assert len(result["opciones"]) == 4
    assert result["mensaje"]


def test_asistente_sugiere_lugares_si_no_hay_coincidencia(monkeypatch):
    monkeypatch.setattr(move, "interpretar_frase", lambda _: {"destino_texto":"sitio inexistente", "modo":"peaton", "perfil":[], "entendido":"Ir allá", "fuente":"fallback"})
    monkeypatch.setattr(move.ruteador, "buscar_lugares", lambda *_a, **_k: [])
    result=move.asistente_move(move.AsistenteMOVEIn(texto="ir a un sitio inexistente"))
    assert result["opciones"] == []
    assert len(result["sugerencias"]) == 3
