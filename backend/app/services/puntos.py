"""Créditos auditables y límites diarios sobre el libro mayor."""
from datetime import datetime, timezone
from sqlalchemy import select, func
from fastapi import HTTPException
from app import config
from app.db import SessionLocal
from app.models import Usuario, TransaccionPuntos
REGLAS={"reporte_validado":config.POINTS_REPORT_VALIDATED,"confirmacion":config.POINTS_REPORT_CONFIRMATION,"reparacion_verificada":config.POINTS_REPAIR_VERIFIED,"siembra":config.POINTS_SEED_PARTICIPATION}
def saldo_en_sesion(session, usuario_id:int)->int:
 return int(session.scalar(select(func.coalesce(func.sum(TransaccionPuntos.delta),0)).where(TransaccionPuntos.usuario_id==usuario_id)) or 0)

def otorgar_puntos_en_sesion(session, usuario_id:int, motivo:str, referencia:str|None=None)->dict:
 """Aplica las reglas del libro mayor dentro de la transacción del llamador."""
 if motivo not in REGLAS:raise ValueError("Motivo de puntos no configurado.")
 ahora=datetime.now(timezone.utc);inicio=ahora.replace(hour=0,minute=0,second=0,microsecond=0);puntos=REGLAS[motivo]
 u=session.scalar(select(Usuario).where(Usuario.id==usuario_id).with_for_update())
 if not u:raise HTTPException(404,"Usuario no encontrado.")
 q=select(func.count()).select_from(TransaccionPuntos).where(TransaccionPuntos.usuario_id==usuario_id,TransaccionPuntos.motivo==motivo,TransaccionPuntos.creado_en>=inicio)
 limite=config.POINTS_DAILY_TYPE_LIMITS.get(motivo,1)
 if session.scalar(q)>=limite:raise HTTPException(409,"Alcanzaste el límite diario de esta recompensa.")
 total=session.scalar(select(func.coalesce(func.sum(TransaccionPuntos.delta),0)).where(TransaccionPuntos.usuario_id==usuario_id,TransaccionPuntos.creado_en>=inicio)) or 0
 if total+puntos>config.POINTS_DAILY_LIMIT:raise HTTPException(409,"Alcanzaste el máximo diario de puntos.")
 if referencia and session.scalar(select(TransaccionPuntos.id).where(TransaccionPuntos.usuario_id==usuario_id,TransaccionPuntos.motivo==motivo,TransaccionPuntos.referencia==referencia)):raise HTTPException(409,"Este evento ya fue recompensado.")
 session.add(TransaccionPuntos(usuario_id=usuario_id,delta=puntos,motivo=motivo,referencia=referencia));session.flush()
 return {"usuario_id":usuario_id,"puntos":puntos,"saldo":saldo_en_sesion(session,usuario_id),"motivo":motivo}

def otorgar_puntos(usuario_id:int,motivo:str,referencia:str|None=None)->dict:
 with SessionLocal.begin() as session:
  return otorgar_puntos_en_sesion(session,usuario_id,motivo,referencia)
