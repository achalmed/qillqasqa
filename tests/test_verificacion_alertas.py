"""Las alertas de la revisión antes de numerar (2026-12-15; servicios/verificacion.py).

El caso que las motivó, con datos neutros: en la Semana de Representación una comisión pidió por Mesa de Partes una
reunión con su hora y su sede, y salió un oficio que la INVITABA; otro oficio fue a un asesor que no era el titular.
"""
from datetime import date

from qillqasqa.servicios import verificacion as v

HOY = date(2026, 12, 15)

PEDIDO = {"id": 262, "registro": "REC-2026-00262", "asunto": "Solicita reunión de trabajo el jueves 17",
          "remitente": "Juan Pérez Quispe", "remitente_cargo": "Presidente de la Comisión de Seguimiento",
          "remitente_membrete": "Comisión de Seguimiento del Hospital de San Miguel", "remitente_persona_id": None,
          "remitente_institucion_id": 40, "naturaleza": "solicitud_reunion", "fecha": "2026-12-10",
          "respuesta_documento_id": None, "estado": "pendiente"}
DESTINO = {"persona_id": None, "institucion_id": 40, "nombre": "Juan Pérez Quispe",
           "institucion": "Comisión de Seguimiento del Hospital de San Miguel", "siglas": ""}


def test_un_oficio_de_reunion_avisa_el_pedido_sin_respuesta():
    a = v.alertas_reunion("Invitación a reunión de trabajo", "", [PEDIDO], DESTINO, HOY)
    assert [x["tipo"] for x in a] == ["reunion_pedida"]
    assert a[0]["titulo"] == "Este oficio parece responder a REC-2026-00262"
    assert "confirme" in a[0]["texto"] and "en vez de invitar" in a[0]["texto"]


def test_un_oficio_que_no_es_de_reunion_no_avisa():
    assert v.alertas_reunion("Pedido de información sobre el presupuesto", "Solicito copia del expediente.",
                             [PEDIDO], DESTINO, HOY) == []


def test_la_reunion_puede_estar_solo_en_el_cuerpo():
    assert v.es_reunion("Hospital de San Miguel", "Tengo el agrado de confirmar la reunión del jueves 17.")


def test_un_pedido_ya_respondido_no_avisa():
    assert v.alertas_reunion("Reunión de trabajo", "", [{**PEDIDO, "respuesta_documento_id": 608}], DESTINO, HOY) == []


def test_un_pedido_viejo_no_avisa():
    assert v.alertas_reunion("Reunión de trabajo", "", [{**PEDIDO, "fecha": "2026-05-01"}], DESTINO, HOY) == []


def test_otro_remitente_no_avisa():
    otro = {**PEDIDO, "remitente_institucion_id": 41, "remitente": "Ana Torres", "remitente_cargo": "Alcaldesa",
            "remitente_membrete": "Municipalidad Distrital de Tambo"}
    assert v.alertas_reunion("Reunión de trabajo", "", [otro], DESTINO, HOY) == []


def test_sin_directorio_se_reconoce_por_el_membrete_o_las_siglas():
    suelto = {**PEDIDO, "remitente_institucion_id": None}
    assert v.es_del_remitente(suelto, {**DESTINO, "institucion_id": None})
    por_siglas = {**suelto, "remitente_membrete": "", "remitente_cargo": "Director de la DRE Ayacucho"}
    assert v.es_del_remitente(por_siglas, {"institucion": "", "siglas": "DRE", "nombre": ""})


def test_la_naturaleza_que_dijo_la_persona_manda_sobre_el_texto():
    evento = {**PEDIDO, "naturaleza": "invitacion_evento"}
    assert not v.pide_reunion(evento)
    sin_naturaleza = {**PEDIDO, "naturaleza": "", "asunto": "Solicitamos una mesa de trabajo"}
    assert v.pide_reunion(sin_naturaleza)


# --- el destinatario --------------------------------------------------------------------------------------------------

INSTITUCIONES = {1: {"nombre": "Gobierno Regional de Ayacucho", "parent_id": None},
                 2: {"nombre": "Dirección Regional de Salud", "parent_id": 1},
                 3: {"nombre": "Municipalidad Provincial de Huanta", "parent_id": None}}


def _reconocido(persona: dict, inst_id: int, motivo: str = "nombre") -> dict:
    return {"persona": persona, "institucion": {"id": inst_id, "nombre": INSTITUCIONES[inst_id]["nombre"]},
            "motivo": {"persona": "nombre", "institucion": motivo}}


def test_destinatario_de_otra_institucion():
    p = {"id": 9, "nombre": "Luis Rojas", "cargo": "Gerente Municipal", "institucion_id": 3, "etiquetas": []}
    a = v.alertas_destinatario({}, _reconocido(p, 1), INSTITUCIONES)
    assert [x["tipo"] for x in a] == ["destinatario_institucion"]
    assert "Municipalidad Provincial de Huanta" in a[0]["texto"]


def test_una_unidad_de_la_institucion_escrita_no_avisa():
    p = {"id": 9, "nombre": "Luis Rojas", "cargo": "Director Regional", "institucion_id": 2, "etiquetas": []}
    assert v.alertas_destinatario({}, _reconocido(p, 1), INSTITUCIONES) == []


def test_la_institucion_deducida_de_la_persona_no_se_compara():
    p = {"id": 9, "nombre": "Luis Rojas", "cargo": "Gerente Municipal", "institucion_id": 3, "etiquetas": []}
    assert v.alertas_destinatario({}, _reconocido(p, 1, motivo="persona"), INSTITUCIONES) == []


def test_ficha_por_confirmar_y_asesor():
    p = {"id": 9, "nombre": "Rosa Huamán", "cargo": "Asesora de la Presidencia", "institucion_id": 1,
         "etiquetas": ["Prensa", "Por confirmar"]}
    tipos = [x["tipo"] for x in v.alertas_destinatario({}, _reconocido(p, 1), INSTITUCIONES)]
    assert tipos == ["destinatario_por_confirmar", "destinatario_no_titular"]


def test_sin_persona_reconocida_no_hay_alertas():
    assert v.alertas_destinatario({"destinatario_nombre": "Alguien"}, {"persona": None}, INSTITUCIONES) == []
    assert v.alertas_destinatario({}, None) == []
