"""tests/test_actividad_registrada.py — una actividad nueva de la Semana se cuenta («sr.actividad_registrada»,
pendiente 7 de la auditoría de integraciones, 2026-11-12): a mano o traída de la Agenda. Pura; datos inventados."""
from types import SimpleNamespace

from qillqasqa.servicios.semana_agenda import hecho_actividad


def test_el_hecho_lleva_la_semana_la_actividad_y_de_donde_vino():
    semana = SimpleNamespace(id=4, codigo="SR-04")
    nombre, entidad, datos, clave = hecho_actividad(semana, "A-03", {"titulo": "Reunión con la UGEL", "fecha": "2026-11-05",
                                                                       "localidad": "Huanta"}, "agenda")
    assert (nombre, entidad, clave) == ("sr.actividad_registrada", "sr:4", "sr:4:actividad:A-03:registrada")
    assert datos == {"semana": "SR-04", "codigo": "A-03", "titulo": "Reunión con la UGEL", "fecha": "2026-11-05",
                     "distrito": "Huanta", "origen": "agenda"}
    assert hecho_actividad(SimpleNamespace(id=5, codigo=""), "A-01", {"distrito": "Ayna"}, "a mano")[2]["semana"] == "5"
