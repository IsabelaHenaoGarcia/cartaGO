"""Modelado de sombras urbanas de Cartago a partir de capas OSM locales.

Las geometrías se preparan en UTM 18N (EPSG:32618); la API devuelve GeoJSON
en WGS84 (EPSG:4326). Las alturas y radios de copa inferidos se identifican
como estimados para que no se confundan con etiquetas OSM observadas.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import geopandas as gpd
import pandas as pd
from pyproj import CRS, Transformer
from shapely import make_valid, transform as transform_geometry
from shapely.affinity import translate
from shapely.geometry import GeometryCollection, LineString, Point, box, mapping, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

from app.config import DATA_DIR
from app import config as app_config

logger = logging.getLogger(__name__)

CRS_METRICO = CRS.from_epsg(32618)
CRS_GEOGRAFICO = CRS.from_epsg(4326)
_A_UTM = Transformer.from_crs(CRS_GEOGRAFICO, CRS_METRICO, always_xy=True).transform
_A_WGS84 = Transformer.from_crs(CRS_METRICO, CRS_GEOGRAFICO, always_xy=True).transform
_ZONA_HORARIA = ZoneInfo("America/Bogota")
_VERSION_CACHE = "sombra-v1"
_MAX_ENTRADAS_MEMORIA = 24
_MAX_ENTRADAS_FRACCIONES = 16


@dataclass(frozen=True)
class _GeometriaBase:
    geometria: Any
    propiedades: dict[str, Any]


@dataclass
class _EstadoSombras:
    clave: str
    instante: datetime
    features: list[dict[str, Any]]
    geometries: list[Any]
    propiedades: list[dict[str, Any]]
    indice: STRtree | None
    union: Any
    solar: dict[str, Any]
    capas_faltantes: list[str]


_lock_datos = threading.RLock()
_lock_cache = threading.RLock()
_base_geometrias: dict[str, list[_GeometriaBase]] | None = None
_capas_faltantes: list[str] = []
_cache_memoria: OrderedDict[str, _EstadoSombras] = OrderedDict()
_cache_fracciones: OrderedDict[tuple[str, int, int], dict[tuple[Any, Any, Any], float]] = OrderedDict()


def _config_float(nombre: str, predeterminado: float) -> float:
    try:
        return max(0.0, float(getattr(app_config, nombre, predeterminado)))
    except (TypeError, ValueError):
        return predeterminado


def _cache_dir() -> Path:
    return Path(getattr(app_config, "SHADOW_CACHE_DIR", DATA_DIR / "cache" / "sombras"))


def _normalizar_instante(instante: datetime | str) -> datetime:
    """Interpreta fechas sin zona como hora local de Cartago."""
    if isinstance(instante, str):
        texto = instante.strip()
        if texto.endswith("Z"):
            texto = texto[:-1] + "+00:00"
        try:
            instante_dt = datetime.fromisoformat(texto)
        except ValueError as exc:
            raise ValueError("La fecha y hora debe tener formato ISO 8601.") from exc
    elif isinstance(instante, datetime):
        instante_dt = instante
    else:
        raise TypeError("instante debe ser datetime o texto ISO 8601.")

    if instante_dt.tzinfo is None:
        return instante_dt.replace(tzinfo=_ZONA_HORARIA)
    return instante_dt.astimezone(_ZONA_HORARIA)


def _instante_redondeado(instante: datetime | str) -> datetime:
    dt = _normalizar_instante(instante).astimezone(timezone.utc)
    minutos = max(1, int(_config_float("SHADOW_CACHE_ROUND_MINUTES", 15)))
    intervalo = minutos * 60
    marca = int(dt.timestamp())
    redondeada = int((marca + intervalo / 2) // intervalo * intervalo)
    return datetime.fromtimestamp(redondeada, tz=timezone.utc).astimezone(_ZONA_HORARIA)


def _clave_instante(instante: datetime) -> str:
    return f"{_VERSION_CACHE}-{instante.astimezone(timezone.utc).strftime('%Y%m%dT%H%MZ')}"


def longitud_sombra(altura_m: float, elevacion_deg: float, max_m: float | None = None) -> float:
    """Calcula altura/tan(elevación) y limita longitudes cerca del horizonte."""
    altura = max(0.0, float(altura_m))
    elevacion = float(elevacion_deg)
    limite = max_m if max_m is not None else _config_float("SHADOW_MAX_LENGTH_M", 120.0)
    limite = max(0.0, float(limite))
    if altura <= 0 or elevacion <= 0 or limite <= 0:
        return 0.0
    tangente = math.tan(math.radians(elevacion))
    if tangente <= 1e-8:
        return limite
    return min(limite, altura / tangente)


def _valor_fila(fila: Any, campo: str, default: Any = None) -> Any:
    try:
        valor = fila.get(campo, default)
    except AttributeError:
        valor = default
    if valor is None:
        return default
    try:
        if bool(pd.isna(valor)):
            return default
    except (TypeError, ValueError, AttributeError):
        pass
    return valor


def _parsear_medida(valor: Any, *, permitir_pies: bool = False) -> float | None:
    if valor is None:
        return None
    texto = str(valor).strip().lower().replace(",", ".")
    if not texto or texto in {"nan", "none", "unknown", "no"}:
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", texto)
    if not match:
        return None
    try:
        numero = float(match.group(0))
    except ValueError:
        return None
    if permitir_pies and ("ft" in texto or "feet" in texto or "'" in texto):
        numero *= 0.3048
    return numero if math.isfinite(numero) and numero > 0 else None


def _altura_edificio(fila: Any) -> tuple[float, str]:
    altura_osm = _parsear_medida(_valor_fila(fila, "height"), permitir_pies=True)
    if altura_osm is not None and altura_osm <= 300:
        return altura_osm, "osm_height"
    pisos = _parsear_medida(_valor_fila(fila, "building:levels"))
    if pisos is not None and pisos <= 80:
        return pisos * 3.0, "osm_levels"

    tipo = str(_valor_fila(fila, "building", "yes") or "yes").strip().lower()
    amenity = str(_valor_fila(fila, "amenity", "") or "").lower()
    religion = str(_valor_fila(fila, "religion", "") or "").lower()
    name = str(_valor_fila(fila, "name", "") or "").lower()
    if tipo in {"cathedral", "church", "chapel", "basilica", "temple"} or amenity == "place_of_worship" or "catedral" in name:
        return 24.0, "estimada"
    if tipo in {"commercial", "office", "retail", "industrial", "warehouse", "hotel", "apartments"}:
        return 12.0 if tipo in {"commercial", "office", "hotel", "apartments"} else 9.0, "estimada"
    if religion:
        return 18.0, "estimada"
    if tipo in {"house", "residential", "detached", "semidetached_house", "terrace"}:
        return 6.0, "estimada"
    return 6.0, "estimada"


def _poligono(geometria: Any, *, buffer_m: float = 3.0) -> Any | None:
    if geometria is None or geometria.is_empty:
        return None
    try:
        geom = make_valid(geometria)
    except Exception:
        geom = geometria
    if geom.geom_type in {"Polygon", "MultiPolygon"}:
        return geom
    if geom.geom_type == "GeometryCollection":
        partes = [parte for parte in geom.geoms if parte.geom_type in {"Polygon", "MultiPolygon"}]
        if partes:
            return unary_union(partes)
    if buffer_m > 0:
        return geom.buffer(buffer_m)
    return None


def _leer_capa(nombre: str, *, requerir_poligono: bool = False) -> tuple[list[tuple[Any, Any]], str | None]:
    ruta = DATA_DIR / nombre
    if not ruta.is_file():
        return [], f"No existe la capa {nombre}."
    try:
        capa = gpd.read_file(ruta)
        if capa.empty:
            return [], f"La capa {nombre} no contiene geometrías."
        if capa.crs is None:
            capa = capa.set_crs(CRS_GEOGRAFICO, allow_override=True)
        capa = capa.to_crs(CRS_METRICO)
        salida: list[tuple[Any, Any]] = []
        for _, fila in capa.iterrows():
            geom = fila.geometry
            if geom is None or geom.is_empty:
                continue
            props = fila.drop(labels=["geometry"], errors="ignore").to_dict()
            props = {str(k): _limpiar_json(v) for k, v in props.items()}
            if requerir_poligono:
                geom = _poligono(geom)
            if geom is not None and not geom.is_empty:
                salida.append((geom, props))
        if not salida:
            return [], f"La capa {nombre} no produjo geometrías utilizables."
        return salida, None
    except Exception as exc:
        logger.exception("No se pudo preparar la capa geoespacial %s", nombre)
        return [], f"No se pudo leer la capa {nombre}: {exc.__class__.__name__}."


def _limpiar_json(valor: Any) -> Any:
    if valor is None:
        return None
    try:
        if bool(pd.isna(valor)):
            return None
    except (TypeError, ValueError, AttributeError):
        pass
    if hasattr(valor, "item"):
        try:
            return valor.item()
        except (ValueError, TypeError):
            pass
    if isinstance(valor, (str, int, float, bool)):
        return valor
    return str(valor)


def _cargar_geometrias_base() -> tuple[dict[str, list[_GeometriaBase]], list[str]]:
    global _base_geometrias, _capas_faltantes
    with _lock_datos:
        if _base_geometrias is not None:
            return _base_geometrias, list(_capas_faltantes)

        faltantes: list[str] = []
        buildings, err = _leer_capa("cartago_edificios.geojson", requerir_poligono=True)
        if err:
            faltantes.append(err)
        trees, err = _leer_capa("cartago_arboles.geojson")
        if err:
            faltantes.append(err)
        parks, err = _leer_capa("cartago_areas_verdes.geojson", requerir_poligono=True)
        if err:
            faltantes.append(err)
        covered, err = _leer_capa("cartago_elementos_urbanos.geojson")
        if err:
            faltantes.append(err)

        park_geoms = [geom for geom, _ in parks]
        try:
            park_index = STRtree(park_geoms) if park_geoms else None
        except Exception:
            park_index = None

        base_buildings: list[_GeometriaBase] = []
        for geom, props in buildings:
            height, source = _altura_edificio(props)
            geom_polygon = _poligono(geom, buffer_m=4.0)
            if geom_polygon is None or geom_polygon.is_empty:
                continue
            base_buildings.append(_GeometriaBase(geom_polygon, {"tipo": "edificio", "altura_m": height, "altura_fuente": source, "nombre": props.get("name"), "fuente": "OpenStreetMap", "es_demo": False}))

        tree_radius = _config_float("TREE_CANOPY_RADIUS_M", 3.5)
        park_radius = _config_float("PARK_TREE_CANOPY_RADIUS_M", 5.0)
        tree_height = _config_float("TREE_HEIGHT_M", 8.0)
        base_trees: list[_GeometriaBase] = []
        for geom, props in trees:
            if geom.geom_type == "Point":
                point = geom
            else:
                point = geom.representative_point()
            radio = tree_radius
            if park_index is not None:
                try:
                    if len(park_index.query(point, predicate="intersects")):
                        radio = park_radius
                except Exception:
                    if any(parque.intersects(point) for parque in park_geoms):
                        radio = park_radius
            canopy = point.buffer(radio)
            base_trees.append(_GeometriaBase(canopy, {"tipo": "arbol", "altura_m": tree_height, "altura_fuente": "estimada", "radio_copa_m": radio, "radio_fuente": "estimado", "nombre": props.get("name"), "fuente": "OpenStreetMap", "es_demo": False}))

        base_permanentes: list[_GeometriaBase] = []
        for geom, props in covered:
            cover = str(props.get("covered", "")).strip().lower() in {"yes", "true", "1"}
            building_type = str(props.get("building", "")).strip().lower()
            amenity_type = str(props.get("amenity", "")).strip().lower()
            arcade = building_type in {"arcade", "roof", "canopy"} or amenity_type in {"shelter", "bus_station"}
            if not (cover or arcade):
                continue
            geom_polygon = _poligono(geom, buffer_m=2.5)
            if geom_polygon is None or geom_polygon.is_empty:
                continue
            base_permanentes.append(_GeometriaBase(geom_polygon, {"tipo": "cubierta_permanente", "altura_fuente": "no_aplica", "fuente": "OpenStreetMap", "es_demo": False}))

        _base_geometrias = {"edificio": base_buildings, "arbol": base_trees, "cubierta_permanente": base_permanentes}
        _capas_faltantes = faltantes
        logger.info("Capas de sombras preparadas: %s", {k: len(v) for k, v in _base_geometrias.items()})
        return _base_geometrias, list(_capas_faltantes)


def _buscar_posicion_solar(instante: datetime) -> dict[str, Any]:
    try:
        from app.services.motor_solar import calcular_posicion_solar

        posicion = calcular_posicion_solar(instante)
        return dict(posicion)
    except (ImportError, AttributeError, ValueError, TypeError):
        logger.exception("El servicio solar no respondió; se usa pvlib directamente como respaldo.")
        import pandas as pd
        import pvlib

        instante_local = _normalizar_instante(instante)
        lat, lon = getattr(app_config, "CARTAGO_CENTRO", (4.7464, -75.9117))
        posicion = pvlib.solarposition.get_solarposition(
            pd.DatetimeIndex([instante_local]), latitude=lat, longitude=lon
        ).iloc[0]
        elevacion = float(posicion["apparent_elevation"] if "apparent_elevation" in posicion else posicion["elevation"])
        azimut = float(posicion["azimuth"])
        return {"elevacion_deg": elevacion, "azimut_deg": azimut, "es_de_noche": elevacion <= 0}


def _claves_solares(posicion: dict[str, Any]) -> tuple[float, float, bool]:
    elevacion = posicion.get("elevacion_deg", posicion.get("elevacion_grados", posicion.get("elevacion", posicion.get("elevation", 0.0))))
    azimut = posicion.get("azimut_deg", posicion.get("azimut_grados", posicion.get("azimut", posicion.get("azimuth", 0.0))))
    noche = bool(posicion.get("es_de_noche", float(elevacion) <= 0))
    try:
        return float(elevacion), float(azimut), noche
    except (TypeError, ValueError):
        return 0.0, 0.0, True


def _sombra_desplazada(huella: Any, altura_m: float, elevacion: float, azimut: float) -> Any | None:
    longitud = longitud_sombra(altura_m, elevacion)
    if longitud <= 0:
        return None
    angulo = math.radians(azimut)
    dx = -longitud * math.sin(angulo)
    dy = -longitud * math.cos(angulo)
    trasladada = translate(huella, xoff=dx, yoff=dy)
    sombra = unary_union([huella, trasladada]).convex_hull
    return sombra if not sombra.is_empty else None


def _feature(geom_utm: Any, propiedades: dict[str, Any]) -> tuple[dict[str, Any], Any] | None:
    try:
        geom_wgs = transform_geometry(geom_utm, _A_WGS84, interleaved=False)
        if geom_wgs.is_empty:
            return None
        props = {k: _limpiar_json(v) for k, v in propiedades.items()}
        return {"type": "Feature", "geometry": mapping(geom_wgs), "properties": props}, geom_utm
    except Exception:
        logger.exception("No fue posible convertir una sombra a GeoJSON.")
        return None


def _cache_path(clave: str) -> Path:
    return _cache_dir() / f"{clave}.geojson"


def _leer_cache_disco(clave: str, instante: datetime, solar: dict[str, Any]) -> _EstadoSombras | None:
    ruta = _cache_path(clave)
    if not ruta.is_file():
        return None
    try:
        with ruta.open("r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
        features = datos.get("features", [])
        geoms: list[Any] = []
        props: list[dict[str, Any]] = []
        kept: list[dict[str, Any]] = []
        for feature in features:
            geom = shape(feature["geometry"])
            if geom.is_empty:
                continue
            kept.append(feature)
            geoms.append(transform_geometry(geom, _A_UTM, interleaved=False))
            props.append(dict(feature.get("properties", {})))
        return _crear_estado(clave, instante, kept, geoms, props, solar, list(datos.get("capas_faltantes", [])))
    except Exception:
        logger.warning("Se descarta la caché de sombras ilegible: %s", ruta, exc_info=True)
        return None


def _guardar_cache_disco(estado: _EstadoSombras) -> None:
    ruta = _cache_path(estado.clave)
    temporal = ruta.with_suffix(".tmp")
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        documento = {"type": "FeatureCollection", "features": estado.features, "capas_faltantes": estado.capas_faltantes}
        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump(documento, archivo, ensure_ascii=False, separators=(",", ":"))
        os.replace(temporal, ruta)
        archivos = sorted(ruta.parent.glob(f"{_VERSION_CACHE}-*.geojson"), key=lambda p: p.stat().st_mtime, reverse=True)
        for viejo in archivos[_MAX_ENTRADAS_MEMORIA:]:
            try:
                viejo.unlink(missing_ok=True)
            except OSError:
                logger.debug("No se pudo limpiar caché antigua %s", viejo)
    except (OSError, TypeError, ValueError):
        logger.warning("No se pudo persistir la caché de sombras %s", ruta, exc_info=True)
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass


def _crear_estado(clave: str, instante: datetime, features: list[dict[str, Any]], geoms: list[Any], props: list[dict[str, Any]], solar: dict[str, Any], faltantes: list[str]) -> _EstadoSombras:
    indice = STRtree(geoms) if geoms else None
    union = unary_union(geoms) if geoms else GeometryCollection()
    return _EstadoSombras(clave, instante, features, geoms, props, indice, union, solar, faltantes)


def _calcular_estado(instante: datetime, solar: dict[str, Any]) -> _EstadoSombras:
    clave = _clave_instante(instante)
    with _lock_cache:
        encontrado = _cache_memoria.get(clave)
        if encontrado is not None:
            _cache_memoria.move_to_end(clave)
            return encontrado

    estado_disco = _leer_cache_disco(clave, instante, solar)
    if estado_disco is not None:
        with _lock_cache:
            _cache_memoria[clave] = estado_disco
            while len(_cache_memoria) > _MAX_ENTRADAS_MEMORIA:
                _cache_memoria.popitem(last=False)
        return estado_disco

    base, faltantes = _cargar_geometrias_base()
    elevacion, azimut, noche = _claves_solares(solar)
    features: list[dict[str, Any]] = []
    geoms: list[Any] = []
    props: list[dict[str, Any]] = []
    for elemento in base["cubierta_permanente"]:
        creado = _feature(elemento.geometria, {**elemento.propiedades, "es_permanente": True})
        if creado:
            feature, geom = creado
            features.append(feature)
            geoms.append(geom)
            props.append(feature["properties"])

    if elevacion > 0 and not noche:
        for categoria in ("edificio", "arbol"):
            for elemento in base[categoria]:
                altura = float(elemento.propiedades.get("altura_m", 0.0))
                if categoria == "arbol":
                    # El dosel proporciona cobertura directa y proyecta sombra solar.
                    huella = elemento.geometria
                    clase = "copa_arbol"
                else:
                    huella = elemento.geometria
                    clase = "edificio"
                sombra = _sombra_desplazada(huella, altura, elevacion, azimut)
                if sombra is None:
                    continue
                sombra_props = {**elemento.propiedades, "tipo": clase, "elevacion_solar_deg": round(elevacion, 3), "azimut_solar_deg": round(azimut, 3), "es_permanente": False}
                creado = _feature(sombra, sombra_props)
                if creado:
                    feature, geom = creado
                    features.append(feature)
                    geoms.append(geom)
                    props.append(feature["properties"])
                if categoria == "arbol":
                    canopy_props = {**elemento.propiedades, "tipo": "copa_arbol", "cobertura_directa": True, "es_permanente": True}
                    creado = _feature(huella, canopy_props)
                    if creado:
                        feature, geom = creado
                        features.append(feature)
                        geoms.append(geom)
                        props.append(feature["properties"])

    estado = _crear_estado(clave, instante, features, geoms, props, solar, faltantes)
    _guardar_cache_disco(estado)
    with _lock_cache:
        _cache_memoria[clave] = estado
        while len(_cache_memoria) > _MAX_ENTRADAS_MEMORIA:
            _cache_memoria.popitem(last=False)
    return estado


def _bbox_utm(bbox: tuple[float, float, float, float] | None) -> Any | None:
    if bbox is None:
        return None
    if len(bbox) != 4:
        raise ValueError("bbox debe contener minlon,minlat,maxlon,maxlat.")
    min_lon, min_lat, max_lon, max_lat = (float(v) for v in bbox)
    if min_lon >= max_lon or min_lat >= max_lat:
        raise ValueError("bbox requiere mínimos menores que máximos.")
    if not (-180 <= min_lon <= 180 and -180 <= max_lon <= 180 and -90 <= min_lat <= 90 and -90 <= max_lat <= 90):
        raise ValueError("bbox debe expresarse en grados EPSG:4326.")
    return transform_geometry(box(min_lon, min_lat, max_lon, max_lat), _A_UTM, interleaved=False)


def calcular_sombras(instante: datetime | str, bbox: tuple[float, float, float, float] | None = None) -> dict[str, Any]:
    """Devuelve sombras GeoJSON en EPSG:4326; bbox usa minlon,minlat,maxlon,maxlat."""
    dt = _instante_redondeado(instante)
    solar = _buscar_posicion_solar(dt)
    estado = _calcular_estado(dt, solar)
    limite = _bbox_utm(bbox)
    resultado: list[dict[str, Any]] = []
    for feature, geom in zip(estado.features, estado.geometries):
        if limite is not None:
            if not geom.intersects(limite):
                continue
            geom = geom.intersection(limite)
            if geom.is_empty:
                continue
            geom_wgs = transform_geometry(geom, _A_WGS84, interleaved=False)
            feature = {**feature, "geometry": mapping(geom_wgs)}
        resultado.append(feature)
    elevacion, azimut, noche = _claves_solares(solar)
    return {
        "type": "FeatureCollection",
        "features": resultado,
        "coordinate_reference_system": "EPSG:4326",
        "instante": dt.isoformat(),
        "es_de_noche": noche or elevacion <= 0,
        "elevacion_solar_deg": round(elevacion, 3),
        "azimut_solar_deg": round(azimut, 3),
        "fuente": "OpenStreetMap y pvlib",
        "capas_faltantes": estado.capas_faltantes,
        "cache": {"clave": estado.clave, "resolucion_min": int(_config_float("SHADOW_CACHE_ROUND_MINUTES", 15))},
    }


def punto_en_sombra(lat: float, lon: float, instante: datetime | str) -> dict[str, Any]:
    """Consulta por índice espacial si el punto está dentro de sombra/copa."""
    punto_lat = float(lat)
    punto_lon = float(lon)
    if not (-90 <= punto_lat <= 90 and -180 <= punto_lon <= 180):
        raise ValueError("Las coordenadas deben estar en grados EPSG:4326.")
    dt = _instante_redondeado(instante)
    solar = _buscar_posicion_solar(dt)
    estado = _calcular_estado(dt, solar)
    punto = transform_geometry(Point(punto_lon, punto_lat), _A_UTM, interleaved=False)
    if estado.indice is not None:
        try:
            indices = estado.indice.query(punto, predicate="covered_by")
        except TypeError:
            indices = estado.indice.query(punto)
        for idx in indices:
            indice = int(idx)
            geom = estado.geometries[indice]
            if geom.covers(punto):
                props = estado.propiedades[indice]
                return {
                    "en_sombra": True,
                    "tipo": props.get("tipo", "sombra"),
                    "altura_fuente": props.get("altura_fuente"),
                    "radio_fuente": props.get("radio_fuente"),
                    "es_permanente": bool(props.get("es_permanente", False)),
                    "instante": dt.isoformat(),
                    "fuente": props.get("fuente", "OpenStreetMap"),
                    "es_demo": bool(props.get("es_demo", False)),
                    "capas_faltantes": estado.capas_faltantes,
                }
    return {"en_sombra": False, "tipo": None, "es_permanente": False, "instante": dt.isoformat(), "fuente": "OpenStreetMap y pvlib", "es_demo": False, "capas_faltantes": estado.capas_faltantes}


def _grafo_a_utm(grafo: Any) -> Any:
    crs_text = getattr(grafo, "graph", {}).get("crs") if hasattr(grafo, "graph") else None
    try:
        crs = CRS.from_user_input(crs_text) if crs_text is not None else None
    except Exception:
        crs = None
    if crs is not None:
        if crs == CRS_METRICO:
            return lambda geom: geom
        convertir = Transformer.from_crs(crs, CRS_METRICO, always_xy=True).transform
        return lambda geom: transform_geometry(geom, convertir, interleaved=False)
    try:
        node_id = next(iter(grafo.nodes))
        nodo = grafo.nodes[node_id]
        lon, lat = float(nodo["x"]), float(nodo["y"])
        if -180 <= lon <= 180 and -90 <= lat <= 90:
            return lambda geom: transform_geometry(geom, _A_UTM, interleaved=False)
    except (StopIteration, KeyError, TypeError, ValueError):
        pass
    return lambda geom: geom


def _linea_arista(grafo: Any, origen: Any, destino: Any, datos: dict[str, Any], convertir_a_utm: Any) -> Any | None:
    geometria = datos.get("geometry")
    if geometria is not None and not geometria.is_empty:
        try:
            return convertir_a_utm(geometria)
        except Exception:
            return None
    try:
        nodo_a = grafo.nodes[origen]
        nodo_b = grafo.nodes[destino]
        linea = LineString([(float(nodo_a["x"]), float(nodo_a["y"])), (float(nodo_b["x"]), float(nodo_b["y"]))])
        return convertir_a_utm(linea)
    except (KeyError, TypeError, ValueError):
        return None


def fraccion_sombra_por_arista(grafo: Any, instante: datetime | str) -> dict[tuple[Any, Any, Any], float]:
    """Muestrea cada arista a intervalos configurables y devuelve fracción 0..1."""
    dt = _instante_redondeado(instante)
    clave = _clave_instante(dt)
    try:
        numero_aristas = grafo.number_of_edges()
    except AttributeError:
        numero_aristas = len(list(grafo.edges))
    cache_key = (clave, id(grafo), int(numero_aristas))
    with _lock_cache:
        if cache_key in _cache_fracciones:
            _cache_fracciones.move_to_end(cache_key)
            return dict(_cache_fracciones[cache_key])

    solar = _buscar_posicion_solar(dt)
    estado = _calcular_estado(dt, solar)
    paso_m = max(1.0, _config_float("SHADOW_SAMPLE_SPACING_M", 7.0))
    convertir_a_utm = _grafo_a_utm(grafo)
    resultado: dict[tuple[Any, Any, Any], float] = {}
    try:
        iterator = grafo.edges(keys=True, data=True) if grafo.is_multigraph() else ((u, v, 0, d) for u, v, d in grafo.edges(data=True))
    except AttributeError:
        iterator = ((u, v, 0, d) for u, v, d in grafo.edges(data=True))
    for origen, destino, key, datos in iterator:
        linea = _linea_arista(grafo, origen, destino, datos, convertir_a_utm)
        if linea is None or linea.is_empty or estado.union.is_empty:
            resultado[(origen, destino, key)] = 0.0
            continue
        largo = float(linea.length)
        muestras = max(1, int(math.ceil(largo / paso_m)))
        total = 0
        en_sombra = 0
        for i in range(muestras + 1):
            punto = linea.interpolate(largo * i / muestras) if largo > 0 else linea.interpolate(0)
            total += 1
            if estado.union.covers(punto):
                en_sombra += 1
        resultado[(origen, destino, key)] = en_sombra / total if total else 0.0

    with _lock_cache:
        _cache_fracciones[cache_key] = resultado
        while len(_cache_fracciones) > _MAX_ENTRADAS_FRACCIONES:
            _cache_fracciones.popitem(last=False)
    return dict(resultado)


def invalidar_cache_sombras() -> None:
    """Invalida índices y sombras en memoria para procesos que cambien capas OSM."""
    global _base_geometrias, _capas_faltantes
    with _lock_datos:
        _base_geometrias = None
        _capas_faltantes = []
    with _lock_cache:
        _cache_memoria.clear()
        _cache_fracciones.clear()
    try:
        for ruta in _cache_dir().glob(f"{_VERSION_CACHE}-*.geojson"):
            ruta.unlink(missing_ok=True)
    except OSError:
        logger.warning("No se pudo limpiar la caché de sombras en disco", exc_info=True)

