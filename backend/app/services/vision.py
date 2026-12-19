"""Clasificación de evidencias ciudadanas con Gemini Vision y fallback seguro."""
from __future__ import annotations
import hashlib, io, json, logging, time
from typing import Any
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator
from app import config
from app.services.gemini_ai import generar_con_modelos_respaldo
from app.services.gemini_estado import registrar_estado_gemini
logger=logging.getLogger(__name__)
class ClasificacionVision(BaseModel):
    foto_valida: bool
    categoria: str=Field(pattern="^(bache|alumbrado|basura|arbolado|otro|no_aplica)$")
    urgencia: str=Field(pattern="^(baja|media|alta|critica)$")
    descripcion: str=Field(max_length=500)
    confianza: float=Field(ge=0,le=1)
    motivo_urgencia: str=Field(max_length=300)
    elementos_detectados: list[str]=Field(default_factory=list, max_length=4)
    razon: str=Field(default="", max_length=240)

    @field_validator("elementos_detectados")
    @classmethod
    def etiquetas_cortas(cls, values: list[str]) -> list[str]:
        etiquetas = [" ".join(str(value).split()) for value in values]
        if etiquetas and not 2 <= len(etiquetas) <= 4:
            raise ValueError("La clasificación requiere de 2 a 4 elementos detectados.")
        if any(not value or len(value.split()) > 3 for value in etiquetas):
            raise ValueError("Cada elemento detectado admite hasta 3 palabras.")
        return etiquetas

    @field_validator("razon")
    @classmethod
    def razon_breve(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value.split()) > 14:
            raise ValueError("La razón admite hasta 14 palabras.")
        return value
class VerificacionResolucion(BaseModel):
    reparado: bool
    confianza: float=Field(ge=0,le=1)
    descripcion: str=Field(max_length=400)
def validar_imagen(data:bytes)->tuple[str,str]:
    try:
        with Image.open(io.BytesIO(data)) as im: im.verify()
        with Image.open(io.BytesIO(data)) as im:
            mime=Image.MIME.get(im.format,"image/jpeg"); im=ImageOps.exif_transpose(im).convert("L").resize((9,8)); px=list(im.tobytes()); bits=[px[y*9+x]>px[y*9+x+1] for y in range(8) for x in range(8)]; h=0
            for bit in bits:h=(h<<1)|int(bit)
        return mime,f"{h:016x}"
    except Exception as exc: raise ValueError("El archivo no es una imagen válida o está dañado.") from exc
def extraer_gps(data:bytes)->tuple[float,float]|None:
    try:
        with Image.open(io.BytesIO(data)) as im:
            ex=im.getexif(); gps=ex.get_ifd(34853) if hasattr(ex,"get_ifd") else ex.get(34853)
            if not gps:return None
            def dms(v):return float(v[0])+float(v[1])/60+float(v[2])/3600
            lat,lon=dms(gps[2]),dms(gps[4]); return (-lat if gps.get(1)=="S" else lat,-lon if gps.get(3)=="W" else lon)
    except Exception:return None
def _fallback(motivo):return {"foto_valida":True,"categoria":"otro","urgencia":"baja","descripcion":"Pendiente de clasificación automática; requiere revisión.","confianza":0.0,"motivo_urgencia":motivo,"elementos_detectados":[],"razon":"La imagen requiere revisión humana.","fuente":"fallback","es_demo":False}

def _validar_clasificacion_json(texto: str) -> dict[str, Any]:
    """Valida el esquema vigente y tolera respuestas almacenadas del esquema anterior."""
    datos = json.loads(texto)
    if not isinstance(datos, dict):
        raise ValueError("La respuesta de clasificación debe ser un objeto JSON.")
    datos.setdefault("elementos_detectados", [])
    datos.setdefault("razon", datos.get("motivo_urgencia", "") or "")
    return ClasificacionVision.model_validate(datos).model_dump()

def clasificar_imagen(data:bytes)->dict[str,Any]:
    if not config.GEMINI_API_KEY:
        registrar_estado_gemini("fallback", motivo="sin clave")
        return _fallback("No hay clave Gemini configurada.")
    client = None
    prompt=("Esquema vision-classification-v2. Clasifica la imagen de un problema urbano. Devuelve JSON con "
            "foto_valida,categoria bache/alumbrado/basura/arbolado/otro/no_aplica,urgencia baja/media/alta/critica,"
            "descripcion,confianza 0..1,motivo_urgencia,elementos_detectados (2 a 4 etiquetas de máximo 3 palabras) "
            "y razon (una frase de máximo 14 palabras). No inventes contexto; describe solo lo visible.")
    try:
        from google import genai
        from google.genai import types
        client=genai.Client(api_key=config.GEMINI_API_KEY,http_options=types.HttpOptions(timeout=config.GEMINI_TIMEOUT_SECONDS*1000))
        for n in range(config.GEMINI_RETRIES+1):
            try:
                r=generar_con_modelos_respaldo(client,model=config.GEMINI_MODEL,contents=[prompt,types.Part.from_bytes(data=data,mime_type="image/jpeg")],config=types.GenerateContentConfig(response_mime_type="application/json",response_schema=ClasificacionVision,temperature=.1))
                salida = _validar_clasificacion_json(r.text or "")
                if not salida["razon"]:
                    salida["razon"] = salida["motivo_urgencia"] or "La imagen fue clasificada según la evidencia visible."
                return {**salida,"fuente":"gemini","es_demo":False}
            except Exception:
                if n==config.GEMINI_RETRIES:raise
                time.sleep(.5*2**n)
    except Exception:logger.exception("Falló Gemini Vision"); return _fallback("Gemini no está disponible.")
    finally:
        close=getattr(client,"close",None) if client is not None else None
        if callable(close):close()
def verificar_reparacion(antes:bytes,despues:bytes)->dict[str,Any]:
    if not config.GEMINI_API_KEY:
        registrar_estado_gemini("fallback", motivo="sin clave")
        return {"reparado":False,"confianza":0.0,"descripcion":"Verificación pendiente: Gemini no está configurado.","fuente":"fallback"}
    from google import genai
    from google.genai import types
    client=genai.Client(api_key=config.GEMINI_API_KEY,http_options=types.HttpOptions(timeout=config.GEMINI_TIMEOUT_SECONDS*1000))
    try:
        r=generar_con_modelos_respaldo(client,model=config.GEMINI_MODEL,contents=["Compara antes y después. JSON reparado,confianza,descripcion; decide solo según evidencia visible.",types.Part.from_bytes(data=antes,mime_type="image/jpeg"),types.Part.from_bytes(data=despues,mime_type="image/jpeg")],config=types.GenerateContentConfig(response_mime_type="application/json",response_schema=VerificacionResolucion,temperature=.1))
        return {**VerificacionResolucion.model_validate_json(r.text or "").model_dump(),"fuente":"gemini"}
    except Exception:logger.exception("Falló verificación visual");return {"reparado":False,"confianza":0.0,"descripcion":"Verificación pendiente por indisponibilidad.","fuente":"fallback"}
    finally:
        close=getattr(client,"close",None)
        if callable(close):close()
def hash_archivo(data:bytes)->str:return hashlib.sha256(data).hexdigest()
