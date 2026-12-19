from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from shapely.geometry import LineString

from app.services import biomap
from scripts.importar_biomap import CAPAS, importar

PROJECT = Path(__file__).resolve().parents[2]
BACKEND = Path(__file__).resolve().parents[1]
BIO_SOURCE = Path(r"C:\Users\ASUS\Downloads\biomap-cartago-main\biomap-cartago-main")


@pytest.fixture(autouse=True)
def reset_service(monkeypatch):
    biomap._capas.clear()
    biomap._errores.clear()
    biomap._cargadas = False
    monkeypatch.setattr(biomap, "DATA_DIR", BACKEND / "data")
    yield
    biomap._capas.clear()
    biomap._errores.clear()
    biomap._cargadas = False


def test_importer_only_copies_allowed_layer_pairs_and_is_idempotent(tmp_path):
    source = BIO_SOURCE
    if not (source / "datos" / "capas").is_dir():
        pytest.skip("No está disponible la carpeta fuente BioMap en esta máquina")
    destination = tmp_path / "biomap"
    first = importar(source, destination)
    snapshot = {p.name: p.read_bytes() for p in first}
    second = importar(source, destination)
    assert {p.name: p.read_bytes() for p in second} == snapshot
    assert {p.name for p in destination.glob("*.png")} == {f"{c}.png" for c in CAPAS}
    assert {p.name for p in destination.glob("*.json")} == {f"{c}.json" for c in CAPAS}
    assert "temperatura superficial" in (destination / "LEEME_BIOMAP.md").read_text(encoding="utf-8").lower()


def test_imported_metadata_dimensions_and_known_cell_decode_against_png():
    biomap.cargar_capas()
    assert set(biomap.listar_capas()) == set(CAPAS)
    for capa in CAPAS:
        meta = biomap.metadata(capa)
        assert meta["rejilla"]["ancho"] == 520
        assert meta["rejilla"]["alto"] == 428
        assert biomap.limites(capa) == [[4.688, -75.985], [4.795, -75.855]]
        with Image.open(BACKEND / "data" / "biomap" / f"{capa}.png") as image:
            rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
        coded = int(rgb[200, 250, 0]) * 256 + int(rgb[200, 250, 1])
        value = biomap.valor_en(capa, 4.795 - (200 + 0.5) * 0.00025, -75.985 + (250 + 0.5) * 0.00025)
        if coded == 0:
            assert value is None
        else:
            expected = (coded - 1) * float(meta["escala"]) + float(meta["desplazamiento"])
            assert value == pytest.approx(expected, abs=0.01)
        assert biomap.normalizar(capa, None) is None
        assert biomap.normalizar(capa, -1e9) == 0
        assert biomap.normalizar(capa, 1e9) == 1


def test_outside_and_no_data_are_not_invented():
    assert biomap.valor_en("lst", 0.0, 0.0) is None
    assert biomap.normalizar("lst", None) is None
    # A real no-data island is searched from the PNG and queried at its center.
    with Image.open(BACKEND / "data" / "biomap" / "lst.png") as image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    nodata = np.argwhere((rgb[..., 0] == 0) & (rgb[..., 1] == 0))
    assert len(nodata) > 0
    row, col = nodata[0]
    lat = 4.795 - (int(row) + 0.5) * 0.00025
    lon = -75.985 + (int(col) + 0.5) * 0.00025
    assert biomap.valor_en("lst", lat, lon) is None


def test_bilinear_normalization_sampling_and_transparent_coloring():
    biomap.cargar_capas()
    lat, lon = 4.7464, -75.9117
    raw = biomap.valor_en("lst", lat, lon)
    assert raw is not None
    normalized = biomap.normalizar("lst", raw)
    assert normalized is not None and 0 <= normalized <= 1
    samples = biomap.muestrear_linea("lst", LineString([(lon, lat), (lon + 0.001, lat)]), 25)
    assert len(samples) > 1
    assert any(v is not None for v in samples)
    colored = Image.open(__import__("io").BytesIO(biomap.colorear_png("lst"))).convert("RGBA")
    assert colored.size == (520, 428)
    with Image.open(BACKEND / "data" / "biomap" / "lst.png") as raw_png:
        raw_pixels = np.asarray(raw_png.convert("RGB"))
    transparent = np.asarray(colored)[(raw_pixels[..., 0] == 0) & (raw_pixels[..., 1] == 0)]
    assert len(transparent) and np.all(transparent[:, 3] == 0)


def test_only_approved_layer_ids_are_exposed():
    with pytest.raises(ValueError):
        biomap.metadata("hand")

