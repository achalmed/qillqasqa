"""tests/test_convocatorias_sr.py — cuándo un oficio parece convocar a una semana de representación
(servicios/semanas_sr.py::puntaje_convocatoria, 2026-10-22). Sin base de datos."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import semanas_sr as sr  # noqa: E402

INICIO, FIN = "2026-10-12", "2026-10-16"


def test_el_codigo_de_la_semana_lo_da_por_seguro():
    assert sr.puntaje_convocatoria("Convocatoria a la SR-03 en Huamanga", "2026-10-01", INICIO, FIN, "SR-03") >= sr.CONVOCATORIA_SEGURA


def test_convoca_en_las_semanas_previas_se_propone():
    p = sr.puntaje_convocatoria("Invitación a reunión de trabajo en Huanta", "2026-10-05", INICIO, FIN, "SR-03")
    assert sr.CONVOCATORIA_PROPONER <= p


def test_fuera_de_fecha_o_sin_convocar_no():
    assert sr.puntaje_convocatoria("Invitación a reunión de trabajo", "2026-07-01", INICIO, FIN, "SR-03") == 0
    assert sr.puntaje_convocatoria("Solicito información presupuestal", "2026-10-13", INICIO, FIN, "SR-03") < sr.CONVOCATORIA_PROPONER


def test_tildes_y_tema_suman():
    con = sr.puntaje_convocatoria("Convocatoria: educación superior", "2026-10-10", INICIO, FIN, "SR-03", "Educación superior")
    sin = sr.puntaje_convocatoria("Convocatoria", "2026-10-10", INICIO, FIN, "SR-03", "Educación superior")
    assert con > sin
