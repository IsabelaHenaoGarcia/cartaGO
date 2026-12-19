import json
import io
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.main import app
from app.models import Reporte
from app.routers.vision import explicacion_reporte
from app.routers import vision as router
from app.services import vision


def reporte_con_explicacion(datos, *, nivel="alto", puntaje=68):
    return SimpleNamespace(
        riesgo_desglose=json.dumps(datos, ensure_ascii=False),
        riesgo_nivel=nivel,
        riesgo_puntaje=puntaje,
    )


def test_explicacion_de_reporte_separa_vision_y_factores_python():
    reporte = reporte_con_explicacion({
        "detectado": ["poste sin luz", "vía peatonal"],
        "razon_ia": "Se observa una luminaria apagada.",
        "generado_por_ia": True,
        "factores": [{"etiqueta": "Hora nocturna", "peso": 12, "porcentaje": 18}],
    })

    explicacion = explicacion_reporte(reporte)

    assert explicacion == {
        "detectado": ["poste sin luz", "vía peatonal"],
        "contexto": [{"etiqueta": "Hora nocturna", "peso": 12, "porcentaje": 18}],
        "razon": "Se observa una luminaria apagada.",
        "conclusion": "Riesgo alto",
        "puntaje": 68,
        "generado_por_ia": True,
    }


def test_explicacion_duplicada_indica_apoyo_y_riesgo_actualizado():
    reporte = reporte_con_explicacion({"detectado": [], "factores": []}, nivel="critico", puntaje=82)

    explicacion = explicacion_reporte(reporte, duplicado=True)

    assert explicacion["razon"] == "Ya estaba reportado: sumaste tu apoyo, el riesgo sube a critico."
    assert explicacion["conclusion"] == "Riesgo critico"
    assert explicacion["puntaje"] == 82


def test_explicacion_legacy_no_inventa_detecciones_ni_origen_ia():
    explicacion = explicacion_reporte(reporte_con_explicacion({"categoria": 18}, nivel="medio", puntaje=39))

    assert explicacion["detectado"] == []
    assert explicacion["generado_por_ia"] is False
    assert explicacion["contexto"] == []


def test_creacion_duplicado_y_detalle_exponen_explicacion(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'explicabilidad.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(router, "SessionLocal", factory)
    monkeypatch.setattr(router, "invalidar_cache_penalizaciones", lambda: None)
    monkeypatch.setattr(vision.config, "UPLOADS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(vision, "clasificar_imagen", lambda _data: {
        "foto_valida": True, "categoria": "bache", "urgencia": "alta",
        "descripcion": "Hueco profundo", "confianza": 0.9,
        "motivo_urgencia": "Puede afectar el paso", "elementos_detectados": ["hueco profundo", "asfalto roto"],
        "razon": "Se observa un hueco profundo en el pavimento.", "fuente": "gemini", "es_demo": False,
    })
    primera = Image.new("RGB", (128, 128), "white")
    ImageDraw.Draw(primera).rectangle((24, 28, 100, 96), fill="black")
    segunda = Image.new("RGB", (128, 128), "white")
    ImageDraw.Draw(segunda).line((0, 0, 127, 127), fill="black", width=25)
    buffers = []
    for image in (primera, segunda):
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG")
        buffers.append(buffer.getvalue())
    try:
        with TestClient(app) as client:
            first = client.post("/api/vision/reportes", data={"lat": 4.7464, "lon": -75.9117, "alias": "explica_test"},
                                files={"archivo": ("primera.jpg", buffers[0], "image/jpeg")})
            assert first.status_code == 200
            created = first.json()
            assert created["explicacion"]["detectado"] == ["hueco profundo", "asfalto roto"]
            assert created["explicacion"]["generado_por_ia"] is True
            assert created["explicacion"]["contexto"]

            duplicate = client.post("/api/vision/reportes", data={"lat": 4.7464, "lon": -75.9117, "alias": "explica_test"},
                                    files={"archivo": ("segunda.jpg", buffers[1], "image/jpeg")})
            assert duplicate.status_code == 200
            assert duplicate.json()["explicacion"]["razon"].startswith("Ya estaba reportado: sumaste tu apoyo")

            detail = client.get(f"/api/vision/reportes/{created['id']}")
            assert detail.status_code == 200
            assert detail.json()["explicacion"]["puntaje"] == detail.json()["riesgo_puntaje"]
    finally:
        engine.dispose()
