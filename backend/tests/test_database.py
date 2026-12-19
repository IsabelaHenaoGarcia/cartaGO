from __future__ import annotations

from sqlalchemy import create_engine, inspect

from app.db import Base
import app.models  # noqa: F401 - registra los modelos en el metadata compartido


def test_base_crea_tablas_de_dominio_en_una_bd_vacia(tmp_path):
    """La inicialización crea el esquema completo sin depender de la BD local."""
    database_url = f"sqlite:///{(tmp_path / 'modulo1.db').as_posix()}"
    engine = create_engine(database_url)
    try:
        Base.metadata.create_all(bind=engine)
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    expected = {
        "usuarios",
        "reportes",
        "sitios_turisticos",
        "marcas_aliadas",
        "promociones",
        "canjes",
        "transacciones_puntos",
        "patrocinios",
        "barrios",
    }
    assert expected <= tables


def test_reporte_tiene_campos_necesarios_para_el_seed_y_modulos_siguientes():
    from app.models import Reporte

    columns = set(Reporte.__table__.columns.keys())
    assert {
        "lat",
        "lon",
        "categoria",
        "urgencia",
        "estado",
        "es_demo",
        "creado_en",
    } <= columns
