# -*- coding: utf-8 -*-
"""El camino mira hacia atrás (propuesta del Taller §9.2.A, PL-2026-010)."""
from qillqasqa.servicios import proyectos as reglas


def _f(clave, nombre, estado, reqs=0, hechos=0, ambito="interna"):
    return {"clave": clave, "nombre": nombre, "ambito": ambito, "estado": estado,
            "requisitos": [{"texto": f"r{i}", "hecho": i < hechos} for i in range(reqs)]}


def test_el_caso_del_pl_2026_010():
    # Redacción en curso con las dos anteriores en cero y una sola fuente: los dos avisos.
    fases = [_f("idea", "Idea y encargo", "pendiente", 2), _f("investigacion", "Investigación y evidencia", "pendiente", 3),
             _f("redaccion", "Redacción", "en_curso", 7)]
    a = reglas.avisos_del_camino(fases, fuentes=1)
    assert len(a) == 2
    assert "«Redacción» ya empezó" in a[0] and "«Idea y encargo» (0 de 2)" in a[0]
    assert "una sola fuente" in a[1]


def test_un_camino_en_orden_no_avisa_nada():
    fases = [_f("idea", "Idea y encargo", "hecha", 2, 2), _f("investigacion", "Investigación y evidencia", "hecha", 3, 3),
             _f("redaccion", "Redacción", "en_curso", 7)]
    assert reglas.avisos_del_camino(fases, fuentes=12) == []


def test_una_fase_omitida_no_estorba():
    fases = [_f("idea", "Idea y encargo", "omitida", 2), _f("redaccion", "Redacción", "en_curso", 7)]
    assert reglas.avisos_del_camino(fases, fuentes=5) == []


def test_avisa_de_una_sola_fase_la_primera_que_se_adelanto():
    fases = [_f("idea", "Idea y encargo", "pendiente", 2), _f("investigacion", "Investigación y evidencia", "en_curso", 3),
             _f("redaccion", "Redacción", "en_curso", 7)]
    assert len(reglas.avisos_del_camino(fases, fuentes=9)) == 1


def test_las_fases_del_congreso_no_cuentan_para_el_orden_interno():
    fases = [_f("idea", "Idea y encargo", "pendiente", 2),
             _f("decreto", "Decreto de envío", "en_curso", 1, ambito="congreso")]
    assert reglas.avisos_del_camino(fases, fuentes=9) == []


def test_sin_fuentes_y_sin_empezar_la_investigacion_no_se_dice_nada():
    fases = [_f("idea", "Idea y encargo", "en_curso", 2)]
    assert reglas.avisos_del_camino(fases, fuentes=0) == []
