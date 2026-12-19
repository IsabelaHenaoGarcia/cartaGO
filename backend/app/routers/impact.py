"""Libro mayor de puntos, promociones, canjes y patrocinios."""
from __future__ import annotations
import secrets, string, re
import threading
from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from app import config
from app.db import SessionLocal
from app.models import Usuario, TransaccionPuntos, MarcaAliada, Promocion, Canje, Patrocinio, Reporte
from app.auth import usuario_actual_opcional
router=APIRouter(prefix="/api/impact",tags=["SOMBRA IMPACT & REWARDS"])
_LOCK_CANJES=threading.RLock()
class CanjearIn(BaseModel):
 model_config=ConfigDict(extra="forbid")
 promocion_id:int=Field(gt=0);usuario_id:int|None=Field(default=None,gt=0)
class UsuarioAliasIn(BaseModel):
 model_config=ConfigDict(extra="forbid")
 alias:Any=None

def requerir_sesion_recompensa(user=Depends(usuario_actual_opcional)):
 if not user:raise HTTPException(401,"Inicia sesión para reportar.")
 return user

@router.post("/usuarios")
def obtener_o_crear_usuario(req:UsuarioAliasIn):
 alias=req.alias.strip() if isinstance(req.alias,str) else ""
 if not re.fullmatch(r"[A-Za-z0-9_-]{3,20}",alias):
  raise HTTPException(422,"El alias debe tener de 3 a 20 caracteres: letras, números, guion o guion bajo.")
 canonico=alias.lower()
 try:
  with SessionLocal.begin() as s:
   usuario=s.scalar(select(Usuario).where(func.lower(Usuario.alias)==canonico))
   if usuario:return {"usuario_id":usuario.id,"alias":usuario.alias,"saldo":saldo(s,usuario.id),"es_demo":True}
   usuario=Usuario(alias=canonico);s.add(usuario);s.flush()
   return {"usuario_id":usuario.id,"alias":usuario.alias,"saldo":0,"es_demo":True}
 except IntegrityError:
  with SessionLocal() as s:
   usuario=s.scalar(select(Usuario).where(func.lower(Usuario.alias)==canonico))
   if usuario:return {"usuario_id":usuario.id,"alias":usuario.alias,"saldo":saldo(s,usuario.id),"es_demo":True}
  raise HTTPException(409,"No se pudo guardar el alias. Inténtalo de nuevo.")
class PatrocinioIn(BaseModel):
 model_config=ConfigDict(extra="forbid")
 marca_id:int=Field(gt=0);descripcion:str=Field(min_length=5,max_length=1000);arboles:int=Field(default=0,ge=0);lat:float=Field(ge=config.CARTAGO_LAT_MIN,le=config.CARTAGO_LAT_MAX);lon:float=Field(ge=config.CARTAGO_LON_MIN,le=config.CARTAGO_LON_MAX)
def saldo(session,uid):return int(session.scalar(select(func.coalesce(func.sum(TransaccionPuntos.delta),0)).where(TransaccionPuntos.usuario_id==uid)) or 0)
def _expiry(c):
 if c.estado=="generado" and c.creado_en and c.creado_en.replace(tzinfo=timezone.utc)+timedelta(hours=config.REDEMPTION_TTL_HOURS)<=datetime.now(timezone.utc):c.estado="vencido"
 return c
@router.get("/marcas")
def marcas():
 with SessionLocal() as s:return [{"id":m.id,"nombre":m.nombre,"tipo":m.tipo,"lat":m.lat,"lon":m.lon,"direccion":m.direccion,"es_oasis":m.es_oasis,"es_demo":m.es_demo} for m in s.scalars(select(MarcaAliada).order_by(MarcaAliada.nombre)).all()]
@router.get("/promociones")
def promociones(marca_id:int|None=None,costo_max:int|None=Query(None,ge=0),lat:float|None=None,lon:float|None=None,radio_m:float=Query(5000,gt=0,le=50000)):
 with SessionLocal() as s:
  q=select(Promocion,MarcaAliada).join(MarcaAliada)
  if marca_id:q=q.where(Promocion.marca_id==marca_id)
  if costo_max is not None:q=q.where(Promocion.costo_puntos<=costo_max)
  salida=[]
  for p,m in s.execute(q).all():
   if p.stock<=0 or p.vigencia and p.vigencia.replace(tzinfo=timezone.utc)<datetime.now(timezone.utc):continue
   d=None
   if lat is not None and lon is not None:
    from app.routers.vision import dist_m
    d=round(dist_m(lat,lon,m.lat,m.lon),1)
    if d>radio_m:continue
   salida.append({"id":p.id,"marca_id":m.id,"marca":m.nombre,"titulo":p.titulo,"descuento":p.descuento,"costo_puntos":p.costo_puntos,"stock":p.stock,"vigencia":p.vigencia.isoformat() if p.vigencia else None,"distancia_m":d,"es_demo":m.es_demo})
  return salida
@router.post("/canjear")
def canjear(req:CanjearIn,session_user=Depends(requerir_sesion_recompensa)):
 try:
  # SQLite no implementa SELECT FOR UPDATE. Serializamos canjes dentro del
  # proceso y mantenemos la transacción corta; en PostgreSQL aplica row lock.
  with _LOCK_CANJES, SessionLocal.begin() as s:
   u=session_user["usuario"];p=s.scalar(select(Promocion).where(Promocion.id==req.promocion_id).with_for_update())
   if not u:raise HTTPException(404,"Usuario no encontrado.")
   if not p:raise HTTPException(404,"Promoción no encontrada.")
   if p.stock<=0:raise HTTPException(409,"Promoción agotada.")
   if p.vigencia and p.vigencia.replace(tzinfo=timezone.utc)<datetime.now(timezone.utc):raise HTTPException(409,"Promoción vencida.")
   actual=saldo(s,u.id)
   if actual<p.costo_puntos:raise HTTPException(409,"Saldo insuficiente.")
   code="SOM-"+"".join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(12));p.stock-=1
   c=Canje(usuario_id=u.id,promocion_id=p.id,codigo=code,estado="generado");s.add(c);s.flush()
   s.add(TransaccionPuntos(usuario_id=u.id,delta=-p.costo_puntos,motivo="canje_promocion",referencia=str(c.id)))
   return {"id":c.id,"codigo":code,"estado":c.estado,"vence_en":(datetime.now(timezone.utc)+timedelta(hours=config.REDEMPTION_TTL_HOURS)).isoformat(),"saldo":actual-p.costo_puntos,"es_demo":True}
 except IntegrityError as e:raise HTTPException(409,"No se pudo reservar el stock; intenta de nuevo.") from e
def otorgar_puntos(usuario_id:int,motivo:str,referencia:str|None=None)->dict[str,Any]:
 """API pública del libro mayor para VISION y otros módulos."""
 from app.services.puntos import otorgar_puntos as acreditar
 return acreditar(usuario_id,motivo,referencia)
@router.post("/canjes/{codigo}/usar")
def usar(codigo:str,x_marca_token:str|None=Header(None)):
 if not config.VISION_ADMIN_TOKEN or not secrets.compare_digest(x_marca_token or "",config.VISION_ADMIN_TOKEN):raise HTTPException(403,"Credencial de marca inválida.")
 with SessionLocal.begin() as s:
  c=s.scalar(select(Canje).where(Canje.codigo==codigo).with_for_update())
  if not c:raise HTTPException(404,"Canje no encontrado.")
  _expiry(c)
  if c.estado!="generado":raise HTTPException(409,f"El canje está {c.estado}.")
  c.estado="usado";return {"codigo":c.codigo,"estado":c.estado}
@router.post("/patrocinios")
def patrocinar(req:PatrocinioIn):
 with SessionLocal.begin() as s:
  m=s.get(MarcaAliada,req.marca_id)
  if not m:raise HTTPException(404,"Marca no encontrada.")
  p=Patrocinio(marca_id=m.id,descripcion=req.descripcion,arboles=req.arboles,lat=req.lat,lon=req.lon,estado="propuesto");s.add(p);s.flush()
  return {"id":p.id,"estado":p.estado,"marca":m.nombre,"es_oasis":m.es_oasis,"es_demo":m.es_demo}
@router.patch("/patrocinios/{pid}")
def estado_patrocinio(pid:int,estado:str, evidencia:str|None=None):
 if estado not in {"propuesto","en_ejecucion","completado"}:raise HTTPException(422,"Estado de patrocinio inválido.")
 if estado=="completado" and not evidencia:raise HTTPException(422,"Adjunta referencia de evidencia para completar.")
 with SessionLocal.begin() as s:
  p=s.get(Patrocinio,pid)
  if not p:raise HTTPException(404,"Patrocinio no encontrado.")
  p.estado=estado
  if estado in {"en_ejecucion","completado"}:p.marca.es_oasis=True
  return {"id":p.id,"estado":p.estado,"evidencia":evidencia,"es_oasis":p.marca.es_oasis}
@router.get("/usuarios/{uid}")
def perfil(uid:int,session_user=Depends(requerir_sesion_recompensa)):
 if session_user["usuario"].id!=uid and session_user.get("rol")!="administrador":raise HTTPException(403,"No puedes consultar el perfil de otra persona.")
 with SessionLocal() as s:
  u=s.get(Usuario,uid)
  if not u:raise HTTPException(404,"Usuario no encontrado.")
  tx=s.scalars(select(TransaccionPuntos).where(TransaccionPuntos.usuario_id==uid).order_by(TransaccionPuntos.creado_en.desc())).all();canjes=s.scalars(select(Canje).where(Canje.usuario_id==uid).order_by(Canje.creado_en.desc())).all();rep=s.scalars(select(Reporte).where(Reporte.usuario_id==uid).order_by(Reporte.creado_en.desc())).all()
  for c in canjes:_expiry(c)
  s.commit()
  return {"usuario_id":uid,"alias":u.alias,"saldo":saldo(s,uid),"historial":[{"delta":t.delta,"motivo":t.motivo,"referencia":t.referencia,"creado_en":t.creado_en.isoformat()} for t in tx],"reportes":[{"id":r.id,"categoria":r.categoria,"estado":r.estado} for r in rep],"canjes":[{"codigo":c.codigo,"estado":c.estado,"promocion_id":c.promocion_id} for c in canjes]}

@router.get("/perfil")
def mi_perfil(session_user=Depends(requerir_sesion_recompensa)):
 uid=session_user["usuario"].id
 with SessionLocal() as s:
  u=s.get(Usuario,uid)
  tx=s.scalars(select(TransaccionPuntos).where(TransaccionPuntos.usuario_id==uid).order_by(TransaccionPuntos.creado_en.desc())).all()
  canjes=s.scalars(select(Canje).where(Canje.usuario_id==uid).order_by(Canje.creado_en.desc())).all()
  rep=s.scalars(select(Reporte).where(Reporte.usuario_id==uid).order_by(Reporte.creado_en.desc())).all()
  for c in canjes:_expiry(c)
  s.commit()
  return {"usuario_id":uid,"nombre":u.nombre,"email":u.email,"alias":u.alias,"saldo":saldo(s,uid),"historial":[{"delta":t.delta,"motivo":t.motivo,"referencia":t.referencia,"creado_en":t.creado_en.isoformat()} for t in tx],"reportes":[{"id":r.id,"categoria":r.categoria,"estado":r.estado,"riesgo_nivel":r.riesgo_nivel,"es_demo":r.es_demo} for r in rep],"canjes":[{"codigo":c.codigo,"estado":c.estado,"promocion_id":c.promocion_id,"creado_en":c.creado_en.isoformat()} for c in canjes]}
