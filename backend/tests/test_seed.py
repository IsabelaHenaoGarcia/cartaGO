from __future__ import annotations

import math

import networkx as nx
import osmnx as ox
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Reporte


@pytest.fixture
def seed_context(tmp_path):
    """Grafo pequeño y BD aislada para que el seed no dependa de OSM ni de red."""
    from scripts.seed_datos import ejecutar_seed

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    graph.add_node(1, x=-75.9130, y=4.7460)
    graph.add_node(2, x=-75.9115, y=4.7460)
    graph.add_node(3, x=-75.9100, y=4.7470)
    graph.add_edge(1, 2, key=0, length=150.0)
    graph.add_edge(2, 3, key=0, length=170.0)
    ox.save_graphml(graph, filepath=data_dir / "cartago_grafo_walk.graphml")

    engine = create_engine(f"sqlite:///{(tmp_path / 'seed-test.db').as_posix()}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield ejecutar_seed, tmp_path, engine, sessions, graph
    finally:
        engine.dispose()


def _distancia_a_segmento_m(lat: float, lon: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distancia local aproximada en metros; suficiente para el umbral de 35 m."""
    lat0 = math.radians(lat)
    escala_x = 111_320 * math.cos(lat0)
    escala_y = 111_320
    px, py = (lon * escala_x, lat * escala_y)
    ax, ay = (a[0] * escala_x, a[1] * escala_y)
    bx, by = (b[0] * escala_x, b[1] * escala_y)
    dx, dy = bx - ax, by - ay
    largo2 = dx * dx + dy * dy
    t = 0.0 if largo2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / largo2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def test_seed_es_idempotente(seed_context):
    ejecutar_seed, base_dir, engine, sessions, _ = seed_context

    ejecutar_seed(base_dir=base_dir, descarga_osm=False, session_factory=sessions, db_engine=engine)
    with sessions() as session:
        primer_conteo = session.scalar(select(func.count()).select_from(Reporte))

    ejecutar_seed(base_dir=base_dir, descarga_osm=False, session_factory=sessions, db_engine=engine)
    with sessions() as session:
        segundo_conteo = session.scalar(select(func.count()).select_from(Reporte))

    assert primer_conteo >= 50
    assert segundo_conteo == primer_conteo


def test_reportes_demo_quedan_junto_a_aristas_del_grafo(seed_context):
    ejecutar_seed, base_dir, engine, sessions, graph = seed_context
    ejecutar_seed(base_dir=base_dir, descarga_osm=False, session_factory=sessions, db_engine=engine)

    segmentos = []
    for origen, destino, *_ in graph.edges(keys=True):
        a = (graph.nodes[origen]["x"], graph.nodes[origen]["y"])
        b = (graph.nodes[destino]["x"], graph.nodes[destino]["y"])
        segmentos.append((a, b))

    with sessions() as session:
        reportes = session.scalars(select(Reporte).where(Reporte.es_demo.is_(True))).all()

    assert len(reportes) >= 50
    for reporte in reportes:
        distancia = min(_distancia_a_segmento_m(reporte.lat, reporte.lon, a, b) for a, b in segmentos)
        assert distancia <= 35, f"Reporte {reporte.id} quedó a {distancia:.1f} m de una arista"
