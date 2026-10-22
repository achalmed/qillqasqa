"""backend/tests/test_informe_fotos_por_fecha.py — los derivados del informe de la semana se llaman por
la fecha de su original en la Mediateca, sin códigos (2026-10-20; docs/plataforma/mediateca-central.md §6.3)."""
import sys
from pathlib import Path

from PIL import Image

GENERADOR = Path(__file__).resolve().parents[1] / "marco_documental" / "generadores" / "informe-sr"
sys.path.insert(0, str(GENERADOR))

from lib import fotos  # noqa: E402


def test_nombre_por_el_original():
    assert fotos.nombre_derivado({"id": "F-158", "actividad": "A-05", "origen": "2026/20260824_155127.jpg"}) == "20260824_155127"
    assert fotos.nombre_derivado({"id": "F-136", "origen": "2026/20261008_172339_4.jpg"}) == "20261008_172339_4"


def test_sin_origen_conserva_el_nombre_de_antes():
    assert fotos.nombre_derivado({"id": "F-001", "actividad": "A-01", "origen": ""}) == "A-01_F-001"
    assert fotos.nombre_derivado({"id": "F-002"}) == "SIN_F-002"


def test_preparar_escribe_nombres_por_fecha(tmp_path, monkeypatch):
    banco = tmp_path / "mediateca"
    (banco / "2026").mkdir(parents=True)
    Image.new("RGB", (1200, 1800), "gray").save(banco / "2026" / "20260824_155127.jpg")
    monkeypatch.setattr(fotos.config, "RAIZ_DESPACHO", tmp_path)
    datos = {"_meta": {"banco": str(banco)}, "fotos": [
        {"id": "F-158", "actividad": "A-05", "origen": "2026/20260824_155127.jpg", "estado": "publica",
         "seleccion": True, "recorte": "arriba"}]}
    listas = fotos.preparar(tmp_path / "informe", datos, apaisadas={"F-158"})
    assert listas["F-158"]["archivo"] == "20260824_155127.jpg"
    assert listas["F-158"]["archivo_galeria"] == "20260824_155127_g.jpg"
    assert listas["F-158"]["archivo_apaisado"] == "20260824_155127_h.jpg"
    sel = tmp_path / "informe" / fotos.config.SUB_FOTOS / "seleccion"
    assert sorted(p.name for p in sel.glob("*.jpg")) == ["20260824_155127.jpg", "20260824_155127_g.jpg",
                                                         "20260824_155127_h.jpg"]
