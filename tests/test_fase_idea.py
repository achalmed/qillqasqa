# -*- coding: utf-8 -*-
"""La fase «Idea y encargo» pide la búsqueda de duplicados (propuesta del Taller §9.2.A)."""
from qillqasqa.servicios.proyectos_plantillas import FASES_PL


def _fase(clave):
    return next(f for f in FASES_PL if f["clave"] == clave)


def test_la_fase_idea_pide_la_busqueda_de_duplicados():
    textos = [r[0] for r in _fase("idea")["requisitos"]]
    assert "Búsqueda de duplicados registrada en la bitácora" in textos


def test_el_requisito_cita_el_articulo_107():
    # No es un trámite de la entidad: el art. 107 manda rechazar de plano lo que copia otros proyectos.
    r = next(r for r in _fase("idea")["requisitos"] if r[0].startswith("Búsqueda de duplicados"))
    assert "art. 107" in r[1]
    assert r[2] == "despacho"


def test_la_fase_idea_conserva_los_suyos():
    textos = [r[0] for r in _fase("idea")["requisitos"]]
    assert "Problema público delimitado en una frase" in textos
    assert "Responsable y equipo asignados" in textos
    assert len(textos) == 3
