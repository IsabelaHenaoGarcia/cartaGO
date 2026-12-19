"""Endpoints de clima, posición solar, sombra y comodidad urbana."""

from __future__ import annotations

import logging
import math
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import ValidationError

from app.config import CARTAGO_LAT_MAX, CARTAGO_LAT_MIN, CARTAGO_LON_MAX, CARTAGO_LON_MIN, CORE_MAP_BBOX, CORE_MAP_RESOLUTION_DEG
from app.schemas import CoordenadasCartago, ExplicarCORERequest
from app.services.clima import obtener_clima
from app.services.comodidad import calcular_indice_comodidad
from app.services.gemini_ai import explicar_comodidad
from app.services.motor_solar import calcular_posicion_solar
from app.services.sombras import calcular_sombras, punto_en_sombra
from app.services import biomap

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/core", tags=["SOMBRA CORE"])
ZONA_CARTAGO = ZoneInfo("America/Bogota")


def _parsear_instante(valor: str | None, *, fecha: date | None = None) -> datetime:
    """Acepta ISO datetime o HH:MM y normaliza a America/Bogota."""
    ahora = datetime.now(ZONA_CARTAGO)
    if not valor:
        if fecha is None:
            return ahora.replace(minute=0, second=0, microsecond=0)
        hora_default = ahora.time().replace(tzinfo=None) if fecha == ahora.date() else time(12, 0)
        return datetime.combine(fecha, hora_default, tzinfo=ZONA_CARTAGO).replace(minute=0, second=0, microsecond=0)
    texto = valor.strip()
    try:
        if "T" in texto or " " in texto:
            instante = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        else:
            hora = time.fromisoformat(texto)
            instante = datetime.combine(fecha or ahora.date(), hora)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="La hora debe ser HH:MM o una fecha ISO 8601 válida.") from exc
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=ZONA_CARTAGO)
    else:
        instante = instante.astimezone(ZONA_CARTAGO)
    return instante.replace(second=0, microsecond=0)


_CAPAS_PUBLICAS = {
    "calor": ("lst", "Calor superficial", "°C"),
    "vegetacion": ("ndvi", "Vegetación", "índice NDVI"),
    "arbolado": ("arbolado", "Cobertura arbórea", "%"),
    "distancia-verde": ("distancia_verde", "Distancia a zona verde", "m"),
}
_ATRIBUCIONES = [
    "BioMap Cartago (I.E. Sor María Juliana; Mosquera Cadavid, Mejia Ortiz y Cardenas Orozco, 2026, https://github.com/alguarito/biomap-cartago)",
    "Landsat 8-9 Collection 2 Level-2, cortesía del U.S. Geological Survey",
    "Contiene datos modificados de Copernicus Sentinel",
    "© ESA WorldCover project 2021 (CC BY 4.0)",
    "© colaboradores de OpenStreetMap (ODbL)",
]


def _cargar_biomap() -> bool:
    try:
        biomap.cargar_capas()
        return True
    except (OSError, ValueError, RuntimeError):
        logger.info("Capas BioMap no disponibles", exc_info=True)
        return False


def _valor_biomap(capa: str, lat: float, lon: float) -> float | None:
    if not _cargar_biomap() or not biomap.disponible(capa):
        return None
    try:
        valor = biomap.valor_en(capa, lat, lon)
        return float(valor) if valor is not None and math.isfinite(float(valor)) else None
    except (KeyError, ValueError, TypeError, RuntimeError):
        logger.debug("No se pudo muestrear BioMap: %s", capa, exc_info=True)
        return None


def _normalizado(capa: str, valor: float | None) -> float | None:
    if valor is None:
        return None
    try:
        resultado = biomap.normalizar(capa, valor)
        return max(0.0, min(1.0, float(resultado))) if resultado is not None else None
    except (KeyError, ValueError, TypeError, RuntimeError):
        return None


@router.get("/capas", summary="Capas urbanas de calor, vegetación y zonas verdes")
def capas_disponibles() -> dict[str, Any]:
    cargadas = _cargar_biomap()
    capas = []
    for identificador, (capa, titulo, unidad) in _CAPAS_PUBLICAS.items():
        if not cargadas or not biomap.disponible(capa):
            continue
        meta = biomap.metadata(capa)
        stats_raiz = meta.get("estadisticas", meta.get("stats", {})) or {}
        stats = stats_raiz.get("cabecera", stats_raiz.get("cabecera_urbana", stats_raiz.get("extension", stats_raiz))) or {}
        minimo = stats.get("p10", meta.get("p10", meta.get("minimo")))
        maximo = stats.get("p90", meta.get("p90", meta.get("maximo")))
        paleta = _paleta_capa(identificador)
        capas.append({"id": identificador, "titulo": titulo, "unidad": unidad,
                      "leyenda": {"paleta": paleta, "minimo": minimo, "maximo": maximo},
                      "limites_url": f"/api/core/capas/{identificador}/limites",
                      "imagen_url": f"/api/core/capas/{identificador}/imagen.png",
                      "atribuciones": _ATRIBUCIONES,
                      "nota": _nota_capa(identificador)})
    return {"capas": capas, "atribuciones": _ATRIBUCIONES, "fuente": "BioMap Cartago", "disponible": bool(capas)}


def _paleta_capa(identificador: str) -> list[str]:
    return {"calor": ["#2d7f62", "#a9c95a", "#f4d35e", "#ed8b36", "#bb3545"],
            "vegetacion": ["#f2e8cf", "#b5cc77", "#3b7d4b"],
            "arbolado": ["#f4e9d8", "#9dbc62", "#286443"],
            "distancia-verde": ["#26734d", "#a8c56b", "#f2d47b", "#d77342"]}[identificador]


def _nota_capa(identificador: str) -> str:
    if identificador == "calor":
        return "Temperatura superficial satelital (~28 m), de un paso matutino típico (~10:19); representa un patrón espacial, no la temperatura del aire ni la medición de la hora consultada."
    return "Estimación satelital/cartográfica; la cobertura aproximada es de 28 m y no sustituye una medición de campo."


@router.get("/capas/{identificador}/limites", summary="Límites geográficos de una capa")
def limites_capa(identificador: str) -> dict[str, Any]:
    definicion = _CAPAS_PUBLICAS.get(identificador)
    if not definicion:
        raise HTTPException(status_code=404, detail="No existe esa capa pública.")
    if not _cargar_biomap() or not biomap.disponible(definicion[0]):
        raise HTTPException(status_code=503, detail="La capa satelital aún no está disponible.")
    return {"id": identificador, "limites": biomap.limites(definicion[0]), "crs": "EPSG:4326", "atribuciones": _ATRIBUCIONES}


@router.get("/capas/{identificador}/imagen.png", summary="Imagen coloreada de una capa")
def imagen_capa(identificador: str) -> Response:
    definicion = _CAPAS_PUBLICAS.get(identificador)
    if not definicion:
        raise HTTPException(status_code=404, detail="No existe esa capa pública.")
    if not _cargar_biomap() or not biomap.disponible(definicion[0]):
        raise HTTPException(status_code=503, detail="La capa satelital aún no está disponible.")
    try:
        png = biomap.colorear_png(definicion[0], _paleta_capa(identificador))
    except (OSError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="No fue posible preparar la capa satelital.") from exc
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "public, max-age=3600", "X-Map-Attribution": "BioMap Cartago; Landsat/Sentinel; ESA WorldCover; OpenStreetMap"})


def _validar_punto(lat: float, lon: float) -> None:
    try:
        CoordenadasCartago(lat=lat, lon=lon)
    except ValidationError as exc:
        errores = exc.errors(include_url=False, include_context=False)
        raise HTTPException(status_code=422, detail=errores) from exc


def _clima_y_sombra(lat: float, lon: float, instante: datetime) -> tuple[dict[str, Any], dict[str, Any]]:
    clima = obtener_clima(instante)
    sombra = punto_en_sombra(lat, lon, instante)
    en_sombra = bool(sombra.get("en_sombra", False))
    solar = calcular_posicion_solar(instante)
    lst = _valor_biomap("lst", lat, lon)
    arbolado = _valor_biomap("arbolado", lat, lon)
    ndvi = _valor_biomap("ndvi", lat, lon)
    lst_norm = _normalizado("lst", lst)
    arbolado_norm = _normalizado("arbolado", arbolado)
    ndvi_norm = _normalizado("ndvi", ndvi)
    coberturas = [v for v in (arbolado_norm, ndvi_norm) if v is not None]
    cobertura_norm = sum(coberturas) / len(coberturas) if coberturas else None
    # Keep the reported canopy field in the dataset's stated percent units;
    # the comfort blend uses the percentile-normalized value separately.
    cobertura_pct = round(arbolado, 2) if arbolado is not None else None
    elevacion = float(solar.get("elevacion_deg", solar.get("elevacion_grados", -90.0)))
    factor_solar = max(0.0, math.sin(math.radians(elevacion))) if elevacion > 0 else 0.0
    disponible_biomap = lst_norm is not None or cobertura_norm is not None
    comodidad = calcular_indice_comodidad(
        clima, en_sombra=en_sombra, calor_suelo_norm=lst_norm,
        cobertura_arbolada_norm=cobertura_norm, calor_suelo_c=lst,
        cobertura_arbolada_pct=cobertura_pct, factor_solar=factor_solar,
    )
    return clima, {
        **comodidad,
        "en_sombra": en_sombra,
        "detalle_sombra": sombra,
        "hora_local": instante.isoformat(),
        "fuente": "biomap+satelital" if disponible_biomap else "estimado",
        "fuente_clima": clima.get("fuente", "estimado"),
        "fuente_superficie": "BioMap Cartago (Landsat/Sentinel/ESA)" if disponible_biomap else "sin dato; se conserva el índice climático previo",
        "atribuciones": _ATRIBUCIONES,
        "es_estimado": not disponible_biomap,
        "es_demo": bool(clima.get("es_demo", False) or sombra.get("es_demo", False)),
        "solar": solar,
    }


@router.get("/clima", summary="Clima horario de Cartago")
def clima_horario(
    hora: str | None = Query(default=None, description="HH:MM local o fecha-hora ISO 8601; por defecto la hora actual."),
) -> dict[str, Any]:
    """Ejemplo: `GET /api/core/clima?hora=12:00` devuelve clima y fuente."""
    instante = _parsear_instante(hora)
    return obtener_clima(instante)


@router.get("/sol", summary="Posición solar y eventos del día")
def sol_horario(
    fecha: date | None = Query(default=None, description="Día local de Cartago, formato AAAA-MM-DD."),
    hora: str | None = Query(default=None, description="HH:MM local o fecha-hora ISO 8601."),
) -> dict[str, Any]:
    """Ejemplo: `GET /api/core/sol?fecha=2026-12-13&hora=12:00`."""
    instante = _parsear_instante(hora, fecha=fecha)
    return calcular_posicion_solar(instante)


def _parsear_bbox(bbox: str | None) -> tuple[float, float, float, float]:
    if not bbox:
        return CORE_MAP_BBOX
    try:
        valores = tuple(float(parte.strip()) for parte in bbox.split(","))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="bbox debe tener min_lon,min_lat,max_lon,max_lat.") from exc
    if len(valores) != 4:
        raise HTTPException(status_code=422, detail="bbox debe tener min_lon,min_lat,max_lon,max_lat.")
    min_lon, min_lat, max_lon, max_lat = valores
    if min_lon >= max_lon or min_lat >= max_lat:
        raise HTTPException(status_code=422, detail="bbox debe tener límites crecientes.")
    if min_lon < CARTAGO_LON_MIN or max_lon > CARTAGO_LON_MAX or min_lat < CARTAGO_LAT_MIN or max_lat > CARTAGO_LAT_MAX:
        raise HTTPException(status_code=422, detail="bbox debe estar dentro del área de Cartago.")
    if (max_lon - min_lon) * (max_lat - min_lat) > 0.035:
        raise HTTPException(status_code=422, detail="bbox es demasiado grande; limita la consulta a un sector de Cartago.")
    return min_lon, min_lat, max_lon, max_lat


@router.get("/sombras", summary="Sombras de edificios, árboles y cubiertas")
def sombras_horarias(
    hora: str | None = Query(default=None, description="HH:MM local o fecha-hora ISO 8601."),
    bbox: str | None = Query(default=None, description="min_lon,min_lat,max_lon,max_lat; si falta usa el área urbana."),
) -> dict[str, Any]:
    """Ejemplo: `GET /api/core/sombras?hora=12:00&bbox=-75.95,4.73,-75.90,4.78`."""
    instante = _parsear_instante(hora)
    limites = _parsear_bbox(bbox)
    return calcular_sombras(instante, bbox=limites)


@router.get("/comodidad", summary="Índice de comodidad para un punto")
def comodidad_punto(
    lat: float = Query(..., description="Latitud WGS84 dentro del área de Cartago."),
    lon: float = Query(..., description="Longitud WGS84 dentro del área de Cartago."),
    hora: str | None = Query(default=None, description="HH:MM local o fecha-hora ISO 8601."),
) -> dict[str, Any]:
    """Ejemplo: `GET /api/core/comodidad?lat=4.7464&lon=-75.9117&hora=12:00`."""
    _validar_punto(lat, lon)
    instante = _parsear_instante(hora)
    clima, resultado = _clima_y_sombra(lat, lon, instante)
    return {**resultado, "lat": lat, "lon": lon, "clima": clima}


def _mejor_franja(horas: list[dict[str, Any]]) -> dict[str, Any]:
    puntajes = [float(item["indice"]) for item in horas]
    if not puntajes:
        return {"desde": None, "hasta": None, "indice_promedio": None}
    mejor_inicio = max(
        range(len(puntajes)),
        key=lambda inicio: sum(puntajes[inicio : min(inicio + 3, len(puntajes))]) / len(puntajes[inicio : min(inicio + 3, len(puntajes))]),
    )
    fin = min(mejor_inicio + 2, len(horas) - 1)
    promedio = sum(puntajes[mejor_inicio : fin + 1]) / (fin - mejor_inicio + 1)
    return {
        "desde": horas[mejor_inicio]["hora"],
        "hasta": (datetime.fromisoformat(horas[fin]["hora"]) + timedelta(hours=1)).isoformat(),
        "indice_promedio": round(promedio, 1),
    }


@router.get("/comodidad/linea-tiempo", summary="Comodidad hora a hora y mejor franja")
def comodidad_linea_tiempo(
    lat: float = Query(..., description="Latitud WGS84 dentro de Cartago."),
    lon: float = Query(..., description="Longitud WGS84 dentro de Cartago."),
    fecha: date = Query(..., description="Día local en formato AAAA-MM-DD."),
) -> dict[str, Any]:
    """Ejemplo: `GET /api/core/comodidad/linea-tiempo?lat=4.7464&lon=-75.9117&fecha=2026-12-13`."""
    _validar_punto(lat, lon)
    resultados: list[dict[str, Any]] = []
    for hora_num in range(24):
        instante = datetime.combine(fecha, time(hour=hora_num), tzinfo=ZONA_CARTAGO)
        clima, resultado = _clima_y_sombra(lat, lon, instante)
        resultados.append({"hora": instante.isoformat(), "indice": resultado["indice"], "categoria": resultado["categoria"], "en_sombra": resultado["en_sombra"], "fuente": clima.get("fuente"), "es_demo": clima.get("es_demo", False)})
    return {
        "fecha": fecha.isoformat(),
        "lat": lat,
        "lon": lon,
        "horas": resultados,
        "mejor_franja": _mejor_franja(resultados),
        "es_demo": any(bool(item["es_demo"]) for item in resultados),
    }


@router.get("/comodidad/mapa", summary="Cuadrícula de comodidad para el mapa")
def comodidad_mapa(
    hora: str | None = Query(default=None, description="HH:MM local o fecha-hora ISO 8601."),
    resolucion: float = Query(default=CORE_MAP_RESOLUTION_DEG, ge=0.005, le=0.05, description="Separación aproximada entre puntos, en grados."),
) -> dict[str, Any]:
    """Ejemplo: `GET /api/core/comodidad/mapa?hora=12:00&resolucion=0.01`."""
    instante = _parsear_instante(hora)
    min_lon, min_lat, max_lon, max_lat = CORE_MAP_BBOX
    puntos = []
    es_demo = False
    lat = min_lat
    while lat <= max_lat + 1e-9:
        lon = min_lon
        while lon <= max_lon + 1e-9:
            _clima, resultado = _clima_y_sombra(lat, lon, instante)
            es_demo = es_demo or bool(resultado["es_demo"])
            puntos.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                    "properties": {
                        "indice": resultado["indice"],
                        "categoria": resultado["categoria"],
                        "color": resultado["color"],
                        "en_sombra": resultado["en_sombra"],
                        "uv_efectiva": resultado["uv_efectiva"],
                        "calor_suelo_c": resultado.get("calor_suelo_c"),
                        "calor_suelo_norm": resultado.get("calor_suelo_norm"),
                        "calor_superficial_es_estimacion_satelital": resultado.get("calor_superficial_es_estimacion_satelital", False),
                        "cobertura_arbolada_pct": resultado.get("cobertura_arbolada_pct"),
                        "factor_solar_superficial": resultado.get("factor_solar_superficial", 0.0),
                        "fuente": resultado.get("fuente"),
                        "es_estimado": resultado.get("es_estimado", True),
                        "atribuciones": _ATRIBUCIONES,
                        "es_demo": resultado["es_demo"],
                    },
                }
            )
            lon += resolucion
        lat += resolucion
    return {
        "type": "FeatureCollection",
        "features": puntos,
        "metadata": {
            "hora_local": instante.isoformat(),
            "resolucion_grados": resolucion,
            "bbox": [min_lon, min_lat, max_lon, max_lat],
            "crs": "EPSG:4326",
            "fuente": "BioMap Cartago (Landsat/Sentinel/ESA) cuando hay píxeles disponibles; clima y sombra previa como respaldo",
            "atribuciones": _ATRIBUCIONES,
            "calor_superficial_nota": _nota_capa("calor"),
            "es_demo": es_demo,
        },
    }


@router.post("/explicar", summary="Explica un resultado ya calculado de comodidad")
def explicar(request: ExplicarCORERequest) -> dict[str, Any]:
    """Ejemplo de cuerpo: `{"clima":{"apparent_temperature":29},"resultado":{"indice":68,"categoria":"Cómodo"}}`."""
    return explicar_comodidad(request.clima, request.resultado)
