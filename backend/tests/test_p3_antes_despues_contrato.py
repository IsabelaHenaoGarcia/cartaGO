from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.main import app
from app.models import MarcaAliada, Patrocinio, Reporte
from app.routers import analytics, vision


def test_detalle_y_analytics_exponen_fotos_verificacion_y_patrono(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'p3.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(vision, "SessionLocal", factory)
    monkeypatch.setattr(analytics, "SessionLocal", factory)
    with factory.begin() as session:
        marca = MarcaAliada(nombre="Café demo", tipo="café", lat=4.74, lon=-75.91, es_demo=True)
        session.add(marca)
        session.flush()
        reporte = Reporte(categoria="bache", urgencia="alta", estado="resuelto", descripcion="Hueco", lat=4.74, lon=-75.91,
                          foto_antes="antes.jpg", foto_despues="despues.jpg", es_demo=True,
                          verificacion_gemini=True, verificacion_motivo="La vía se ve reparada.", verificacion_fuente="gemini",
                          creado_en=datetime.now(timezone.utc), resuelto_en=datetime.now(timezone.utc))
        session.add(reporte)
        session.flush()
        session.add(Patrocinio(marca_id=marca.id, reporte_id=reporte.id, descripcion="Apoyo a la reparación", estado="completado", lat=4.74, lon=-75.91))
        reporte_id = reporte.id
    try:
        with TestClient(app) as client:
            detail = client.get(f"/api/vision/reportes/{reporte_id}")
            gallery = client.get("/api/analytics/antes-despues")
        assert detail.status_code == 200 and gallery.status_code == 200
        row = gallery.json()["resultados"][0]
        assert detail.json()["foto_antes"] == "/uploads/antes.jpg"
        assert row["foto_despues"] == "/uploads/despues.jpg"
        assert row["verificacion"] == {"verificado": True, "motivo": "La vía se ve reparada.", "generado_por_ia": True}
        assert detail.json()["patrocinador"]["nombre"] == "Café demo"
        assert row["patrocinador"]["nombre"] == "Café demo"
    finally:
        engine.dispose()


def test_verificacion_legacy_no_afirma_revision_gemini():
    from types import SimpleNamespace
    reporte = SimpleNamespace(id=1, usuario_id=None, categoria="bache", urgencia="baja", estado="resuelto", descripcion="",
        lat=4.74, lon=-75.91, barrio=None, foto_antes="antes.jpg", foto_despues="despues.jpg", confirmaciones=0,
        prioridad=1, riesgo_puntaje=10, riesgo_nivel="bajo", riesgo_desglose="{}", explicacion={}, es_demo=True,
        creado_en=datetime.now(timezone.utc), resuelto_en=datetime.now(timezone.utc), verificacion_gemini=None,
        verificacion_motivo=None, verificacion_fuente=None)
    result = vision.serializar(reporte)["verificacion"]
    assert result["verificado"] is None
    assert result["generado_por_ia"] is False
