"""Flujo transversal aislado: Vision → libro mayor/canje → resolución → Analytics."""
import io
from PIL import Image,ImageDraw
import networkx as nx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app import auth,db
from app.db import Base
from app.auth import crear_token
from app.models import Usuario,MarcaAliada,Promocion
from app.routers import vision,impact,analytics
from app.services import puntos
from app.services import vision as vision_service
from app.services import ruteador

def imagen(color):
 im=Image.new("RGB",(32,32),color);draw=ImageDraw.Draw(im)
 for x in range(0,32,4):draw.rectangle((x,0,x+1,31),fill="black" if x%8==0 else "white")
 b=io.BytesIO();im.save(b,"JPEG");return b.getvalue()

def test_ciclo_reporta_duplica_puntos_canjea_resuelve_y_mide(tmp_path,monkeypatch):
 e=create_engine(f"sqlite:///{(tmp_path/'cycle.db').as_posix()}",connect_args={"check_same_thread":False});Base.metadata.create_all(e);sf=sessionmaker(e,expire_on_commit=False)
 for module in (vision,impact,analytics,puntos,db):monkeypatch.setattr(module,"SessionLocal",sf)
 monkeypatch.setattr(ruteador,"SessionLocal",sf)
 g=nx.MultiDiGraph(crs="EPSG:4326")
 nodes={1:(-75.9117,4.7464),2:(-75.9107,4.7464),3:(-75.9117,4.7474),4:(-75.9107,4.7474)}
 for n,(x,y) in nodes.items():g.add_node(n,x=x,y=y)
 for u,v,l in [(1,2,100),(2,4,100),(1,3,150),(3,4,150)]:g.add_edge(u,v,length=l,highway="residential",name="Calle Test",lit="yes")
 monkeypatch.setattr(ruteador,"_cargar_grafo",lambda modo:g)
 monkeypatch.setattr(ruteador,"obtener_clima",lambda _: {"is_day":1,"es_demo":False,"shortwave_radiation":500,"uv_index":6,"temperature_2m":27,"apparent_temperature":29,"relative_humidity_2m":60,"direct_radiation":300,"diffuse_radiation":100,"wind_speed_10m":2,"precipitation":0})
 shadows={(1,2,0):0.0,(2,4,0):0.0,(1,3,0):0.9,(3,4,0):0.9};monkeypatch.setattr(ruteador,"fraccion_sombra_por_arista",lambda *a,**k:shadows)
 monkeypatch.setattr(vision,"invalidar_cache_penalizaciones",lambda:None)
 monkeypatch.setattr(vision_service,"clasificar_imagen",lambda _: {"foto_valida":True,"categoria":"bache","urgencia":"critica","descripcion":"Bache visible","confianza":.99,"motivo_urgencia":"Riesgo vial","fuente":"gemini","es_demo":False})
 hashes=iter(["hash-before","hash-confirmation","hash-after"]);monkeypatch.setattr(vision_service,"validar_imagen",lambda _: ("image/jpeg",next(hashes)))
 monkeypatch.setattr(vision_service,"verificar_reparacion",lambda a,b:{"reparado":True,"confianza":.99,"descripcion":"Cambio visible","fuente":"gemini"})
 monkeypatch.setattr(analytics,"obtener_clima",lambda _: {"is_day":0,"es_demo":False,"temperature_2m":22,"apparent_temperature":22,"relative_humidity_2m":60})
 monkeypatch.setattr(analytics,"calcular_indice_comodidad",lambda *a,**k:{"indice":80})
 with sf.begin() as s:
  u=Usuario(alias="cycle");m=MarcaAliada(nombre="Oasis ciclo",lat=4.7464,lon=-75.9117,es_oasis=True);s.add_all([u,m]);s.flush();uid,mid=u.id,m.id;s.add(Promocion(marca_id=mid,titulo="Agua",costo_puntos=10,stock=2))
 with sf() as s:pid=s.query(Promocion.id).scalar()
 headers={"Authorization":f"Bearer {crear_token(uid,'ciudadano')}"}
 calls=[];monkeypatch.setattr(vision,"invalidar_cache_penalizaciones",lambda:calls.append(True))
 with TestClient(app) as c:
  a=c.post("/api/vision/reportes",headers=headers,data={"lat":4.7464,"lon":-75.9112},files={"archivo":("a.jpg",imagen("red"),"image/jpeg")});assert a.status_code==200;rid=a.json()["id"]
  dup=c.post("/api/vision/reportes",headers=headers,data={"lat":4.74641,"lon":-75.9112},files={"archivo":("b.jpg",imagen("blue"),"image/jpeg")});assert dup.status_code==200 and dup.json()["duplicado"] and dup.json()["puntos_saldo"] is not None
  route=c.post("/api/move/ruta",json={"origen":{"lat":nodes[1][1],"lon":nodes[1][0]},"destino":{"lat":nodes[4][1],"lon":nodes[4][0]},"modo":"moto","hora":"2026-12-13T12:00:00-05:00","preferencia":1.0});assert route.status_code==200;assert route.json()["ruta_rapida"]["alertas"];assert route.json()["ruta_recomendada"]["distancia_m"]>=route.json()["ruta_rapida"]["distancia_m"]
  award=impact.otorgar_puntos(uid,"reporte_validado","cycle-report");assert award["saldo"]>0
  canje=c.post("/api/impact/canjear",headers=headers,json={"promocion_id":pid});assert canje.status_code==200
  res=c.post(f"/api/vision/reportes/{rid}/resolucion",files={"archivo":("after.jpg",imagen("green"),"image/jpeg")});assert res.status_code==200 and res.json()["estado"]=="resuelto"
  kpi=c.get("/api/analytics/kpis").json();assert kpi["total_reportes"]==1 and kpi["estados"]["resuelto"]["cantidad"]==1
 assert calls and dup.json()["confirmaciones"]==1
 e.dispose()
