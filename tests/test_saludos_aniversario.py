"""Mociones de saludo programadas por aniversario de distrito (2026-10-27): el texto y la clave (puros)."""
from datetime import date

from qillqasqa.servicios import mociones, territorio
from qillqasqa.servicios import saludos_aniversario as saludos


def _aniversario(**extra) -> dict:
    d = {"departamento": "Ayacucho", "provincia": "Huamanga", "distrito": "Acocro", "norma": "Ley N.° 15232",
         "creacion": "23 de noviembre de 1964", "anio": 1964, "mes": 11, "dia": 23,
         "fecha_aniversario": "2026-11-23", "anios": 62}
    return {**d, **extra}


def test_contenido_de_un_distrito_con_ley():
    campos, cuerpo = saludos.contenido(_aniversario())
    assert campos["tipo_mocion"] == "Mociones de saludo"
    assert mociones.tipo_mocion(campos["tipo_mocion"])["titulo"] == "Moción de saludo"
    assert campos["asunto"].startswith("Saludo del distrito de Acocro, provincia de Huamanga")
    assert "62.° aniversario de su creación política" in campos["asunto"]
    textos = [p["content"][0]["text"] for p in cuerpo["content"]]
    assert textos[0] == ("Que, el distrito de Acocro, de la provincia de Huamanga, departamento de Ayacucho, fue creado "
                         "mediante Ley N.° 15232, del 23 de noviembre de 1964;")
    assert all(t.startswith("Que, ") and t.endswith(";") for t in textos)
    acuerdos = mociones.acuerdos(campos["acuerdo"])
    assert len(acuerdos) == 3 and acuerdos[0].startswith("EXPRESAR SALUDOS por el 62.° Aniversario de Creación Política")
    assert "23 de noviembre de 2026" in acuerdos[0] and acuerdos[1].startswith("RECONOCER")
    assert acuerdos[2] == "TRANSCRIBIR la presente moción de saludo a la Municipalidad Distrital de Acocro."
    assert textos[-1].endswith("es justo que la Cámara de Diputados se sume al reconocimiento de su aniversario;")


def test_capital_fundacion_y_sin_anios():
    campos, cuerpo = saludos.contenido(_aniversario(
        distrito="Ayacucho (capital)", norma="Sin ley republicana – Época de la Independencia",
        creacion="25 de abril (aniversario de la fundación española de la ciudad, 1540)", anios=None,
        fecha_aniversario="2027-04-25"))
    assert "(capital)" not in campos["asunto"] and "aniversario de su fundación" in campos["asunto"]
    # Sin ley republicana no se cita la norma: el primer considerando ya es el del aniversario.
    assert len(cuerpo["content"]) == 2 and "Aniversario de Fundación" in campos["acuerdo"]
    assert "Municipalidad Provincial de Huamanga" in campos["acuerdo"]


def test_una_por_distrito_y_anio():
    assert saludos.clave(_aniversario()) == "2026|Huamanga|Acocro"
    assert saludos.clave(_aniversario(fecha_aniversario="2027-11-23")) != saludos.clave(_aniversario())


def test_el_catalogo_alcanza():
    # Todo aniversario con fecha del catálogo produce una moción legible.
    for d in territorio.aniversarios(territorio.distritos(), date(2026, 1, 1), 366):
        campos, cuerpo = saludos.contenido(d)
        assert campos["asunto"] and cuerpo["content"] and len(mociones.acuerdos(campos["acuerdo"])) == 3


def test_una_moción_para_varios_distritos_del_mismo_dia():
    sivia = _aniversario(distrito="Sivia", provincia="Huanta", norma="Decreto Ley N.° 25845",
                         creacion="6 de noviembre de 1992", fecha_aniversario="2026-11-06", anios=34)
    santa = _aniversario(distrito="Santa Rosa", provincia="La Mar", norma="Decreto Ley N.° 25845",
                         creacion="6 de noviembre de 1992", fecha_aniversario="2026-11-06", anios=34)
    campos, cuerpo = saludos.contenido_de([sivia, santa])
    assert campos["asunto"].startswith("Saludo de los distritos de Sivia (provincia de Huanta) y Santa Rosa")
    textos = [p["content"][0]["text"] for p in cuerpo["content"]]
    assert len(textos) == 4 and textos[0].startswith("Que, el distrito de Sivia, de la provincia de Huanta, creado")
    acuerdos = mociones.acuerdos(campos["acuerdo"])
    assert "que se conmemora el 6 de noviembre de 2026" in acuerdos[0]
    assert acuerdos[2] == ("TRANSCRIBIR la presente moción de saludo a la Municipalidad Distrital de Sivia y la "
                           "Municipalidad Distrital de Santa Rosa.")


def test_lo_automatico_viene_apagado():
    assert saludos.DEFECTO["activo"] is False
