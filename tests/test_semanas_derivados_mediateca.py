"""backend/tests/test_semanas_derivados_mediateca.py — los derivados del informe que se rehacen al
cambiar una foto de la semana (2026-10-20): los de nombre por fecha del original y los de antes, con
código (api/semanas_sr.py · derivados_de_foto; docs/plataforma/mediateca-central.md §6.3)."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.api.semanas_sr import DERIVADO_MEDIATECA, MINIATURA, derivados_de_foto  # noqa: E402

CARPETA = ["20260824_155127.jpg", "20260824_155127_g.jpg", "20260824_155127_h.jpg", "20260824_155127_2.jpg",
           "A-05_F-158.jpg", "A-05_F-158_g.jpg", "A-07_F-158_h.jpg", "A-05_F-1580.jpg", "portada.jpg"]
FOTO = {"id": "F-158", "actividad": "A-05", "origen": "2026/20260824_155127.jpg"}


def test_los_de_nombre_por_fecha_y_los_de_antes():
    assert sorted(derivados_de_foto(CARPETA, FOTO)) == [
        "20260824_155127.jpg", "20260824_155127_g.jpg", "20260824_155127_h.jpg",
        "A-05_F-158.jpg", "A-05_F-158_g.jpg", "A-07_F-158_h.jpg"]


def test_no_toca_otra_foto_ni_la_portada():
    otros = derivados_de_foto(CARPETA, FOTO)
    assert "20260824_155127_2.jpg" not in otros  # otro original del mismo segundo
    assert "A-05_F-1580.jpg" not in otros and "portada.jpg" not in otros


def test_sin_origen_solo_por_codigo():
    assert sorted(derivados_de_foto(CARPETA, {"id": "F-158", "origen": ""})) == [
        "A-05_F-158.jpg", "A-05_F-158_g.jpg", "A-07_F-158_h.jpg"]


def test_miniatura_y_vista_salen_de_la_cache_de_la_mediateca():
    assert DERIVADO_MEDIATECA == {MINIATURA: "miniatura", "vistas": "vista"}
