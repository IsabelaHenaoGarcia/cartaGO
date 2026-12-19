"""Importa únicamente las cinco capas autorizadas de BioMap a SOMBRA AI."""

from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path

from PIL import Image

CAPAS = ("lst", "ndvi", "arbolado", "construido", "distancia_verde")
RAIZ_BACKEND = Path(__file__).resolve().parents[1]
RAIZ_PROYECTO = RAIZ_BACKEND.parent
ORIGEN_POR_DEFECTO = RAIZ_PROYECTO / "referencias" / "biomap-cartago-main"
DESTINO_POR_DEFECTO = RAIZ_BACKEND / "data" / "biomap"

ATRIBUCIONES = """## Fuente y atribuciones

Capas derivadas de **BioMap Cartago**, proyecto abierto de la I.E. Sor María Juliana (Mosquera Cadavid, Mejia Ortiz y Cardenas Orozco, 2026): https://github.com/alguarito/biomap-cartago.

- `lst`: Landsat 8-9 Collection 2 Level-2, cortesía del U.S. Geological Survey. Es temperatura superficial satelital matinal, no temperatura del aire ni medición de campo.
- `ndvi`: contiene datos modificados de Copernicus Sentinel.
- `arbolado` y `construido`: © ESA WorldCover project 2021, CC BY 4.0.
- `distancia_verde`: © colaboradores de OpenStreetMap, ODbL.

Los datos conservan las licencias de sus fuentes. Resolución de la rejilla: aproximadamente 28 m. La aplicación atribuye BioMap y las fuentes originales al presentar capas o métricas derivadas.
"""


def _validar_metadata(nombre: str, path_json: Path) -> dict:
    metadata = json.loads(path_json.read_text(encoding="utf-8"))
    rejilla = metadata.get("rejilla")
    if not isinstance(rejilla, dict):
        raise ValueError(f"{path_json} no contiene rejilla")
    esperado = {"oeste": -75.985, "este": -75.855, "sur": 4.688, "norte": 4.795, "res": 0.00025, "ancho": 520, "alto": 428, "crs": "EPSG:4326"}
    for key, value in esperado.items():
        actual = rejilla.get(key)
        if isinstance(value, float):
            valido = isinstance(actual, (int, float)) and math.isclose(float(actual), value, rel_tol=0, abs_tol=1e-9)
        else:
            valido = actual == value
        if not valido:
            raise ValueError(f"Rejilla no compatible en {nombre}: {key}={actual!r}")
    for key in ("escala", "desplazamiento"):
        valor = metadata.get(key)
        if not isinstance(valor, (int, float)) or not math.isfinite(float(valor)):
            raise ValueError(f"{nombre}: {key} debe ser finito")
    stats = metadata.get("estadisticas") or {}
    candidates = [stats.get("cabecera_urbana"), stats.get("cabecera"), stats.get("extension")]
    if not any(isinstance(s, dict) and isinstance(s.get("p10"), (int, float)) and isinstance(s.get("p90"), (int, float)) and s["p90"] > s["p10"] for s in candidates):
        raise ValueError(f"{nombre}: no hay percentiles p10/p90 válidos")
    return metadata


def importar(origen: Path | str = ORIGEN_POR_DEFECTO, destino: Path | str = DESTINO_POR_DEFECTO) -> list[Path]:
    """Valida primero todas las entradas y luego copia de forma repetible."""
    origen = Path(origen).expanduser().resolve()
    destino = Path(destino).expanduser().resolve()
    capas_dir = origen / "datos" / "capas"
    validados: list[tuple[str, Path, Path]] = []
    for nombre in CAPAS:
        png, js = capas_dir / f"{nombre}.png", capas_dir / f"{nombre}.json"
        if not png.is_file() or not js.is_file():
            raise FileNotFoundError(f"Falta la pareja PNG/JSON permitida de {nombre} en {capas_dir}")
        metadata = _validar_metadata(nombre, js)
        with Image.open(png) as image:
            esperado = (metadata["rejilla"]["ancho"], metadata["rejilla"]["alto"])
            if image.size != esperado:
                raise ValueError(f"Dimensiones incorrectas en {png}: {image.size}; esperado {esperado}")
            if image.mode not in ("RGB", "RGBA", "P"):
                raise ValueError(f"Formato PNG RGB no compatible en {png}: {image.mode}")
        validados.append((nombre, png, js))
    destino.mkdir(parents=True, exist_ok=True)
    copiados: list[Path] = []
    for _, png, js in validados:
        for fuente in (png, js):
            salida = destino / fuente.name
            shutil.copy2(fuente, salida)
            copiados.append(salida)
    readme = destino / "LEEME_BIOMAP.md"
    readme.write_text("# Capas BioMap instaladas en SOMBRA AI\n\nImportadas de forma selectiva desde `datos/capas/`. Solo se distribuyen lst, ndvi, arbolado, construido y distancia_verde.\n\n" + ATRIBUCIONES, encoding="utf-8")
    copiados.append(readme)
    return copiados


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origen", nargs="?", type=Path, default=ORIGEN_POR_DEFECTO, help=f"carpeta raíz BioMap (default: {ORIGEN_POR_DEFECTO})")
    parser.add_argument("--destino", type=Path, default=DESTINO_POR_DEFECTO)
    args = parser.parse_args()
    paths = importar(args.origen, args.destino)
    print(f"Importadas {len(CAPAS)} capas (10 archivos PNG/JSON) y atribuciones en {args.destino.resolve()}")


if __name__ == "__main__":
    main()
