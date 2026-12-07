# -*- coding: utf-8 -*-
"""El texto cita y el expediente respalda: que no se separen (propuesta del Taller §9.2.A)."""
from qillqasqa.servicios import citas_sueltas as cs


def test_reconoce_las_formas_en_que_se_escribe_una_ley():
    for texto in ("Ley N.° 30512", "Ley Nº 30512", "ley 30512", "LEY 30512", "Ley N° 30512"):
        assert cs.citas_del_texto(texto) == ["ley 30512"], texto


def test_reconoce_proyectos_decretos_y_expedientes():
    t = "El PL 00838-2026-2031-CD, el PL 03215/2022-CR, el D.S. 010-2017-MINEDU y el Exp. 00018-2023-PI/TC."
    assert cs.citas_del_texto(t) == ["pl 00838", "pl 03215", "ds 010-2017", "exp 00018-2023"]


def test_un_ano_suelto_no_es_una_ley():
    # «la ley 2024» es un año mal escrito; una ley peruana viva tiene cinco cifras.
    assert cs.citas_del_texto("la ley 2024 y la ley 30512") == ["ley 30512"]


def test_no_repite_ni_pierde_el_orden():
    assert cs.citas_del_texto("Ley 30220, Ley 30512 y otra vez la Ley 30220") == ["ley 30220", "ley 30512"]


def test_una_referencia_en_apa_respalda_su_norma():
    assert cs.respaldo_de("Ley 30512. (s. f.). Diario Oficial El Peruano.") == ["ley 30512"]


def test_solo_falta_lo_que_ninguna_fuente_respalda():
    texto = "Modifica la Ley 30512 y se compara con la Ley 30220."
    assert cs.sin_respaldo(texto, ["Ley 30512. (s. f.). Diario Oficial El Peruano."]) == ["ley 30220"]
    assert cs.sin_respaldo(texto, ["Ley 30512...", "Ley 30220..."]) == []


def test_sin_fuentes_falta_todo_y_se_dice_en_palabras():
    citas = cs.sin_respaldo("La Ley 30512 y el PL 00838-2026-2031-CD.", [])
    assert citas == ["ley 30512", "pl 00838"]
    assert cs.en_palabras(citas) == "Ley 30512, PL 00838"


def test_un_texto_sin_citas_no_avisa_nada():
    assert cs.sin_respaldo("El estudiante tiene derecho a un trato digno.", []) == []


def test_lo_que_se_muestra_va_una_cita_por_linea():
    assert cs.legibles(["ley 30512", "pl 00838", "ds 010-2017"]) == ["Ley 30512", "PL 00838", "D.S. 010-2017"]
