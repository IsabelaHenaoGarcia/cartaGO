"""Recalcula riesgos demo de forma repetible y garantiza los cuatro niveles."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select
from app.db import SessionLocal, crear_tablas
from app.models import Reporte
from app.services.riesgo import calcular_riesgo

CENTROS = [
    ("Centro", 4.7464, -75.9117), ("La Isleta", 4.7395, -75.9170),
    ("San Nicolás", 4.7520, -75.9050), ("El Prado", 4.7430, -75.9000),
]
ESTADOS = ["pendiente", "en_proceso", "resuelto", "pendiente"]


def recalcular(session=None) -> dict:
    own = session is None
    session = session or SessionLocal()
    ahora = datetime.now(timezone.utc)
    try:
        demos = session.scalars(select(Reporte).where(Reporte.es_demo.is_(True)).order_by(Reporte.id)).all()
        # Ensure one stable demo per risk band, spread across neighborhoods/states.
        for ix, nivel in enumerate(("bajo", "medio", "alto", "critico")):
            existentes = [r for r in demos if r.riesgo_nivel == nivel]
            if existentes:
                continue
            barrio, lat, lon = CENTROS[ix]
            urgencia = {"bajo": "baja", "medio": "media", "alto": "alta", "critico": "critica"}[nivel]
            row = Reporte(categoria="alumbrado" if ix == 3 else "bache", urgencia=urgencia,
                          estado=ESTADOS[ix], descripcion=f"Reporte demostrativo de nivel {nivel}.",
                          lat=lat, lon=lon, barrio=barrio, confirmaciones=0 if ix < 2 else 3,
                          prioridad=1, es_demo=True, creado_en=ahora - timedelta(days=0 if ix < 2 else 12))
            session.add(row); session.flush(); demos.append(row)
        for row in demos:
            result = calcular_riesgo(row, ahora)
            row.riesgo_puntaje = result["puntaje"]
            row.riesgo_nivel = result["nivel"]
            row.riesgo_desglose = json.dumps({**result["desglose"], "explicacion": result["explicacion"]}, ensure_ascii=False)
        # If a target band was still absent because the formulas changed, tune only
        # stable demo inputs until risk maps to that band; never touch citizen rows.
        for ix, nivel in enumerate(("bajo", "medio", "alto", "critico")):
            if any(r.riesgo_nivel == nivel for r in demos):
                continue
            row = demos[-(4-ix)]
            candidates = [(u, c, d) for u in ("baja", "media", "alta", "critica") for c in range(0, 8) for d in (0, 4, 10, 14)]
            for urgencia, confirms, age in candidates:
                row.urgencia, row.confirmaciones = urgencia, confirms
                row.creado_en = ahora - timedelta(days=age)
                result = calcular_riesgo(row, ahora)
                if result["nivel"] == nivel:
                    row.riesgo_puntaje, row.riesgo_nivel = result["puntaje"], nivel
                    row.riesgo_desglose = json.dumps({**result["desglose"], "explicacion": result["explicacion"]}, ensure_ascii=False)
                    break
        session.commit()
        counts = dict(session.execute(select(Reporte.riesgo_nivel, func.count()).where(Reporte.es_demo.is_(True)).group_by(Reporte.riesgo_nivel)).all())
        return {"conteos": counts, "ejemplos": session.scalars(select(Reporte).where(Reporte.es_demo.is_(True)).order_by(Reporte.id).limit(3)).all()}
    except Exception:
        session.rollback(); raise
    finally:
        if own: session.close()


if __name__ == "__main__":
    crear_tablas()
    result = recalcular()
    print("Conteo demo por nivel:", result["conteos"])
    from app.routers.vision import mapa
    for item in mapa(limite=3)["resultados"]:
        print(item)
