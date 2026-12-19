from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import db as database
from app.auth import crear_token
from app.db import Base
from app.main import app
from app.models import Reporte, Usuario
from app.routers import vision


def test_confirmacion_persiste_riesgo_invalida_cache_y_devuelve_mapa(monkeypatch, tmp_path):
    engine=create_engine(f"sqlite:///{(tmp_path/'confirmar.db').as_posix()}");Base.metadata.create_all(engine)
    factory=sessionmaker(engine,expire_on_commit=False);monkeypatch.setattr(vision,"SessionLocal",factory);monkeypatch.setattr(database,"SessionLocal",factory)
    invalidaciones=[];monkeypatch.setattr(vision,"invalidar_cache_penalizaciones",lambda:invalidaciones.append(True))
    with factory.begin() as s:
        user=Usuario(alias="vecina");s.add(user);s.flush();uid=user.id
        report=Reporte(categoria="bache",urgencia="alta",estado="pendiente",descripcion="Hueco en la calle",lat=4.7464,lon=-75.9117,confirmaciones=0,prioridad=1,es_demo=True);s.add(report);s.flush();rid=report.id
    try:
        with TestClient(app) as client:
            response=client.post(f"/api/vision/reportes/{rid}/confirmar",headers={"Authorization":f"Bearer {crear_token(uid,'ciudadano')}"})
        assert response.status_code==200
        body=response.json()
        assert set(body)=={"id","lat","lon","categoria","riesgo_nivel","riesgo_puntaje","estado","urgencia","descripcion","foto","es_demo"}
        with factory() as s:
            saved=s.get(Reporte,rid);assert saved.confirmaciones==1 and saved.riesgo_puntaje>0
        assert invalidaciones
    finally:engine.dispose()


def test_no_permite_repeticion_ni_confirmar_reporte_propio(monkeypatch, tmp_path):
    engine=create_engine(f"sqlite:///{(tmp_path/'confirmar_errores.db').as_posix()}");Base.metadata.create_all(engine)
    factory=sessionmaker(engine,expire_on_commit=False);monkeypatch.setattr(vision,"SessionLocal",factory);monkeypatch.setattr(database,"SessionLocal",factory);monkeypatch.setattr(vision,"invalidar_cache_penalizaciones",lambda:None)
    with factory.begin() as s:
        owner=Usuario(alias="autor");other=Usuario(alias="otra");s.add_all([owner,other]);s.flush();oid,uid=owner.id,other.id
        own=Reporte(usuario_id=oid,categoria="bache",estado="pendiente",urgencia="baja",lat=4.746,lon=-75.911,es_demo=False);s.add(own)
        done=Reporte(categoria="basura",estado="resuelto",urgencia="baja",lat=4.747,lon=-75.912,es_demo=False);s.add(done);s.flush();own_id,done_id=own.id,done.id
    try:
        with TestClient(app) as client:
            own_headers={"Authorization":f"Bearer {crear_token(oid,'ciudadano')}"}
            other_headers={"Authorization":f"Bearer {crear_token(uid,'ciudadano')}"}
            assert client.post(f"/api/vision/reportes/{own_id}/confirmar",headers=own_headers).status_code==409
            assert client.post(f"/api/vision/reportes/{own_id}/confirmar",headers=other_headers).status_code==200
            assert client.post(f"/api/vision/reportes/{own_id}/confirmar",headers=other_headers).status_code==409
            assert client.post(f"/api/vision/reportes/{done_id}/confirmar",headers=other_headers).status_code==409
            assert client.post("/api/vision/reportes/999999/confirmar",headers=other_headers).status_code==404
    finally:engine.dispose()
