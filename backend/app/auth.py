"""Hash de contraseñas, sesiones firmadas y dependencias de autorización."""
from __future__ import annotations
import base64, hashlib, hmac, json, logging, os, secrets, time
from fastapi import Depends, Header, HTTPException
from app import config
logger=logging.getLogger(__name__)
_SECRET=config.AUTH_SECRET or secrets.token_urlsafe(48)
if not config.AUTH_SECRET: logger.warning("AUTH_SECRET no configurado; se usará una clave temporal y las sesiones expirarán al reiniciar")

def hash_password(password:str)->str:
    salt=os.urandom(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,200000)
    return "pbkdf2$200000$"+base64.urlsafe_b64encode(salt).decode().rstrip("=")+"$"+base64.urlsafe_b64encode(digest).decode().rstrip("=")

def verify_password(password:str,encoded:str|None)->bool:
    try:
        algorithm, rounds, salt, expected=encoded.split("$",3)
        if algorithm!="pbkdf2": return False
        actual=hashlib.pbkdf2_hmac("sha256",password.encode(),base64.urlsafe_b64decode(salt+"=="),int(rounds))
        return hmac.compare_digest(actual,base64.urlsafe_b64decode(expected+"=="))
    except Exception: return False

def _b64(value:bytes)->str: return base64.urlsafe_b64encode(value).decode().rstrip("=")
def crear_token(user_id:int,role:str,ttl:int=43200)->str:
    payload=_b64(json.dumps({"sub":user_id,"rol":role,"exp":int(time.time())+ttl},separators=(",",":")).encode())
    signature=_b64(hmac.new(_SECRET.encode(),payload.encode(),hashlib.sha256).digest())
    return payload+"."+signature

def validar_token(token:str)->dict:
    try:
        payload,signature=token.split(".",1)
        expected=_b64(hmac.new(_SECRET.encode(),payload.encode(),hashlib.sha256).digest())
        if not hmac.compare_digest(signature,expected): raise ValueError
        data=json.loads(base64.urlsafe_b64decode(payload+"=="))
        if int(data["exp"])<int(time.time()): raise ValueError
        return data
    except Exception: raise HTTPException(401,"La sesión no es válida o expiró.")

def usuario_actual_opcional(authorization:str|None=Header(None)):
    if not authorization or not authorization.startswith("Bearer "): return None
    claims=validar_token(authorization[7:])
    from app.db import SessionLocal
    from app.models import Usuario
    with SessionLocal() as db:
        user=db.get(Usuario,int(claims["sub"]))
        if not user or not user.activo: raise HTTPException(401,"La cuenta no está disponible.")
        claims["usuario"]=user
    return claims

def requerir_usuario(user=Depends(usuario_actual_opcional)):
    if not user: raise HTTPException(401,"Inicia sesión para continuar.")
    return user

def requerir_rol(role:str):
    def dependency(user=Depends(requerir_usuario)):
        if user.get("rol")!=role: raise HTTPException(403,"No tienes permisos para esta acción.")
        return user
    return dependency
