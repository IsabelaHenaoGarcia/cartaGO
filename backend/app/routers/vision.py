"""Recepción, clasificación y consulta de reportes ciudadanos."""
from __future__ import annotations
import json, logging, math, secrets, uuid, subprocess, shutil, tempfile
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import select, func
from app import config
from app.db import SessionLocal
from app.models import AccionReporte, ConfirmacionReporte, Reporte, Usuario, MarcaAliada, Promocion, TransaccionPuntos, Patrocinio
from app.auth import usuario_actual_opcional
from app.services import vision as service
from app.services.riesgo import calcular_riesgo
from app.services.ruteador import invalidar_cache_penalizaciones
logger=logging.getLogger(__name__)
router=APIRouter(prefix="/api/vision",tags=["SOMBRA VISION"])
def requerir_sesion_reporte(user=Depends(usuario_actual_opcional)):
 if not user:raise HTTPException(401,"Inicia sesión para reportar.")
 return user

class EstadoAccionIn(BaseModel):
 estado:str

def requerir_admin(authorization:str|None=Header(None),x_admin_token:str|None=Header(None)):
 if authorization and authorization.startswith("Bearer "):
  claims=usuario_actual_opcional(authorization)
  if claims and claims.get("rol")=="administrador":return claims
  raise HTTPException(403,"No tienes permisos para esta acción.")
 # Compatibilidad temporal con X-Admin-Token (obsoleto); el frontend usa sesiones Bearer.
 if config.VISION_ADMIN_TOKEN and secrets.compare_digest(x_admin_token or "",config.VISION_ADMIN_TOKEN):return {"rol":"administrador","obsoleto":True}
 raise HTTPException(403,"Se requiere una sesión de administrador.")

def dist_m(a,b,c,d):
 r=6371000; p1,p2=math.radians(a),math.radians(c); dp=math.radians(c-a); dl=math.radians(d-b); x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2; return 2*r*math.asin(math.sqrt(x))
def validar_geo(lat,lon):
 if not(config.CARTAGO_LAT_MIN<=lat<=config.CARTAGO_LAT_MAX and config.CARTAGO_LON_MIN<=lon<=config.CARTAGO_LON_MAX):raise HTTPException(422,"Las coordenadas deben estar dentro del área de Cartago.")
def guardar(data,mime,sufijo=""):
 ext={"image/jpeg":".jpg","image/png":".png","image/webp":".webp","video/mp4":".mp4"}.get(mime)
 if not ext:raise HTTPException(415,"Formato no permitido; usa JPEG, PNG o WEBP.")
 root=Path(config.UPLOADS_DIR).resolve(); root.mkdir(parents=True,exist_ok=True); nombre=f"{uuid.uuid4().hex}{sufijo}{ext}"; destino=(root/nombre).resolve()
 if destino.parent!=root:raise HTTPException(400,"Nombre de archivo inválido.")
 destino.write_bytes(data); return nombre
def normalizar_video(data):
 if len(data)<12 or data[4:8]!=b"ftyp":raise HTTPException(415,"Video MP4 inválido.")
 ffprobe,ffmpeg=shutil.which("ffprobe"),shutil.which("ffmpeg")
 if not ffprobe or not ffmpeg:raise HTTPException(503,"Procesamiento de video requiere ffmpeg/ffprobe; envía una imagen por ahora.")
 with tempfile.TemporaryDirectory() as td:
  src=Path(td)/"in.mp4";dst=Path(td)/"frame.jpg";src.write_bytes(data)
  try:
   dur=float(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(src)],timeout=5,text=True).strip())
   if dur>config.VISION_MAX_VIDEO_SECONDS:raise HTTPException(413,"El video supera los 30 segundos permitidos.")
   subprocess.run([ffmpeg,"-v","error","-i",str(src),"-frames:v","1","-q:v","3",str(dst)],check=True,timeout=10,capture_output=True)
   return dst.read_bytes()
  except HTTPException:raise
  except Exception as exc:raise HTTPException(415,"No se pudo decodificar el video MP4.") from exc
def url_archivo(nombre):return f"/uploads/{Path(nombre).name}" if nombre else None
def actualizar_riesgo(r, ahora=None, clasificacion=None):
 resultado=calcular_riesgo(r,ahora or datetime.now(timezone.utc))
 r.riesgo_puntaje=resultado["puntaje"];r.riesgo_nivel=resultado["nivel"]
 try: anterior=json.loads(r.riesgo_desglose or "{}")
 except (TypeError, ValueError): anterior={}
 clasificacion=clasificacion or {}
 r.riesgo_desglose=json.dumps({**anterior,**resultado["desglose"],"explicacion":resultado["explicacion"],"factores":resultado.get("factores",[]),"detectado":clasificacion.get("elementos_detectados",anterior.get("detectado",[])),"razon_ia":clasificacion.get("razon",anterior.get("razon_ia","")),"generado_por_ia":clasificacion.get("fuente")=="gemini" if clasificacion else anterior.get("generado_por_ia",False)},ensure_ascii=False)
 return resultado
def explicacion_reporte(r, duplicado=False):
 try: datos=json.loads(r.riesgo_desglose or "{}")
 except (TypeError, ValueError): datos={}
 if datos.get("generado_por_ia") and datos.get("razon_ia"):
  razon=datos["razon_ia"]
 elif r.es_demo:
  razon="Este dato de demostración no conserva una clasificación de IA; el riesgo se calcula con la información del reporte."
 else:
  razon=datos.get("razon_ia") or "La clasificación automática no está disponible; el riesgo se calcula con los datos del reporte."
 if duplicado: razon=f"Ya estaba reportado: sumaste tu apoyo, el riesgo sube a {r.riesgo_nivel}."
 return {"detectado":datos.get("detectado") or [],"contexto":datos.get("factores") or [],"razon":razon,"conclusion":f"Riesgo {r.riesgo_nivel}","puntaje":r.riesgo_puntaje,"generado_por_ia":bool(datos.get("generado_por_ia"))}
def serializar(r):return {"id":r.id,"usuario_id":r.usuario_id,"categoria":r.categoria,"urgencia":r.urgencia,"estado":r.estado,"descripcion":r.descripcion,"lat":r.lat,"lon":r.lon,"barrio":r.barrio,"foto_antes":url_archivo(r.foto_antes),"foto_despues":url_archivo(r.foto_despues),"verificacion":{"verificado":r.verificacion_gemini,"motivo":r.verificacion_motivo or "No hay una verificación de reparación registrada.","generado_por_ia":r.verificacion_fuente=="gemini"},"confirmaciones":r.confirmaciones,"prioridad":r.prioridad,"riesgo_puntaje":r.riesgo_puntaje,"riesgo_nivel":r.riesgo_nivel,"riesgo_desglose":r.riesgo_desglose,"explicacion":explicacion_reporte(r),"es_demo":r.es_demo,"creado_en":r.creado_en.isoformat() if r.creado_en else None,"resuelto_en":r.resuelto_en.isoformat() if r.resuelto_en else None}
def asegurar_usuario(session,usuario_id):
 if usuario_id is None:return None
 u=session.get(Usuario,usuario_id)
 if not u:raise HTTPException(404,"No existe el usuario indicado.")
 return u.id
@router.post("/reportes",summary="Crea reporte y clasifica evidencia visual")
async def crear_reporte(lat:float|None=Form(None),lon:float|None=Form(None),descripcion:str|None=Form(None),usuario_id:int|None=Form(None),alias:str|None=Form(None),archivo:UploadFile|None=File(None),session_user=Depends(usuario_actual_opcional)):
 if not session_user and not alias:raise HTTPException(401,"Inicia sesión para reportar.")
 data=b""; mime=None; phash=None; ruta=None
 if archivo:
  data=await archivo.read(config.VISION_MAX_UPLOAD_BYTES+1)
  if len(data)>config.VISION_MAX_UPLOAD_BYTES:raise HTTPException(413,"El archivo supera el máximo de 8 MB.")
  if len(data)>=12 and data[4:8]==b"ftyp":mime="video/mp4";data=normalizar_video(data);_,phash=service.validar_imagen(data)
  else:
   try:mime,phash=service.validar_imagen(data)
   except ValueError as e:raise HTTPException(415,str(e)) from e
   if mime not in {"image/jpeg","image/png","image/webp"}:raise HTTPException(415,"Formato de imagen no admitido.")
  gps=service.extraer_gps(data)
  if gps:lat,lon=gps
 if lat is None or lon is None:raise HTTPException(422,"Envía lat/lon o una imagen con coordenadas GPS EXIF.")
 validar_geo(lat,lon)
 if not archivo and not descripcion:raise HTTPException(422,"Incluye una imagen o una descripción del problema.")
 clasif=service.clasificar_imagen(data) if data else {"foto_valida":True,"categoria":"otro","urgencia":"baja","descripcion":descripcion or "","confianza":0,"motivo_urgencia":"Reporte sin imagen; pendiente de revisión.","fuente":"pendiente_clasificacion","es_demo":False}
 if not clasif["foto_valida"] or clasif["categoria"]=="no_aplica":raise HTTPException(422,"La imagen no muestra un problema urbano reportable.")
 if clasif["confianza"]<config.VISION_LOW_CONFIDENCE:clasif.update(categoria="otro",urgencia="baja",descripcion="Pendiente de clasificación; requiere revisión.")
 categoria=clasif["categoria"]; path=guardar(data,mime) if data else None; uid=None
 if session_user:
  usuario=session_user["usuario"]
  uid=usuario.id
 try:
  with SessionLocal.begin() as s:
   if session_user:
    uid=session_user["usuario"].id
   elif alias:
    alias=alias.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,20}",alias):raise HTTPException(422,"El alias debe tener de 3 a 20 caracteres: letras, números, guion o guion bajo.")
    usuario=s.scalar(select(Usuario).where(func.lower(Usuario.alias)==alias.lower()))
    if usuario_id and usuario and usuario.id!=usuario_id:raise HTTPException(409,"El alias está asociado a otra cuenta de demostración.")
    if usuario is None:
     usuario=Usuario(alias=alias.lower());s.add(usuario);s.flush()
    uid=usuario.id
   else:uid=asegurar_usuario(s,usuario_id)
   if phash and s.scalar(select(Reporte.id).where(Reporte.hash_imagen==phash,Reporte.estado!="resuelto")):raise HTTPException(409,"Esta imagen ya fue utilizada en un reporte abierto.")
   existentes=s.scalars(select(Reporte).where(Reporte.estado.in_(("pendiente","en_proceso")),Reporte.categoria==categoria)).all()
   dup=next((r for r in existentes if dist_m(lat,lon,r.lat,r.lon)<config.VISION_REPORT_DUPLICATE_RADIUS_M),None)
   if dup:
    dup.confirmaciones=(dup.confirmaciones or 0)+1; dup.prioridad=(dup.prioridad or 0)+1; actualizar_riesgo(dup); s.flush(); salida={**serializar(dup),"explicacion":explicacion_reporte(dup,duplicado=True),"duplicado":True,"clasificacion":clasif,"puntos_otorgados":0,"puntos_ganados":0,"motivo_puntos":"Este reporte ya existía; no se otorgaron puntos por duplicado."}
   else:
    r=Reporte(usuario_id=uid,categoria=categoria,urgencia=clasif["urgencia"],estado="pendiente",descripcion=(descripcion or clasif["descripcion"]),lat=lat,lon=lon,foto_antes=path,hash_imagen=phash,confirmaciones=0,prioridad=1,es_demo=False)
    s.add(r);actualizar_riesgo(r,clasificacion=clasif);s.flush(); salida={**serializar(r),"explicacion":explicacion_reporte(r),"duplicado":False,"clasificacion":clasif,"puntos_otorgados":0,"recompensa_habilitada":False}
 except Exception:
  if path:
   try:(Path(config.UPLOADS_DIR)/path).unlink(missing_ok=True)
   except OSError:logger.exception("No se pudo limpiar evidencia huérfana")
  raise
 invalidar_cache_penalizaciones()
 salida["puntos_usuario_id"]=uid
 salida["puntos_ganados"]=0
 salida["puntos_saldo"]=None
 salida["motivo_puntos"]="No hay una cuenta de demostración vinculada." if not uid else "La foto requiere revisión antes de otorgar puntos."
 puede_ganar_puntos=bool(uid and (not session_user or session_user["rol"]=="ciudadano"))
 if puede_ganar_puntos and not salida["duplicado"] and clasif.get("foto_valida") and clasif.get("categoria")!="no_aplica" and clasif.get("confianza",0)>=config.VISION_LOW_CONFIDENCE:
  try:
   from app.services.puntos import otorgar_puntos as acreditar
   tx=acreditar(uid,"reporte_validado",str(salida["id"]))
   salida["puntos_ganados"]=tx["puntos"];salida["puntos_saldo"]=tx["saldo"];salida["motivo_puntos"]="Reporte válido dentro de los topes diarios."
  except HTTPException as exc:
   if exc.status_code!=409:raise
   salida["motivo_puntos"]=str(exc.detail)
  except Exception:
   logger.exception("No se pudieron acreditar puntos del reporte")
   salida["motivo_puntos"]="No pudimos acreditar los puntos ahora."
 if uid and salida.get("puntos_saldo") is None:
  with SessionLocal() as s:salida["puntos_saldo"]=int(s.scalar(select(func.coalesce(func.sum(TransaccionPuntos.delta),0)).where(TransaccionPuntos.usuario_id==uid)) or 0)
 from app.services.impacto import estimar_personas
 salida["impacto_estimado"]=estimar_personas(lat,lon,categoria)
 premio=None
 if uid:
  saldo_actual=salida.get("puntos_saldo",0)
  with SessionLocal() as s:
   ahora=datetime.now(timezone.utc)
   opciones=s.execute(select(Promocion,MarcaAliada).join(MarcaAliada).where(Promocion.stock>0).order_by(Promocion.costo_puntos)).all()
   for promocion,marca in opciones:
    if promocion.vigencia and promocion.vigencia.replace(tzinfo=timezone.utc)<ahora:continue
    faltan=max(0,int(promocion.costo_puntos)-saldo_actual)
    if faltan and faltan<=config.VISION_NEXT_REWARD_MAX_GAP:
     premio={"marca":marca.nombre,"promocion":promocion.titulo,"puntos_faltantes":faltan};break
 if premio:salida["siguiente_premio"]=premio
 return salida
@router.post("/reportes/{reporte_id}/resolucion",summary="Adjunta evidencia después y verifica reparación")
async def resolver(reporte_id:int,archivo:UploadFile=File(...)):
 data=await archivo.read(config.VISION_MAX_UPLOAD_BYTES+1)
 if len(data)>config.VISION_MAX_UPLOAD_BYTES:raise HTTPException(413,"El archivo supera el máximo de 8 MB.")
 try:mime,_=service.validar_imagen(data)
 except ValueError as e:raise HTTPException(415,str(e)) from e
 if not mime.startswith("image/"):raise HTTPException(415,"Adjunta una imagen válida.")
 with SessionLocal() as s:r=s.get(Reporte,reporte_id); antes=(Path(config.UPLOADS_DIR)/r.foto_antes).read_bytes() if r and r.foto_antes else None
 if not r:raise HTTPException(404,"Reporte no encontrado.")
 verif=service.verificar_reparacion(antes,data) if antes else {"reparado":False,"confianza":0,"descripcion":"No hay evidencia inicial para comparar.","fuente":"pendiente_verificacion"}
 path=guardar(data,mime,"_despues")
 with SessionLocal.begin() as s:
  r=s.get(Reporte,reporte_id); r.foto_despues=path
  aceptada=bool(verif.get("reparado") and verif.get("confianza",0)>=config.VISION_LOW_CONFIDENCE)
  r.verificacion_gemini=aceptada if verif.get("fuente")=="gemini" else None
  r.verificacion_motivo=verif.get("descripcion") or "La verificación no devolvió un motivo."
  r.verificacion_fuente=verif.get("fuente")
  if aceptada:r.estado="resuelto";r.resuelto_en=datetime.now(timezone.utc)
  salida={**serializar(r),"verificacion":verif,"resolucion_verificada":aceptada}
 invalidar_cache_penalizaciones();return salida
@router.get("/reportes",summary="Lista reportes con filtros y paginación")
def listar(estado:str|None=None,categoria:str|None=None,barrio:str|None=None,bbox:str|None=None,limite:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0)):
 q=select(Reporte)
 if estado:q=q.where(Reporte.estado==estado)
 if categoria:q=q.where(Reporte.categoria==categoria)
 if barrio:q=q.where(Reporte.barrio.ilike(f"%{barrio}%"))
 if bbox:
  try:a,b,c,d=[float(x) for x in bbox.split(",")]
  except Exception:raise HTTPException(422,"bbox usa min_lon,min_lat,max_lon,max_lat.")
  if a>=c or b>=d:raise HTTPException(422,"bbox requiere límites crecientes.")
  q=q.where(Reporte.lon.between(a,c),Reporte.lat.between(b,d))
 with SessionLocal() as s:return {"total":s.scalar(select(func.count()).select_from(q.subquery())),"resultados":[serializar(r) for r in s.scalars(q.order_by(Reporte.creado_en.desc()).offset(offset).limit(limite)).all()],"limite":limite,"offset":offset}
@router.get("/mapa",summary="Feed de reportes ciudadanos para el mapa")
def mapa(categoria:str|None=None,nivel:str|None=None,estado:str|None=None,bbox:str|None=None,zoom:int=Query(16,ge=0,le=22),limite:int=Query(1000,ge=1,le=5000)):
 q=select(Reporte)
 if categoria:q=q.where(Reporte.categoria==categoria)
 if nivel:q=q.where(Reporte.riesgo_nivel==nivel)
 if estado:q=q.where(Reporte.estado==estado)
 if bbox:
  try:minlon,minlat,maxlon,maxlat=map(float,bbox.split(","))
  except Exception:raise HTTPException(422,"bbox usa min_lon,min_lat,max_lon,max_lat.")
  if minlon>=maxlon or minlat>=maxlat:raise HTTPException(422,"bbox requiere límites crecientes.")
  q=q.where(Reporte.lon.between(minlon,maxlon),Reporte.lat.between(minlat,maxlat))
 with SessionLocal() as s:
  items=s.scalars(q.order_by(Reporte.creado_en.desc()).limit(limite)).all()
  puntos=[{"id":r.id,"lat":r.lat,"lon":r.lon,"categoria":r.categoria,"riesgo_nivel":r.riesgo_nivel,"riesgo_puntaje":r.riesgo_puntaje,"estado":r.estado,"urgencia":r.urgencia,"descripcion":(r.descripcion or "")[:180],"foto":url_archivo(r.foto_antes),"es_demo":r.es_demo} for r in items]
 return {"resultados":puntos,"clusters":False,"clusters_en":"frontend","zoom":zoom}
@router.post("/reportes/{reporte_id}/confirmar",summary="Confirma un reporte ciudadano")
def confirmar_reporte(reporte_id:int,session_user=Depends(requerir_sesion_reporte)):
 usuario_id=session_user["usuario"].id
 with SessionLocal.begin() as s:
  r=s.get(Reporte,reporte_id)
  if not r:raise HTTPException(404,"Reporte no encontrado.")
  if r.estado=="resuelto":raise HTTPException(409,"El reporte ya está resuelto.")
  if r.usuario_id==usuario_id:raise HTTPException(409,"No puedes confirmar tu propio reporte.")
  if not s.get(Usuario,usuario_id):raise HTTPException(404,"Usuario no encontrado.")
  if s.scalar(select(ConfirmacionReporte.id).where(ConfirmacionReporte.reporte_id==reporte_id,ConfirmacionReporte.usuario_id==usuario_id)):
   raise HTTPException(409,"Ya confirmaste este reporte.")
  s.add(ConfirmacionReporte(reporte_id=reporte_id,usuario_id=usuario_id))
  r.confirmaciones=(r.confirmaciones or 0)+1
  r.prioridad=(r.prioridad or 0)+1
  actualizar_riesgo(r)
  puntos_ganados=0
  motivo_puntos="La confirmación quedó registrada."
  if session_user.get("rol")=="ciudadano":
   from app.services.puntos import otorgar_puntos_en_sesion, saldo_en_sesion
   try:
    credito=otorgar_puntos_en_sesion(s,usuario_id,"confirmacion",f"confirmacion:{reporte_id}")
    puntos_ganados=credito["puntos"]
    puntos_saldo=credito["saldo"]
    motivo_puntos="Gracias por participar en este reporte."
   except HTTPException as exc:
    if exc.status_code!=409:raise
    puntos_saldo=saldo_en_sesion(s,usuario_id)
    motivo_puntos=str(exc.detail)
  else:
   from app.services.puntos import saldo_en_sesion
   puntos_saldo=saldo_en_sesion(s,usuario_id)
   motivo_puntos="Las cuentas de turista o administrador pueden participar, pero no acumulan puntos."
  s.flush()
  salida={"id":r.id,"lat":r.lat,"lon":r.lon,"categoria":r.categoria,"riesgo_nivel":r.riesgo_nivel,"riesgo_puntaje":r.riesgo_puntaje,"estado":r.estado,"urgencia":r.urgencia,"descripcion":(r.descripcion or "")[:180],"foto":url_archivo(r.foto_antes),"es_demo":r.es_demo,"puntos_ganados":puntos_ganados,"puntos_saldo":puntos_saldo,"motivo_puntos":motivo_puntos}
 invalidar_cache_penalizaciones()
 return salida
@router.post("/demo/simular-luminaria",summary="Simula el ciclo nocturno de una luminaria (administrador)")
def simular_demo_luminaria(_admin=Depends(requerir_admin)):
 try:
  from scripts.demo_luminaria import correr
  resultado=correr()
 except Exception as exc:
  logger.exception("Falló la simulación demo de luminaria")
  raise HTTPException(503,"No se pudo preparar la simulación de la luminaria.") from exc
 if not resultado.get("cambio"):
  raise HTTPException(422,{"mensaje":"No se encontró una ruta alternativa razonable.",**resultado})
 return resultado
@router.delete("/demo/simular-luminaria",summary="Limpia el reporte de luminaria demo (administrador)")
def limpiar_demo_luminaria(_admin=Depends(requerir_admin)):
 try:
  from scripts.demo_luminaria import limpiar
  limpiar()
 except Exception as exc:
  logger.exception("No se pudo limpiar la demo de luminaria")
  raise HTTPException(503,"No se pudo limpiar el reporte de demostración.") from exc
 return {"limpiado":True,"es_demo":True}
@router.get("/reportes/{reporte_id}",summary="Obtiene un reporte")
def detalle(reporte_id:int):
 with SessionLocal() as s:
  r=s.get(Reporte,reporte_id)
  patrocinio=s.execute(select(Patrocinio,MarcaAliada).join(MarcaAliada).where(Patrocinio.reporte_id==reporte_id).order_by(Patrocinio.creado_en.desc())).first()
 if not r:raise HTTPException(404,"Reporte no encontrado.")
 salida=serializar(r)
 salida["patrocinador"]={"nombre":patrocinio[1].nombre,"estado":patrocinio[0].estado,"es_demo":patrocinio[1].es_demo} if patrocinio else None
 return salida
@router.patch("/reportes/{reporte_id}/estado",summary="Actualiza estado administrativo")
def cambiar_estado(reporte_id:int,estado:str=Form(...),_admin=Depends(requerir_admin)):
 if estado not in {"pendiente","en_proceso","resuelto"}:raise HTTPException(422,"Estado no válido.")
 with SessionLocal.begin() as s:
  r=s.get(Reporte,reporte_id)
  if not r:raise HTTPException(404,"Reporte no encontrado.")
  r.estado=estado;r.resuelto_en=datetime.now(timezone.utc) if estado=="resuelto" else None;actualizar_riesgo(r);s.flush();salida=serializar(r)
 invalidar_cache_penalizaciones();return salida

@router.get("/acciones",summary="Lista las acciones propuestas para revisión administrativa")
def listar_acciones(estado:str="propuesta",limite:int=Query(100,ge=1,le=500),_admin=Depends(requerir_admin)):
 with SessionLocal() as s:
  acciones=s.scalars(select(AccionReporte).where(AccionReporte.estado==estado).order_by(AccionReporte.creado_en.desc()).limit(limite)).all()
  return {"resultados":[{"id":a.id,"reporte_id":a.reporte_id,"tipo":a.tipo,"nivel":a.nivel,"texto":a.texto,"estado":a.estado,"es_demo":a.es_demo,"creado_en":a.creado_en.isoformat() if a.creado_en else None} for a in acciones]}

@router.patch("/acciones/{accion_id}",summary="Aprueba o descarta una acción propuesta")
def actualizar_accion(accion_id:int,data:EstadoAccionIn,_admin=Depends(requerir_admin)):
 if data.estado not in {"aprobada","descartada"}:raise HTTPException(422,"El estado debe ser aprobada o descartada.")
 with SessionLocal.begin() as s:
  accion=s.get(AccionReporte,accion_id)
  if not accion:raise HTTPException(404,"Acción no encontrada.")
  if accion.estado!="propuesta":raise HTTPException(409,"La acción ya fue revisada.")
  accion.estado=data.estado
  salida={"id":accion.id,"reporte_id":accion.reporte_id,"tipo":accion.tipo,"nivel":accion.nivel,"texto":accion.texto,"estado":accion.estado,"es_demo":accion.es_demo}
 return salida
def otorgar_puntos(usuario:int|Usuario,motivo:str,referencia:str|None=None)->None:
 """Gancho reservado al Módulo 5; Vision aún no acredita puntos."""
 from app.services.puntos import otorgar_puntos as acreditar
 acreditar(int(getattr(usuario,"id",usuario)),motivo,referencia)
