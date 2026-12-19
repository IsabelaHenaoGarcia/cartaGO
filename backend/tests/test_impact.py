from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from sqlalchemy import create_engine,select,func
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from app.main import app
from app.db import Base
from app import db as database
from app.auth import crear_token
from app.models import Usuario,TransaccionPuntos,MarcaAliada,Promocion
from app.routers import impact
from app.services import puntos
import pytest
@pytest.fixture
def db(tmp_path,monkeypatch):
 e=create_engine(f"sqlite:///{(tmp_path/'impact.db').as_posix()}",connect_args={"check_same_thread":False});Base.metadata.create_all(e);sf=sessionmaker(e,expire_on_commit=False);monkeypatch.setattr(impact,"SessionLocal",sf);monkeypatch.setattr(puntos,"SessionLocal",sf);monkeypatch.setattr(database,"SessionLocal",sf)
 with sf.begin() as s:
  u=Usuario(alias="tester");m=MarcaAliada(nombre="Marca test",lat=4.7464,lon=-75.9117,es_demo=True);s.add_all([u,m]);s.flush();s.add(TransaccionPuntos(usuario_id=u.id,delta=100,motivo="seed",referencia="fixture",creado_en=datetime.now(timezone.utc)-timedelta(days=1)));p=Promocion(marca_id=m.id,titulo="Agua",costo_puntos=60,stock=1);s.add(p);s.flush();ids=(u.id,m.id,p.id)
 yield sf,ids;e.dispose()
def test_canje_sin_saldo_falla(db):
 sf,ids=db
 with sf.begin() as s:s.add(Usuario(alias="pobre"));s.flush();uid=s.scalar(select(Usuario.id).where(Usuario.alias=="pobre"))
 headers={"Authorization":f"Bearer {crear_token(uid,'ciudadano')}"}
 with TestClient(app) as c:r=c.post("/api/impact/canjear",headers=headers,json={"promocion_id":ids[2]})
 assert r.status_code==409
def test_stock_se_agota_y_saldo_deriva_del_libro(db):
 sf,ids=db
 headers={"Authorization":f"Bearer {crear_token(ids[0],'ciudadano')}"}
 with TestClient(app) as c:r=c.post("/api/impact/canjear",headers=headers,json={"promocion_id":ids[2]});assert r.status_code==200;assert c.post("/api/impact/canjear",headers=headers,json={"promocion_id":ids[2]}).status_code==409
 with sf() as s:assert s.scalar(select(func.sum(TransaccionPuntos.delta)).where(TransaccionPuntos.usuario_id==ids[0]))==40
def test_tope_diario_por_tipo(db):
 sf,ids=db
 for i in range(2):impact.otorgar_puntos(ids[0],"reporte_validado",f"r{i}")
 with pytest.raises(Exception):impact.otorgar_puntos(ids[0],"reporte_validado","r3")
def test_canjes_concurrentes_no_dejan_saldo_negativo(db):
 sf,ids=db
 with sf.begin() as s:s.add(Promocion(marca_id=ids[1],titulo="Otra",costo_puntos=60,stock=2));s.flush();pid=s.scalar(select(Promocion.id).where(Promocion.titulo=="Otra"))
 def request(_):
  headers={"Authorization":f"Bearer {crear_token(ids[0],'ciudadano')}"}
  with TestClient(app) as c:return c.post("/api/impact/canjear",headers=headers,json={"promocion_id":pid}).status_code
 with ThreadPoolExecutor(2) as pool:codes=list(pool.map(request,range(2)))
 with sf() as s:assert s.scalar(select(func.sum(TransaccionPuntos.delta)).where(TransaccionPuntos.usuario_id==ids[0]))>=0
