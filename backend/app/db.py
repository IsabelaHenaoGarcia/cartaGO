"""Motor y sesiones SQLAlchemy."""

from __future__ import annotations

import logging
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import BASE_DIR, DATABASE_URL

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base declarativa compartida por los modelos."""


def _normalizar_url(url_texto: str) -> str:
    """Resuelve SQLite relativo desde backend, independientemente del cwd."""
    url = make_url(url_texto)
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return url_texto
    ruta = url.database
    if ruta.startswith("file:") or ruta == "":
        return url_texto
    ruta_obj = Path(ruta)
    if not ruta_obj.is_absolute():
        ruta_obj = BASE_DIR / ruta_obj
    ruta_obj.parent.mkdir(parents=True, exist_ok=True)
    return url.set(database=str(ruta_obj.resolve())).render_as_string(hide_password=False)


_URL_EFECTIVA = _normalizar_url(DATABASE_URL)
_ES_SQLITE = make_url(_URL_EFECTIVA).get_backend_name() == "sqlite"
engine = create_engine(
    _URL_EFECTIVA,
    connect_args={"check_same_thread": False, "timeout": 30} if _ES_SQLITE else {},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Dependencia FastAPI: sesión con cierre garantizado."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def crear_tablas() -> None:
    """Crea las tablas declaradas; importar modelos antes de invocarla."""
    from app import models  # noqa: F401

    # Upgrade the existing report table in place before create_all indexes the
    # new fields. This deliberately avoids rebuilding or dropping citizen data.
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    if "usuarios" in inspector.get_table_names():
        existing = {column["name"] for column in inspector.get_columns("usuarios")}
        additions = {"nombre": "VARCHAR(160)", "email": "VARCHAR(254)", "password_hash": "VARCHAR(512)",
                     "rol": "VARCHAR(24) NOT NULL DEFAULT 'ciudadano'", "activo": "BOOLEAN NOT NULL DEFAULT 1",
                     "ultimo_acceso": "DATETIME", "es_demo": "BOOLEAN NOT NULL DEFAULT 0"}
        with engine.begin() as connection:
            for name, definition in additions.items():
                if name not in existing:
                    connection.execute(text(f"ALTER TABLE usuarios ADD COLUMN {name} {definition}"))
    if "reportes" in inspector.get_table_names():
        existing = {column["name"] for column in inspector.get_columns("reportes")}
        additions = {
            "riesgo_puntaje": "INTEGER NOT NULL DEFAULT 0",
            "riesgo_nivel": "VARCHAR(16) NOT NULL DEFAULT 'bajo'",
            "riesgo_desglose": "TEXT NOT NULL DEFAULT '{}'",
            "verificacion_gemini": "BOOLEAN",
            "verificacion_motivo": "TEXT",
            "verificacion_fuente": "VARCHAR(32)",
        }
        with engine.begin() as connection:
            for name, definition in additions.items():
                if name not in existing:
                    connection.execute(text(f"ALTER TABLE reportes ADD COLUMN {name} {definition}"))
    if "patrocinios" in inspector.get_table_names():
        existing = {column["name"] for column in inspector.get_columns("patrocinios")}
        if "reporte_id" not in existing:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE patrocinios ADD COLUMN reporte_id INTEGER REFERENCES reportes(id) ON DELETE SET NULL"))
    Base.metadata.create_all(bind=engine)
    logger.info("Tablas verificadas en la base de datos configurada")
