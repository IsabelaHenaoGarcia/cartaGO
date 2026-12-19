from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db import Base
from app.models import Reporte
from app.routers import vision as router
from app.services import vision
import pytest


@pytest.fixture
def contexto(monkeypatch,tmp_path):
    engine=create_engine(f"sqlite:///{(tmp_path/'vision_risk.db').as_posix()}");Base.metadata.create_all(engine)
    factory=sessionmaker(engine,expire_on_commit=False);monkeypatch.setattr(router,"SessionLocal",factory)
    monkeypatch.setattr(router,"invalidar_cache_penalizaciones",lambda:None)
    monkeypatch.setattr(vision.config,"UPLOADS_DIR",tmp_path/"uploads")
    yield factory,tmp_path
    engine.dispose()


def test_mapa_filtra_categoria_nivel_estado_bbox(monkeypatch, tmp_path):
    engine=create_engine(f"sqlite:///{(tmp_path/'mapa.db').as_posix()}");Base.metadata.create_all(engine)
    factory=sessionmaker(engine,expire_on_commit=False);monkeypatch.setattr(router,"SessionLocal",factory)
    with factory.begin() as s:
        s.add_all([Reporte(categoria="bache",urgencia="alta",estado="pendiente",descripcion="Hueco",lat=4.746,lon=-75.912,riesgo_puntaje=80,riesgo_nivel="critico",es_demo=True),
                   Reporte(categoria="basura",urgencia="baja",estado="resuelto",descripcion="Residuos",lat=4.75,lon=-75.91,riesgo_puntaje=10,riesgo_nivel="bajo",es_demo=False)])
    try:
        with TestClient(app) as c:
            r=c.get("/api/vision/mapa",params={"categoria":"bache","nivel":"critico","estado":"pendiente","bbox":"-75.92,4.74,-75.90,4.76"})
        assert r.status_code==200 and len(r.json()["resultados"])==1
        assert r.json()["resultados"][0]["riesgo_puntaje"]==80
    finally:engine.dispose()


def test_creacion_reporte_guarda_riesgo_y_confirma_recalcula(contexto, monkeypatch):
    import io
    from PIL import Image, ImageDraw
    factory,_=contexto
    monkeypatch.setattr(vision,"clasificar_imagen",lambda _: {"foto_valida":True,"categoria":"bache","urgencia":"alta","descripcion":"Hueco","confianza":.9,"motivo_urgencia":"","fuente":"fallback","es_demo":False})
    primera=Image.new("RGB",(128,128),"white");draw=ImageDraw.Draw(primera)
    for y in range(0,128,32):
        for x in range(0,128,32):
            if (x//32+y//32)%2==0:draw.rectangle((x,y,x+31,y+31),fill="black")
    segunda=Image.new("RGB",(128,128),"black");ImageDraw.Draw(segunda).line((0,0,127,127),fill="white",width=28)
    primera_io=io.BytesIO();primera.save(primera_io,format="JPEG")
    segunda_io=io.BytesIO();segunda.save(segunda_io,format="JPEG")
    assert vision.validar_imagen(primera_io.getvalue())[1] != vision.validar_imagen(segunda_io.getvalue())[1]
    with TestClient(app) as c:
        first=c.post("/api/vision/reportes",data={"lat":4.7464,"lon":-75.9117,"alias":"riesgo_test"},files={"archivo":("a.jpg",primera_io.getvalue(),"image/jpeg")}).json()
        assert first["riesgo_puntaje"]>0
        created=datetime.fromisoformat(first["creado_en"])
        with factory.begin() as s:
            row=s.get(Reporte,first["id"]);row.creado_en=created;row.riesgo_puntaje=first["riesgo_puntaje"]
        # Confirmar con otra imagen diferente y dentro de 40 m.
        second=c.post("/api/vision/reportes",data={"lat":4.7464,"lon":-75.9117,"alias":"riesgo_test"},files={"archivo":("b.jpg",segunda_io.getvalue(),"image/jpeg")})
        assert second.status_code==200 and second.json()["duplicado"]
        assert second.json()["confirmaciones"]==1 and second.json()["riesgo_puntaje"]>=first["riesgo_puntaje"]
