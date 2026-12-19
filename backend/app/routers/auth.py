"""Registro e inicio de sesión para cuentas SOMBRA AI."""
from __future__ import annotations
import re, threading, time
from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from app import config
from app.auth import crear_token, hash_password, requerir_usuario, usuario_actual_opcional, verify_password
from app.db import SessionLocal
from app.models import Usuario, TransaccionPuntos
router=APIRouter(prefix="/api/auth",tags=["Autenticación"])
_LOCK=threading.Lock();_FAILS:dict[str,list[float]]={}

class LoginIn(BaseModel): email:str; password:str
class RegistroIn(BaseModel): nombre:str=Field(min_length=2,max_length=160);email:str=Field(min_length=5,max_length=254);password:str=Field(min_length=8,max_length=256)

def _limite(key:str)->None:
    now=time.time()
    with _LOCK:
        attempts=[stamp for stamp in _FAILS.get(key,[]) if now-stamp<60]
        if len(attempts)>=5: raise HTTPException(429,"Demasiados intentos. Espera un minuto e inténtalo de nuevo.")
        # Reserva el intento dentro del mismo lock que comprueba el límite;
        # evita que varias solicitudes simultáneas superen cinco intentos.
        attempts.append(now)
        _FAILS[key]=attempts
def _clear(key:str)->None:
    with _LOCK:_FAILS.pop(key,None)
def _out(user:Usuario)->dict[str,Any]:
    saldo=SessionLocal()
    try:
        points=saldo.query(func.coalesce(func.sum(TransaccionPuntos.delta),0)).filter(TransaccionPuntos.usuario_id==user.id).scalar() or 0
    finally:saldo.close()
    return {"id":user.id,"nombre":user.nombre,"email":user.email,"rol":user.rol,"alias":user.alias,"puntos_saldo":int(points)}

@router.post("/login")
def login(data:LoginIn,request:Request):
    email=data.email.strip().casefold(); key=f"{request.client.host if request.client else 'unknown'}:{email}"
    _limite(key)
    with SessionLocal() as db:user=db.scalar(select(Usuario).where(func.lower(Usuario.email)==email,Usuario.activo.is_(True)))
    if not user or not verify_password(data.password,user.password_hash):
        raise HTTPException(401,"Correo o contraseña incorrectos.")
    with SessionLocal.begin() as db:
        current=db.get(Usuario,user.id);current.ultimo_acceso=datetime.now(timezone.utc)
    _clear(key)
    return {"token":crear_token(user.id,user.rol),"usuario":_out(user)}

@router.get("/me")
def me(claims=Depends(requerir_usuario)):
    return {"usuario":_out(claims["usuario"])}

@router.post("/logout",status_code=204)
def logout():return Response(status_code=204)

@router.post("/registro",status_code=201)
def registro(data:RegistroIn):
    email=data.email.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):raise HTTPException(422,"Escribe un correo válido.")
    with SessionLocal.begin() as db:
        if db.scalar(select(Usuario.id).where(func.lower(Usuario.email)==email)):raise HTTPException(409,"Ese correo ya está registrado.")
        alias="ciudadano_"+__import__("secrets").token_hex(5)
        user=Usuario(alias=alias,nombre=data.nombre.strip(),email=email,password_hash=hash_password(data.password),rol="ciudadano",activo=True)
        db.add(user);db.flush();uid=user.id
    with SessionLocal() as db:user=db.get(Usuario,uid);return {"token":crear_token(user.id,user.rol),"usuario":_out(user)}

@router.get("/cuentas-demo")
def cuentas_demo():
    if not config.DEMO_MODE:raise HTTPException(404,"No disponible.")
    with SessionLocal() as db:users=db.scalars(select(Usuario).where(Usuario.email.in_(["admin@sombra.demo","isabela@sombra.demo"]))).all()
    return [{"correo":u.email,"nombre":u.nombre,"rol":u.rol} for u in users]
