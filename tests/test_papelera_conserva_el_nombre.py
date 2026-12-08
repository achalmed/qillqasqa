"""tests/test_papelera_conserva_el_nombre.py — vaciar la papelera borra todo menos el nombre (2026-12-07).

Lo que CITA a un documento le sobrevive: un evento de la Agenda ligado a uno descartado dibujaba «doc:386», su
identificador interno. Antes `vaciar_viejos` borraba la fila y con ella lo único que podía decir qué era. Sin base.
"""
from types import SimpleNamespace

from qillqasqa.servicios import papelera


def _fila(**kw):
    return SimpleNamespace(**{"documento_id": 386, "etiqueta": "Oficio N°0170-2026-2027-ABC-CD/CRP",
                              "tipo": "oficio", "asunto": "Pedido de información al MEF",
                              "campos": {"destinatario": "MEF"}, "cuerpo": {"parrafos": ["…"]},
                              "datos": {"estado": "enviado", "adjuntos": [1, 2], "serie": "ABC"},
                              "carpeta": "", "restaurado_en": None, **kw})


def test_descartar_deja_el_nombre_y_borra_lo_demás():
    f = _fila()
    papelera.descartar(f)

    assert papelera.solo_el_nombre(f) is True
    assert f.etiqueta == "Oficio N°0170-2026-2027-ABC-CD/CRP"   # lo que alguien tiene que poder leer
    assert f.asunto == "Pedido de información al MEF"
    assert f.campos == {} and f.cuerpo == {} and f.carpeta == ""
    assert f.datos == {"descartada": True}                        # ni estado, ni adjuntos, ni serie


def test_descartarlo_otra_vez_no_lo_toca():
    """`vaciar_viejos` vuelve a verlo cada día, porque su fecha de eliminación no cambia: no debe repetir el trabajo
    ni perder lo que quedó."""
    f = _fila()
    papelera.descartar(f)
    papelera.descartar(f)
    assert f.etiqueta == "Oficio N°0170-2026-2027-ABC-CD/CRP" and f.datos == {"descartada": True}


def test_lo_descartado_no_se_restaura():
    import asyncio

    f = _fila()
    papelera.descartar(f)
    try:
        asyncio.run(papelera.restaurar(None, f, 1, "2026-2027"))
    except ValueError as e:
        assert "ya se descartó" in str(e)
    else:
        raise AssertionError("restauró un documento del que solo queda el nombre")


def test_una_fila_viva_no_es_solo_el_nombre():
    assert papelera.solo_el_nombre(_fila()) is False
    assert papelera.solo_el_nombre(_fila(datos={})) is False
