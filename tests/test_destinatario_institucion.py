"""El bloque del destinatario no repite la institución que el cargo ya nombra (2026-10-26)."""
from qillqasqa.latex.generador import _cargo_nombra, _maestro_oficio, _maestro_solicitud, cargo_con_entidad

CUERPO = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Texto."}]}]}


def _campos(cargo, inst):
    return {"destinatario_tratamiento": "Señor:", "destinatario_nombre": "Nombre Apellido",
            "destinatario_cargo": cargo, "destinatario_institucion": inst, "asunto": "Pedido"}


def test_el_cargo_que_nombra_la_entidad_la_omite():
    assert _cargo_nombra("Ministro de Economía y Finanzas", "Ministerio de Economía y Finanzas")
    tex = _maestro_oficio(_campos("Ministro de Economía y Finanzas", "Ministerio de Economía y Finanzas"), CUERPO)
    assert "setdestinatarioinstitucion" not in tex
    assert "Ministro del Ministerio de Economía y Finanzas" in tex
    assert tex.count("Economía y Finanzas") == 1


def test_el_cargo_generico_se_une_a_la_entidad():
    tex = _maestro_oficio(_campos("Director", "UGEL Huamanga"), CUERPO)
    assert "Director de la UGEL Huamanga" in tex and "setdestinatarioinstitucion" not in tex


def test_la_solicitud_tampoco_la_repite():
    tex = _maestro_solicitud(_campos("Ministro de Economía y Finanzas", "Ministerio de Economía y Finanzas"), CUERPO)
    assert tex.count("Economía y Finanzas") == 1 and "Ministro del Ministerio de Economía y Finanzas" in tex


def test_la_entidad_va_siempre_completa():
    assert cargo_con_entidad("Ministro de Economia y Finanzas", "Ministerio de Economía y Finanzas") == "Ministro del Ministerio de Economía y Finanzas"
    assert cargo_con_entidad("Alcalde de la Municipalidad Distrital de Vilcanchos", "Municipalidad Distrital de Vilcanchos") == "Alcalde de la Municipalidad Distrital de Vilcanchos"
    assert cargo_con_entidad("Gobernador Regional de Ayacucho", "Gobierno Regional de Ayacucho") == "Gobernador del Gobierno Regional de Ayacucho"
    assert cargo_con_entidad("Director", "UGEL Huamanga") == "Director de la UGEL Huamanga"
    assert cargo_con_entidad("Directora Regional", "Dirección Regional de Educación de Ayacucho") == "Directora Regional de la Dirección Regional de Educación de Ayacucho"
