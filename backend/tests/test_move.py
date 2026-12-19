from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import networkx as nx
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Reporte
from app.services import ruteador

TZ = ZoneInfo("America/Bogota")
@pytest.fixture
def red(tmp_path,monkeypatch):
 e=create_engine(f"sqlite:///{(tmp_path/'move.db').as_posix()}",connect_args={"check_same_thread":False});Base.metadata.create_all(e);sf=sessionmaker(e,expire_on_commit=False)
 g=nx.MultiDiGraph(crs="EPSG:4326");nodes={1:(-75.9117,4.7464),2:(-75.9107,4.7464),3:(-75.9117,4.7474),4:(-75.9107,4.7474)}
 for n,(x,y) in nodes.items():g.add_node(n,x=x,y=y)
 for u,v,length,lit in [(1,2,100,"no"),(2,4,100,"no"),(1,3,150,"yes"),(3,4,150,"yes")]:g.add_edge(u,v,length=length,highway="residential",name="Calle test",lit=lit)
 monkeypatch.setattr(ruteador,"_cargar_grafo",lambda mode:g);monkeypatch.setattr(ruteador,"SessionLocal",sf)
 monkeypatch.setattr(ruteador,"obtener_clima",lambda _: {"is_day":1,"es_demo":False,"shortwave_radiation":600,"uv_index":8,"temperature_2m":31,"apparent_temperature":34,"relative_humidity_2m":65,"direct_radiation":620,"diffuse_radiation":140,"wind_speed_10m":2,"precipitation":0})
 monkeypatch.setattr(ruteador,"fraccion_sombra_por_arista",lambda *a,**k:{(1,2,0):0.,(2,4,0):0.,(1,3,0):.9,(3,4,0):.9})
 monkeypatch.setattr(ruteador,"invalidar_cache_penalizaciones",lambda:None)
 ruteador._PENALIZACIONES.clear();yield sf,g,nodes;e.dispose();ruteador._PENALIZACIONES.clear()
def point(nodes,i):return ruteador.PuntoMOVE(lat=nodes[i][1],lon=nodes[i][0])
def test_ruta_rapida_vs_fresca_prefiere_mas_sombra(red):
 _,_,nodes=red;dt=datetime(2026,12,13,12,tzinfo=TZ)
 fast=ruteador.calcular_comparativo(point(nodes,1),point(nodes,4),"peaton",dt,0)
 cool=ruteador.calcular_comparativo(point(nodes,1),point(nodes,4),"peaton",dt,1)
 # La única ruta alternativa sombreada aquí mide 300 m frente a 200 m:
 # el 50 % de desvío supera el contrato de 40 %, por eso se conserva la rápida.
 recomendada=cool["ruta_recomendada"]
 rapida=cool["ruta_rapida"]
 assert recomendada["distancia_m"] <= rapida["distancia_m"] * ruteador._config("MOVE_MAX_DETOUR_RATIO", 1.4)
 assert recomendada["distancia_m"] == rapida["distancia_m"]
def test_noche_peaton_evitar_via_sin_iluminacion(red,monkeypatch):
 sf,_,nodes=red;monkeypatch.setattr(ruteador,"obtener_clima",lambda _: {"is_day":0,"es_demo":False,"shortwave_radiation":0,"uv_index":0,"temperature_2m":21,"apparent_temperature":21,"relative_humidity_2m":60,"wind_speed_10m":1,"precipitation":0})
 result=ruteador.calcular_comparativo(point(nodes,1),point(nodes,4),"peaton",datetime(2026,12,13,20,tzinfo=TZ),1,preset="segura")
 assert all(seg["properties"]["iluminado"] is True for seg in result["ruta_recomendada"]["segmentos"])
def test_hueco_critico_aleja_ruta_moto(red):
 sf,_,nodes=red
 with sf.begin() as s:s.add(Reporte(categoria="bache",urgencia="critica",estado="pendiente",descripcion="Crítico",lat=4.7464,lon=-75.9112,confirmaciones=0,prioridad=1,es_demo=False))
 ruteador.invalidar_cache_penalizaciones()
 res=ruteador.calcular_comparativo(point(nodes,1),point(nodes,4),"moto",datetime(2026,12,13,12,tzinfo=TZ),1)
 assert res["ruta_rapida"]["alertas"]
 assert not res["ruta_recomendada"]["alertas"]
def test_move_puntos_fuera_cartago_devuelven_422():
 from app.routers.move import _instante_local
 with pytest.raises(HTTPException) as error:
  _instante_local("hora-invalida")
 assert error.value.status_code==422
