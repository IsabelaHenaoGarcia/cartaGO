"""Endpoints de búsqueda local, rutas y alertas de SOMBRA MOVE."""

from __future__ import annotations

import logging
import json
import urllib.parse
import urllib.request
import urllib.error
import threading
import time
from datetime import datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError

from app.config import MOVE_OASIS_RADIO_DEFAULT_M, MOVE_OASIS_RADIO_MAX_M
from app import config
from app.schemas import PuntoRutaMOVE, RutaMOVERequest
from app.services.gemini_ai import consejos_ruta, guia_ruta, interpretar_frase
from app.services import ruteador
from app.services.ruta_despejada import construir_hitos, contar_por_nivel, comparar_rutas, titular as titular_ruta

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/move", tags=["SOMBRA MOVE"])
ZONA_CARTAGO = ZoneInfo("America/Bogota")
_PHOTON_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_PHOTON_LOCK = threading.Lock()
_PHOTON_LAST_REQUEST = 0.0


def _buscar_photon_cartago(q: str, limite: int) -> list[dict[str, Any]]:
    """Autocompletado de direcciones OSM en Cartago; Photon se consulta desde backend."""
    global _PHOTON_LAST_REQUEST
    key = q.strip().casefold()
    cached = _PHOTON_CACHE.get(key)
    if cached and time.monotonic() - cached[0] < 900:
        return cached[1][:limite]
    params = urllib.parse.urlencode({
        "q": q,
        "lat": config.CARTAGO_CENTRO[0],
        "lon": config.CARTAGO_CENTRO[1],
        "zoom": 14,
        "limit": min(8, limite * 2),
        "lang": "es",
        "bbox": f"{config.CARTAGO_LON_MIN},{config.CARTAGO_LAT_MIN},{config.CARTAGO_LON_MAX},{config.CARTAGO_LAT_MAX}",
    })
    request = urllib.request.Request(
        f"https://photon.komoot.io/api/?{params}",
        headers={"User-Agent": "SOMBRA-AI/1.0 (Cartago address autocomplete)"},
    )
    with _PHOTON_LOCK:
        delay = 1.0 - (time.monotonic() - _PHOTON_LAST_REQUEST)
        if delay > 0:
            time.sleep(delay)
        _PHOTON_LAST_REQUEST = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=2.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        logger.info("Photon no disponible para la búsqueda de lugares: %s", exc)
        return []
    results = []
    for feature in payload.get("features", []):
        coords = feature.get("geometry", {}).get("coordinates", [])
        props = feature.get("properties", {})
        if len(coords) < 2:
            continue
        lon, lat = float(coords[0]), float(coords[1])
        if not (config.CARTAGO_LON_MIN <= lon <= config.CARTAGO_LON_MAX and config.CARTAGO_LAT_MIN <= lat <= config.CARTAGO_LAT_MAX):
            continue
        name = props.get("name") or props.get("street")
        if not name:
            continue
        address = " ".join(part for part in [str(name), str(props.get("housenumber") or "")] if part).strip()
        district = props.get("district") or props.get("city") or "Cartago"
        results.append({"nombre": f"{address}, {district}", "tipo": props.get("type") or props.get("osm_value") or "dirección", "lat": lat, "lon": lon, "es_demo": False, "fuente": "OpenStreetMap · Photon"})
    _PHOTON_CACHE[key] = (time.monotonic(), results)
    return results[:limite]

def _campos_rutas_nuevos(data: dict[str, Any]) -> dict[str, Any]:
    quick, clear = data.get("ruta_rapida") or {}, data.get("ruta_recomendada") or {}
    def opcion(route, ident, label):
        alerts = route.get("alertas", [])
        reports = [{**a, "tipo": "reporte", "nivel": a.get("riesgo_nivel"), "metros_desde_inicio": 0, "nombre": a.get("descripcion") or a.get("categoria")} for a in alerts]
        hits = construir_hitos(route.get("distancia_m", 0), reports, [])
        counts = contar_por_nivel(hits)
        return {"id": ident, "etiqueta": label, "minutos": route.get("duracion_min", 0), "metros": route.get("distancia_m", 0), "geometria": route.get("segmentos", []), "conteo": counts, "total_problemas": counts["total"], "hitos": hits}
    a, b = opcion(clear, "despejada", "Más despejada"), opcion(quick, "rapida", "Más rápida")
    same = clear.get("segmentos") == quick.get("segmentos")
    avoided = max(0, b["total_problemas"] - a["total_problemas"])
    routes = [a] if same or avoided == 0 else [a, b]
    diff = comparar_rutas(a, b) if len(routes) == 2 else None
    return {"rutas": routes, "recomendada": routes[0]["id"], "diferencia": diff, "titular": titular_ruta(a["conteo"], avoided), "mensaje": "Es la mejor opción" if len(routes) == 1 else ""}

class AsistenteMOVEIn(BaseModel):
    texto: str = Field(min_length=1, max_length=500)
    ubicacion: dict[str, float] | None = None
    hora: str | None = None


@router.post("/asistente", summary="Interpreta una solicitud de viaje y calcula la ruta")
def asistente_move(request: AsistenteMOVEIn) -> dict[str, Any]:
    intent = interpretar_frase(request.texto)
    query = (intent.get("destino_texto") or "").strip()
    if not query:
        return {"entendido": intent, "opciones": [], "mensaje": "Escribe el lugar al que quieres ir.", "sugerencias": ["Parque Bolívar", "Catedral", "Hospital"]}
    candidates = ruteador.buscar_lugares(query, limite=12)
    exact = [p for p in candidates if str(p.get("nombre", "")).casefold() == query.casefold()]
    if len(exact) == 1: candidates = exact
    elif len(candidates) > 1:
        return {"entendido": intent, "opciones": candidates[:4], "mensaje": "Elige cuál lugar buscas."}
    elif not candidates:
        return {"entendido": intent, "opciones": [], "mensaje": "No encontré ese lugar en Cartago. Prueba con uno de estos sitios.", "sugerencias": ["Parque Bolívar", "Catedral", "Hospital"]}
    place = candidates[0]
    origin_data = request.ubicacion or {"lat": config.CARTAGO_CENTRO[0], "lon": config.CARTAGO_CENTRO[1]}
    profiles = set(intent.get("perfil", []))
    priority = 0.0 if "prisa" in profiles else 1.0 if profiles.intersection({"adulto_mayor", "ninos", "calor"}) else None
    body = RutaMOVERequest(origen=PuntoRutaMOVE(lat=origin_data["lat"], lon=origin_data["lon"], nombre="Mi ubicación"),
        destino=PuntoRutaMOVE(lat=float(place["lat"]), lon=float(place["lon"]), nombre=str(place["nombre"])),
        modo=intent["modo"], hora=request.hora or intent.get("hora_sugerida"), preferencia=priority,
        preset="segura" if "noche" in profiles else "rapida" if "prisa" in profiles else "fresca" if priority == 1.0 else "equilibrada",
        perfil_frase=", ".join(sorted(profiles))[:120])
    result = calcular_ruta(body)
    result["entendido"] = {"destino": place["nombre"], "origen": intent.get("origen_texto"), "modo": intent["modo"], "perfil": intent["perfil"], "hora": body.hora}
    result["fuente_interpretacion"] = intent["fuente"]
    result["fuente"] = (result.get("guia_ruta") or {}).get("fuente", intent["fuente"])
    return result


@router.get("/ejemplo", summary="Recorrido de demostración nocturno")
def ejemplo() -> dict[str, Any]:
    """Devuelve el recorrido guardado localmente o el par Cartago de respaldo."""
    path = config.DEMO_LUMINARIA_JSON
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else dict(config.DEMO_LUMINARIA)
    origen = data["origen"]
    destino = data["destino"]
    return {
        "nombre": data.get("nombre", config.DEMO_LUMINARIA["nombre"]),
        "origen": {**origen, "nombre": data.get("origen_nombre", "Parque Bolívar")},
        "destino": {**destino, "nombre": data.get("destino_nombre", "Parque de La Isleta")},
        "hora": data.get("hora", "20:00"),
        "modo": data.get("modo", "peaton"),
        "es_demo": True,
    }


def _instante_local(valor: str | None) -> datetime:
    if not valor:
        return datetime.now(ZONA_CARTAGO).replace(second=0, microsecond=0)
    try:
        texto = valor.strip()
        instante = (
            datetime.combine(datetime.now(ZONA_CARTAGO).date(), time.fromisoformat(texto))
            if "T" not in texto and " " not in texto
            else datetime.fromisoformat(texto.replace("Z", "+00:00"))
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="hora debe ser HH:MM o una fecha ISO 8601 válida.") from exc
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=ZONA_CARTAGO)
    else:
        instante = instante.astimezone(ZONA_CARTAGO)
    return instante.replace(second=0, microsecond=0)


def _punto_servicio(punto: PuntoRutaMOVE) -> Any:
    try:
        if punto.lat is not None and punto.lon is not None:
            return ruteador.PuntoMOVE(lat=punto.lat, lon=punto.lon, nombre=punto.nombre)
        coincidencias = ruteador.buscar_lugares(punto.nombre or "", limite=12)
        exactas = [lugar for lugar in coincidencias if str(lugar.get("nombre", "")).casefold() == (punto.nombre or "").casefold()]
        if len(exactas) == 1:
            lugar = exactas[0]
        elif not exactas and len(coincidencias) == 1:
            lugar = coincidencias[0]
        elif coincidencias:
            raise HTTPException(status_code=422, detail={"mensaje": "El nombre coincide con varios lugares; elige uno de los resultados de /api/move/lugares.", "coincidencias": coincidencias})
        else:
            raise HTTPException(status_code=404, detail=f"No se encontró '{punto.nombre}' en los lugares locales de Cartago.")
        return ruteador.PuntoMOVE(lat=float(lugar["lat"]), lon=float(lugar["lon"]), nombre=str(lugar["nombre"]))
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors(include_url=False, include_context=False)) from exc


@router.post("/ruta", summary="Compara la ruta rápida con la recomendada")
def calcular_ruta(request: RutaMOVERequest) -> dict[str, Any]:
    """Ejemplo: POST con origen, destino, modo y preferencia; retorna rutas y diferencias verificables."""
    try:
        comparativo = ruteador.calcular_comparativo(
            origen=_punto_servicio(request.origen),
            destino=_punto_servicio(request.destino),
            modo=request.modo,
            instante=_instante_local(request.hora),
            preferencia=request.preferencia,
            preset=request.preset,
            incluir_segura=request.incluir_segura,
        )
        comparativo.update(_campos_rutas_nuevos(comparativo))
        condiciones = comparativo.get("condiciones_actuales") or {}
        resumen = comparativo.get("resumen_simple") or {}
        guia = guia_ruta({
            "hora": comparativo.get("hora_local"),
            "temperatura_aparente_c": condiciones.get("temperatura_aparente_c"),
            "uv": condiciones.get("uv"),
            "sol_nivel": resumen.get("sol_nivel"),
            "tramos_calientes": comparativo.get("tramos_calientes", []),
            "reportes_en_camino": comparativo.get("reportes_en_camino", []),
            "problemas_evitados": comparativo.get("problemas_evitados", {}),
            "mejor_hora": comparativo.get("mejor_hora"),
            "paradas_en_camino": comparativo.get("paradas_en_camino", []),
            "perfil_frase": getattr(request, "perfil_frase", None),
        })
        comparativo["consejos"] = consejos_ruta({"hitos": comparativo.get("rutas", []), "conteos": [r.get("conteo", {}) for r in comparativo.get("rutas", [])], "diferencia": comparativo.get("diferencia"), "modo": request.modo, "hora": comparativo.get("hora_local"), "perfil": getattr(request, "perfil_frase", None)})
        comparativo["guia_ruta"] = guia
        # Se mantiene el campo anterior para clientes ya integrados.
        comparativo["explicacion"] = {
            "texto": " ".join([guia["titular"], *guia.get("consejos", [])]),
            "recomendaciones": guia.get("consejos", []),
            "fuente": guia.get("fuente", "plantilla"),
            "generado_por_ia": bool(guia.get("generado_por_ia", False)),
            "es_demo": comparativo.get("es_demo", False),
        }
        return comparativo
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Falló el cálculo de ruta MOVE")
        raise HTTPException(status_code=503, detail="No fue posible calcular la ruta con los datos locales disponibles.") from exc


@router.get("/lugares", summary="Busca lugares guardados localmente")
def buscar_lugares(q: str = Query(..., min_length=2, max_length=100, description="Nombre de barrio, sitio, marca o calle."), limite: int = Query(default=10, ge=1, le=30)) -> dict[str, Any]:
    """Ejemplo: `GET /api/move/lugares?q=Casa%20del%20Virrey`."""
    locales = [item for item in ruteador.buscar_lugares(q, limite) if not item.get("es_demo")]
    photon = _buscar_photon_cartago(q, max(1, limite - len(locales))) if len(q.strip()) >= 3 and len(locales) < limite else []
    vistos = {(round(float(item["lat"]), 5), round(float(item["lon"]), 5)) for item in locales if item.get("lat") is not None and item.get("lon") is not None}
    resultados = locales + [item for item in photon if (round(item["lat"], 5), round(item["lon"], 5)) not in vistos]
    return {"consulta": q, "resultados": resultados[:limite], "fuente": "datos locales y OpenStreetMap" if photon else "datos locales de Cartago"}


@router.get("/oasis-cercanos", summary="Encuentra parques y Oasis Aliados cercanos")
def oasis_cercanos(
    lat: float = Query(..., ge=4.60, le=4.90, description="Latitud WGS84 en Cartago."),
    lon: float = Query(..., ge=-76.05, le=-75.75, description="Longitud WGS84 en Cartago."),
    radio: float = Query(default=MOVE_OASIS_RADIO_DEFAULT_M, gt=0, le=MOVE_OASIS_RADIO_MAX_M, description="Radio de búsqueda en metros."),
) -> dict[str, Any]:
    """Ejemplo: `GET /api/move/oasis-cercanos?lat=4.7464&lon=-75.9117&radio=800`."""
    try:
        resultados = ruteador.oasis_cercanos(lat, lon, radio)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"centro": {"lat": lat, "lon": lon}, "radio_m": radio, "resultados": resultados}


def _bbox(valor: str | None) -> tuple[float, float, float, float] | None:
    if not valor:
        return None
    try:
        limites = tuple(float(parte.strip()) for parte in valor.split(","))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="bbox debe ser min_lon,min_lat,max_lon,max_lat.") from exc
    if len(limites) != 4:
        raise HTTPException(status_code=422, detail="bbox debe ser min_lon,min_lat,max_lon,max_lat.")
    min_lon, min_lat, max_lon, max_lat = limites
    if min_lon >= max_lon or min_lat >= max_lat:
        raise HTTPException(status_code=422, detail="bbox debe tener límites crecientes.")
    if min_lon < -76.05 or max_lon > -75.75 or min_lat < 4.60 or max_lat > 4.90:
        raise HTTPException(status_code=422, detail="bbox debe estar dentro del área de Cartago.")
    return min_lon, min_lat, max_lon, max_lat


@router.get("/alertas", summary="Lista huecos graves y fallas de alumbrado activos")
def alertas(bbox: str | None = Query(default=None, description="Caja opcional min_lon,min_lat,max_lon,max_lat.")) -> dict[str, Any]:
    """Ejemplo: `GET /api/move/alertas?bbox=-75.95,4.73,-75.90,4.78`."""
    limites = _bbox(bbox)
    resultados = ruteador.alertas_activas(limites)
    return {"alertas": resultados, "total": len(resultados), "bbox": list(limites) if limites else None}
