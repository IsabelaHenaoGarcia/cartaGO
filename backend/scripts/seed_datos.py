"""Descarga los datos base de Cartago y siembra registros de demostración.

Los objetos que no provienen de OpenStreetMap se marcan siempre como demo o
aproximados. El script conserva las fuentes geográficas descargadas entre
ejecuciones; ``--reset`` reinicia los registros de la base de datos, pero no
borra los archivos OSM ya obtenidos.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select

from app.config import (
    OSM_NETWORK_TIMEOUT_SECONDS,
    OSM_OVERPASS_RATE_LIMIT,
    OSM_OVERPASS_URL,
    OSM_RETRIES,
    OSM_RETRY_BACKOFF_SECONDS,
)

logger = logging.getLogger("sombra.seed")

CENTRO_CARTAGO = (4.7464, -75.9117)
PLACE = "Cartago, Valle del Cauca, Colombia"
# Coordenadas aproximadas para que la app tenga barrios aunque OSM no publique
# suficientes polígonos. Se identifican como aproximadas en la tabla.
BARRIOS_APROXIMADOS: tuple[tuple[str, float, float], ...] = (
    ("Centro", 4.7464, -75.9117),
    ("Santa Ana", 4.7511, -75.9077),
    ("Zaragoza", 4.7207, -75.9168),
    ("El Prado", 4.7561, -75.9021),
    ("La Isleta", 4.7392, -75.9160),
    ("San Nicolás", 4.7398, -75.9050),
    ("Guadalupe", 4.7580, -75.9171),
)

SITIOS_DEMO: tuple[dict[str, Any], ...] = (
    {"nombre": "Casa del Virrey", "categoria": "patrimonio", "descripcion_historica": "Inmueble patrimonial de Cartago. Descripción general de demostración; verificar datos históricos, horarios y acceso.", "lat": 4.7463, "lon": -75.9114, "costo_cop": 0, "duracion_min": 35, "horario_apertura": "09:00", "horario_cierre": "17:00", "techado": True},
    {"nombre": "Catedral de Nuestra Señora del Carmen", "categoria": "religioso", "descripcion_historica": "Templo católico de la ciudad. Reseña y horarios pendientes de verificación con fuentes locales.", "lat": 4.7469, "lon": -75.9125, "costo_cop": 0, "duracion_min": 25, "horario_apertura": "08:00", "horario_cierre": "18:00", "techado": True},
    {"nombre": "Catedral de San Vicente", "categoria": "religioso", "descripcion_historica": "Punto de interés religioso incluido para demostración; confirmar denominación, reseña y horarios antes de publicar.", "lat": 4.7467, "lon": -75.9118, "costo_cop": 0, "duracion_min": 25, "horario_apertura": "08:00", "horario_cierre": "18:00", "techado": True},
    {"nombre": "Plaza de Bolívar", "categoria": "espacio_publico", "descripcion_historica": "Plaza central propuesta como punto de interés. Descripción general; verificar detalles históricos y programación local.", "lat": 4.7464, "lon": -75.9120, "costo_cop": 0, "duracion_min": 25, "horario_apertura": "00:00", "horario_cierre": "23:59", "techado": False},
    {"nombre": "Parque de La Isleta", "categoria": "parque", "descripcion_historica": "Zona verde urbana de interés local. Información de sombra, accesibilidad y horarios por verificar.", "lat": 4.7392, "lon": -75.9160, "costo_cop": 0, "duracion_min": 40, "horario_apertura": "06:00", "horario_cierre": "18:00", "techado": False},
    {"nombre": "Casa de la Cultura", "categoria": "cultura", "descripcion_historica": "Equipamiento cultural sugerido como destino. Actividades y reseña específica por verificar.", "lat": 4.7476, "lon": -75.9108, "costo_cop": 0, "duracion_min": 45, "horario_apertura": "09:00", "horario_cierre": "17:00", "techado": True},
    {"nombre": "Taller de bordado tradicional (demo)", "categoria": "artesania", "descripcion_historica": "Categoría de experiencia artesanal local; el establecimiento, la dirección y la disponibilidad son datos ficticios de demostración.", "lat": 4.7482, "lon": -75.9097, "costo_cop": 0, "duracion_min": 45, "horario_apertura": "09:00", "horario_cierre": "17:00", "techado": True},
)

MARCAS_DEMO: tuple[dict[str, Any], ...] = (
    {"nombre": "Café Sombra Demo", "tipo": "cafeteria", "direccion": "Ubicación de demostración, Centro", "lat": 4.7468, "lon": -75.9104, "es_oasis": True},
    {"nombre": "Frutas del Parque Demo", "tipo": "alimentos", "direccion": "Ubicación de demostración, Centro", "lat": 4.7474, "lon": -75.9122, "es_oasis": True},
    {"nombre": "Bici Cartago Demo", "tipo": "movilidad", "direccion": "Ubicación de demostración, Cartago", "lat": 4.7490, "lon": -75.9086, "es_oasis": False},
    {"nombre": "Agua Clara Demo", "tipo": "hidratacion", "direccion": "Ubicación de demostración, Cartago", "lat": 4.7450, "lon": -75.9098, "es_oasis": True},
    {"nombre": "Librería Ceiba Demo", "tipo": "comercio", "direccion": "Ubicación de demostración, Cartago", "lat": 4.7485, "lon": -75.9132, "es_oasis": False},
    {"nombre": "Pan del Río Demo", "tipo": "panaderia", "direccion": "Ubicación de demostración, Cartago", "lat": 4.7500, "lon": -75.9112, "es_oasis": True},
    {"nombre": "Taller Hilo Demo", "tipo": "artesania", "direccion": "Ubicación de demostración, Cartago", "lat": 4.7478, "lon": -75.9077, "es_oasis": False},
    {"nombre": "Mercado Verde Demo", "tipo": "alimentos", "direccion": "Ubicación de demostración, Cartago", "lat": 4.7438, "lon": -75.9125, "es_oasis": True},
)


def _rutas(base_dir: Path) -> dict[str, Path]:
    data_dir = base_dir / "data"
    return {
        "walk": data_dir / "cartago_grafo_walk.graphml",
        "drive": data_dir / "cartago_grafo_drive.graphml",
        "buildings": data_dir / "cartago_edificios.geojson",
        "trees": data_dir / "cartago_arboles.geojson",
        "parks": data_dir / "cartago_areas_verdes.geojson",
        "urban": data_dir / "cartago_elementos_urbanos.geojson",
    }


def _con_reintentos(nombre: str, operacion: Any) -> Any | None:
    for intento in range(1, OSM_RETRIES + 1):
        try:
            resultado = operacion()
            if resultado is None or getattr(resultado, "empty", False):
                logger.warning("La fuente OSM '%s' no devolvió elementos.", nombre)
                return resultado
            return resultado
        except Exception as exc:  # OSMnx puede propagar errores de HTTP/Overpass diversos.
            if intento == OSM_RETRIES:
                logger.error("No se pudo obtener '%s' tras %s intentos: %s", nombre, OSM_RETRIES, exc)
                return None
            pausa = OSM_RETRY_BACKOFF_SECONDS * intento
            logger.warning("Fallo al obtener '%s' (intento %s/%s): %s. Reintento en %ss.", nombre, intento, OSM_RETRIES, exc, pausa)
            time.sleep(pausa)
    return None


def descargar_datos_osm(base_dir: Path) -> dict[str, Any]:
    """Descarga y guarda grafos peatonal/vehicular y capas OSM.

    Las fuentes vacías o fallidas se reportan y se omiten. Los archivos válidos
    existentes se conservan ante un fallo para no perder datos locales.
    """
    try:
        import osmnx as ox
        import geopandas as gpd
        from shapely.geometry import mapping
    except ImportError as exc:
        raise RuntimeError("Falta instalar osmnx, geopandas o shapely para descargar datos OSM.") from exc

    ox.settings.overpass_url = OSM_OVERPASS_URL
    ox.settings.overpass_rate_limit = OSM_OVERPASS_RATE_LIMIT
    ox.settings.requests_timeout = OSM_NETWORK_TIMEOUT_SECONDS

    paths = _rutas(base_dir)
    data_dir = paths["walk"].parent
    data_dir.mkdir(parents=True, exist_ok=True)
    summary: dict[str, Any] = {}

    for name, network_type in (("walk", "walk"), ("drive", "drive")):
        path = paths[name]
        if path.exists() and path.stat().st_size > 0:
            logger.info("Se conserva el grafo existente: %s", path.name)
            continue
        graph = _con_reintentos(name, lambda nt=network_type: ox.graph_from_place(PLACE, network_type=nt, simplify=True))
        if graph is None:
            summary[name] = None
            continue
        try:
            ox.save_graphml(graph, filepath=path)
            summary[name] = {"nodes": len(graph.nodes), "edges": len(graph.edges)}
        except Exception as exc:
            logger.error("No se pudo guardar el grafo %s: %s", name, exc)
            summary[name] = None

    specs = (
        ("buildings", {"building": True}),
        ("trees", {"natural": ["tree", "tree_row"]}),
        ("parks", {"leisure": ["park", "garden", "playground"], "landuse": ["grass", "recreation_ground", "village_green"]}),
        ("urban", {"covered": "yes", "lit": True, "building": ["arcade", "roof"]}),
    )
    for name, tags in specs:
        path = paths[name]
        if path.exists() and path.stat().st_size > 0:
            try:
                existing = gpd.read_file(path)
                if not existing.empty:
                    logger.info("Se conserva la capa existente: %s", path.name)
                    summary[name] = len(existing)
                    continue
            except Exception:
                logger.warning("La capa local %s no se pudo leer; se intentará descargar de nuevo.", path.name)
        features = _con_reintentos(name, lambda tags=tags: ox.features_from_place(PLACE, tags=tags))
        if features is None:
            summary[name] = 0
            continue
        try:
            # GeoJSON requiere geometrías serializables y CRS geográfico.
            if features.crs is not None and features.crs.to_epsg() != 4326:
                features = features.to_crs(epsg=4326)
            features.to_file(path, driver="GeoJSON", index=False)
            summary[name] = len(features)
        except Exception as exc:
            logger.error("No se pudo guardar capa '%s': %s", name, exc)
            summary[name] = None
    return summary


def obtener_grafos(base_dir: Path, descargar: bool = True) -> tuple[Any | None, Any | None]:
    """Carga los GraphML locales y descarga únicamente los que faltan."""
    paths = _rutas(base_dir)
    paths["walk"].parent.mkdir(parents=True, exist_ok=True)
    if descargar and (not paths["walk"].exists() or not paths["drive"].exists()):
        descargar_datos_osm(base_dir)
    try:
        import osmnx as ox
    except ImportError:
        logger.error("OSMnx no está instalado; no es posible cargar los grafos.")
        return None, None
    graphs: list[Any | None] = []
    for key in ("walk", "drive"):
        path = paths[key]
        try:
            graphs.append(ox.load_graphml(filepath=path) if path.exists() else None)
        except Exception as exc:
            logger.error("No se pudo leer %s: %s", path.name, exc)
            graphs.append(None)
    return graphs[0], graphs[1]


def _barrios_desde_osm(base_dir: Path) -> list[dict[str, Any]]:
    """Lee barrios etiquetados en OSM; el resto se añade como aproximado."""
    try:
        import osmnx as ox
    except ImportError:
        return []
    places = _con_reintentos("barrios", lambda: ox.features_from_place(PLACE, tags={"place": ["suburb", "neighbourhood"]}))
    if places is None or getattr(places, "empty", False):
        return []
    salida = []
    for _, row in places.iterrows():
        nombre = row.get("name")
        geometry = row.geometry
        if not nombre or geometry is None or geometry.is_empty:
            continue
        centro = geometry.representative_point()
        geometry_simple = geometry.simplify(0.0001, preserve_topology=True)
        salida.append({"nombre": str(nombre), "lat": float(centro.y), "lon": float(centro.x), "geometria": json.dumps(geometry_simple.__geo_interface__), "aproximado": False})
    return salida


def _datos_barrios(base_dir: Path) -> list[dict[str, Any]]:
    barrios = _barrios_desde_osm(base_dir)
    nombres = {b["nombre"].casefold() for b in barrios}
    # Aunque haya polígonos OSM, conservar los nombres principales que pide el producto.
    for nombre, lat, lon in BARRIOS_APROXIMADOS:
        if nombre.casefold() not in nombres:
            barrios.append({"nombre": nombre, "lat": lat, "lon": lon, "geometria": None, "aproximado": True})
    return barrios


def _upsert(session: Any, model: Any, key_field: str, key_value: Any, values: dict[str, Any]) -> Any:
    obj = session.scalar(select(model).where(getattr(model, key_field) == key_value))
    if obj is None:
        obj = model(**{key_field: key_value, **values})
        session.add(obj)
    else:
        for field, value in values.items():
            setattr(obj, field, value)
    session.flush()
    return obj


def _reset_demo(session: Any, models: dict[str, Any]) -> None:
    """Borra únicamente datos de catálogo/demo para conservar datos ajenos."""
    Reporte = models["Reporte"]
    Promocion = models["Promocion"]
    MarcaAliada = models["MarcaAliada"]
    demo_brand_ids = select(MarcaAliada.id).where(MarcaAliada.es_demo.is_(True))
    demo_promo_ids = select(Promocion.id).where(
        Promocion.marca_id.in_(demo_brand_ids),
        Promocion.titulo.like("Beneficio de bienvenida #%"),
    )
    session.execute(delete(models["Canje"]).where(models["Canje"].promocion_id.in_(demo_promo_ids)))
    session.execute(delete(Promocion).where(Promocion.id.in_(demo_promo_ids)))
    session.execute(delete(Reporte).where(Reporte.es_demo.is_(True)))
    session.execute(delete(models["Patrocinio"]).where(models["Patrocinio"].marca_id.in_(demo_brand_ids)))
    session.execute(delete(MarcaAliada).where(MarcaAliada.es_demo.is_(True)))
    session.execute(delete(models["SitioTuristico"]).where(models["SitioTuristico"].es_demo.is_(True)))
    demo_user = session.scalar(select(models["Usuario"]).where(models["Usuario"].alias == "sombra_demo"))
    if demo_user is not None:
        session.execute(delete(models["Canje"]).where(models["Canje"].usuario_id == demo_user.id))
        session.execute(delete(models["TransaccionPuntos"]).where(models["TransaccionPuntos"].usuario_id == demo_user.id))
        session.delete(demo_user)
    session.flush()


def _seed_barrio(session: Any, model: Any, data: dict[str, Any]) -> Any:
    return _upsert(session, model, "nombre", data["nombre"], {
        "centroide_lat": data["lat"], "centroide_lon": data["lon"], "geometria": data["geometria"], "es_aproximado": data["aproximado"]
    })


def _seed_sitios(session: Any, model: Any) -> int:
    for item in SITIOS_DEMO:
        _upsert(session, model, "nombre", item["nombre"], {**item, "es_demo": True, "sombra": item["techado"]})
    return len(SITIOS_DEMO)


def _seed_marcas_y_promos(session: Any, MarcaAliada: Any, Promocion: Any) -> tuple[int, int]:
    promos = 0
    for index, item in enumerate(MARCAS_DEMO, start=1):
        marca = _upsert(session, MarcaAliada, "nombre", item["nombre"], {**item, "es_demo": True})
        promo = {"titulo": f"Beneficio de bienvenida #{index}", "descuento": "10% (demo)", "costo_puntos": 20 + index * 5, "stock": 25, "vigencia": datetime.now(timezone.utc) + timedelta(days=90)}
        _upsert(session, Promocion, "titulo", promo["titulo"], {**promo, "marca_id": marca.id})
        promos += 1
    return len(MARCAS_DEMO), promos


def _coords_nodos(grafo: Any | None) -> list[tuple[float, float]]:
    if grafo is None:
        return []
    coords = []
    for _, nodo in grafo.nodes(data=True):
        try:
            lon, lat = float(nodo["x"]), float(nodo["y"])
        except (KeyError, TypeError, ValueError):
            continue
        # La consulta de OSM por nombre es el filtro geográfico principal; se
        # descartan valores anómalos fuera del municipio aproximado.
        if 4.65 <= lat <= 4.84 and -76.02 <= lon <= -75.80:
            coords.append((lat, lon))
    return coords


def _seed_reportes(session: Any, Reporte: Any, Usuario: Any, coords: list[tuple[float, float]], barrios: list[dict[str, Any]]) -> int:
    if not coords:
        logger.warning("No hay nodos de calle locales; se omite la siembra de reportes para no inventar coordenadas viales.")
        return 0
    user = session.scalar(select(Usuario).where(Usuario.alias == "sombra_demo"))
    if user is None:
        user = Usuario(alias="sombra_demo", puntos_saldo=0)
        session.add(user)
        session.flush()
    categorias = ("bache", "alumbrado", "basura", "arbolado")
    urgencias = ("baja", "media", "alta", "critica")
    estados = ("pendiente", "en_proceso", "resuelto")
    rng = random.Random(42618)
    ahora = datetime.now(timezone.utc)
    for indice in range(60):
        barrio_data = barrios[indice % len(barrios)] if barrios else {"nombre": "Centro", "lat": CENTRO_CARTAGO[0], "lon": CENTRO_CARTAGO[1]}
        barrio = barrio_data["nombre"]
        lat_centro, lon_centro = barrio_data["lat"], barrio_data["lon"]
        # Mantener el nombre del barrio coherente con la ubicación: se toma un
        # nodo vial cercano a su centroide, nunca una coordenada aleatoria de
        # todo el municipio.
        cercanos = [p for p in coords if abs(p[0] - lat_centro) <= 0.008 and abs(p[1] - lon_centro) <= 0.008]
        if not cercanos:
            cercanos = [min(coords, key=lambda p: (p[0] - lat_centro) ** 2 + (p[1] - lon_centro) ** 2)]
        lat, lon = cercanos[rng.randrange(len(cercanos))]
        creado = ahora - timedelta(days=rng.randrange(0, 240), hours=rng.randrange(0, 24))
        estado = estados[indice % len(estados)]
        resuelto = creado + timedelta(hours=rng.randrange(8, 120)) if estado == "resuelto" else None
        valores = {
            "usuario_id": user.id,
            "categoria": categorias[indice % len(categorias)],
            "urgencia": urgencias[(indice * 3) % len(urgencias)],
            "estado": estado,
            "descripcion": f"Registro histórico de demostración #{indice + 1}; validar en terreno.",
            "lat": lat, "lon": lon, "barrio": barrio,
            "foto_antes": None, "foto_despues": None, "hash_imagen": None,
            "confirmaciones": indice % 4, "prioridad": 1 + (indice % 5),
            "es_demo": True, "creado_en": creado, "resuelto_en": resuelto,
        }
        existente = session.scalar(select(Reporte).where(Reporte.es_demo.is_(True), Reporte.descripcion == valores["descripcion"]))
        if existente is None:
            session.add(Reporte(**valores))
    session.flush()
    return 60


def ejecutar_seed(
    reset: bool = False,
    *,
    base_dir: Path | None = None,
    descarga_osm: bool = True,
    db_engine: Any | None = None,
    session_factory: Any | None = None,
) -> dict[str, Any]:
    """Ejecuta seed idempotente; ``base_dir`` suele ser la carpeta ``backend``."""
    if base_dir is None:
        base_dir = Path(__file__).resolve().parents[1]
    base_dir = Path(base_dir)
    (base_dir / "data").mkdir(parents=True, exist_ok=True)
    from app.db import Base, SessionLocal, engine
    from app.models import Barrio, Canje, MarcaAliada, Patrocinio, Promocion, Reporte, SitioTuristico, TransaccionPuntos, Usuario

    db_engine = db_engine or engine
    session_factory = session_factory or SessionLocal
    if reset and getattr(db_engine.dialect, "name", None) != "sqlite":
        raise ValueError("--reset solo está permitido en la base SQLite local configurada.")
    Base.metadata.create_all(bind=db_engine)
    if descarga_osm:
        try:
            descargar_datos_osm(base_dir)
        except RuntimeError as exc:
            logger.error("Descarga OSM no disponible: %s", exc)
    graf_walk, graf_drive = obtener_grafos(base_dir, descargar=False)
    barrios_data = _datos_barrios(base_dir) if descarga_osm else [
        {"nombre": nombre, "lat": lat, "lon": lon, "geometria": None, "aproximado": True}
        for nombre, lat, lon in BARRIOS_APROXIMADOS
    ]
    models = {"Reporte": Reporte, "Canje": Canje, "Promocion": Promocion, "Patrocinio": Patrocinio, "MarcaAliada": MarcaAliada, "SitioTuristico": SitioTuristico, "Barrio": Barrio, "Usuario": Usuario, "TransaccionPuntos": TransaccionPuntos}
    session = session_factory()
    try:
        if reset:
            _reset_demo(session, models)
        for barrio in barrios_data:
            _seed_barrio(session, Barrio, barrio)
        sitios = _seed_sitios(session, SitioTuristico)
        marcas, promociones = _seed_marcas_y_promos(session, MarcaAliada, Promocion)
        reportes = _seed_reportes(session, Reporte, Usuario, _coords_nodos(graf_walk), barrios_data)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    def contar_capa(key: str) -> int | None:
        path = _rutas(base_dir)[key]
        if not path.exists():
            return None
        try:
            import geopandas as gpd
            return len(gpd.read_file(path))
        except Exception:
            return None

    def contar_alturas() -> tuple[int | None, float | None]:
        try:
            import geopandas as gpd
            buildings = gpd.read_file(_rutas(base_dir)["buildings"])
            if buildings.empty:
                return 0, 0.0
            known = buildings["height"].notna() if "height" in buildings else None
            if "building:levels" in buildings:
                levels = buildings["building:levels"].notna()
                known = levels if known is None else known | levels
            if known is None:
                return len(buildings), 0.0
            count = int(sum(known))
            return len(buildings), round(100 * count / len(buildings), 1)
        except Exception:
            return None, None

    edificios, pct_altura = contar_alturas()
    resumen = {
        "grafo_peatonal": {"nodos": len(graf_walk.nodes) if graf_walk is not None else 0, "aristas": len(graf_walk.edges) if graf_walk is not None else 0},
        "grafo_vehicular": {"nodos": len(graf_drive.nodes) if graf_drive is not None else 0, "aristas": len(graf_drive.edges) if graf_drive is not None else 0},
        "edificios": edificios, "edificios_con_altura_pct": pct_altura,
        "arboles": contar_capa("trees"), "parques": contar_capa("parks"), "elementos_urbanos": contar_capa("urban"),
        "barrios": len(barrios_data), "reportes_demo": reportes, "sitios_demo": sitios,
        "marcas_demo": marcas, "promociones_demo": promociones,
    }
    logger.info("Resumen del seed: %s", resumen)
    return resumen


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Descarga capas OSM de Cartago y siembra datos demo de SOMBRA AI.")
    parser.add_argument("--reset", action="store_true", help="Borra y vuelve a crear los registros demo en la base de datos.")
    parser.add_argument("--sin-descarga", action="store_true", help="Usa únicamente los archivos OSM locales (útil para pruebas sin red).")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        resumen = ejecutar_seed(reset=args.reset, descarga_osm=not args.sin_descarga)
    except Exception as exc:
        logger.exception("El seed no pudo completarse: %s", exc)
        return 1
    print("Resumen del seed de Cartago:")
    for nombre, valor in resumen.items():
        print(f"- {nombre}: {valor}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
