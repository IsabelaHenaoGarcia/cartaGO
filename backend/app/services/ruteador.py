"""Enrutamiento urbano multimodal para SOMBRA MOVE.

Los grafos son locales y dirigidos como los entrega OSMnx. Los costes se
calculan en Python a partir de tiempo, sombras, iluminación y reportes activos;
los reportes nunca se convierten en restricciones duras para que una incidencia
aislada no desconecte artificialmente la red.
"""

from __future__ import annotations

import logging
import json
import hashlib
import math
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo

import networkx as nx
import osmnx as ox
from pyproj import Transformer
from shapely import transform as transform_geometry
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
from sqlalchemy import select

from app import config
from app.db import SessionLocal
from app.models import Barrio, MarcaAliada, Promocion, Reporte, SitioTuristico
from app.services.clima import obtener_clima
from app.services.comodidad import calcular_indice_comodidad
from app.services.sombras import fraccion_sombra_por_arista
from app.services.motor_solar import calcular_posicion_solar
from app.services.ruta_despejada import costo_arista, peso_penalizacion

_TERMICAS: dict[tuple[str, int], tuple[nx.MultiDiGraph, dict[tuple[Any, Any, Any], dict[str, Any]]]] = {}
_LOCK_TERMICAS = threading.RLock()
ATRIBUCIONES_BIOMAP = [
    "BioMap Cartago (I.E. Sor María Juliana; Mosquera Cadavid, Mejia Ortiz y Cardenas Orozco, 2026, https://github.com/alguarito/biomap-cartago)",
    "Landsat 8-9 Collection 2 Level-2, cortesía del U.S. Geological Survey",
    "Contiene datos modificados de Copernicus Sentinel",
    "© ESA WorldCover project 2021 (CC BY 4.0)",
    "© colaboradores de OpenStreetMap (ODbL)",
]

logger = logging.getLogger(__name__)
ZONA_CARTAGO = ZoneInfo("America/Bogota")
_A_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32618", always_xy=True).transform

PRESETS = {"rapida": 0.0, "equilibrada": 0.5, "fresca": 0.9, "segura": 0.9}
MODOS = {"peaton", "moto", "carro"}
_GRAFOS: dict[str, nx.MultiDiGraph] = {}
_LOCK_GRAFOS = threading.RLock()
_LOCK_PENALIZACIONES = threading.RLock()
_PENALIZACIONES: dict[tuple[str, int, int], dict[tuple[Any, Any, Any], list[dict[str, Any]]]] = {}
_PENALIZACIONES_CREADA: dict[tuple[str, int, int], datetime] = {}
_MAX_CACHES = 8
_MAX_SNAP_METROS = 450.0
_MEJOR_HORA_CACHE: dict[str, tuple[datetime, dict[str, Any] | None]] = {}
_LOCK_MEJOR_HORA = threading.RLock()


@dataclass(frozen=True)
class PuntoMOVE:
    """Punto WGS84 aceptado por el enrutador."""

    lat: float
    lon: float
    nombre: str | None = None


def _config(nombre: str, defecto: Any) -> Any:
    return getattr(config, nombre, defecto)


def _validar_punto(punto: PuntoMOVE) -> None:
    lat_min = float(_config("CARTAGO_LAT_MIN", 4.60))
    lat_max = float(_config("CARTAGO_LAT_MAX", 4.90))
    lon_min = float(_config("CARTAGO_LON_MIN", -76.05))
    lon_max = float(_config("CARTAGO_LON_MAX", -75.75))
    if not (math.isfinite(punto.lat) and math.isfinite(punto.lon)):
        raise ValueError("Las coordenadas deben ser valores numéricos finitos.")
    if not lat_min <= punto.lat <= lat_max or not lon_min <= punto.lon <= lon_max:
        raise ValueError("El punto está fuera del área de Cartago.")


def _instante_local(valor: datetime | str | None) -> datetime:
    if valor is None:
        actual = datetime.now(ZONA_CARTAGO)
        return actual.replace(minute=0, second=0, microsecond=0)
    if isinstance(valor, str):
        texto = valor.strip()
        try:
            if len(texto) == 5 and texto[2] == ":":
                hora, minuto = (int(parte) for parte in texto.split(":"))
                ahora = datetime.now(ZONA_CARTAGO)
                valor = ahora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
            else:
                valor = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        except (ValueError, TypeError) as exc:
            raise ValueError("La hora debe ser HH:MM local o una fecha ISO 8601 válida.") from exc
    if not isinstance(valor, datetime):
        raise ValueError("La hora debe ser HH:MM local o una fecha ISO 8601 válida.")
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=ZONA_CARTAGO)
    else:
        valor = valor.astimezone(ZONA_CARTAGO)
    return valor.replace(second=0, microsecond=0)


def _cargar_grafo(modo: str) -> nx.MultiDiGraph:
    tipo = "walk" if modo == "peaton" else "drive"
    with _LOCK_GRAFOS:
        existente = _GRAFOS.get(tipo)
        if existente is not None:
            return existente
        archivo = Path(config.DATA_DIR) / f"cartago_grafo_{tipo}.graphml"
        if not archivo.is_file():
            raise RuntimeError(f"No está disponible el grafo {tipo} de Cartago; ejecuta el seed de datos.")
        try:
            grafo = ox.load_graphml(filepath=archivo)
        except Exception as exc:
            logger.exception("No se pudo cargar el grafo local %s", archivo)
            raise RuntimeError(f"No se pudo leer el grafo {tipo} de Cartago.") from exc
        if grafo.number_of_nodes() == 0 or grafo.number_of_edges() == 0:
            raise RuntimeError(f"El grafo {tipo} de Cartago no contiene calles utilizables.")
        if not grafo.is_directed():
            grafo = nx.MultiDiGraph(grafo)
        _GRAFOS[tipo] = grafo
        return grafo


def _distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radio = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radio * math.asin(math.sqrt(min(1.0, a)))


def _ajustar_nodo(grafo: nx.MultiDiGraph, punto: PuntoMOVE) -> tuple[Any, float]:
    try:
        nodo = ox.distance.nearest_nodes(grafo, X=punto.lon, Y=punto.lat)
    except Exception as exc:
        logger.exception("Falló el ajuste al nodo más cercano")
        raise ValueError("No se encontró una vía cercana para este punto.") from exc
    datos = grafo.nodes[nodo]
    distancia = _distancia_m(punto.lat, punto.lon, float(datos["y"]), float(datos["x"]))
    maximo = float(_config("MOVE_MAX_SNAP_DISTANCE_M", _MAX_SNAP_METROS))
    if distancia > maximo:
        raise ValueError(f"El punto queda a {distancia:.0f} m de la vía más cercana; máximo permitido: {maximo:.0f} m.")
    return nodo, distancia


def _valor_tag(valor: Any) -> str:
    if isinstance(valor, (list, tuple, set)):
        return str(next(iter(valor), ""))
    return str(valor or "")


def _velocidad_kmh(atributos: dict[str, Any], modo: str) -> float:
    if modo == "peaton":
        return float(_config("MOVE_SPEED_PEATON_KMH", 4.8))
    por_via = _config(
        "MOVE_SPEEDS_KMH",
        {"motorway": 55, "trunk": 45, "primary": 35, "secondary": 30, "tertiary": 25, "residential": 20, "unclassified": 18, "service": 12, "living_street": 10},
    )
    highway = _valor_tag(atributos.get("highway", "residential")).split(",")[0]
    if highway in {"footway", "pedestrian", "steps", "path", "cycleway", "track"}:
        highway = "residential"
    try:
        return max(5.0, float(por_via.get(highway, por_via.get("default", 20))))
    except (AttributeError, TypeError, ValueError):
        return 20.0


def _iluminado(atributos: dict[str, Any]) -> bool | None:
    valor = _valor_tag(atributos.get("lit", "")).strip().lower()
    if valor in {"yes", "true", "1", "24/7", "automatic", "sunset-sunrise"}:
        return True
    if valor in {"no", "false", "0"}:
        return False
    return None


def _aristas(grafo: nx.MultiDiGraph) -> Iterable[tuple[Any, Any, Any, dict[str, Any]]]:
    return grafo.edges(keys=True, data=True) if grafo.is_multigraph() else ((u, v, 0, d) for u, v, d in grafo.edges(data=True))


def _linea_arista(grafo: nx.MultiDiGraph, u: Any, v: Any, datos: dict[str, Any]) -> LineString:
    geometria = datos.get("geometry")
    if geometria is not None and not geometria.is_empty:
        return geometria
    return LineString([(float(grafo.nodes[u]["x"]), float(grafo.nodes[u]["y"])), (float(grafo.nodes[v]["x"]), float(grafo.nodes[v]["y"]))])


def _atributos_termicos(grafo: nx.MultiDiGraph) -> dict[tuple[Any, Any, Any], dict[str, Any]]:
    """Atributos espaciales BioMap por arista; caché persistente versionada."""
    try:
        from app.services import biomap
    except ImportError:
        return {}
    if not any(biomap.disponible(c) for c in ("lst", "ndvi", "arbolado", "construido")):
        return {}
    clave = ("biomap-v1", id(grafo))
    with _LOCK_TERMICAS:
        cacheado = _TERMICAS.get(clave)
        if cacheado is not None and cacheado[0] is grafo:
            return cacheado[1]
        aristas = list(_aristas(grafo))
        firma_base = "|".join(f"{u}:{v}:{k}:{d.get('length', 0)}" for u, v, k, d in aristas)
        firma_base += "|" + "|".join(str(biomap.metadata(c)) for c in ("lst", "ndvi", "arbolado", "construido") if biomap.disponible(c))
        firma_hash = hashlib.sha256(firma_base.encode("utf-8")).hexdigest()[:20]
        firma = f"v1-{grafo.number_of_nodes()}-{grafo.number_of_edges()}-{firma_hash}"
        archivo = Path(_config("MOVE_THERMAL_CACHE_DIR", Path(config.DATA_DIR) / "cache" / "move_thermal")) / f"{firma}.json"
        valores: list[dict[str, Any]] | None = None
        try:
            if archivo.is_file():
                datos = json.loads(archivo.read_text(encoding="utf-8"))
                if datos.get("version") == 1 and len(datos.get("edges", [])) == len(aristas):
                    valores = datos["edges"]
        except (OSError, ValueError, TypeError):
            valores = None
        if valores is None:
            valores = []
            for u, v, _key, attrs in aristas:
                linea = _linea_arista(grafo, u, v, attrs)
                def promedio(capa: str, normalizar: bool = False) -> float | None:
                    try:
                        muestras = biomap.muestrear_linea(capa, linea, 20.0)
                        procesadas = [biomap.normalizar(capa, x) if normalizar and x is not None else x for x in muestras]
                        finitas = [float(x) for x in procesadas if x is not None and math.isfinite(float(x))]
                        return sum(finitas) / len(finitas) if finitas else None
                    except (ValueError, TypeError, KeyError):
                        return None
                lst = promedio("lst", True)
                arb = promedio("arbolado", True)
                ndvi = promedio("ndvi", True)
                tree_parts = [x for x in (arb, ndvi) if x is not None]
                valores.append({"calor_suelo_norm": lst, "cobertura_arbolada": sum(tree_parts) / len(tree_parts) if tree_parts else None,
                               "construido_pct": promedio("construido", True), "calor_suelo_c": promedio("lst")})
            try:
                archivo.parent.mkdir(parents=True, exist_ok=True)
                archivo.write_text(json.dumps({"version": 1, "edges": valores}, ensure_ascii=False), encoding="utf-8")
            except OSError:
                logger.warning("No se pudo persistir la caché térmica de MOVE", exc_info=True)
        salida = {(u, v, k): dict(valores[i]) for i, (u, v, k, _a) in enumerate(aristas)}
        _TERMICAS[clave] = (grafo, salida)
        return salida


def _factor_solar(instante: datetime) -> float:
    try:
        solar = calcular_posicion_solar(instante)
        elevacion = float(solar["elevacion_deg"])
        maximo = max(1.0, float(solar.get("elevacion_maxima_grados") or 90.0))
        return max(0.0, min(1.0, math.sin(math.radians(max(0.0, elevacion))) / math.sin(math.radians(maximo))))
    except (KeyError, TypeError, ValueError):
        return 0.0


def _exposicion_termica(atributos: dict[str, Any], sombra_edificios: float, factor_solar: float) -> tuple[float | None, float | None, float | None]:
    calor, arboles, construido = (atributos.get(k) for k in ("calor_suelo_norm", "cobertura_arbolada", "construido_pct"))
    if calor is None and arboles is None and construido is None:
        return None, None, atributos.get("calor_suelo_c")
    sombra = max(float(sombra_edificios), float(arboles or 0.0))
    w = _config("MOVE_THERMAL_WEIGHTS", {})
    term_calor = float(calor) if calor is not None else 0.5
    term_sombra = 1.0 - sombra
    term_construido = float(construido) if construido is not None else 0.5
    weights_presentes = [(float(w.get("calor_suelo_norm", 0.5)), calor is not None),
                         (float(w.get("sombra_efectiva", 0.35)), arboles is not None or sombra_edificios > 0),
                         (float(w.get("construido_pct", 0.15)), construido is not None)]
    denom = sum(weight for weight, yes in weights_presentes if yes)
    raw = (sum(weight * value for (weight, yes), value in zip(weights_presentes, (term_calor, term_sombra, term_construido)) if yes) / denom) if denom else None
    return (max(0.0, min(1.0, raw * factor_solar)) if raw is not None else None, sombra, atributos.get("calor_suelo_c"))


def _urgencia_factor(valor: Any) -> float:
    valores = _config("MOVE_REPORT_URGENCY_WEIGHTS", {"baja": 0.25, "media": 0.5, "alta": 0.8, "critica": 1.0})
    return float(valores.get(str(valor or "media").lower(), 0.5))


def _cargar_penalizaciones(grafo: nx.MultiDiGraph, tipo_grafo: str) -> dict[tuple[Any, Any, Any], list[dict[str, Any]]]:
    clave = (tipo_grafo, id(grafo), grafo.number_of_edges())
    with _LOCK_PENALIZACIONES:
        cache = _PENALIZACIONES.get(clave)
        ttl = float(_config("MOVE_CACHE_PENALIZACIONES_SECONDS", 60))
        creada = _PENALIZACIONES_CREADA.get(clave)
        if cache is not None and creada is not None and (datetime.now() - creada).total_seconds() <= ttl:
            return cache
        _PENALIZACIONES.pop(clave, None)
        with SessionLocal() as session:
            reportes = session.scalars(
                select(Reporte).where(Reporte.estado.in_(("pendiente", "en_proceso")))
            ).all()
            datos_reportes = [
                {
                    "id": r.id,
                    "categoria": r.categoria,
                    "riesgo_nivel": getattr(r, "riesgo_nivel", None),
                    "urgencia": r.urgencia,
                    "estado": r.estado,
                    "confirmaciones": int(r.confirmaciones or 0),
                    "descripcion": r.descripcion or "",
                    "lat": float(r.lat),
                    "lon": float(r.lon),
                    "es_demo": bool(r.es_demo),
                    "factor": _urgencia_factor(r.urgencia) * (1.0 + min(5, int(r.confirmaciones or 0)) * 0.15),
                }
                for r in reportes
            ]
        aristas = list(_aristas(grafo))
        geometries = [_linea_arista(grafo, u, v, d) for u, v, _k, d in aristas]
        a_utm = [transform_geometry(geom, _A_UTM, interleaved=False) for geom in geometries]
        indice = STRtree(a_utm) if a_utm else None
        salida: dict[tuple[Any, Any, Any], list[dict[str, Any]]] = {}
        max_dist = float(_config("MOVE_MAX_REPORT_DISTANCE_M", 25.0))
        if indice is not None:
            for reporte in datos_reportes:
                indice_categoria = str(reporte["categoria"]).lower()
                if indice_categoria not in {"bache", "alumbrado", "hueco", "iluminado", "iluminacion", "alumbrado_dañado", "alumbrado_danado"}:
                    continue
                punto = transform_geometry(Point(reporte["lon"], reporte["lat"]), _A_UTM, interleaved=False)
                try:
                    candidatos = indice.query(punto.buffer(max_dist), predicate="intersects")
                except TypeError:
                    candidatos = indice.query(punto.buffer(max_dist))
                distancias = [(int(idx), float(a_utm[int(idx)].distance(punto))) for idx in candidatos]
                cercanas = [(n, d) for n, d in distancias if d <= max_dist]
                if not cercanas:
                    continue
                distancia_minima = min(d for _n, d in cercanas)
                # Un reporte se asigna a una arista física más cercana. Si esa
                # calle está representada en ambos sentidos, penaliza ambas
                # direcciones equivalentes, sin extenderse a calles paralelas.
                seleccionadas = [n for n, d in cercanas if d <= distancia_minima + 0.25]
                base_seleccionada = list(seleccionadas)
                extremos = {(aristas[n][0], aristas[n][1]) for n in base_seleccionada}
                for n, d in cercanas:
                    u0, v0, _k0, _attrs0 = aristas[n]
                    if d <= distancia_minima + 0.25 and (v0, u0) in extremos:
                        seleccionadas.append(n)
                for n in set(seleccionadas):
                    u, v, key_edge, _ = aristas[n]
                    entrada = {
                        "id": reporte["id"],
                        "categoria": indice_categoria,
                        "riesgo_nivel": reporte.get("riesgo_nivel"),
                        "urgencia": reporte["urgencia"],
                        "estado": reporte["estado"],
                        "confirmaciones": reporte["confirmaciones"],
                        "descripcion": reporte["descripcion"],
                        "factor": reporte["factor"],
                        "es_demo": reporte["es_demo"],
                        "lat": reporte["lat"],
                        "lon": reporte["lon"],
                        "distancia_m": round(float(a_utm[n].distance(punto)), 1),
                    }
                    salida.setdefault((u, v, key_edge), []).append(entrada)
        while len(_PENALIZACIONES) >= _MAX_CACHES:
            _PENALIZACIONES.pop(next(iter(_PENALIZACIONES)))
        _PENALIZACIONES[clave] = salida
        _PENALIZACIONES_CREADA[clave] = datetime.now()
        return salida


def invalidar_cache_penalizaciones() -> None:
    """Vacía el mapa de incidencias; lo invocará VISION al cambiar reportes."""
    with _LOCK_PENALIZACIONES:
        _PENALIZACIONES.clear()
        _PENALIZACIONES_CREADA.clear()


def _clave_arista(u: Any, v: Any, key: Any, es_multi: bool) -> tuple[Any, Any, Any]:
    return u, v, key if es_multi else 0


def _penalizacion(incidencias: list[dict[str, Any]], modo: str, noche: bool = False) -> tuple[float, bool, list[dict[str, Any]]]:
    usa_bache = modo in {"moto", "carro"}
    relevantes = [
        r for r in incidencias
        if (usa_bache and r["categoria"] in {"bache", "hueco"})
        or (modo == "peaton" and noche and (r["categoria"].startswith("alumbrado") or r["categoria"] in {"iluminado", "iluminacion"}))
        or (modo == "peaton" and not noche and r["categoria"] in {"bache", "hueco"} and _rango_riesgo(r.get("riesgo_nivel"), r.get("urgencia"))[1] >= 3)
    ]
    def factor_riesgo(reporte: dict[str, Any]) -> float:
        nivel = str(reporte.get("riesgo_nivel") or "").lower().replace("í", "i")
        minimo = 1.0 if nivel == "critico" else 0.75 if nivel == "alto" else 0.0
        return max(float(reporte.get("factor", 0.0)), minimo)
    factor = max((factor_riesgo(r) for r in relevantes), default=0.0)
    return factor, any(bool(r["es_demo"]) for r in relevantes), relevantes


def _normalizar_preferencia(preferencia: float | None, preset: str | None) -> float:
    if preset is not None:
        nombre = preset.strip().lower()
        if nombre not in PRESETS:
            raise ValueError("El preset debe ser rapida, equilibrada, fresca o segura.")
        return float(PRESETS[nombre])
    valor = 0.5 if preferencia is None else float(preferencia)
    if not math.isfinite(valor) or not 0 <= valor <= 1:
        raise ValueError("La preferencia debe estar entre 0 y 1.")
    return valor


def _tiempo_base_segundos(distancia: float, atributos: dict[str, Any], modo: str) -> float:
    velocidad = _velocidad_kmh(atributos, modo)
    return max(0.01, distancia / (velocidad * 1000 / 3600))


def _pesos_red(
    grafo: nx.MultiDiGraph,
    modo: str,
    preferencia: float,
    noche: bool,
    sombras: dict[tuple[Any, Any, Any], float],
    penalizaciones: dict[tuple[Any, Any, Any], list[dict[str, Any]]],
    factor_hora: float,
    *,
    fuerza_segura: bool = False,
    termicas: dict[tuple[Any, Any, Any], dict[str, Any]] | None = None,
    factor_solar: float = 0.0,
):
    def peso(u: Any, v: Any, datos: dict[Any, dict[str, Any]]) -> float:
        mejor = math.inf
        es_multi = grafo.is_multigraph()
        items = datos.items() if es_multi else [(0, datos)]
        for key_edge, attrs in items:
            largo = float(attrs.get("length", 1.0))
            base = _tiempo_base_segundos(largo, attrs, modo)
            if preferencia <= 0 and not fuerza_segura:
                costo = base
            else:
                p = 1.0 if fuerza_segura else preferencia
                incidence = penalizaciones.get(_clave_arista(u, v, key_edge, es_multi), [])
                factor_riesgo, _demo, relevantes = _penalizacion(incidence, modo, noche)
                peso_reportes = sum(peso_penalizacion(r.get("riesgo_nivel") or r.get("urgencia", "bajo"), r.get("categoria", ""), modo) for r in incidence if r.get("estado") != "resuelto")
                sombra = max(0.0, min(1.0, float(sombras.get(_clave_arista(u, v, key_edge, es_multi), 0.0))))
                attrs_termicos = (termicas or {}).get(_clave_arista(u, v, key_edge, es_multi), {})
                costo = base
                if modo == "peaton" and not noche:
                    exposure, _effective_shadow, _soil = _exposicion_termica(attrs_termicos, sombra, factor_solar)
                    if exposure is None:
                        exposure = (1.0 - sombra) * max(0.0, min(1.0, factor_hora))
                    peso_sol = float(_config("MOVE_THERMAL_PENALTY", _config("MOVE_SUN_PENALTY", 2.2)))
                    costo *= 1.0 + p * peso_sol * exposure
                elif modo == "peaton" and noche:
                    oscuridad = _iluminado(attrs)
                    penal_oscuridad = float(_config("MOVE_DARKNESS_PENALTY", 2.5))
                    costo *= 1.0 + p * penal_oscuridad * (1.0 if oscuridad is False else 0.5 if oscuridad is None else 0.0)
                costo *= 1.0 + p * peso_reportes
                if modo == "peaton" and noche and relevantes:
                    peso_falla_luz = float(_config("MOVE_LIGHTING_FAILURE_PENALTY", 5.0))
                    costo *= 1.0 + min(2.0, factor_riesgo) * p * peso_falla_luz
            mejor = min(mejor, costo)
        return mejor
    return peso


def _resolver_camino(grafo: nx.MultiDiGraph, inicio: Any, fin: Any, peso: Any) -> list[Any]:
    if inicio == fin:
        return [inicio]
    try:
        return nx.shortest_path(grafo, inicio, fin, weight=peso, method="dijkstra")
    except (nx.NetworkXNoPath, nx.NodeNotFound) as exc:
        raise ValueError("No existe una ruta conectada entre los puntos seleccionados para este modo.") from exc


def _seleccionar_arista(
    grafo: nx.MultiDiGraph,
    u: Any,
    v: Any,
    modo: str,
    preferencia: float,
    noche: bool,
    sombras: dict[tuple[Any, Any, Any], float],
    penalizaciones: dict[tuple[Any, Any, Any], list[dict[str, Any]]],
    factor_hora: float,
    fuerza_segura: bool = False,
    *,
    termicas: dict[tuple[Any, Any, Any], dict[str, Any]] | None = None,
    factor_solar: float = 0.0,
) -> tuple[Any, dict[str, Any]]:
    datos = grafo.get_edge_data(u, v) or {}
    candidatos = datos.items() if grafo.is_multigraph() else [(0, datos)]
    peso = _pesos_red(grafo, modo, preferencia, noche, sombras, penalizaciones, factor_hora, fuerza_segura=fuerza_segura, termicas=termicas, factor_solar=factor_solar)
    elegida = min(candidatos, key=lambda kv: peso(u, v, {kv[0]: kv[1]}))
    return elegida[0], elegida[1]


def _muestra_geometria(grafo: nx.MultiDiGraph, u: Any, v: Any, attrs: dict[str, Any]) -> list[list[float]]:
    geom = attrs.get("geometry")
    if geom is not None and not geom.is_empty:
        return [[float(coordenada[0]), float(coordenada[1])] for coordenada in geom.coords]
    return [[float(grafo.nodes[u]["x"]), float(grafo.nodes[u]["y"])], [float(grafo.nodes[v]["x"]), float(grafo.nodes[v]["y"])]]


def _nombre_calle(attrs: dict[str, Any]) -> str:
    return _valor_tag(attrs.get("name", attrs.get("nombre", "vía sin nombre"))) or "vía sin nombre"


def _pasos(segmentos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pasos: list[dict[str, Any]] = []
    for seg in segmentos:
        nombre = seg["nombre"]
        if pasos and pasos[-1]["calle"] == nombre:
            pasos[-1]["distancia_m"] += seg["distancia_m"]
        else:
            pasos.append({"orden": len(pasos) + 1, "calle": nombre, "distancia_m": seg["distancia_m"], "instruccion": f"Continúa por {nombre}."})
    for paso in pasos:
        paso["distancia_m"] = round(float(paso["distancia_m"]), 1)
    return pasos


def _construir_ruta(
    grafo: nx.MultiDiGraph,
    camino: list[Any],
    modo: str,
    preferencia: float,
    noche: bool,
    clima: dict[str, Any],
    sombras: dict[tuple[Any, Any, Any], float],
    penalizaciones: dict[tuple[Any, Any, Any], list[dict[str, Any]]],
    factor_hora: float,
    *,
    fuerza_segura: bool = False,
    termicas: dict[tuple[Any, Any, Any], dict[str, Any]] | None = None,
    factor_solar: float = 0.0,
) -> dict[str, Any]:
    segmentos: list[dict[str, Any]] = []
    alertas: dict[int, dict[str, Any]] = {}
    distancia_total = tiempo_total = sombra_ponderada = sombra_efectiva_ponderada = comodidad_ponderada = uv_ponderada = exposicion_ponderada = 0.0
    tiene_exposicion = False
    uv = float(clima.get("uv_index") or 0.0)
    demo = bool(clima.get("es_demo", False))
    for u, v in zip(camino, camino[1:]):
        key, attrs = _seleccionar_arista(grafo, u, v, modo, preferencia, noche, sombras, penalizaciones, factor_hora, fuerza_segura, termicas=termicas, factor_solar=factor_solar)
        longitud = float(attrs.get("length", 1.0))
        segundos = _tiempo_base_segundos(longitud, attrs, modo)
        shadow_fraction = float(sombras.get((u, v, key), 0.0))
        thermal = (termicas or {}).get((u, v, key), {}) if modo == "peaton" else {}
        exposure, effective_shadow, soil_c = _exposicion_termica(thermal, shadow_fraction, factor_solar if not noche else 0.0)
        tree_cover = thermal.get("cobertura_arbolada")
        effective_shadow = shadow_fraction if effective_shadow is None else effective_shadow
        iluminado = _iluminado(attrs)
        incidencias = penalizaciones.get((u, v, key), [])
        _factor, demo_incident, relevantes = _penalizacion(incidencias, modo, noche)
        demo = demo or demo_incident
        es_alerta = bool(relevantes)
        nivel = calcular_indice_comodidad(
            clima,
            en_sombra=effective_shadow >= 0.5,
            calor_suelo_norm=thermal.get("calor_suelo_norm"),
            cobertura_arbolada_norm=tree_cover,
            calor_suelo_c=soil_c,
            cobertura_arbolada_pct=(float(tree_cover) * 100 if tree_cover is not None else None),
            factor_solar=factor_solar if not noche else 0.0,
        )["indice"]
        sombra_ponderada += shadow_fraction * longitud
        sombra_efectiva_ponderada += effective_shadow * longitud
        exposicion_ponderada += (exposure or 0.0) * longitud
        tiene_exposicion = tiene_exposicion or exposure is not None
        comodidad_ponderada += float(nivel) * longitud
        uv_local = uv * (1.0 - 0.85 * shadow_fraction) if not noche else 0.0
        uv_ponderada += uv_local * longitud
        distancia_total += longitud
        tiempo_total += segundos
        for incidente in relevantes:
            rid = int(incidente["id"])
            alertas[rid] = {
                "reporte_id": rid,
                "categoria": incidente["categoria"],
                "urgencia": incidente["urgencia"],
                "estado": incidente["estado"],
                "confirmaciones": incidente["confirmaciones"],
                "descripcion": incidente["descripcion"],
                "es_demo": incidente["es_demo"],
            }
        segmentos.append(
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": _muestra_geometria(grafo, u, v, attrs)},
                "properties": {
                    "desde_nodo": str(u),
                    "hasta_nodo": str(v),
                    "nombre": _nombre_calle(attrs),
                    "calle": _nombre_calle(attrs),
                    "distancia_m": round(longitud, 1),
                    "duracion_s": round(segundos, 1),
                    "pct_sombra": round(shadow_fraction * 100, 1),
                    "sombra_efectiva_pct": round(effective_shadow * 100, 1),
                    "calor_suelo_c": round(float(soil_c), 1) if soil_c is not None else None,
                    "calor_suelo_tipo": "temperatura superficial satelital" if soil_c is not None else None,
                    "cobertura_arbolada_pct": round(float(tree_cover) * 100, 1) if tree_cover is not None else None,
                    "exposicion_termica": round(exposure, 4) if exposure is not None else None,
                    "exposicion_termica_base": round(exposure / factor_solar, 4) if exposure is not None and factor_solar > 0 else None,
                    "nivel_calor": _nivel_calor(float(exposure or 0.0)),
                    "nivel_comodidad": nivel,
                    "iluminado": iluminado,
                    "tiene_alerta": es_alerta,
                    "alertas": [a["id"] for a in relevantes],
                    "es_demo": bool(clima.get("es_demo", False) or demo_incident),
                },
            }
        )
    coordenadas: list[list[float]] = []
    for segment in segmentos:
        coords = segment["geometry"]["coordinates"]
        if coordenadas and coords and coordenadas[-1] == coords[0]:
            coordenadas.extend(coords[1:])
        else:
            coordenadas.extend(coords)
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coordenadas},
        "segmentos": segmentos,
        "pasos": _pasos([s["properties"] for s in segmentos]),
        "distancia_m": round(distancia_total, 1),
        "duracion_min": round(tiempo_total / 60, 1),
        "pct_sombra": round(100 * sombra_ponderada / distancia_total, 1) if distancia_total else 0.0,
        "sombra_efectiva_pct": round(100 * sombra_efectiva_ponderada / distancia_total, 1) if distancia_total else 0.0,
        "exposicion_termica_promedio": round(exposicion_ponderada / distancia_total, 4) if distancia_total and tiene_exposicion else None,
        "uv_estimada": round(uv_ponderada / distancia_total, 2) if distancia_total else 0.0,
        "indice_comodidad_promedio": round(comodidad_ponderada / distancia_total, 1) if distancia_total else None,
        "alertas": list(alertas.values()),
        "es_demo": demo,
    }


def _diferencias(rapida: dict[str, Any], recomendada: dict[str, Any]) -> dict[str, Any]:
    alertas_rapida = {a["reporte_id"] for a in rapida["alertas"]}
    alertas_recomendada = {a["reporte_id"] for a in recomendada["alertas"]}
    ganancia_sombra_efectiva = (recomendada.get("sombra_efectiva_pct") or 0) - (rapida.get("sombra_efectiva_pct") or 0)
    return {
        "minutos_extra": round(recomendada["duracion_min"] - rapida["duracion_min"], 1),
        "metros_extra": round(recomendada["distancia_m"] - rapida["distancia_m"], 1),
        "puntos_porcentuales_sombra": round(recomendada["pct_sombra"] - rapida["pct_sombra"], 1),
        "puntos_porcentuales_sombra_efectiva": round(ganancia_sombra_efectiva, 1),
        "uv_ahorrada": round(max(0.0, rapida["uv_estimada"] - recomendada["uv_estimada"]), 2),
        "mejora_comodidad": round((recomendada["indice_comodidad_promedio"] or 0) - (rapida["indice_comodidad_promedio"] or 0), 1),
        "reduccion_exposicion_termica": round(max(0.0, (rapida.get("exposicion_termica_promedio") or 0) - (recomendada.get("exposicion_termica_promedio") or 0)), 4),
        "alertas_evitadas": len(alertas_rapida - alertas_recomendada),
        "beneficio_sombra_relevante": ganancia_sombra_efectiva >= 3.0,
    }


def _rango_riesgo(valor: Any, urgencia: Any = None) -> tuple[str, int]:
    nivel = str(valor or "").strip().lower().replace("í", "i")
    rangos = {"bajo": 1, "medio": 2, "alto": 3, "critico": 4}
    if nivel not in rangos:
        urgencia_nivel = str(urgencia or "").strip().lower().replace("í", "i")
        nivel = {"critica": "critico", "alta": "alto", "media": "medio", "baja": "bajo"}.get(urgencia_nivel, "medio")
    return ("crítico" if nivel == "critico" else nivel, rangos.get(nivel, 2))


def _es_relevante_modo(categoria: str, riesgo_nivel: str, modo: str, noche: bool) -> bool:
    categoria = categoria.strip().lower().replace("á", "a")
    alumbrado = "alumbr" in categoria or categoria in {"iluminado", "iluminacion"}
    hueco = categoria in {"bache", "hueco"} or "bache" in categoria
    if noche and alumbrado:
        return True
    if modo in {"moto", "carro"}:
        return hueco
    if modo == "peaton":
        return hueco and riesgo_nivel in {"alto", "critico", "crítico"}
    return False


def _reportes_en_camino(ruta: dict[str, Any], modo: str, noche: bool) -> list[dict[str, Any]]:
    """Reportes abiertos a menos de 30 m de la ruta y avance acumulado hasta ellos."""
    coordenadas = (ruta.get("geometry") or {}).get("coordinates") or []
    if len(coordenadas) < 2:
        return []
    linea = transform_geometry(LineString(coordenadas), _A_UTM, interleaved=False)
    segmentos = []
    avance = 0.0
    for feature in ruta.get("segmentos", []):
        coords = (feature.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        metrica = transform_geometry(LineString(coords), _A_UTM, interleaved=False)
        props = feature.get("properties") or {}
        segmentos.append((metrica, avance, str(props.get("nombre") or props.get("name") or "vía sin nombre")))
        avance += float(props.get("distancia_m") or metrica.length)
    maximo = float(_config("MOVE_REPORT_RELEVANCE_RADIUS_M", 30.0))
    with SessionLocal() as session:
        reportes = session.scalars(select(Reporte).where(Reporte.estado.in_(("pendiente", "en_proceso"))).order_by(Reporte.id)).all()
        salida = []
        for reporte in reportes:
            punto = transform_geometry(Point(float(reporte.lon), float(reporte.lat)), _A_UTM, interleaved=False)
            lateral = float(linea.distance(punto))
            if lateral > maximo:
                continue
            posicion = float(linea.project(punto))
            calle = "vía sin nombre"
            mejor = math.inf
            for tramo, _inicio, nombre in segmentos:
                distancia = float(tramo.distance(punto))
                if distancia < mejor:
                    mejor, calle = distancia, nombre
            nombre, rango = _rango_riesgo(getattr(reporte, "riesgo_nivel", None), reporte.urgencia)
            categoria = str(reporte.categoria or "otro")
            salida.append({
                "id": reporte.id, "categoria": categoria, "riesgo_nivel": nombre,
                "riesgo_puntaje": getattr(reporte, "riesgo_puntaje", None),
                "estado": reporte.estado, "urgencia": reporte.urgencia,
                "calle": calle, "distancia_recorrida_m": round(posicion, 1),
                "distancia_m": round(lateral, 1),
                "relevante": _es_relevante_modo(categoria, nombre, modo, noche),
                "lat": float(reporte.lat), "lon": float(reporte.lon), "es_demo": bool(reporte.es_demo),
            })
    return sorted(salida, key=lambda item: item["distancia_recorrida_m"])


def _nivel_calor(exposicion: float) -> str:
    limites = _config("MOVE_SOL_LEVEL_THRESHOLDS", {"bajo": 0.18, "medio": 0.36, "alto": 0.58})
    if exposicion <= float(limites.get("bajo", 0.18)):
        return "fresco"
    if exposicion <= float(limites.get("medio", 0.36)):
        return "templado"
    if exposicion <= float(limites.get("alto", 0.58)):
        return "caliente"
    return "muy_caliente"


def _tramos_calor(ruta: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Reparte la longitud de la ruta en doce tramos con calor ponderado."""
    segmentos = ruta.get("segmentos") or []
    total = sum(float((s.get("properties") or {}).get("distancia_m") or 0) for s in segmentos)
    if total <= 0 or not segmentos:
        return [], []
    cantidad = max(10, min(12, int(_config("MOVE_HOT_SEGMENT_COUNT", 12))))
    ancho = total / cantidad
    bins = [{"exposicion": 0.0, "metros": 0.0, "calles": {}, "coords": []} for _ in range(cantidad)]
    inicio_segmento = 0.0
    for segment in segmentos:
        props = segment.get("properties") or {}
        length = max(0.0, float(props.get("distancia_m") or 0))
        if not length:
            continue
        exposure = props.get("exposicion_termica")
        if exposure is None:
            comfort = props.get("nivel_comodidad")
            exposure = max(0.0, min(1.0, (100.0 - float(comfort)) / 100.0)) if comfort is not None else 0.0
        segment_end = inicio_segmento + length
        first = min(cantidad - 1, int(inicio_segmento / ancho))
        last = min(cantidad - 1, int(max(inicio_segmento, segment_end - 1e-8) / ancho))
        for idx in range(first, last + 1):
            left, right = idx * ancho, (idx + 1) * ancho
            overlap = max(0.0, min(segment_end, right) - max(inicio_segmento, left))
            if overlap <= 0:
                continue
            bucket = bins[idx]
            bucket["exposicion"] += float(exposure) * overlap
            bucket["metros"] += overlap
            calle = str(props.get("calle") or props.get("nombre") or props.get("name") or "vía sin nombre")
            bucket["calles"][calle] = bucket["calles"].get(calle, 0.0) + overlap
            coords = (segment.get("geometry") or {}).get("coordinates") or []
            if coords and not bucket["coords"]:
                bucket["coords"] = coords
        inicio_segmento = segment_end
    salida = []
    for bucket in bins:
        metros = bucket["metros"]
        exposure = bucket["exposicion"] / metros if metros else 0.0
        calle = max(bucket["calles"], key=bucket["calles"].get) if bucket["calles"] else "vía sin nombre"
        salida.append({"nivel_calor": _nivel_calor(exposure), "calle": calle, "distancia_m": round(metros, 1), "exposicion_termica": round(exposure, 4), "geometria": bucket["coords"]})
    rank = {"fresco": 0, "templado": 1, "caliente": 2, "muy_caliente": 3}
    calientes = sorted((x for x in salida if rank[x["nivel_calor"]] >= 2), key=lambda x: (rank[x["nivel_calor"]], x["distancia_m"]), reverse=True)[:2]
    return salida, calientes


def _sol_nivel(exposicion: float | None) -> str:
    if exposicion is None:
        return "medio"
    nivel = _nivel_calor(max(0.0, float(exposicion)))
    return {"fresco": "bajo", "templado": "medio", "caliente": "alto", "muy_caliente": "extremo"}[nivel]


def _resumen_simple(ruta: dict[str, Any], otra: dict[str, Any] | None = None) -> dict[str, Any]:
    exposicion = ruta.get("exposicion_termica_promedio")
    diferencia_minutos = abs(float(ruta.get("duracion_min") or 0) - float((otra or ruta).get("duracion_min") or 0))
    diferencia_metros = abs(float(ruta.get("distancia_m") or 0) - float((otra or ruta).get("distancia_m") or 0))
    otra_exposicion = (otra or ruta).get("exposicion_termica_promedio")
    diferencia_exposicion = abs(float(exposicion or 0) - float(otra_exposicion or 0))
    casi_iguales = otra is None or (diferencia_minutos < 0.5 and diferencia_metros < 30 and diferencia_exposicion < 0.02)
    return {
        "sol_nivel": _sol_nivel(exposicion),
        "minutos": round(float(ruta.get("duracion_min") or 0), 1),
        "metros": round(float(ruta.get("distancia_m") or 0)),
        "frase": "Es la mejor ruta ahora" if casi_iguales else "Esta ruta reduce la exposición al sol según los datos del trayecto.",
    }


def _mejor_hora(ruta: dict[str, Any], ahora: datetime) -> dict[str, Any] | None:
    """Evalúa el mismo recorrido cada media hora; memoiza por geometría y día."""
    segmentos = ruta.get("segmentos") or []
    if not segmentos or not 6 <= ahora.hour < 19:
        return None
    datos = []
    firma_items = []
    for segmento in segmentos:
        props = segmento.get("properties") or {}
        base = props.get("exposicion_termica_base")
        duracion = float(props.get("duracion_s") or 0)
        longitud = float(props.get("distancia_m") or 0)
        if base is None or longitud <= 0:
            return None
        datos.append((float(base), duracion, longitud))
        firma_items.append((round(float(base), 4), round(duracion), round(longitud)))
    primero_minuto = (ahora.minute // 30 + 1) * 30
    primero = ahora.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=primero_minuto)
    slot = primero.strftime("%H:%M")
    cache_key = hashlib.sha256(json.dumps([ahora.date().isoformat(), slot, firma_items], separators=(",", ":")).encode()).hexdigest()
    ttl = float(_config("MOVE_BEST_HOUR_CACHE_SECONDS", 900))
    with _LOCK_MEJOR_HORA:
        anterior = _MEJOR_HORA_CACHE.get(cache_key)
        if anterior and (datetime.now(ZONA_CARTAGO) - anterior[0]).total_seconds() <= ttl:
            return dict(anterior[1]) if anterior[1] else None
    distancia_total = sum(longitud for _base, _duracion, longitud in datos)
    base_ponderada = sum(base * longitud for base, _duracion, longitud in datos) / distancia_total
    duracion_total = sum(duracion for _base, duracion, _longitud in datos)
    def evaluar(salida: datetime) -> float:
        inicio_solar = _factor_solar(salida) if salida.hour < 19 else 0.0
        solar = inicio_solar
        if duracion_total >= 20 * 60:
            mitad = salida + timedelta(seconds=duracion_total / 2)
            mitad_solar = _factor_solar(mitad) if mitad.hour < 19 else 0.0
            solar = (inicio_solar + mitad_solar) / 2
        return base_ponderada * solar
    baseline = evaluar(ahora)
    mejor = (ahora, baseline)
    candidato = primero
    while candidato.hour < 19:
        exposure = evaluar(candidato)
        if exposure < mejor[1]:
            mejor = (candidato, exposure)
        candidato += timedelta(minutes=30)
    reduccion = 100.0 * (baseline - mejor[1]) / baseline if baseline > 0 else 0.0
    resultado = {"hora": mejor[0].strftime("%H:%M"), "reduccion_pct": round(reduccion, 1)} if reduccion >= float(_config("MOVE_BEST_HOUR_MIN_REDUCTION_PCT", 15.0)) else None
    with _LOCK_MEJOR_HORA:
        if len(_MEJOR_HORA_CACHE) > 128:
            _MEJOR_HORA_CACHE.clear()
        _MEJOR_HORA_CACHE[cache_key] = (datetime.now(ZONA_CARTAGO), resultado)
    return resultado


def _paradas_en_camino(ruta: dict[str, Any], origen: PuntoMOVE) -> list[dict[str, Any]]:
    coords = (ruta.get("geometry") or {}).get("coordinates") or []
    if len(coords) < 2:
        return []
    linea = transform_geometry(LineString(coords), _A_UTM, interleaved=False)
    radio = float(_config("MOVE_SHADE_STOP_RADIUS_M", 120.0))
    candidatos = oasis_cercanos(origen.lat, origen.lon, radio_m=5000.0)
    salida = []
    for sitio in candidatos:
        punto = transform_geometry(Point(float(sitio["lon"]), float(sitio["lat"])), _A_UTM, interleaved=False)
        distancia = float(linea.distance(punto))
        if distancia > radio:
            continue
        salida.append({**sitio, "distancia_m": round(distancia, 1), "distancia_recorrida_m": round(float(linea.project(punto)), 1), "promocion": sitio.get("promocion")})
    salida.sort(key=lambda item: item["distancia_recorrida_m"])
    return salida[:3]


def _sin_mejora_termica(rapida: dict[str, Any], recomendada: dict[str, Any], tolerancia: float) -> bool:
    """True si la alternativa no mejora exposición más allá de tolerancia."""
    exp_rapida = rapida.get("exposicion_termica_promedio")
    exp_recomendada = recomendada.get("exposicion_termica_promedio")
    return exp_rapida is not None and exp_recomendada is not None and exp_recomendada >= exp_rapida - max(0.0, tolerancia)


def calcular_comparativo(
    origen: PuntoMOVE,
    destino: PuntoMOVE,
    modo: str,
    instante: datetime | str | None,
    preferencia: float | None,
    preset: str | None = None,
    incluir_segura: bool = False,
) -> dict[str, Any]:
    """Devuelve ruta más rápida y ruta recomendada con métricas comparables."""
    modo = modo.strip().lower()
    if modo not in MODOS:
        raise ValueError("El modo debe ser peaton, moto o carro.")
    _validar_punto(origen)
    _validar_punto(destino)
    preferencia_final = _normalizar_preferencia(preferencia, preset)
    hora = _instante_local(instante)
    if _distancia_m(origen.lat, origen.lon, destino.lat, destino.lon) < 0.5:
        raise ValueError("El origen y el destino son el mismo punto.")
    grafo = _cargar_grafo(modo)
    nodo_origen, ajuste_origen = _ajustar_nodo(grafo, origen)
    nodo_destino, ajuste_destino = _ajustar_nodo(grafo, destino)
    if nodo_origen == nodo_destino:
        raise ValueError("El origen y el destino se ajustan a la misma vía; sepáralos más.")

    clima = obtener_clima(hora)
    noche = not bool(clima.get("is_day", 0))
    # Se calcula una sola pasada por instante y grafo y el servicio CORE la cachea.
    sombras_salida = fraccion_sombra_por_arista(grafo, hora)
    penalizaciones = _cargar_penalizaciones(grafo, "walk" if modo == "peaton" else "drive")
    peso_rapido = _pesos_red(grafo, modo, 0.0, noche, sombras_salida, penalizaciones, 1.0)
    camino_rapido = _resolver_camino(grafo, nodo_origen, nodo_destino, peso_rapido)
    distancia_rapida = 0.0
    tiempo_rapido = 0.0
    for u, v in zip(camino_rapido, camino_rapido[1:]):
        _key, attrs = _seleccionar_arista(grafo, u, v, modo, 0.0, noche, sombras_salida, penalizaciones, 1.0)
        distancia_rapida += float(attrs.get("length", 1.0))
        tiempo_rapido += _tiempo_base_segundos(float(attrs.get("length", 1.0)), attrs, modo)
    sombras_media = sombras_salida
    duracion_proyectada = tiempo_rapido
    if duracion_proyectada > 20 * 60:
        mitad = hora + timedelta(seconds=duracion_proyectada / 2)
        sombras_media = fraccion_sombra_por_arista(grafo, mitad)
    sombras_costo = {
        key: (float(sombras_salida.get(key, 0.0)) + float(sombras_media.get(key, 0.0))) / 2
        for key in set(sombras_salida) | set(sombras_media)
    }
    radiacion = float(clima.get("shortwave_radiation") or 0.0)
    indice_al_sol = float(calcular_indice_comodidad(clima, en_sombra=False)["indice"])
    factor_calor = 1.0 + max(0.0, 70.0 - indice_al_sol) / 70.0
    factor_hora = min(1.0, radiacion / 600.0) * factor_calor if not noche else 0.0
    termicas = _atributos_termicos(grafo) if modo == "peaton" else {}
    factor_solar = _factor_solar(hora) if modo == "peaton" and not noche else 0.0
    if modo == "peaton" and not noche and tiempo_rapido > 20 * 60:
        factor_solar = (factor_solar + _factor_solar(hora + timedelta(seconds=tiempo_rapido / 2))) / 2
    peso_recomendado = _pesos_red(grafo, modo, preferencia_final, noche, sombras_costo, penalizaciones, factor_hora, termicas=termicas, factor_solar=factor_solar)
    camino_recomendado = _resolver_camino(grafo, nodo_origen, nodo_destino, peso_recomendado)
    # Limita el desvío ajustando la preferencia efectiva con búsqueda binaria.
    ratio_max = 1.0 + float(_config("TOPE_DESVIO", 0.40))
    reportes_criticos_en_rapida = any(
        item.get("riesgo_nivel") == "critico" or item.get("urgencia") == "critica"
        for u, v in zip(camino_rapido, camino_rapido[1:])
        for item in penalizaciones.get(_clave_arista(u, v, 0, grafo.is_multigraph()), [])
    )
    if reportes_criticos_en_rapida:
        ratio_max = max(ratio_max, 1.5)
    def tiempo_camino(camino: list[Any], preferencia_camino: float = preferencia_final) -> float:
        total = 0.0
        for a, b in zip(camino, camino[1:]):
            _k, edge = _seleccionar_arista(grafo,a,b,modo,preferencia_camino,noche,sombras_costo,penalizaciones,factor_hora,termicas=termicas,factor_solar=factor_solar)
            total += _tiempo_base_segundos(float(edge.get("length",1.0)),edge,modo)
        return total
    preferencia_efectiva = preferencia_final
    aplica_tope_desvio = True
    if aplica_tope_desvio and tiempo_camino(camino_recomendado) > tiempo_rapido * ratio_max:
        low, high = 0.0, preferencia_final
        camino_recomendado = camino_rapido
        for _ in range(12):
            prueba = (low + high) / 2
            peso_prueba = _pesos_red(grafo, modo, prueba, noche, sombras_costo, penalizaciones, factor_hora, termicas=termicas, factor_solar=factor_solar)
            candidato = _resolver_camino(grafo, nodo_origen, nodo_destino, peso_prueba)
            if tiempo_camino(candidato, prueba) <= tiempo_rapido * ratio_max:
                low, camino_recomendado = prueba, candidato
            else:
                high = prueba
        preferencia_efectiva = low
    rapida = _construir_ruta(grafo, camino_rapido, modo, 0.0, noche, clima, sombras_salida, penalizaciones, factor_hora, termicas=termicas, factor_solar=factor_solar)
    recomendada = _construir_ruta(grafo, camino_recomendado, modo, preferencia_efectiva, noche, clima, sombras_salida, penalizaciones, factor_hora, termicas=termicas, factor_solar=factor_solar)
    # La capa horaria media queda reflejada en la métrica de sombra cuando el viaje excede 20 min.
    if sombras_media is not sombras_salida and recomendada["segmentos"]:
        recomendada = _construir_ruta(grafo, camino_recomendado, modo, preferencia_efectiva, noche, clima, sombras_costo, penalizaciones, factor_hora, termicas=termicas, factor_solar=factor_solar)
    sin_beneficio_termico = False
    tolerancia_termica = max(0.0, float(_config("MOVE_THERMAL_MIN_IMPROVEMENT", 0.001)))
    if (modo == "peaton" and not noche and preferencia_final > 0 and
            _sin_mejora_termica(rapida, recomendada, tolerancia_termica) and
            _diferencias(rapida, recomendada)["alertas_evitadas"] == 0):
        # No presentar como recomendación térmica una ruta igual o peor dentro
        # de la tolerancia de precisión del índice; conservar la rápida.
        camino_recomendado = camino_rapido
        preferencia_efectiva = 0.0
        recomendada = rapida
        sin_beneficio_termico = True
    resultado: dict[str, Any] = {
        "modo": modo,
        "hora_local": hora.isoformat(),
        "origen": {"lat": origen.lat, "lon": origen.lon, "nombre": origen.nombre, "ajuste_via_m": round(ajuste_origen, 1)},
        "destino": {"lat": destino.lat, "lon": destino.lon, "nombre": destino.nombre, "ajuste_via_m": round(ajuste_destino, 1)},
        "preferencia": preferencia_final,
        "preferencia_efectiva": preferencia_efectiva,
        "sin_beneficio_termico": sin_beneficio_termico,
        "preset": preset,
        "ruta_rapida": rapida,
        "ruta_recomendada": recomendada,
        "diferencias": _diferencias(rapida, recomendada),
        "condiciones_actuales": {
            "temperatura_aparente_c": clima.get("apparent_temperature"),
            "uv": clima.get("uv_index"),
        },
        "fuente": "OSM local, Open-Meteo, CORE" + (" y BioMap Cartago" if termicas else ""),
        "atribuciones": ATRIBUCIONES_BIOMAP if termicas else [],
        "es_demo": bool(clima.get("es_demo", False) or rapida["es_demo"] or recomendada["es_demo"]),
    }
    reportes_recomendados = _reportes_en_camino(recomendada, modo, noche)
    reportes_rapidos = _reportes_en_camino(rapida, modo, noche)
    id_recomendados = {int(item["id"]) for item in reportes_recomendados}
    problemas_evitados = [
        {**item, "relevante": _es_relevante_modo(item["categoria"], item["riesgo_nivel"], modo, noche)}
        for item in reportes_rapidos
        if int(item["id"]) not in id_recomendados and _rango_riesgo(item.get("riesgo_nivel"), item.get("urgencia"))[1] >= 2
    ]
    tramos, tramos_calientes = _tramos_calor(recomendada)
    resumen = _resumen_simple(recomendada, rapida)
    resultado.update({
        "reportes_en_camino": reportes_recomendados,
        "problemas_evitados": {"total": len(problemas_evitados), "reportes": problemas_evitados},
        "tramos_calor": tramos,
        "tramos_calientes": tramos_calientes,
        "mejor_hora": None if noche else _mejor_hora(recomendada, hora),
        "paradas_en_camino": _paradas_en_camino(recomendada, origen),
        "resumen_simple": resumen,
    })
    if incluir_segura:
        peso_seguro = _pesos_red(grafo, modo, 1.0, noche, sombras_costo, penalizaciones, factor_hora, fuerza_segura=True)
        camino_seguro = _resolver_camino(grafo, nodo_origen, nodo_destino, peso_seguro)
        resultado["segura"] = _construir_ruta(grafo, camino_seguro, modo, 1.0, noche, clima, sombras_costo, penalizaciones, factor_hora, fuerza_segura=True, termicas=termicas, factor_solar=factor_solar)
    if not resultado["diferencias"]["beneficio_sombra_relevante"] and abs(resultado["diferencias"]["minutos_extra"]) < 0.2:
        resultado["mensaje"] = "La ruta recomendada es prácticamente igual a la rápida; no se atribuye una ganancia de sombra relevante."
    return resultado


def buscar_lugares(q: str, limite: int = 12) -> list[dict[str, Any]]:
    """Busca barrios, destinos, aliados y calles en los datos ya guardados."""
    consulta = q.strip().casefold()
    if len(consulta) < 2:
        raise ValueError("Escribe al menos dos caracteres para buscar un lugar.")
    limite = max(1, min(int(limite), 30))
    salida: list[dict[str, Any]] = []
    with SessionLocal() as session:
        for barrio in session.scalars(select(Barrio).order_by(Barrio.nombre)).all():
            if consulta in barrio.nombre.casefold():
                salida.append({"nombre": barrio.nombre, "tipo": "barrio", "lat": barrio.centroide_lat, "lon": barrio.centroide_lon, "es_demo": bool(barrio.es_aproximado), "fuente": "aproximado" if barrio.es_aproximado else "OpenStreetMap"})
        for sitio in session.scalars(select(SitioTuristico).order_by(SitioTuristico.nombre)).all():
            if consulta in sitio.nombre.casefold() or consulta in sitio.categoria.casefold():
                salida.append({"nombre": sitio.nombre, "tipo": sitio.categoria, "lat": sitio.lat, "lon": sitio.lon, "es_demo": bool(sitio.es_demo), "fuente": "catálogo local"})
        for marca in session.scalars(select(MarcaAliada).order_by(MarcaAliada.nombre)).all():
            if consulta in marca.nombre.casefold() or consulta in marca.tipo.casefold():
                salida.append({"nombre": marca.nombre, "tipo": marca.tipo, "lat": marca.lat, "lon": marca.lon, "es_demo": bool(marca.es_demo), "fuente": "catálogo local"})
    # Los nombres de vía se derivan de los grafos descargados y se consolidan.
    nombres_calles: dict[str, tuple[float, float]] = {}
    for tipo in ("walk", "drive"):
        try:
            grafo = _cargar_grafo("peaton" if tipo == "walk" else "carro")
        except RuntimeError:
            continue
        for u, v, _key, attrs in _aristas(grafo):
            nombre = _nombre_calle(attrs)
            if nombre != "vía sin nombre" and consulta in nombre.casefold() and nombre.casefold() not in nombres_calles:
                nombres_calles[nombre.casefold()] = ((float(grafo.nodes[u]["y"]) + float(grafo.nodes[v]["y"])) / 2, (float(grafo.nodes[u]["x"]) + float(grafo.nodes[v]["x"])) / 2)
    salida.extend({"nombre": nombre, "tipo": "calle", "lat": coords[0], "lon": coords[1], "es_demo": False, "fuente": "OpenStreetMap"} for llave, coords in nombres_calles.items() for nombre in [llave.title()])
    return salida[:limite]


def alertas_activas(bbox: tuple[float, float, float, float] | None = None) -> list[dict[str, Any]]:
    """Lista baches/alumbrado activos; bbox WGS84 usa minlon,minlat,maxlon,maxlat."""
    consulta = select(Reporte).where(
        Reporte.estado.in_(("pendiente", "en_proceso")),
        Reporte.categoria.in_(("bache", "alumbrado", "hueco", "alumbrado_dañado", "alumbrado_danado")),
    )
    if bbox is not None:
        if len(bbox) != 4:
            raise ValueError("bbox requiere min_lon,min_lat,max_lon,max_lat.")
        min_lon, min_lat, max_lon, max_lat = (float(v) for v in bbox)
        if min_lon >= max_lon or min_lat >= max_lat:
            raise ValueError("bbox requiere límites crecientes.")
        if min_lon < config.CARTAGO_LON_MIN or max_lon > config.CARTAGO_LON_MAX or min_lat < config.CARTAGO_LAT_MIN or max_lat > config.CARTAGO_LAT_MAX:
            raise ValueError("bbox debe estar dentro del área de Cartago.")
        consulta = consulta.where(Reporte.lon >= min_lon, Reporte.lon <= max_lon, Reporte.lat >= min_lat, Reporte.lat <= max_lat)
    with SessionLocal() as session:
        reportes = session.scalars(consulta.order_by(Reporte.creado_en.desc())).all()
        return [
            {
                "id": r.id,
                "categoria": r.categoria,
                "urgencia": r.urgencia,
                "estado": r.estado,
                "descripcion": r.descripcion,
                "confirmaciones": int(r.confirmaciones or 0),
                "prioridad": float(r.prioridad or 0),
                "lat": float(r.lat),
                "lon": float(r.lon),
                "creado_en": r.creado_en.isoformat() if r.creado_en else None,
                "es_demo": bool(r.es_demo),
                "fuente": "reporte ciudadano" if not r.es_demo else "reporte demo",
            }
            for r in reportes
        ]


def oasis_cercanos(lat: float, lon: float, radio_m: float = 500.0) -> list[dict[str, Any]]:
    """Busca parques, soportales y aliados Oasis en un radio métrico."""
    punto = PuntoMOVE(float(lat), float(lon))
    _validar_punto(punto)
    radio = float(radio_m)
    if not math.isfinite(radio) or not 25 <= radio <= 5000:
        raise ValueError("El radio debe estar entre 25 y 5000 metros.")
    origen_utm = Point(*_A_UTM(lon, lat))
    resultados: list[dict[str, Any]] = []
    with SessionLocal() as session:
        aliados = session.scalars(select(MarcaAliada).where(MarcaAliada.es_oasis.is_(True))).all()
        for aliado in aliados:
            distancia = _distancia_m(lat, lon, float(aliado.lat), float(aliado.lon))
            if distancia <= radio:
                promociones = session.scalars(select(Promocion).where(Promocion.marca_id == aliado.id, Promocion.stock > 0).order_by(Promocion.id)).all()
                promocion = next((p for p in promociones if p.vigencia is None or p.vigencia.date() >= datetime.now(ZONA_CARTAGO).date()), None)
                resultados.append({"nombre": aliado.nombre, "tipo": "oasis_aliado", "lat": aliado.lat, "lon": aliado.lon, "distancia_m": round(distancia, 1), "es_demo": bool(aliado.es_demo), "fuente": "catálogo local", "promocion": ({"titulo": promocion.titulo, "descuento": promocion.descuento, "es_demo": bool(aliado.es_demo)} if promocion else None)})
    for nombre_archivo, etiqueta, predeterminado in (("cartago_areas_verdes.geojson", "parque", True), ("cartago_elementos_urbanos.geojson", "cubierta", False)):
        archivo = Path(config.DATA_DIR) / nombre_archivo
        if not archivo.is_file():
            continue
        try:
            import geopandas as gpd

            capa = gpd.read_file(archivo)
            if capa.crs is None:
                capa = capa.set_crs("EPSG:4326")
            capa = capa.to_crs("EPSG:32618")
            for _, fila in capa.iterrows():
                geom = fila.geometry
                if geom is None or geom.is_empty:
                    continue
                props = fila.drop(labels=["geometry"], errors="ignore").to_dict()
                if etiqueta == "cubierta" and str(props.get("covered", "")).lower() not in {"yes", "true", "1"} and str(props.get("building", "")).lower() not in {"arcade", "roof", "canopy"}:
                    continue
                distancia = float(geom.distance(origen_utm))
                if distancia > radio:
                    continue
                centro = geom.representative_point()
                x, y = Transformer.from_crs("EPSG:32618", "EPSG:4326", always_xy=True).transform(centro.x, centro.y)
                resultados.append({"nombre": str(props.get("name") or ("Área verde" if etiqueta == "parque" else "Cubierta permanente")), "tipo": etiqueta, "lat": y, "lon": x, "distancia_m": round(distancia, 1), "es_demo": False, "fuente": "OpenStreetMap", "sombra_permanente": etiqueta == "cubierta", "sombra_en_parque_verificada": False if etiqueta == "parque" else None})
        except Exception:
            logger.exception("No se pudo consultar la capa de oasis %s", nombre_archivo)
    resultados.sort(key=lambda item: item["distancia_m"])
    return resultados
