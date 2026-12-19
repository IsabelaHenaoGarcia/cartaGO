import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db import Base
from app.main import app
from app.routers import impact as router
from app.services.impacto import estimar_personas


@pytest.fixture
def client_db(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'p2.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(router, "SessionLocal", factory)
    with TestClient(app) as client:
        yield client, factory
    engine.dispose()


def test_alias_mismo_usuario_sin_distinguir_mayusculas(client_db):
    client, _ = client_db
    first = client.post("/api/impact/usuarios", json={"alias": "Caminante_7"})
    second = client.post("/api/impact/usuarios", json={"alias": "cAMINANTE_7"})
    assert first.status_code == second.status_code == 200
    assert first.json()["usuario_id"] == second.json()["usuario_id"]
    assert first.json()["es_demo"] is True


@pytest.mark.parametrize("alias", ["ab", "alias con espacios", "álias", "a" * 21, "a@b"])
def test_alias_invalido_tiene_error_en_espanol(client_db, alias):
    response = client_db[0].post("/api/impact/usuarios", json={"alias": alias})
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert response.json()["detail"] == "El alias debe tener de 3 a 20 caracteres: letras, números, guion o guion bajo."

def test_estimacion_monotona_por_clase_vial(monkeypatch):
    from app.services import impacto

    class Graph:
        def __init__(self, highway): self.highway = highway
        def get_edge_data(self, *_args): return {"highway": self.highway}

    class Distance:
        highway = "residential"
        @classmethod
        def nearest_edges(cls, *_args, **_kwargs): return (1, 2, 0)

    import osmnx
    monkeypatch.setattr(osmnx.distance, "nearest_edges", Distance.nearest_edges)
    monkeypatch.setattr("app.services.ruteador._cargar_grafo", lambda _mode: Graph("residential"))
    residential = estimar_personas(4.74, -75.91, "bache")["personas_aprox"]
    monkeypatch.setattr("app.services.ruteador._cargar_grafo", lambda _mode: Graph("primary"))
    main_road = estimar_personas(4.74, -75.91, "bache")["personas_aprox"]
    assert main_road >= residential
