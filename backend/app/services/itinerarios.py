"""Planificador determinista de visitas y tramos peatonales frescos."""
from __future__ import annotations
import itertools,logging,math
from datetime import datetime,timedelta,time
from zoneinfo import ZoneInfo
from sqlalchemy import select
from app import config
from app.db import SessionLocal
from app.models import SitioTuristico,MarcaAliada
from app.services.ruteador import PuntoMOVE,calcular_comparativo
from app.services.gemini_ai import narrar_itinerario
logger=logging.getLogger(__name__);TZ=ZoneInfo("America/Bogota")
def _d(a,b,c,d):
 r=6371000;p1,p2=math.radians(a),math.radians(c);x=math.sin(math.radians(c-a)/2)**2+math.cos(p1)*math.cos(p2)*math.sin(math.radians(d-b)/2)**2;return 2*r*math.asin(math.sqrt(x))
def _abierto(s,dt):
 if not s.horario_apertura or not s.horario_cierre:return True
 try:
  a=time.fromisoformat(s.horario_apertura);b=time.fromisoformat(s.horario_cierre);return a<=dt.time()<b
 except ValueError:return True
def planificar(presupuesto_cop:int,tiempo_min:int,intereses:list[str],hora_inicio:datetime,punto_inicio:dict,movilidad:str="peaton"):
 if presupuesto_cop<0 or tiempo_min<1:raise ValueError("Presupuesto debe ser >=0 y tiempo >=1 minuto.")
 if movilidad not in {"peaton","moto","carro"}:raise ValueError("Movilidad debe ser peaton, moto o carro.")
 with SessionLocal() as s: sitios=s.scalars(select(SitioTuristico).order_by(SitioTuristico.id)).all();marcas=s.scalars(select(MarcaAliada).where(MarcaAliada.es_oasis.is_(True))).all()
 intereses_n={x.casefold() for x in intereses}; candidatos=[]
 for x in sitios:
  if x.costo_cop>presupuesto_cop or x.duracion_min>tiempo_min:continue
  if intereses_n and not any(i in (x.categoria+" "+x.nombre).casefold() for i in intereses_n):continue
  if not _abierto(x,hora_inicio):continue
  candidatos.append(x)
 inicio=(float(punto_inicio["lat"]),float(punto_inicio["lon"]))
 mejor=[];mejor_puntaje=-1;mejor_tiempo=0;mejor_costo=0
 # Enumeración exacta de subconjuntos para catálogo urbano pequeño.
 for n in range(1,min(len(candidatos),12)+1):
  for subset in itertools.combinations(candidatos,n):
   costo=sum(x.costo_cop for x in subset);visita=sum(x.duracion_min for x in subset)
   if costo>presupuesto_cop or costo>presupuesto_cop or visita>tiempo_min:continue
   orden=[];actual=inicio;rest=list(subset);dist=0
   while rest:
    x=min(rest,key=lambda y:_d(actual[0],actual[1],y.lat,y.lon));rest.remove(x);dist+=_d(actual[0],actual[1],x.lat,x.lon);orden.append(x);actual=(x.lat,x.lon)
   total_estimado=visita+dist/(4500/60)
   if total_estimado>tiempo_min:continue
   frescura=sum((2 if (x.techado or x.sombra) else 0)+(.5 if x.es_demo else 0) for x in orden)
   interes=sum(2 for x in orden if not intereses_n or any(i in (x.categoria+" "+x.nombre).casefold() for i in intereses_n))
   puntaje=len(orden)*5+interes+frescura-dist/3000
   if puntaje>mejor_puntaje:mejor,mejor_puntaje,mejor_tiempo,mejor_costo=orden,puntaje,total_estimado,costo
 llegada=hora_inicio;actual=inicio;paradas=[];tramos=[]
 for sitio in mejor:
  try:
   ruta=calcular_comparativo(PuntoMOVE(*actual),PuntoMOVE(sitio.lat,sitio.lon,sitio.nombre),"peaton",llegada,1.0,"fresca")
   tramo=ruta["ruta_recomendada"]
  except Exception as exc:logger.warning("Sin ruta MOVE a %s: %s",sitio.nombre,exc);continue
  llegada+=timedelta(minutes=tramo["duracion_min"])
  tramos.append({"desde":actual,"hasta":{"lat":sitio.lat,"lon":sitio.lon},"ruta":tramo,"pct_sombra":tramo["pct_sombra"],"comodidad":tramo["indice_comodidad_promedio"],"es_demo":tramo["es_demo"]})
  paradas.append({"sitio_id":sitio.id,"nombre":sitio.nombre,"categoria":sitio.categoria,"llegada":llegada.isoformat(),"costo_cop":sitio.costo_cop,"duracion_min":sitio.duracion_min,"techado":sitio.techado,"sombra":sitio.sombra,"descripcion_fuente":sitio.descripcion_historica,"es_demo":sitio.es_demo})
  llegada+=timedelta(minutes=sitio.duracion_min);actual=(sitio.lat,sitio.lon)
 total=sum(x["costo_cop"] for x in paradas);minutos=(llegada-hora_inicio).total_seconds()/60
 sugerencias=sorted([{"nombre":m.nombre,"tipo":m.tipo,"lat":m.lat,"lon":m.lon,"es_demo":m.es_demo} for m in marcas],key=lambda m:_d(actual[0],actual[1],m["lat"],m["lon"]))[:3]
 salida={"paradas":paradas,"tramos":tramos,"sugerencias_oasis":sugerencias,"resumen":{"presupuesto_cop":presupuesto_cop,"total_cop":total,"restante_cop":presupuesto_cop-total,"tiempo_max_min":tiempo_min,"tiempo_total_min":round(minutos,1)},"sin_resultados":not bool(paradas),"alternativas_gratuitas":[{"nombre":x.nombre,"categoria":x.categoria,"costo_cop":0,"es_demo":x.es_demo} for x in sitios if x.costo_cop==0][:5],"es_demo":any(x["es_demo"] for x in paradas) or any(t["es_demo"] for t in tramos)}
 if salida["resumen"]["total_cop"]>presupuesto_cop or salida["resumen"]["tiempo_total_min"]>tiempo_min:raise RuntimeError("El plan excede límites; se cancela para proteger presupuesto y tiempo.")
 salida["narrativa"]=narrar_itinerario(salida,paradas)
 return salida
