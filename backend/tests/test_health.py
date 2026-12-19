from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_responde_json_sin_exponer_credenciales():
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["estado"] == "ok"
    assert payload["base_datos"]["estado"] == "ok"
    assert isinstance(payload["archivos_datos"], dict)
    assert isinstance(payload["gemini"]["configurada"], bool)
    assert payload["gemini"]["modelo_configurado"]
    assert payload["gemini"]["ultima_llamada"] is None or payload["gemini"]["ultima_llamada"]["estado"] in {"respondio", "fallback"}
    assert payload["version"]
    # Health informa si hay clave configurada, nunca su contenido.
    assert "GEMINI_API_KEY" not in response.text

def test_contrato_api_refleja_todas_las_rutas_openapi():
    from pathlib import Path
    from app.main import app
    contrato=Path(__file__).resolve().parents[1]/"docs"/"API_CONTRATO.md"
    paths=app.openapi()["paths"]
    assert contrato.is_file()
    contenido=contrato.read_text(encoding="utf-8")
    for path,methods in paths.items():
        for method in methods:
            if method in {"get","post","patch","put","delete"}:
                assert f"`{method.upper()} {path}`" in contenido
