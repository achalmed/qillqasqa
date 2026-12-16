"""Reescribir la fecha, la hora o el tema de una reunión que cambió (servicios/reescritura.py). Pura."""

from qillqasqa.servicios import reescritura as rs


def _p(*trozos):
    return {"type": "paragraph", "content": [
        {"type": "text", "text": t, **({"marks": [{"type": "bold"}]} if negrita else {})} for t, negrita in trozos]}


CUERPO = {"type": "doc", "content": [
    _p(("Le invito al Foro con trabajadores municipales el ", False), ("sábado 19", True),
       (" de diciembre de 2026, a las 9:00 a. m.", False)),
    _p(("Atentamente.", False)),
]}
CAMPOS = {"asunto": "Invitación al Foro del sábado 19 de diciembre de 2026", "destinatario_nombre": "Foro S. A."}
PARES = [{"de": "sábado 19 de diciembre de 2026", "a": "lunes 21 de diciembre de 2026"},
         {"de": "a las 9:00 a. m.", "a": "a las 10:00 a. m."}, {"de": "Foro", "a": "Reunión"}]


def test_reescribe_campos_y_cuerpo_aunque_el_texto_este_partido():
    r = rs.reescribir(CAMPOS, CUERPO, PARES)
    assert r["campos"]["asunto"] == "Invitación al Reunión del lunes 21 de diciembre de 2026"
    assert r["campos"]["destinatario_nombre"] == "Foro S. A."            # el destinatario no se toca
    p = r["cuerpo"]["content"][0]["content"]
    assert "".join(x["text"] for x in p) == "Le invito al Reunión con trabajadores municipales el lunes 21 de diciembre de 2026, a las 10:00 a. m."
    assert p[1]["marks"] == [{"type": "bold"}] and p[1]["text"] == "lunes 21 de diciembre de 2026"   # toma el formato del primero
    assert [v["donde"] for v in r["vista"]] == ["asunto", "párrafo 1"] and r["cambia"] and not r["no_encontrados"]


def test_no_toca_lo_que_recibe_y_dice_lo_que_no_encontro():
    original = repr(CUERPO)
    r = rs.reescribir(CAMPOS, CUERPO, [{"de": "martes 3", "a": "jueves 5"}])
    assert repr(CUERPO) == original and not r["cambia"] and r["no_encontrados"] == ["martes 3"]


def test_pares_vacios_o_iguales_se_ignoran():
    r = rs.reescribir(CAMPOS, CUERPO, [{"de": "", "a": "x"}, {"de": "Foro", "a": "Foro"}])
    assert not r["cambia"] and r["no_encontrados"] == []


def test_oficio_que_precisa_y_que_deja_sin_efecto():
    origen = {"destinatario_nombre": "Ana Pérez", "destinatario_cargo": "Alcaldesa", "asunto": "Invitación al foro",
              "con_copia": "X"}
    campos, cuerpo = rs.oficio_que_precisa("precisa", "OF-0281-2026", origen, "la reunión será el lunes 21 de diciembre.")
    assert campos["referencia"] == "OF-0281-2026" and campos["destinatario_nombre"] == "Ana Pérez"
    assert "con_copia" not in campos and campos["asunto"] == "Precisión sobre invitación al foro"
    assert cuerpo["content"][0]["content"][0]["text"].endswith("para precisarle que la reunión será el lunes 21 de diciembre.")
    campos, cuerpo = rs.oficio_que_precisa("deja_sin_efecto", "OF-0281-2026", origen, "")
    assert campos["asunto"] == "Se deja sin efecto el OF-0281-2026"
    assert cuerpo["content"][0]["content"][0]["text"].endswith("queda sin efecto el documento de la referencia.")
