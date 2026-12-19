from datetime import datetime,timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from app.db import Base
from app.main import app
from app.models import Reporte
from app.routers import analytics
from app.services import gemini_ai
def test_kpis_filtrados_y_vacios(tmp_path,monkeypatch):
 e=create_engine(f"sqlite:///{(tmp_path/'a.db').as_posix()}");Base.metadata.create_all(e);sf=sessionmaker(e,expire_on_commit=False);monkeypatch.setattr(analytics,"SessionLocal",sf);monkeypatch.setattr(analytics,"obtener_clima",lambda _: {"es_demo":True,"is_day":0,"temperature_2m":22,"apparent_temperature":22,"relative_humidity_2m":60});monkeypatch.setattr(analytics,"calcular_indice_comodidad",lambda *a,**k:{"indice":75})
 with sf.begin() as s:s.add_all([Reporte(categoria="bache",estado="resuelto",lat=4.7,lon=-75.9,barrio="Centro",creado_en=datetime(2026,1,1,tzinfo=timezone.utc),resuelto_en=datetime(2026,1,2,tzinfo=timezone.utc),es_demo=False),Reporte(categoria="basura",estado="pendiente",lat=4.7,lon=-75.9,barrio="Norte",creado_en=datetime(2026,2,1,tzinfo=timezone.utc),es_demo=False)])
 with TestClient(app) as c:
  r=c.get("/api/analytics/kpis",params={"categoria":"bache"});assert r.status_code==200 and r.json()["total_reportes"]==1 and r.json()["estados"]["resuelto"]["porcentaje"]==100
  assert c.get("/api/analytics/kpis",params={"desde":"2030-01-01"}).json()["total_reportes"]==0
  assert c.get("/api/analytics/series").status_code==200
  assert c.get("/api/analytics/mapa-calor").status_code==200
 e.dispose()
def test_informe_fallback_sin_clave(monkeypatch):
 monkeypatch.setattr(gemini_ai,"GEMINI_API_KEY","");x=gemini_ai.redactar_informe_analytics({"total_reportes":0,"es_demo":False});assert x["fuente"]=="fallback" and "0" in x["resumen_ejecutivo"]
