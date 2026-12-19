"""Indicadores, series, mapas y exportaciones de transparencia."""
from __future__ import annotations
import csv,io,json,hashlib,logging
from datetime import date,datetime,time,timezone
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select,func,case
from app import config
from app.db import SessionLocal
from app.models import Reporte,Patrocinio,Canje,Usuario,Barrio,MarcaAliada
from app.services.clima import obtener_clima
from app.services.comodidad import calcular_indice_comodidad
from app.services.gemini_ai import redactar_informe_analytics
logger=logging.getLogger(__name__);router=APIRouter(prefix="/api/analytics",tags=["SOMBRA ANALYTICS & TRANSPARENCY"])
class InformeIn(BaseModel): filtros:dict[str,str|None]={}
def filtros_q(q,desde,hasta,barrio,categoria):
 if desde:q=q.where(Reporte.creado_en>=datetime.combine(desde,time.min,tzinfo=timezone.utc))
 if hasta:q=q.where(Reporte.creado_en<datetime.combine(hasta,time.max,tzinfo=timezone.utc))
 if barrio:q=q.where(Reporte.barrio.ilike(f"%{barrio}%"))
 if categoria:q=q.where(Reporte.categoria==categoria)
 return q
def datos(desde=None,hasta=None,barrio=None,categoria=None):
 with SessionLocal() as s:
  rs=s.scalars(filtros_q(select(Reporte),desde,hasta,barrio,categoria)).all(); total=len(rs)
  estados={e:sum(r.estado==e for r in rs) for e in ("resuelto","pendiente","en_proceso")}
  tiempos=[(r.resuelto_en.replace(tzinfo=timezone.utc)-r.creado_en.replace(tzinfo=timezone.utc)).total_seconds()/3600 for r in rs if r.estado=="resuelto" and r.resuelto_en and r.creado_en]
  cats={}
  for r in rs:cats[r.categoria]=cats.get(r.categoria,0)+1
  patrocinio=s.scalars(select(Patrocinio).where(Patrocinio.estado=="completado")).all();arboles=sum(max(0,p.arboles) for p in patrocinio)
  canjes=s.scalar(select(func.count()).select_from(Canje).where(Canje.estado.in_(("generado","usado")))) or 0
  activos=s.scalar(select(func.count(func.distinct(Reporte.usuario_id))).where(Reporte.usuario_id.is_not(None))) or 0
  barrios=s.scalars(select(Barrio).order_by(Barrio.nombre)).all()
 clima=obtener_clima(datetime.now(timezone.utc));indice=calcular_indice_comodidad(clima,False)["indice"]
 # Estimación exploratoria: 0.02 °C por árbol; no equivale a medición ambiental.
 grados=round(arboles*0.02,2)
 return {"total_reportes":total,"estados":{k:{"cantidad":v,"porcentaje":round(v*100/total,1) if total else 0} for k,v in estados.items()},"tiempo_promedio_resolucion_horas":round(sum(tiempos)/len(tiempos),1) if tiempos else None,"por_categoria":cats,"arboles_patrocinados_completados":arboles,"canjes_realizados":canjes,"usuarios_activos_con_reportes":activos,"indice_comodidad_hora_consulta":indice,"barrios":[{"nombre":b.nombre,"lat":b.centroide_lat,"lon":b.centroide_lon,"es_aproximado":b.es_aproximado} for b in barrios],"estimacion_calor_reducido_c":{"valor":grados,"es_estimacion":True,"metodologia":"0.02 °C por árbol reportado en patrocinios completados; proxy ilustrativo, no medición ni simulación microclimática."},"es_demo":any(r.es_demo for r in rs) or bool(clima.get("es_demo")),"fuente_clima":clima.get("fuente")}
def params(desde,hasta,barrio,categoria):return {"desde":desde,"hasta":hasta,"barrio":barrio,"categoria":categoria}
@router.get("/kpis")
def kpis(desde:date|None=None,hasta:date|None=None,barrio:str|None=None,categoria:str|None=None):return {**datos(desde,hasta,barrio,categoria),"filtros":params(desde,hasta,barrio,categoria)}
@router.get("/series")
def series(desde:date|None=None,hasta:date|None=None,barrio:str|None=None,categoria:str|None=None):
 base=datos(desde,hasta,barrio,categoria);q=filtros_q(select(Reporte),desde,hasta,barrio,categoria)
 with SessionLocal() as s:rs=s.scalars(q).all()
 mensual={};por_barrio={}
 for r in rs:
  m=r.creado_en.strftime("%Y-%m");mensual.setdefault(m,{"mes":m,"nuevos":0,"resueltos":0});mensual[m]["nuevos"]+=1
  if r.resuelto_en:mensual[m]["resueltos"]+=1
  b=r.barrio or "Sin barrio";por_barrio.setdefault(b,{"reportes":0,"lat":r.lat,"lon":r.lon});por_barrio[b]["reportes"]+=1
 return {"distribucion_categoria":base["por_categoria"],"evolucion_mensual":[mensual[k] for k in sorted(mensual)],"barrios":[{"barrio":k,**v,"indice_comodidad":base["indice_comodidad_hora_consulta"],"estres_termico":round(100-base["indice_comodidad_hora_consulta"],1)} for k,v in por_barrio.items()],"filtros":params(desde,hasta,barrio,categoria),"metodologia_estres":"100 menos índice CORE consultado para el clima actual; mismo valor climático de referencia para barrios sin estación meteorológica local."}
@router.get("/mapa-calor")
def mapa(desde:date|None=None,hasta:date|None=None,barrio:str|None=None,categoria:str|None=None):
 ss=series(desde,hasta,barrio,categoria);return {"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"Point","coordinates":[b.get("lon",0),b.get("lat",0)]},"properties":{"barrio":b["barrio"],"reportes":b["reportes"],"estres_termico":b["estres_termico"],"es_demo":True}} for b in ss["barrios"]],"metodologia":ss["metodologia_estres"],"filtros":ss["filtros"]}
@router.get("/antes-despues")
def antes_despues(desde:date|None=None,hasta:date|None=None,barrio:str|None=None,categoria:str|None=None):
 q=filtros_q(select(Reporte).where(Reporte.estado=="resuelto"),desde,hasta,barrio,categoria)
 with SessionLocal() as s:
  rs=s.scalars(q.order_by(Reporte.resuelto_en.desc())).all()
  ids=[r.id for r in rs]
  sponsors={row.Patrocinio.reporte_id:row for row in s.execute(select(Patrocinio,MarcaAliada).join(MarcaAliada).where(Patrocinio.reporte_id.in_(ids))).all()} if ids else {}
 resultados=[]
 for r in rs:
  row=sponsors.get(r.id)
  resultados.append({"id":r.id,"categoria":r.categoria,"barrio":r.barrio,"foto_antes":f"/uploads/{r.foto_antes}" if r.foto_antes else None,"foto_despues":f"/uploads/{r.foto_despues}" if r.foto_despues else None,"verificacion":{"verificado":r.verificacion_gemini,"motivo":r.verificacion_motivo or "No hay una verificación de reparación registrada.","generado_por_ia":r.verificacion_fuente=="gemini"},"patrocinador":{"nombre":row.MarcaAliada.nombre,"estado":row.Patrocinio.estado,"es_demo":row.MarcaAliada.es_demo} if row else None,"creado_en":r.creado_en.isoformat(),"resuelto_en":r.resuelto_en.isoformat() if r.resuelto_en else None,"es_demo":r.es_demo})
 return {"resultados":resultados,"filtros":params(desde,hasta,barrio,categoria)}
@router.post("/informe")
def informe(req:InformeIn):
 f=req.filtros;d=datos(date.fromisoformat(f["desde"]) if f.get("desde") else None,date.fromisoformat(f["hasta"]) if f.get("hasta") else None,f.get("barrio"),f.get("categoria"));return redactar_informe_analytics(d)
def csv_response(rows,filename):
 out=io.StringIO();keys=list(rows[0]) if rows else ["sin_datos"];w=csv.DictWriter(out,fieldnames=keys);w.writeheader();w.writerows(rows);return StreamingResponse(iter([out.getvalue()]),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":f'attachment; filename="{filename}"'})
@router.get("/exportar/reportes.csv")
def exportar_reportes(desde:date|None=None,hasta:date|None=None,barrio:str|None=None,categoria:str|None=None):
 q=filtros_q(select(Reporte),desde,hasta,barrio,categoria)
 with SessionLocal() as s:rs=s.scalars(q).all()
 return csv_response([{"id":r.id,"categoria":r.categoria,"estado":r.estado,"urgencia":r.urgencia,"barrio":r.barrio,"lat":r.lat,"lon":r.lon,"creado_en":r.creado_en.isoformat(),"resuelto_en":r.resuelto_en.isoformat() if r.resuelto_en else "","es_demo":r.es_demo} for r in rs],"reportes.csv")
@router.get("/exportar/kpis.csv")
def exportar_kpis(desde:date|None=None,hasta:date|None=None,barrio:str|None=None,categoria:str|None=None):
 d=datos(desde,hasta,barrio,categoria);return csv_response([{"metrica":k,"valor":json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v} for k,v in d.items()],"kpis.csv")
@router.get("/exportar/informe.md")
def exportar_markdown(desde:date|None=None,hasta:date|None=None,barrio:str|None=None,categoria:str|None=None):
 d=datos(desde,hasta,barrio,categoria);rep=redactar_informe_analytics(d);md="# Informe SOMBRA AI\n\n## Resumen ejecutivo\n\n"+rep["resumen_ejecutivo"]+"\n\n## Hallazgos\n"+"\n".join("- "+x for x in rep["hallazgos"])+"\n\n## Riesgos\n"+"\n".join("- "+x for x in rep["riesgos"])
 return StreamingResponse(iter([md]),media_type="text/markdown; charset=utf-8",headers={"Content-Disposition":"attachment; filename=informe.md"})
