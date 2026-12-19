"""Generación de itinerarios urbanos en Cartago."""
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Any
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,model_validator
from app import config
from app.services.itinerarios import planificar
router=APIRouter(prefix="/api/explore",tags=["SOMBRA EXPLORE"]);TZ=ZoneInfo("America/Bogota")
class ItinerarioIn(BaseModel):
 model_config=ConfigDict(extra="forbid",json_schema_extra={"examples":[{"presupuesto_cop":0,"tiempo_min":180,"intereses":["patrimonio","parque"],"hora_inicio":"2026-12-13T09:00:00-05:00","punto_inicio":{"lat":4.7464,"lon":-75.9117},"movilidad":"peaton"}]})
 presupuesto_cop:int=Field(ge=0,le=100000000);tiempo_min:int=Field(ge=1,le=1440);intereses:list[str]=Field(default_factory=list,max_length=12);hora_inicio:str;punto_inicio:dict[str,float];movilidad:str=Field(default="peaton",pattern="^(peaton|moto|carro)$")
 @model_validator(mode="after")
 def validar_punto(self):
  if set(self.punto_inicio)!={"lat","lon"}:raise ValueError("punto_inicio requiere lat y lon.")
  lat,lon=self.punto_inicio["lat"],self.punto_inicio["lon"]
  if not(config.CARTAGO_LAT_MIN<=lat<=config.CARTAGO_LAT_MAX and config.CARTAGO_LON_MIN<=lon<=config.CARTAGO_LON_MAX):raise ValueError("punto_inicio debe estar dentro de Cartago.")
  return self
@router.post("/itinerario",summary="Planifica visitas con presupuesto, horario y rutas frescas")
def itinerario(req:ItinerarioIn)->dict[str,Any]:
 """Ejemplo en OpenAPI; cálculo determinista de selección, horas y costos."""
 try:h=datetime.fromisoformat(req.hora_inicio.replace("Z","+00:00"));h=h.replace(tzinfo=TZ) if h.tzinfo is None else h.astimezone(TZ)
 except ValueError as exc:raise HTTPException(422,"hora_inicio debe ser ISO 8601 válido.") from exc
 try:return planificar(req.presupuesto_cop,req.tiempo_min,req.intereses,h,req.punto_inicio,req.movilidad)
 except ValueError as exc:raise HTTPException(422,str(exc)) from exc
 except Exception as exc:raise HTTPException(503,"No se pudo calcular el itinerario con los datos y rutas locales disponibles.") from exc
