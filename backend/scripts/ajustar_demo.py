"""Distribuye reportes demo por nivel sin asignar nunca el nivel directamente."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import func, select
from app.db import SessionLocal, crear_tablas
from app.models import Reporte
from app.services.riesgo import calcular_riesgo

OBJETIVOS = {"bajo": 14, "medio": 24, "alto": 17, "critico": 7}
ESTADOS = {"bajo": ["resuelto", "resuelto", "pendiente", "en_proceso"],
           "medio": ["pendiente", "en_proceso", "resuelto"],
           "alto": ["pendiente", "en_proceso", "pendiente"],
           "critico": ["pendiente", "en_proceso", "pendiente"]}
CATEGORIAS = ("bache", "alumbrado", "basura", "arbolado")


def _ajuste_para_nivel(reporte, nivel, ahora):
    # Buscar una combinación real de atributos; no escribe riesgo_nivel/puntaje.
    candidatos = []
    for categoria in CATEGORIAS:
        for urgencia in ("baja", "media", "alta", "critica"):
            for confirmaciones in range(0, 9):
                for dias in (0, 2, 5, 9, 14, 20, 30):
                    reporte.categoria, reporte.urgencia = categoria, urgencia
                    reporte.confirmaciones = confirmaciones
                    reporte.creado_en = (ahora - timedelta(days=dias)).replace(hour=(7 + dias * 3) % 24)
                    resultado = calcular_riesgo(reporte, ahora)
                    if resultado["nivel"] == nivel:
                        candidatos.append((abs(resultado["puntaje"] - {"bajo": 15, "medio": 37, "alto": 62, "critico": 84}[nivel]), resultado))
                        break
                if candidatos and candidatos[-1][1]["nivel"] == nivel:
                    break
            if candidatos and candidatos[-1][1]["nivel"] == nivel:
                break
        if candidatos:
            break
    if not candidatos:
        raise RuntimeError(f"No existe combinación de datos de entrada para nivel {nivel} con pesos actuales.")
    result = min(candidatos, key=lambda item: item[0])[1]
    reporte.riesgo_puntaje = result["puntaje"]
    reporte.riesgo_nivel = result["nivel"]
    reporte.riesgo_desglose = json.dumps({**result["desglose"], "explicacion": result["explicacion"]}, ensure_ascii=False)


def ejecutar():
    crear_tablas()
    ahora = datetime.now(timezone.utc)
    with SessionLocal.begin() as s:
        rows = s.scalars(select(Reporte).where(Reporte.es_demo.is_(True)).order_by(Reporte.id)).all()
        if not rows:
            raise RuntimeError("No hay reportes demo; ejecuta primero scripts/seed_datos.py.")
        barrios = [b for b in dict.fromkeys(r.barrio for r in rows if r.barrio)] or ["Centro"]
        # Expand to 62 only when the current seed contains fewer reports.
        while len(rows) < sum(OBJETIVOS.values()):
            i = len(rows)
            base = rows[i % len(rows)]
            row = Reporte(categoria=base.categoria, urgencia="baja", estado="pendiente",
                          descripcion=f"Reporte demo adicional {i+1}.", lat=base.lat, lon=base.lon,
                          barrio=barrios[i % len(barrios)], prioridad=1, confirmaciones=0,
                          es_demo=True, creado_en=ahora)
            s.add(row); s.flush(); rows.append(row)
        # Stable id order makes each run idempotently assign the target distribution.
        plan = [nivel for nivel, cantidad in OBJETIVOS.items() for _ in range(cantidad)]
        for i, (row, nivel) in enumerate(zip(rows, plan)):
            row.barrio = barrios[i % len(barrios)]
            row.estado = ESTADOS[nivel][i % len(ESTADOS[nivel])]
            row.resuelto_en = ahora - timedelta(days=max(1, i % 20)) if row.estado == "resuelto" else None
            _ajuste_para_nivel(row, nivel, ahora)
        # Any demo extras remain calibrated into a band using their current features.
        for row in rows[len(plan):]:
            result = calcular_riesgo(row, ahora)
            row.riesgo_puntaje, row.riesgo_nivel = result["puntaje"], result["nivel"]
            row.riesgo_desglose = json.dumps({**result["desglose"], "explicacion": result["explicacion"]}, ensure_ascii=False)
    with SessionLocal() as s:
        counts = dict(s.execute(select(Reporte.riesgo_nivel, func.count()).where(Reporte.es_demo.is_(True)).group_by(Reporte.riesgo_nivel)).all())
    print("Conteo por nivel:", {nivel: counts.get(nivel, 0) for nivel in OBJETIVOS})


if __name__ == "__main__":
    ejecutar()
