"""Esquemas compartidos y validación geográfica inicial."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import CARTAGO_LAT_MAX, CARTAGO_LAT_MIN, CARTAGO_LON_MAX, CARTAGO_LON_MIN


class CoordenadasCartago(BaseModel):
    """Par de coordenadas geográficas dentro del área de trabajo de Cartago."""

    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)

    @field_validator("lat")
    @classmethod
    def validar_latitud_cartago(cls, value: float) -> float:
        if not CARTAGO_LAT_MIN <= value <= CARTAGO_LAT_MAX:
            raise ValueError("La latitud debe estar dentro del área de Cartago, Valle del Cauca.")
        return value

    @field_validator("lon")
    @classmethod
    def validar_longitud_cartago(cls, value: float) -> float:
        if not CARTAGO_LON_MIN <= value <= CARTAGO_LON_MAX:
            raise ValueError("La longitud debe estar dentro del área de Cartago, Valle del Cauca.")
        return value


class ExplicarCORERequest(BaseModel):
    """Resultado ya calculado que Gemini solo puede explicar."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "clima": {"apparent_temperature": 29.0, "uv_index": 6.0, "es_demo": False},
                    "resultado": {"indice": 68.0, "categoria": "Cómodo", "en_sombra": True},
                }
            ]
        },
    )

    clima: dict[str, Any]
    resultado: dict[str, Any]


class PuntoRutaMOVE(BaseModel):
    """Un origen o destino puede darse por coordenadas o por nombre local."""

    model_config = ConfigDict(extra="forbid")

    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    nombre: str | None = Field(default=None, min_length=2, max_length=180)

    @model_validator(mode="after")
    def validar_referencia(self) -> "PuntoRutaMOVE":
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lat y lon deben enviarse juntas.")
        if self.lat is None and not self.nombre:
            raise ValueError("Indica coordenadas o un nombre de lugar.")
        if self.lat is not None and not CARTAGO_LAT_MIN <= self.lat <= CARTAGO_LAT_MAX:
            raise ValueError("La latitud debe estar dentro del área de Cartago.")
        if self.lon is not None and not CARTAGO_LON_MIN <= self.lon <= CARTAGO_LON_MAX:
            raise ValueError("La longitud debe estar dentro del área de Cartago.")
        return self


class RutaMOVERequest(BaseModel):
    """Parámetros estrictos para el comparador de rutas MOVE."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{
                "origen": {"nombre": "Casa del Virrey"},
                "destino": {"lat": 4.7392, "lon": -75.9160},
                "modo": "peaton",
                "hora": "2026-12-13T12:30:00-05:00",
                "preferencia": 0.7,
            }]
        },
    )

    origen: PuntoRutaMOVE
    destino: PuntoRutaMOVE
    modo: str = Field(default="peaton", pattern="^(peaton|moto|carro)$")
    hora: str | None = Field(default=None, max_length=40)
    preferencia: float | None = Field(default=None, ge=0, le=1)
    preset: str | None = Field(default=None, pattern="^(rapida|equilibrada|fresca|segura)$")
    incluir_segura: bool = False
    perfil_frase: str | None = Field(default=None, max_length=120, description="Contexto breve para adaptar el tono de la guía; no afecta los cálculos de ruta.")

    @model_validator(mode="after")
    def validar_preferencia(self) -> "RutaMOVERequest":
        if self.preferencia is None and self.preset is None:
            self.preferencia = 0.5
        return self
