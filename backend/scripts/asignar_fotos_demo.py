"""Asigna de forma reversible las fotos locales de demostración antes/después."""
from __future__ import annotations

import argparse
import json
import shutil
import uuid
from pathlib import Path

from app import config
from app.db import SessionLocal
from app.models import Reporte
from sqlalchemy import select

BASE = Path(__file__).resolve().parents[1]
FUENTES = (BASE / "demo_fotos" / "antes.jpg", BASE / "demo_fotos" / "despues.jpg")
MANIFIESTO = config.DATA_DIR / "demo_fotos_manifest.json"


def limpiar() -> int:
    if not MANIFIESTO.exists():
        print("No hay una asignación de fotos demo para limpiar.")
        return 0
    data = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    with SessionLocal.begin() as session:
        reporte = session.get(Reporte, data["reporte_id"])
        if reporte and reporte.foto_antes == data["foto_antes"] and reporte.foto_despues == data["foto_despues"]:
            reporte.foto_antes = data["anterior_foto_antes"]
            reporte.foto_despues = data["anterior_foto_despues"]
            reporte.verificacion_gemini = data["anterior_verificacion_gemini"]
            reporte.verificacion_motivo = data["anterior_verificacion_motivo"]
            reporte.verificacion_fuente = data["anterior_verificacion_fuente"]
        else:
            print("El reporte ya no coincide con la asignación guardada; conservo sus cambios y archivos.")
            return 1
    uploads = Path(config.UPLOADS_DIR).resolve()
    for key in ("foto_antes", "foto_despues"):
        name = Path(data[key]).name
        if name.startswith(f"p3_demo_{data['reporte_id']}_"):
            (uploads / name).unlink(missing_ok=True)
    MANIFIESTO.unlink(missing_ok=True)
    print("Fotos de demostración retiradas y valores previos restaurados.")
    return 0


def asignar() -> int:
    missing = [path for path in FUENTES if not path.is_file()]
    if missing:
        print("Faltan las fotos demo; no se modificó ningún reporte: " + ", ".join(str(p) for p in missing))
        return 0
    if MANIFIESTO.exists():
        print("Las fotos demo ya están asignadas. Usa --limpiar antes de volver a asignarlas.")
        return 0
    with SessionLocal.begin() as session:
        reporte = session.scalar(select(Reporte).where(
            Reporte.es_demo.is_(True), Reporte.estado == "resuelto",
            Reporte.categoria.in_(("bache", "alumbrado")),
            Reporte.foto_antes.is_(None), Reporte.foto_despues.is_(None),
        ).order_by(Reporte.id))
        if not reporte:
            print("No hay un reporte demo resuelto de bache/alumbrado sin fotos; no se modificó la base.")
            return 0
        uploads = Path(config.UPLOADS_DIR).resolve()
        uploads.mkdir(parents=True, exist_ok=True)
        token = uuid.uuid4().hex
        names = [f"p3_demo_{reporte.id}_{token}_{suffix}.jpg" for suffix in ("antes", "despues")]
        destinations = [(uploads / name).resolve() for name in names]
        if any(path.parent != uploads for path in destinations):
            raise ValueError("Ruta de destino inválida.")
        for source, destination in zip(FUENTES, destinations):
            temporary = destination.with_suffix(".tmp")
            shutil.copyfile(source, temporary)
            temporary.replace(destination)
        old = {
            "anterior_foto_antes": reporte.foto_antes,
            "anterior_foto_despues": reporte.foto_despues,
            "anterior_verificacion_gemini": reporte.verificacion_gemini,
            "anterior_verificacion_motivo": reporte.verificacion_motivo,
            "anterior_verificacion_fuente": reporte.verificacion_fuente,
        }
        reporte.foto_antes, reporte.foto_despues = names
        reporte.verificacion_gemini = True
        reporte.verificacion_motivo = "Demostración: evidencia antes/después asignada manualmente; no es una verificación de Gemini."
        reporte.verificacion_fuente = "demo_manual"
        manifest = {"reporte_id": reporte.id, "foto_antes": names[0], "foto_despues": names[1], **old}
    MANIFIESTO.parent.mkdir(parents=True, exist_ok=True)
    MANIFIESTO.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Fotos de demostración asignadas al reporte #{manifest['reporte_id']}.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limpiar", action="store_true", help="Retira solo la asignación creada por este script.")
    args = parser.parse_args()
    raise SystemExit(limpiar() if args.limpiar else asignar())
