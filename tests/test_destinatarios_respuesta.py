"""tests/test_destinatarios_respuesta.py — los destinatarios que «documentos.v1» entrega a la Mesa de Partes para llevar
quién respondió y quién falta (2026-10-28, servicios/documentos_contrato.py::_destinatarios). Datos inventados."""
from types import SimpleNamespace

from qillqasqa.servicios import documentos_contrato as dc


def _doc(tipo: str, **campos):
    return SimpleNamespace(tipo=tipo, campos=campos)


def test_oficio_multiple_una_linea_por_destinatario(monkeypatch):
    monkeypatch.setattr(dc, "breve", lambda d: {"id": 1, "numero": "OM-001", "estado": "ENVIADO", "asunto": "x"})
    r = dc._destinatarios(_doc("oficio_multiple", destinatario_nombre="Ana Prueba — Alcaldesa de Villa Uno\n\nLuis Ejemplo — Alcalde de Villa Dos"))
    assert r["multiple"] and r["destinatarios"] == ["Ana Prueba — Alcaldesa de Villa Uno", "Luis Ejemplo — Alcalde de Villa Dos"]


def test_un_destinatario_con_su_cargo_aparte(monkeypatch):
    monkeypatch.setattr(dc, "breve", lambda d: {"id": 2, "numero": "OF-002", "estado": "ENVIADO", "asunto": "x"})
    r = dc._destinatarios(_doc("oficio", destinatario_nombre="Rosa Prueba", destinatario_cargo="Gerente general",
                               destinatario_institucion="Gobierno Regional de Ejemplo"))
    assert not r["multiple"] and r["destinatarios"] == ["Rosa Prueba — Gerente general"]
    assert r["institucion"] == "Gobierno Regional de Ejemplo"


def test_el_contrato_ofrece_las_funciones_nuevas():
    for n in ("respuesta_retirada", "destinatarios_de", "esperan_respuesta"):
        assert n in dc.NOMBRES
