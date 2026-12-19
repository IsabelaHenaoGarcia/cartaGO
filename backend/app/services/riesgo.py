"""Puntaje de riesgo ciudadano, determinista y auditable."""
from __future__ import annotations

from datetime import datetime, timezone
from app import config


def calcular_riesgo(reporte, ahora: datetime) -> dict:
    """Devuelve puntaje [0,100], nivel, explicación y desglose.

    `reporte` puede ser ORM o mapping. `ahora` se inyecta para facilitar
    reproducción y pruebas; no se realizan llamadas externas.
    """
    def get(nombre, default=None):
        return reporte.get(nombre, default) if isinstance(reporte, dict) else getattr(reporte, nombre, default)

    pesos = config.VISION_RISK_WEIGHTS
    categoria = str(get("categoria", "otro") or "otro").lower()
    urgencia = str(get("urgencia", "baja") or "baja").lower()
    base_categoria = int(pesos["categoria"].get(categoria, pesos["categoria"]["otro"]))
    base_urgencia = int(pesos["urgencia"].get(urgencia, pesos["urgencia"]["baja"]))
    confirmaciones = max(0, int(get("confirmaciones", 0) or 0))
    confirmacion = min(confirmaciones, pesos["confirmaciones_max"]) * pesos["confirmacion"]
    creado = get("creado_en") or ahora
    if creado.tzinfo is None and ahora.tzinfo is not None:
        creado = creado.replace(tzinfo=timezone.utc)
    if ahora.tzinfo is None and creado.tzinfo is not None:
        ahora = ahora.replace(tzinfo=timezone.utc)
    antiguedad_dias = max(0, (ahora - creado).total_seconds() / 86400)
    antiguedad = min(pesos["antiguedad_max"], int(antiguedad_dias * pesos["antiguedad_dia"]))
    hora = ahora.hour
    nocturno = hora >= 18 or hora < 6
    noche = pesos["alumbrado_nocturno"] if categoria == "alumbrado" and nocturno else 0
    puntaje = max(0, min(100, base_categoria + base_urgencia + confirmacion + antiguedad + noche))
    nivel = next(nombre for limite, nombre in pesos["niveles"] if puntaje < limite)
    contribuciones = [
        (f"Tipo de problema: {categoria}", base_categoria),
        (f"Urgencia {urgencia} según la foto", base_urgencia),
    ]
    if confirmacion:
        contribuciones.append((f"{confirmaciones} personas lo confirmaron", confirmacion))
    if antiguedad:
        dias = int(antiguedad_dias)
        contribuciones.append((f"Lleva {dias} días sin arreglo", antiguedad))
    if noche:
        contribuciones.append(("Hora nocturna", noche))
    total_contribuciones = sum(peso for _, peso in contribuciones)
    factores = [
        {"etiqueta": etiqueta, "peso": peso,
         "porcentaje": round(peso / total_contribuciones * 100) if total_contribuciones else 0}
        for etiqueta, peso in contribuciones if peso > 0
    ]
    partes = [f"{categoria}: {base_categoria} puntos", f"urgencia {urgencia}: {base_urgencia}"]
    if confirmacion:
        partes.append(f"confirmaciones: +{confirmacion}")
    if antiguedad:
        partes.append(f"sin resolver: +{antiguedad}")
    if noche:
        partes.append(f"alumbrado nocturno: +{noche}")
    return {"puntaje": puntaje, "nivel": nivel, "explicacion": "; ".join(partes)[:240],
            "factores": factores,
            "desglose": {"categoria": base_categoria, "urgencia": base_urgencia,
                         "confirmaciones": confirmacion, "antiguedad": antiguedad,
                         "alumbrado_nocturno": noche}}
