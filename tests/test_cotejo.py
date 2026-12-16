"""La lista de cotejo de la Mesa de revisión (servicios/cotejo.py): reglas puras."""
from datetime import datetime

from qillqasqa.servicios import cotejo as c
from qillqasqa.servicios.validar_firmado import palabras_distintas

PDFSIG = """Digital Signature Info of: x.pdf
Signature #1:
  - Signature Field Name: Firma1
  - Signer Certificate Common Name: ANA PEREZ QUISPE
  - Signer full Distinguished Name: CN=ANA PEREZ QUISPE
  - Signing Time: Dec 17 2026 10:12:33
  - Signing Hash Algorithm: SHA-256
  - Signature Type: ETSI.CAdES.detached
  - Signed Ranges: [0 - 138512], [157458 - 168266]
  - Total document signed
  - Signature Validation: Signature is Valid.
"""


def test_leer_pdfsig():
    [f] = c.leer_pdfsig(PDFSIG)
    assert f == {"firmante": "ANA PEREZ QUISPE", "hora": "17/12/2026 10:12", "valida": True, "total": True,
                 "validacion": "Signature is Valid."}


def test_firma_parcial_o_invalida():
    [f] = c.leer_pdfsig(PDFSIG.replace("  - Total document signed\n", "  - Not total document signed\n"))
    assert f["total"] is False
    assert c.punto_firma(True, True, [f])["estado"] == c.REVISAR
    [g] = c.leer_pdfsig(PDFSIG.replace("Signature is Valid.", "Digest Mismatch."))
    assert c.punto_firma(True, True, [g])["estado"] == c.REVISAR
    assert c.punto_firma(True, True, c.leer_pdfsig(PDFSIG))["estado"] == c.BIEN


def test_firma_falta_solo_si_esta_numerado():
    assert c.punto_firma(False, True, None)["estado"] == c.FALTA
    assert c.punto_firma(False, False, None)["estado"] == c.NO_APLICA
    assert c.punto_firma(True, True, [])["estado"] == c.REVISAR


def test_palabras_distintas():
    faltan, sobran = palabras_distintas(["a", "las", "10:00", "en", "Huanta"], ["b", "a", "las", "11:00", "en", "b", "Huanta"])
    assert faltan == ["b", "11:00", "b"] and sobran == ["10:00"]


def test_punto_vigente():
    assert c.punto_vigente(True, {"estado": "igual"})["estado"] == c.BIEN
    p = c.punto_vigente(True, {"estado": "distinto", "motivo": "Se firmó una versión anterior.", "faltan": ["11:00"],
                               "sobran": ["10:00"]})
    assert p["estado"] == c.REVISAR and p["detalle"] == "Se firmó una versión anterior."


def test_fechas_y_horas_en_el_texto():
    t = "la reunión del miércoles 17 de diciembre de 2026, a las 10:00 horas; y el 18/12/2026 a las 3 p. m."
    assert c.fechas_en(t) == {(17, 12), (18, 12)}
    assert c.horas_en(t) == {(10, 0), (15, 0)}
    assert c.horas_en("a las 12:00 m.") == {(12, 0)}
    assert c.horas_en("artículo 15. Monto de 3.50 soles") == set()


def _evento(**k):
    return {"titulo": "Reunión en Huanta", "inicio": datetime(2026, 12, 17, 10, 0, tzinfo=c.LIMA), "todo_el_dia": False,
            "lugar": "Auditorio de la Municipalidad Provincial de Huanta", "estado": "confirmado", **k}


def test_agenda_coincide():
    texto = "Reunión el 17 de diciembre a las 10:00 horas en la Municipalidad Provincial de Huanta."
    assert c.punto_agenda(texto, "Reunión", [_evento()])["estado"] == c.BIEN


def test_agenda_hora_mal_puesta():
    texto = "Reunión el 17 de diciembre a las 11:00 horas en la Municipalidad Provincial de Huanta."
    p = c.punto_agenda(texto, "Reunión", [_evento()])
    assert p["estado"] == c.REVISAR and "10:00" in p["detalle"] and "11:00" in p["detalle"]


def test_agenda_sin_evento():
    assert c.punto_agenda("Invito a la reunión de trabajo", "Invitación a reunión", [])["estado"] == c.FALTA
    assert c.punto_agenda("Remito información", "Remito", [])["estado"] == c.NO_APLICA


def test_destinatario_frente_al_recibido():
    recibido = {"remitente": "Juan Carlos Huamán Rojas", "remitente_cargo": "Alcalde", "registro": "REC-2026-00300"}
    bien = c.punto_destinatario({"destinatario_nombre": "Juan Carlos Huamán Rojas"}, [recibido], None, [])
    assert bien["estado"] == c.BIEN
    otro = c.punto_destinatario({"destinatario_nombre": "Pedro Gómez Ramos"}, [recibido], None, [])
    assert otro["estado"] == c.REVISAR and "Huamán" in otro["detalle"]
    assert c.punto_destinatario({}, [], None, [])["estado"] == c.NO_APLICA


def test_cargo_y_resumen():
    assert c.punto_cargo(True, "enviado", 0, 1)["estado"] == c.FALTA
    assert c.punto_cargo(True, "FIRMADO", 1, 1)["estado"] == c.BIEN
    assert c.punto_cargo(False, "BORRADOR", 0, 1)["estado"] == c.NO_APLICA
    assert c.resumen([c.punto("a", "", c.BIEN), c.punto("b", "", c.REVISAR)]) == c.REVISAR
    assert c.resumen([c.punto("a", "", c.NO_APLICA)]) == c.BIEN
