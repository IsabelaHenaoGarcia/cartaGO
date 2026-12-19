"""Lectura propia de las capas raster públicas de BioMap Cartago.

El PNG almacena un entero de 16 bits en R*256+G; cero es NoData. Este módulo
solo conoce las cinco capas térmicas/ambientales aprobadas para SOMBRA MOVE.
"""

from __future__ import annotations

import copy
import io
import json
import logging
import math
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from PIL import Image
from pyproj import Transformer
from shapely import transform as transform_geometry
from shapely.geometry import shape

from app.config import DATA_DIR

logger = logging.getLogger(__name__)

CAPAS_PERMITIDAS = ("lst", "ndvi", "arbolado", "construido", "distancia_verde")
_CRS_UTM = "EPSG:32618"
_CRS_WGS84 = "EPSG:4326"
_A_UTM = Transformer.from_crs(_CRS_WGS84, _CRS_UTM, always_xy=True).transform
_A_WGS84 = Transformer.from_crs(_CRS_UTM, _CRS_WGS84, always_xy=True).transform

_PALETAS = {
    "lst": ("#236b78", "#73b7a5", "#d3d875", "#f5a344", "#b83232"),
    "ndvi": ("#8c6d31", "#d6c27c", "#c3df8f", "#5aa95a", "#1b5e20"),
    "arbolado": ("#f4f0d0", "#d4df91", "#80b75c", "#31834a", "#14532d"),
    "construido": ("#e7f1e8", "#bdd2bf", "#879d91", "#596d69", "#283b3a"),
    "distancia_verde": ("#176b4d", "#76ad60", "#d7d36b", "#e9a044", "#a84235"),
}


@dataclass(frozen=True)
class _Capa:
    metadata: dict[str, Any]
    valores: np.ndarray
    p10: float
    p90: float


_lock = threading.RLock()
_cargadas = False
_capas: dict[str, _Capa] = {}
_errores: dict[str, str] = {}


def _data_dir() -> Path:
    """Permite redirigir el almacenamiento en pruebas sin mover datos reales."""
    return Path(DATA_DIR) / "biomap"


def _validar_id(capa: str) -> str:
    nombre = str(capa).strip().lower()
    if nombre not in CAPAS_PERMITIDAS:
        raise ValueError(f"Capa BioMap no permitida: {capa!r}.")
    return nombre


def _leer_metadatos(nombre: str, ruta: Path) -> dict[str, Any]:
    metadata = json.loads(ruta.read_text(encoding="utf-8"))
    rejilla = metadata.get("rejilla")
    if not isinstance(rejilla, dict):
        raise ValueError(f"La capa {nombre} no declara su rejilla.")
    esperado = {"oeste": -75.985, "este": -75.855, "sur": 4.688, "norte": 4.795, "res": 0.00025, "ancho": 520, "alto": 428, "crs": "EPSG:4326"}
    for llave, valor in esperado.items():
        actual = rejilla.get(llave)
        if isinstance(valor, float):
            if not isinstance(actual, (int, float)) or not math.isclose(float(actual), valor, rel_tol=0, abs_tol=1e-9):
                raise ValueError(f"Rejilla BioMap inválida en {nombre}: {llave}={actual!r}.")
        elif actual != valor:
            raise ValueError(f"Rejilla BioMap inválida en {nombre}: {llave}={actual!r}.")
    escala, desplazamiento = metadata.get("escala"), metadata.get("desplazamiento")
    if not isinstance(escala, (int, float)) or not math.isfinite(float(escala)):
        raise ValueError(f"La capa {nombre} no tiene una escala finita.")
    if not isinstance(desplazamiento, (int, float)) or not math.isfinite(float(desplazamiento)):
        raise ValueError(f"La capa {nombre} no tiene un desplazamiento finito.")
    return metadata


def _decodificar_png(ruta: Path, metadata: dict[str, Any], nombre: str) -> np.ndarray:
    rejilla = metadata["rejilla"]
    with Image.open(ruta) as imagen:
        if imagen.size != (int(rejilla["ancho"]), int(rejilla["alto"])):
            raise ValueError(
                f"Dimensiones inesperadas en {nombre}: {imagen.width}x{imagen.height}; "
                f"el JSON declara {rejilla['ancho']}x{rejilla['alto']}."
            )
        rgb = np.asarray(imagen.convert("RGB"), dtype=np.uint8)
    codificado = rgb[..., 0].astype(np.uint16) * np.uint16(256) + rgb[..., 1].astype(np.uint16)
    valido = codificado != 0
    valores = np.full(codificado.shape, np.nan, dtype=np.float32)
    escala = np.float32(metadata["escala"])
    desplazamiento = np.float32(metadata["desplazamiento"])
    valores[valido] = (codificado[valido].astype(np.float32) - 1.0) * escala + desplazamiento
    valores.setflags(write=False)
    return valores


def _percentiles(metadata: dict[str, Any]) -> tuple[float, float]:
    estadisticas = metadata.get("estadisticas") or {}
    urbana = estadisticas.get("cabecera_urbana") or estadisticas.get("cabecera") or {}
    if not isinstance(urbana, dict):
        urbana = {}
    for fuente in (urbana, estadisticas.get("extension") or {}):
        try:
            p10, p90 = float(fuente["p10"]), float(fuente["p90"])
            if math.isfinite(p10) and math.isfinite(p90) and p90 > p10:
                return p10, p90
        except (KeyError, TypeError, ValueError):
            continue
    raise ValueError("La capa BioMap no declara percentiles p10/p90 utilizables.")


def cargar_capas() -> None:
    """Carga cada PNG y JSON una sola vez; capas no instaladas quedan sin dato."""
    global _cargadas
    with _lock:
        if _cargadas:
            return
        directorio = _data_dir()
        cargadas: dict[str, _Capa] = {}
        errores: dict[str, str] = {}
        for nombre in CAPAS_PERMITIDAS:
            ruta_json = directorio / f"{nombre}.json"
            ruta_png = directorio / f"{nombre}.png"
            if not ruta_json.is_file() or not ruta_png.is_file():
                errores[nombre] = "Capa BioMap no instalada. Ejecuta scripts/importar_biomap.py."
                continue
            try:
                metadata = _leer_metadatos(nombre, ruta_json)
                valores = _decodificar_png(ruta_png, metadata, nombre)
                p10, p90 = _percentiles(metadata)
                cargadas[nombre] = _Capa(metadata, valores, p10, p90)
            except Exception as exc:
                logger.exception("No se pudo cargar la capa BioMap %s", nombre)
                errores[nombre] = f"Capa BioMap inválida: {exc.__class__.__name__}."
        _capas.clear()
        _capas.update(cargadas)
        _errores.clear()
        _errores.update(errores)
        _cargadas = True
        if errores:
            logger.warning("Capas BioMap ausentes o inválidas: %s", ", ".join(sorted(errores)))


def disponible(capa: str) -> bool:
    """Indica si una capa permitida pudo cargarse desde backend/data/biomap."""
    nombre = _validar_id(capa)
    cargar_capas()
    return nombre in _capas


def listar_capas() -> list[str]:
    """Devuelve únicamente IDs permitidos que tienen datos cargados."""
    cargar_capas()
    return [nombre for nombre in CAPAS_PERMITIDAS if nombre in _capas]


def metadata(capa: str) -> dict[str, Any]:
    nombre = _validar_id(capa)
    cargar_capas()
    if nombre not in _capas:
        raise FileNotFoundError(_errores.get(nombre, f"Capa BioMap {nombre} no disponible."))
    return copy.deepcopy(_capas[nombre].metadata)


def limites(capa: str) -> list[list[float]]:
    rejilla = metadata(capa)["rejilla"]
    return [[float(rejilla["sur"]), float(rejilla["oeste"])], [float(rejilla["norte"]), float(rejilla["este"])]]


def _obtener(capa: str) -> _Capa | None:
    nombre = _validar_id(capa)
    cargar_capas()
    return _capas.get(nombre)


def valor_en(capa: str, lat: float, lon: float) -> float | None:
    """Muestra bilineal WGS84; devuelve None fuera de la rejilla o en NoData."""
    datos = _obtener(capa)
    if datos is None:
        return None
    try:
        latitud, longitud = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(latitud) and math.isfinite(longitud)):
        return None
    rejilla = datos.metadata["rejilla"]
    oeste, este = float(rejilla["oeste"]), float(rejilla["este"])
    sur, norte, resolucion = float(rejilla["sur"]), float(rejilla["norte"]), float(rejilla["res"])
    if not (oeste <= longitud <= este and sur <= latitud <= norte):
        return None

    # Las coordenadas del JSON describen bordes de celda; la interpolación se
    # realiza desde sus centros y se limita a la primera/última celda en bordes.
    columnas = datos.valores.shape[1]
    filas = datos.valores.shape[0]
    x = min(max((longitud - oeste) / resolucion - 0.5, 0.0), columnas - 1.0)
    y = min(max((norte - latitud) / resolucion - 0.5, 0.0), filas - 1.0)
    x0, y0 = int(math.floor(x)), int(math.floor(y))
    x1, y1 = min(x0 + 1, columnas - 1), min(y0 + 1, filas - 1)
    dx, dy = x - x0, y - y0
    celdas = ((y0, x0, (1 - dx) * (1 - dy)), (y0, x1, dx * (1 - dy)), (y1, x0, (1 - dx) * dy), (y1, x1, dx * dy))
    total = 0.0
    for fila, columna, peso in celdas:
        if peso <= 1e-12:
            continue
        valor = float(datos.valores[fila, columna])
        if not math.isfinite(valor):
            return None
        total += valor * peso
    return float(total) if math.isfinite(total) else None


def normalizar(capa: str, valor: float | None) -> float | None:
    """Normaliza con percentiles p10–p90 de la cabecera y limita a 0..1."""
    datos = _obtener(capa)
    if datos is None or valor is None:
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(numero):
        return None
    return min(1.0, max(0.0, (numero - datos.p10) / (datos.p90 - datos.p10)))


def muestrear_linea(capa: str, geometria: Any, paso_m: float) -> list[float | None]:
    """Devuelve valores raster a intervalos métricos sobre una línea WGS84."""
    paso = float(paso_m)
    if not math.isfinite(paso) or paso <= 0:
        raise ValueError("paso_m debe ser un número positivo y finito.")
    if geometria is None:
        return []
    if isinstance(geometria, dict):
        geometria = shape(geometria)
    if getattr(geometria, "is_empty", True):
        return []
    metric = transform_geometry(geometria, _A_UTM, interleaved=False)
    longitud = float(metric.length)
    cantidad = max(1, int(math.ceil(longitud / paso)))
    muestras: list[float | None] = []
    for indice in range(cantidad + 1):
        punto_m = metric.interpolate(longitud * indice / cantidad) if longitud else metric.representative_point()
        punto = transform_geometry(punto_m, _A_WGS84, interleaved=False)
        muestras.append(valor_en(capa, punto.y, punto.x))
    return muestras


def _parsear_color(valor: str) -> tuple[int, int, int]:
    texto = str(valor).strip().lstrip("#")
    if len(texto) != 6:
        raise ValueError(f"Color hexadecimal inválido: {valor!r}.")
    try:
        return int(texto[0:2], 16), int(texto[2:4], 16), int(texto[4:6], 16)
    except ValueError as exc:
        raise ValueError(f"Color hexadecimal inválido: {valor!r}.") from exc


def colorear_png(capa: str, paleta: Iterable[str] | None = None) -> bytes:
    """Colorea la capa con interpolación continua y alpha 0 en los NoData."""
    nombre = _validar_id(capa)
    datos = _obtener(nombre)
    if datos is None:
        raise FileNotFoundError(_errores.get(nombre, f"Capa BioMap {nombre} no disponible."))
    colores = tuple(paleta or _PALETAS[nombre])
    if len(colores) < 2:
        raise ValueError("La paleta debe contener al menos dos colores.")
    rgb = np.asarray([_parsear_color(color) for color in colores], dtype=np.float32)
    valores = datos.valores
    valido = np.isfinite(valores)
    normalizado = np.zeros(valores.shape, dtype=np.float32)
    normalizado[valido] = np.clip((valores[valido] - datos.p10) / (datos.p90 - datos.p10), 0, 1)
    pos = normalizado * np.float32(len(rgb) - 1)
    inferior = np.floor(pos).astype(np.int16)
    superior = np.minimum(inferior + 1, len(rgb) - 1)
    fraccion = (pos - inferior)[..., None]
    colores_rgb = rgb[inferior] * (1.0 - fraccion) + rgb[superior] * fraccion
    rgba = np.zeros((*valores.shape, 4), dtype=np.uint8)
    rgba[..., :3] = np.rint(colores_rgb).astype(np.uint8)
    rgba[..., 3] = np.where(valido, 255, 0).astype(np.uint8)
    salida = io.BytesIO()
    Image.fromarray(rgba).save(salida, format="PNG", optimize=True)
    return salida.getvalue()


def error_capa(capa: str) -> str | None:
    """Motivo breve del estado sin datos para mensajes/API de CORE."""
    nombre = _validar_id(capa)
    cargar_capas()
    return _errores.get(nombre)

