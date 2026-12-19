"""Ejecuta localmente el ciclo MOVE nocturno → reporte de luminaria → desvío.

No usa HTTP. El servicio climático se fija a fallback nocturno para mantener
el ejemplo reproducible y sin llamadas de red.
"""
from __future__ import annotations
import argparse, json, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from sqlalchemy import select
from app import config
from app.db import SessionLocal, crear_tablas
from app.models import AccionReporte, Reporte
from app.services import ruteador
from app.services.riesgo import calcular_riesgo

TAG="[DEMO-LUMINARIA]"
MODO=config.DEMO_LUMINARIA["modo"]
HORA=config.DEMO_LUMINARIA["hora"]
def instante():
    local=datetime.now(ZoneInfo("America/Bogota"));return local.replace(hour=20,minute=0,second=0,microsecond=0)
def ruta(a,b):
    return ruteador.calcular_comparativo(ruteador.PuntoMOVE(a["lat"],a["lon"]),ruteador.PuntoMOVE(b["lat"],b["lon"]),MODO,instante(),1.0)
def metricas(result):
    r=result["ruta_recomendada"];return float(r["distancia_m"]),float(r["duracion_min"]),r
def limpiar():
    crear_tablas()
    with SessionLocal.begin() as s:
        ids=select(Reporte.id).where(Reporte.es_demo.is_(True),Reporte.descripcion.like(f"{TAG}%"))
        s.execute(AccionReporte.__table__.delete().where(AccionReporte.reporte_id.in_(ids)))
        s.execute(Reporte.__table__.delete().where(Reporte.es_demo.is_(True),Reporte.descripcion.like(f"{TAG}%")))
    ruteador.invalidar_cache_penalizaciones()
def pares():
    graph=ruteador._cargar_grafo("walk")
    nodos=list(graph.nodes)
    if not nodos:raise RuntimeError("El grafo peatonal local está vacío.")
    stride=max(1,len(nodos)//40);out=[]
    for source in nodos[::stride][:40]:
        lengths=ruteador.nx.single_source_dijkstra_path_length(graph,source,cutoff=1200,weight="length")
        targets=[(d,n) for n,d in lengths.items() if 800<=d<=1200 and n!=source]
        if not targets:continue
        distance,target=min(targets,key=lambda x:abs(x[0]-1000));a,b=graph.nodes[source],graph.nodes[target]
        out.append(({"lat":float(a["y"]),"lon":float(a["x"])},{"lat":float(b["y"]),"lon":float(b["x"])},float(distance)))
    return out
def correr():
    crear_tablas()
    limpiar()
    original_clima=ruteador.obtener_clima
    ruteador.obtener_clima=lambda _hora:{**config.OPEN_METEO_FALLBACK,"is_day":0,"shortwave_radiation":0,"es_demo":True,"fuente":"fallback local"}
    try:
        intentos=0
        for origen,destino,distancia_grafo in pares():
            if intentos>=20:break
            intentos+=1
            try:antes=ruta(origen,destino)
            except Exception:continue
            _,_,base=metricas(antes)
            for seg in base["segmentos"]:
                if intentos>=20:break
                coords=seg["geometry"]["coordinates"]
                if not coords:continue
                intentos+=1
                lon=sum(p[0] for p in coords)/len(coords);lat=sum(p[1] for p in coords)/len(coords)
                hora=instante()
                row=Reporte(categoria="alumbrado",urgencia="critica",estado="pendiente",descripcion=f"{TAG} luminaria apagada sobre {seg['properties'].get('nombre','vía sin nombre')}",lat=lat,lon=lon,barrio="Cartago",confirmaciones=5,prioridad=1,es_demo=True,creado_en=hora)
                result=calcular_riesgo(row,hora);row.riesgo_puntaje=result["puntaje"];row.riesgo_nivel=result["nivel"]
                row.riesgo_desglose=json.dumps({**result["desglose"],"explicacion":result["explicacion"]},ensure_ascii=False)
                with SessionLocal.begin() as s:
                    s.add(row);s.flush();report_id=row.id
                    s.add(AccionReporte(reporte_id=row.id,tipo="senalizacion_provisional",nivel=row.riesgo_nivel,texto=f"Propuesta demo: señalizar luminaria dañada en {seg['properties'].get('nombre','vía sin nombre')}.",estado="propuesta",es_demo=True))
                ruteador.invalidar_cache_penalizaciones()
                try:despues=ruta(origen,destino)
                except Exception:
                    with SessionLocal.begin() as s:
                        s.query(AccionReporte).filter(AccionReporte.reporte_id==report_id).delete()
                        s.query(Reporte).filter(Reporte.id==report_id).delete()
                    ruteador.invalidar_cache_penalizaciones();continue
                dist0,min0,_=metricas(antes);dist1,min1,new=metricas(despues)
                changed=new["geometry"]["coordinates"]!=base["geometry"]["coordinates"]
                extra=dist1-dist0
                if changed and 0<=extra<=300:
                    chosen={"nombre":config.DEMO_LUMINARIA["nombre"],"origen":origen,"destino":destino,"hora":HORA,"modo":MODO,"distancia_directa_m":round(distancia_grafo,1),"reporte_id":report_id,"calle_evitada":seg["properties"].get("nombre","vía sin nombre")}
                    config.DEMO_LUMINARIA_JSON.parent.mkdir(parents=True,exist_ok=True);config.DEMO_LUMINARIA_JSON.write_text(json.dumps(chosen,ensure_ascii=False,indent=2),encoding="utf-8")
                    result={"cambio":True,"metros_extra":round(extra,1),"minutos_extra":round(min1-min0,1),"calle_evitada":chosen["calle_evitada"],"origen":origen,"destino":destino,"nombre":chosen["nombre"],"hora":HORA,"hora_local":despues["hora_local"],"reporte_id":report_id,"ruta_antes":antes["ruta_recomendada"],"ruta_despues":despues["ruta_recomendada"],"diferencias":despues["diferencias"],"es_demo":True,"reporte":{"id":report_id,"lat":lat,"lon":lon,"categoria":"alumbrado","riesgo_nivel":row.riesgo_nivel,"estado":"pendiente","urgencia":"critica","descripcion":row.descripcion,"es_demo":True}}
                    print(json.dumps(result,ensure_ascii=False));return result
                with SessionLocal.begin() as s:
                    s.query(AccionReporte).filter(AccionReporte.reporte_id==report_id).delete()
                    s.query(Reporte).filter(Reporte.id==report_id).delete()
                ruteador.invalidar_cache_penalizaciones()
        result={"cambio":False,"intentos":intentos,"diagnostico":{"peso_penalizacion_alumbrado":config.MOVE_LIGHTING_FAILURE_PENALTY,"distancia_maxima_arista_m":config.MOVE_REPORT_SNAP_DISTANCE_M,"alternativa":"El script evalúa las rutas encontradas en el grafo entre 800 y 1200 m.","causa":"No se encontró ruta alternativa dentro del desvío máximo de 300 m o las aristas candidatas no cambiaron la ruta."}}
        print(json.dumps(result,ensure_ascii=False));return result
    finally:ruteador.obtener_clima=original_clima
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--limpiar",action="store_true");args=parser.parse_args()
    limpiar() if args.limpiar else correr()
