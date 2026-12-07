"""tests/test_normas_citadas.py — las normas que cita el documento que se redacta, por «normas.v1».citadas
(2026-11-14). Qillqasqa no detecta normas: junta el texto de los campos y del cuerpo y las normas enlazadas en el
editor. Sin base: «normas.v1» de mentira."""
import asyncio
from types import SimpleNamespace

from qillqasqa.servicios import normas_citadas

CUERPO = {"type": "doc", "content": [
    {"type": "paragraph", "content": [
        {"type": "text", "text": "En el marco de la "},
        {"type": "referencia", "attrs": {"tipo": "norma", "id": "ley-32513", "texto": "Ley N° 32513, Ley de Presupuesto…"}},
        {"type": "text", "text": " y la Ley Universitaria, "},
        {"type": "referencia", "attrs": {"tipo": "documento", "id": "12", "texto": "Oficio N° 12"}},
    ]},
]}


def _con(normas, monkeypatch):
    import tiqsi.modulo

    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda nombre: normas if nombre == "normas.v1" else None)


def test_junta_campos_y_cuerpo_y_solo_las_normas_enlazadas():
    texto, claves = normas_citadas.texto_y_claves(
        {"asunto": "Pedido sobre la Ley N° 30220", "destinatarios": [{"nombre": "Rector"}], "vacio": "", "numero": 3}, CUERPO)
    assert "Ley N° 30220" in texto and "Rector" in texto
    assert "Ley N° 32513, Ley de Presupuesto…" in texto and "Ley Universitaria" in texto
    assert claves == ["ley-32513"]                        # el oficio citado no es una norma
    assert normas_citadas.texto_y_claves({}, "Ley 27444") == ("Ley 27444", [])


def test_lo_pide_a_inteligencia_legislativa_con_la_cuenta(monkeypatch):
    pedido = []

    async def citadas(texto, claves, usuario_id=0):
        pedido.append((texto, claves, usuario_id))
        return {"normas": [{"clave": "ley_32513", "en_acervo": True, "estudios": 0}]}

    _con(SimpleNamespace(citadas=citadas), monkeypatch)
    r = asyncio.run(normas_citadas.de_documento({"asunto": "Presupuesto"}, CUERPO, 7))
    assert r == {"disponible": True, "normas": [{"clave": "ley_32513", "en_acervo": True, "estudios": 0}]}
    assert pedido[0][1:] == (["ley-32513"], 7)


def test_sin_inteligencia_sin_texto_o_si_falla(monkeypatch):
    _con(None, monkeypatch)
    assert asyncio.run(normas_citadas.de_documento({"asunto": "Ley 27444"}, None, 1)) == {"disponible": False, "normas": []}

    llamadas = []

    async def citadas(texto, claves, usuario_id=0):
        llamadas.append(texto)
        raise RuntimeError("caída")

    _con(SimpleNamespace(citadas=citadas), monkeypatch)
    assert asyncio.run(normas_citadas.de_documento({"asunto": "  "}, None, 1)) == {"disponible": True, "normas": []}
    assert llamadas == []                                 # sin texto, no se pregunta
    r = asyncio.run(normas_citadas.de_documento({"asunto": "Ley 27444"}, None, 1))
    assert r["disponible"] and r["normas"] == [] and r["error"]
