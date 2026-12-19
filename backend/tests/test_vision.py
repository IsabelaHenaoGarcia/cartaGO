from __future__ import annotations
import io
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.db import Base
from app.models import Reporte
from app.routers import vision as router
from app.services import vision

def jpeg(color="red", size=(32,32)):
 b=io.BytesIO();Image.new("RGB",size,color).save(b,format="JPEG");return b.getvalue()

@pytest.fixture
def contexto(tmp_path,monkeypatch):
 engine=create_engine(f"sqlite:///{(tmp_path/'vision.db').as_posix()}");Base.metadata.create_all(engine);factory=sessionmaker(engine,expire_on_commit=False)
 monkeypatch.setattr(router,"SessionLocal",factory);monkeypatch.setattr(router,"invalidar_cache_penalizaciones",lambda:None);monkeypatch.setattr(vision.config,"UPLOADS_DIR",tmp_path/"uploads");monkeypatch.setattr(vision.config,"GEMINI_API_KEY","mock")
 yield factory,tmp_path
 engine.dispose()

def test_clasificacion_gemini_simulada(monkeypatch):
 class R:text='{"foto_valida":true,"categoria":"bache","urgencia":"alta","descripcion":"Hueco visible","confianza":0.92,"motivo_urgencia":"Afecta el paso"}'
 class Models:
  def generate_content(self,**kw):return R()
 class Client:
  models=Models()
  def __init__(self,**kw):pass
  def close(self):pass
 import google.genai
 monkeypatch.setattr(google.genai,"Client",Client)
 assert vision.clasificar_imagen(jpeg())["categoria"]=="bache"

@pytest.mark.parametrize("offset,duplicado",[(39,True),(41,False)])
def test_duplicado_por_distancia(offset,duplicado,contexto,monkeypatch):
 factory,tmp=contexto; monkeypatch.setattr(vision,"clasificar_imagen",lambda _: {"foto_valida":True,"categoria":"bache","urgencia":"media","descripcion":"bache","confianza":.9,"motivo_urgencia":"","fuente":"gemini","es_demo":False})
 lat=4.7464; lon=-75.9117+offset/(111320*__import__('math').cos(__import__('math').radians(lat)))
 with factory.begin() as s:s.add(Reporte(categoria="bache",urgencia="baja",estado="pendiente",descripcion="existente",lat=lat,lon=-75.9117,confirmaciones=0,prioridad=1,es_demo=False))
 with TestClient(app) as c:r=c.post("/api/vision/reportes",data={"lat":lat,"lon":lon,"alias":"vision_test"},files={"archivo":("a.jpg",jpeg(),"image/jpeg")})
 assert r.status_code==200 and r.json()["duplicado"] is duplicado

def test_imagen_invalida_rechazada(contexto):
 with TestClient(app) as c:r=c.post("/api/vision/reportes",data={"lat":4.7464,"lon":-75.9117,"alias":"vision_test"},files={"archivo":("x.jpg",b"no es imagen","image/jpeg")})
 assert r.status_code==415

def test_hash_perceptual_rechaza_reuso(contexto,monkeypatch):
 factory,tmp=contexto; monkeypatch.setattr(vision,"clasificar_imagen",lambda _: {"foto_valida":True,"categoria":"bache","urgencia":"baja","descripcion":"bache","confianza":.9,"motivo_urgencia":"","fuente":"gemini","es_demo":False})
 body=jpeg()
 with TestClient(app) as c:
  assert c.post("/api/vision/reportes",data={"lat":4.7464,"lon":-75.9117,"alias":"vision_test"},files={"archivo":("a.jpg",body,"image/jpeg")}).status_code==200
  assert c.post("/api/vision/reportes",data={"lat":4.80,"lon":-75.80,"alias":"vision_test"},files={"archivo":("b.jpg",body,"image/jpeg")}).status_code==409

@pytest.mark.parametrize("reparado,estado",[(True,"resuelto"),(False,"pendiente")])
def test_resolucion_verificada_o_rechazada(reparado,estado,contexto,monkeypatch):
 factory,tmp=contexto; monkeypatch.setattr(vision,"clasificar_imagen",lambda _: {"foto_valida":True,"categoria":"bache","urgencia":"baja","descripcion":"bache","confianza":.9,"motivo_urgencia":"","fuente":"gemini","es_demo":False});monkeypatch.setattr(vision,"verificar_reparacion",lambda a,b:{"reparado":reparado,"confianza":.95,"descripcion":"simulado","fuente":"gemini"})
 with TestClient(app) as c:
  created=c.post("/api/vision/reportes",data={"lat":4.7464,"lon":-75.9117,"alias":"vision_test"},files={"archivo":("a.jpg",jpeg(),"image/jpeg")}).json();res=c.post(f"/api/vision/reportes/{created['id']}/resolucion",files={"archivo":("despues.jpg",jpeg("green"),"image/jpeg")});assert res.status_code==200 and res.json()["estado"]==estado

def test_fallback_sin_gemini_mantiene_revision(monkeypatch):
 monkeypatch.setattr(vision.config,"GEMINI_API_KEY","");assert vision.clasificar_imagen(jpeg())["fuente"]=="fallback"
