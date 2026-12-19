"""Punto de entrada FastAPI para SOMBRA AI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import APP_NAME, APP_VERSION, CORS_ORIGINS, DATA_DIR, GEMINI_API_KEY, GEMINI_MODEL, UPLOADS_DIR
from app.db import crear_tablas, engine
from app.services import biomap
from app.services.gemini_estado import obtener_estado_gemini
from app.routers.core import router as core_router
from app.routers.move import router as move_router
from app.routers.vision import router as vision_router
from app.routers.impact import router as impact_router
from app.routers.explore import router as explore_router
from app.routers.analytics import router as analytics_router
from app.routers.auth import router as auth_router
from fastapi.staticfiles import StaticFiles

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)

ARCHIVOS_DATOS = (
    "cartago_grafo_walk.graphml",
    "cartago_grafo_drive.graphml",
    "cartago_edificios.geojson",
    "cartago_arboles.geojson",
    "cartago_areas_verdes.geojson",
    "cartago_elementos_urbanos.geojson",
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        crear_tablas()
    except SQLAlchemyError:
        logger.exception("No fue posible inicializar las tablas de la base de datos")
    try:
        biomap.cargar_capas()
    except Exception:
        logger.exception("No fue posible cargar las capas térmicas BioMap; CORE y MOVE usarán sus datos de respaldo")
    yield
    engine.dispose()


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Backend urbano de SOMBRA AI para Cartago: clima, sombra, rutas, reportes ciudadanos, recompensas, turismo y analítica transparente.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(core_router)
app.include_router(move_router)
app.include_router(vision_router)
app.include_router(impact_router)
app.include_router(explore_router)
app.include_router(analytics_router)
app.include_router(auth_router)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")


@app.get("/api/health", tags=["Salud"], summary="Estado de la API y sus recursos")
def health() -> dict[str, object]:
    """Informa disponibilidad de BD, activos locales y configuración Gemini."""
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
        db: dict[str, str] = {"estado": "ok"}
    except SQLAlchemyError as exc:
        logger.exception("Falló la comprobación de la base de datos")
        db = {"estado": "error", "detalle": "No fue posible consultar la base de datos."}
        raise HTTPException(status_code=503, detail={"estado": "degradado", "base_datos": db}) from exc

    archivos = {nombre: (DATA_DIR / nombre).is_file() for nombre in ARCHIVOS_DATOS}
    return {
        "estado": "ok",
        "base_datos": db,
        "archivos_datos": archivos,
        "biomap": {capa: biomap.disponible(capa) for capa in ("lst", "ndvi", "arbolado", "construido", "distancia_verde")},
        "gemini": {
            "configurada": bool(GEMINI_API_KEY),
            "modelo_configurado": GEMINI_MODEL,
            "ultima_llamada": obtener_estado_gemini(),
        },
        "version": APP_VERSION,
    }
