from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo
import pytest
from app.services import itinerarios
TZ=ZoneInfo("America/Bogota")
def fake_site(i,name,cat,cost,dur,open="00:00",close="23:59",cover=False):return SimpleNamespace(id=i,nombre=name,categoria=cat,costo_cop=cost,duracion_min=dur,horario_apertura=open,horario_cierre=close,techado=cover,sombra=cover,descripcion_historica="Dato demo; verificar.",es_demo=True,lat=4.746+i*.001,lon=-75.911)
def setup(monkeypatch,sites):
 class S:
  def __enter__(self):return self
  def __exit__(self,*a):pass
  def scalars(self,q):return SimpleNamespace(all=lambda:sites if "sitios" in str(q) else [])
 monkeypatch.setattr(itinerarios,"SessionLocal",lambda:S());monkeypatch.setattr(itinerarios,"calcular_comparativo",lambda *a,**k:{"ruta_recomendada":{"duracion_min":4,"pct_sombra":60,"indice_comodidad_promedio":75,"es_demo":True}});monkeypatch.setattr(itinerarios,"narrar_itinerario",lambda a,b:{"pasos":[],"fuente":"plantilla"})
def test_respeta_presupuesto_y_tiempo(monkeypatch):
 sites=[fake_site(1,"Museo","museo",2000,30),fake_site(2,"Parque","parque",0,20)];setup(monkeypatch,sites);r=itinerarios.planificar(0,90,["parque"],datetime(2026,12,13,8,tzinfo=TZ),{"lat":4.7464,"lon":-75.9117});assert r["resumen"]["total_cop"]<=0 and r["resumen"]["tiempo_total_min"]<=90
def test_presupuesto_cero_propone_alternativas(monkeypatch):
 setup(monkeypatch,[fake_site(1,"Museo","museo",1000,20),fake_site(2,"Parque","parque",0,20)]);r=itinerarios.planificar(0,90,[],datetime(2026,12,13,8,tzinfo=TZ),{"lat":4.7464,"lon":-75.9117});assert r["alternativas_gratuitas"]
def test_filtra_horario_e_interes(monkeypatch):
 setup(monkeypatch,[fake_site(1,"Museo","museo",0,20,"09:00","17:00"),fake_site(2,"Parque","parque",0,20)]);r=itinerarios.planificar(0,90,["museo"],datetime(2026,12,13,8,tzinfo=TZ),{"lat":4.7464,"lon":-75.9117});assert not r["paradas"]
def test_intereses_sin_resultados(monkeypatch):
 setup(monkeypatch,[fake_site(1,"Parque","parque",0,20)]);r=itinerarios.planificar(0,60,["astronomía"],datetime(2026,12,13,8,tzinfo=TZ),{"lat":4.7464,"lon":-75.9117});assert r["sin_resultados"]
