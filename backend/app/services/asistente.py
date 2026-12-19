"""Fallback local para extraer intención básica de una frase de MOVE."""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from app.services.gemini_ai import IntencionMover


def _normalizar(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if unicodedata.category(c) != "Mn")


def interpretar_respaldo(texto: str) -> dict[str, Any]:
    limpio = " ".join((texto or "").split())
    n = _normalizar(limpio)
    modo = "moto" if re.search(r"\bmoto\b", n) else "carro" if re.search(r"\bcarro\b|\bauto\b", n) else "peaton"
    perfiles: list[str] = []
    if re.search(r"\bmama\b|\babuela\b|\badulto mayor\b", n): perfiles.append("adulto_mayor")
    if re.search(r"\bninos?\b|\bhijos?\b", n): perfiles.append("ninos")
    if re.search(r"\bcalor\b|\bsol\b", n): perfiles.append("calor")
    if re.search(r"\brapido\b|\bprisa\b", n): perfiles.append("prisa")
    if re.search(r"\bnoche\b|\boscuro\b|\boscuras\b", n): perfiles.append("noche")
    destino = limpio
    patterns = [r"\bquiero llegar\b", r"\bnecesito llegar\b", r"\bll[eé]vame\b", r"\bvoy\b", r"\bquiero caminar\b", r"\bhasta\b", r"\bal\b", r"\ba\b"]
    for pattern in patterns: destino = re.sub(pattern, " ", destino, flags=re.I)
    filler = r"\b(con mi mam[aá]|con mi abuela|con niños?|hace (?:mucho )?(?:sol|calor)|(?:mucho )?sol|sin pasar por calles oscuras|por calles oscuras|de noche|r[aá]pido|en moto|en carro|caminando|caminar)\b"
    destino = re.sub(filler, " ", destino, flags=re.I)
    destino = re.sub(r"\s+", " ", destino).strip(" ,.;")
    if destino: destino = destino[0].upper() + destino[1:]
    understood = f"Ruta a {destino}" if destino else "Dime a dónde quieres ir"
    payload = {"destino_texto": destino, "origen_texto": None, "modo": modo, "perfil": perfiles,
               "hora_sugerida": "20:00" if "noche" in perfiles else None, "entendido": understood[:120]}
    return IntencionMover.model_validate(payload).model_dump()
