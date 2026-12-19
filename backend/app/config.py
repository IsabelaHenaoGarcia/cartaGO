"""Configuración central de SOMBRA AI.

Las rutas del proyecto se resuelven desde esta carpeta para que la ejecución
sea consistente tanto en Windows como en Linux/macOS.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = BASE_DIR / "uploads"
ENV_FILE = BASE_DIR / ".env"
load_dotenv(ENV_FILE, override=False)

APP_NAME = "SOMBRA AI"
APP_VERSION = "0.1.0"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_MODELOS_RESPALDO = tuple(
    modelo.strip()
    for modelo in os.getenv("GEMINI_MODELOS_RESPALDO", "gemini-3.5-flash,gemini-3.1-flash-lite").split(",")
    if modelo.strip()
)
AUTH_SECRET = os.getenv("AUTH_SECRET", "").strip()
DEMO_PASSWORD_ADMIN = os.getenv("DEMO_PASSWORD_ADMIN", "").strip()
DEMO_PASSWORD_ISABELA = os.getenv("DEMO_PASSWORD_ISABELA", "").strip()
DEMO_MODE = os.getenv("DEMO_MODE", "false").strip().casefold() == "true"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'sombra_cartago.db').as_posix()}").strip()

# Caja geográfica inicial de Cartago. Los servicios validarán después la forma
# administrativa exacta; esta caja evita aceptar coordenadas claramente ajenas.
CARTAGO_LAT_MIN = 4.60
CARTAGO_LAT_MAX = 4.90
CARTAGO_LON_MIN = -76.05
CARTAGO_LON_MAX = -75.75
CARTAGO_CENTRO = (4.7464, -75.9117)

CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
OSM_NETWORK_TIMEOUT_SECONDS = 90
OSM_RETRIES = 3
OSM_RETRY_BACKOFF_SECONDS = 2.0
OSM_OVERPASS_URL = os.getenv("OSM_OVERPASS_URL", "https://overpass.osm.lat/api").strip()
OSM_OVERPASS_RATE_LIMIT = True

# Clima y CORE
OPEN_METEO_TIMEOUT_SECONDS = 8
OPEN_METEO_RETRIES = 2
OPEN_METEO_CACHE_TTL_SECONDS = 900
OPEN_METEO_FORECAST_DAYS = 7
OPEN_METEO_CACHE_DIR = DATA_DIR / "cache" / "clima"
OPEN_METEO_FALLBACK = {
    "temperature_2m": 23.0,
    "apparent_temperature": 25.0,
    "relative_humidity_2m": 72.0,
    "shortwave_radiation": 480.0,
    "direct_radiation": 230.0,
    "diffuse_radiation": 250.0,
    "direct_normal_irradiance": 430.0,
    "uv_index": 7.0,
    "cloud_cover": 55.0,
    "wind_speed_10m": 1.5,
    "precipitation": 0.0,
    "is_day": 1,
}

SHADOW_MAX_LENGTH_M = 120.0
SHADOW_CACHE_ROUND_MINUTES = 15
SHADOW_CACHE_DIR = DATA_DIR / "cache" / "sombras"
TREE_CANOPY_RADIUS_M = 3.5
PARK_TREE_CANOPY_RADIUS_M = 5.0
TREE_HEIGHT_M = 8.0
SHADOW_SAMPLE_SPACING_M = 7.0
SHADOW_DIRECT_RADIATION_FACTOR = 0.12
SHADOW_DIFFUSE_RADIATION_FACTOR = 0.72
SHADOW_UV_FACTOR = 0.15

CORE_MAP_BBOX = (-76.01, 4.685, -75.845, 4.805)
CORE_MAP_RESOLUTION_DEG = 0.01
CORE_COMFORT_WEIGHTS = {
    "estres_termico": 0.36,
    "carga_radiacion": 0.24,
    "carga_uv": 0.18,
    "humedad": 0.13,
    "viento": 0.09,
}
CORE_BIOMAP_STRESS_WEIGHTS = {"superficie": 0.35, "arbolado": 0.15}
CORE_COMFORT_CATEGORIES = (
    (85, "Muy cómodo", "#2E8B57"),
    (70, "Cómodo", "#8BAF3F"),
    (50, "Calor moderado", "#E8B33A"),
    (30, "Calor intenso", "#E87932"),
    (0, "Peligroso", "#C83E4D"),
)
GEMINI_TIMEOUT_SECONDS = max(10, int(os.getenv("GEMINI_TIMEOUT_SECONDS", "20")))
GEMINI_RETRIES = 2
GEMINI_CACHE_DIR = DATA_DIR / "cache" / "gemini"

# SOMBRA MOVE
MOVE_GRAPH_WALK = DATA_DIR / "cartago_grafo_walk.graphml"
MOVE_GRAPH_DRIVE = DATA_DIR / "cartago_grafo_drive.graphml"
MOVE_MAX_SNAP_DISTANCE_M = 500.0
MOVE_REPORT_SNAP_DISTANCE_M = 30.0
MOVE_MAX_REPORT_DISTANCE_M = MOVE_REPORT_SNAP_DISTANCE_M
MOVE_SPEED_PEATON_KMH = 4.8
MOVE_SUN_PENALTY = 2.2
MOVE_THERMAL_WEIGHTS = {"calor_suelo_norm": 0.50, "sombra_efectiva": 0.35, "construido_pct": 0.15}
MOVE_THERMAL_PENALTY = 3.0
MOVE_THERMAL_MIN_IMPROVEMENT = 0.001
MOVE_MAX_DETOUR_RATIO = 1.4
MOVE_THERMAL_CACHE_DIR = DATA_DIR / "cache" / "move_thermal"
MOVE_DARKNESS_PENALTY = 2.5
MOVE_POTHOLE_PENALTY = 8.0
MOVE_PEDESTRIAN_POTHOLE_PENALTY = 4.5
MOVE_LIGHTING_FAILURE_PENALTY = 5.0
PENALIZACION_REPORTES = {
    "nivel": {"critico": 100.0, "alto": 12.0, "medio": 2.5, "bajo": 0.5},
    "categoria": {"bache": 1.0, "alumbrado": 0.8, "basura": 0.25, "arbolado": 0.15},
    "modo": {"peaton": 0.6, "moto": 1.0, "carro": 1.0},
}
PESO_CALOR_RUTA = 0.08
PESO_OSCURIDAD_RUTA = 0.5
TOPE_DESVIO = 0.40
MOVE_REPORT_RELEVANCE_RADIUS_M = 30.0
MOVE_SHADE_STOP_RADIUS_M = 120.0
MOVE_HOT_SEGMENT_COUNT = 12
MOVE_SOL_LEVEL_THRESHOLDS = {"bajo": 0.18, "medio": 0.36, "alto": 0.58}
MOVE_BEST_HOUR_MIN_REDUCTION_PCT = 15.0
MOVE_BEST_HOUR_CACHE_SECONDS = 900
MOVE_REPORT_URGENCY_WEIGHTS = {"baja": 0.25, "media": 0.5, "alta": 0.8, "critica": 1.0}
MOVE_LONG_ROUTE_MINUTES = 20.0
MOVE_CACHE_PENALIZACIONES_SECONDS = 60
MOVE_SPEEDS_KMH = {
    "peaton": {"default": 4.5},
    "moto": {"motorway": 45.0, "trunk": 40.0, "primary": 32.0, "secondary": 28.0, "tertiary": 24.0, "residential": 20.0, "living_street": 12.0, "service": 15.0, "default": 18.0},
    "carro": {"motorway": 40.0, "trunk": 35.0, "primary": 28.0, "secondary": 24.0, "tertiary": 20.0, "residential": 18.0, "living_street": 10.0, "service": 12.0, "default": 16.0},
}
MOVE_PRESETS = {
    "rapida": 0.0,
    "equilibrada": 0.5,
    "fresca": 1.0,
    "segura": 0.8,
}
MOVE_OASIS_RADIO_DEFAULT_M = 800.0
MOVE_OASIS_RADIO_MAX_M = 5000.0

# SOMBRA VISION
VISION_MAX_UPLOAD_BYTES = 8 * 1024 * 1024
VISION_MAX_VIDEO_SECONDS = 30
VISION_LOW_CONFIDENCE = 0.45
VISION_MAX_DAILY_REWARDED_REPORTS = 3
VISION_REPORT_DUPLICATE_RADIUS_M = 40.0
VISION_RISK_WEIGHTS = {
    "categoria": {"bache": 18, "alumbrado": 14, "basura": 8, "arbolado": 7, "otro": 5},
    "urgencia": {"baja": 4, "media": 12, "alta": 22, "critica": 30},
    "confirmacion": 3,
    "confirmaciones_max": 5,
    "antiguedad_dia": 2,
    "antiguedad_max": 14,
    "alumbrado_nocturno": 12,
    "niveles": ((25, "bajo"), (50, "medio"), (75, "alto"), (101, "critico")),
}
VISION_ADMIN_TOKEN = os.getenv("VISION_ADMIN_TOKEN", "").strip()
VISION_GEMINI_MODEL = GEMINI_MODEL
DEMO_LUMINARIA = {
    "nombre": "Ciclo nocturno de luminaria · Cartago",
    "origen": {"lat": 4.7464, "lon": -75.9117},
    "destino": {"lat": 4.7392, "lon": -75.9160},
    "hora": "20:00",
    "modo": "peaton",
}
DEMO_LUMINARIA_JSON = DATA_DIR / "demo_recorrido.json"

# Impact & Rewards
POINTS_REPORT_VALIDATED = 20
POINTS_REPORT_CONFIRMATION = 5
POINTS_REPAIR_VERIFIED = 15
POINTS_SEED_PARTICIPATION = 10
VISION_IMPACT_BY_HIGHWAY = {"footway": 90, "pedestrian": 100, "path": 70, "residential": 180, "living_street": 140, "service": 100, "unclassified": 220, "tertiary": 420, "secondary": 700, "primary": 1100, "trunk": 1500, "default": 180}
VISION_IMPACT_POI_BONUS = {"school": 180, "hospital": 220, "bus_stop": 100}
VISION_IMPACT_POI_RADIUS_M = 250
VISION_NEXT_REWARD_MAX_GAP = 60
POINTS_DAILY_LIMIT = 50
POINTS_DAILY_TYPE_LIMITS = {"reporte_validado": 2, "confirmacion": 5, "reparacion_verificada": 2, "siembra": 1}
REDEMPTION_TTL_HOURS = 72
