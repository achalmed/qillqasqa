"""tests/test_destinatario_vinculo.py — el número del Directorio que guarda el destinatario vale mientras el texto no
cambie (pendiente 2 de la auditoría de integraciones, 2026-11-12). Datos inventados."""
from qillqasqa.servicios.destinatario_vinculo import vinculo

BASE = {"destinatario_nombre": "Ana María Quispe Rojas", "destinatario_institucion": "Dirección Regional de Prueba",
        "destinatario_persona_id": "7", "destinatario_persona_texto": "Ana María Quispe Rojas",
        "destinatario_institucion_id": "12", "destinatario_institucion_texto": "Dirección Regional de Prueba"}


def test_vale_mientras_el_texto_sea_el_elegido():
    assert vinculo(BASE) == (7, 12)
    # Mayúsculas (la normalización de redacción), tildes y espacios no cuentan.
    assert vinculo({**BASE, "destinatario_nombre": "ANA MARIA  QUISPE ROJAS"}) == (7, 12)


def test_si_el_texto_cambia_el_numero_no_vale():
    assert vinculo({**BASE, "destinatario_nombre": "Luis Pérez"}) == (None, 12)
    assert vinculo({**BASE, "destinatario_institucion": "Otra Entidad"}) == (7, None)


def test_la_institucion_puede_ser_el_destinatario_mismo():
    campos = {"destinatario_nombre": "Municipalidad de Prueba", "destinatario_institucion_id": "3",
              "destinatario_institucion_texto": "Municipalidad de Prueba"}
    assert vinculo(campos) == (None, 3)


def test_sin_numero_varios_destinatarios_o_basura_no_hay_vinculo():
    assert vinculo({}) == (None, None) and vinculo(None) == (None, None)
    assert vinculo({**BASE, "destinatario_nombre": "Ana María Quispe Rojas\nOtra Persona"}) == (None, None)
    assert vinculo({**BASE, "destinatario_persona_id": "x", "destinatario_institucion_id": "0"}) == (None, None)
    assert vinculo({**BASE, "destinatario_persona_texto": ""}) == (None, 12)


# --- quienes lo leen: la bandeja, el ámbito y la revisión antes de numerar --------------------------------------------

import asyncio  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from qillqasqa.servicios import ambito, instituciones_destino, verificacion  # noqa: E402


def _idx():
    fichas = [SimpleNamespace(id=12, activo=True), SimpleNamespace(id=13, activo=False)]
    return instituciones_destino.Indice([("DIRECCIÓN REGIONAL DE PRUEBA", "DRP"), ("Vieja Entidad", "VE")], fichas=fichas)


def test_la_bandeja_muestra_la_institucion_elegida_con_el_nombre_del_directorio():
    from qillqasqa.api.documentos import _instituciones

    doc = SimpleNamespace(campos={**BASE, "destinatario_institucion": "Dirección Regional de Prueba"})
    assert _instituciones(doc, _idx()) == ["Dirección Regional de Prueba (DRP)"]
    # Inactiva (unida a otra): se vuelve al texto, como antes.
    viejo = SimpleNamespace(campos={**BASE, "destinatario_institucion_id": "13"})
    assert _instituciones(viejo, _idx()) == _instituciones(SimpleNamespace(campos={"destinatario_nombre": BASE["destinatario_nombre"], "destinatario_institucion": BASE["destinatario_institucion"]}), _idx())


def test_el_ambito_lo_decide_la_institucion_elegida():
    congreso = ambito.IndiceCongreso({"oficialia mayor"}, {1, 5})
    doc = lambda campos: SimpleNamespace(ambito="", tipo="oficio", campos=campos)  # noqa: E731
    interno = {"destinatario_nombre": "Ana María Quispe Rojas", "destinatario_institucion": "Oficialía Mayor",
               "destinatario_institucion_id": "5", "destinatario_institucion_texto": "Oficialía Mayor"}
    assert ambito.clasificar(doc(interno), congreso) == ambito.INTERNO
    # Elegida fuera del Congreso, aunque el texto mencione un órgano suyo: manda lo elegido.
    afuera = {**interno, "destinatario_institucion_id": "9"}
    assert ambito.clasificar(doc(afuera), congreso) == ambito.EXTERNO
    # Sin número que valga, como antes: por el texto.
    assert ambito.clasificar(doc({**interno, "destinatario_institucion_texto": "otra"}), congreso) == ambito.EXTERNO
    assert ambito.clasificar(doc({**interno, "destinatario_cargo": "Oficialía Mayor"}), {"oficialia mayor"}) == ambito.INTERNO


def test_la_revision_ofrece_lo_que_el_directorio_dice_hoy_de_la_ficha_elegida(monkeypatch):
    from qillqasqa import puertos

    pedido = {}

    async def reconocer(nombre, institucion, persona_id, institucion_id):
        pedido.update(nombre=nombre, persona_id=persona_id, institucion_id=institucion_id)
        return {"persona": {"id": 7, "nombre": "Ana María Quispe Rojas de León", "cargo": "Directora General"}, "institucion": None, "motivo": {}}

    async def personas_por_nombre(nombres):
        return []

    monkeypatch.setattr(puertos, "reconocer", reconocer)
    monkeypatch.setattr(puertos, "personas_por_nombre", personas_por_nombre)
    campos = {**BASE, "destinatario_cargo": "Directora"}
    lista, _ = asyncio.run(verificacion.segun_directorio(None, campos, [], []))
    assert pedido == {"nombre": "Ana María Quispe Rojas", "persona_id": 7, "institucion_id": 12}
    ofrecido = {p["clave"]: p["directorio"] for p in lista}
    assert ofrecido == {"destinatario_nombre": "Ana María Quispe Rojas de León", "destinatario_cargo": "Directora General"}


def test_sin_el_reconocedor_la_revision_sigue_como_antes(monkeypatch):
    from qillqasqa import puertos

    async def nada(*a):
        return None

    async def personas_por_nombre(nombres):
        return [{"nombre": "Ana María Quispe Rojas", "cargo": "Jefa", "institucion": ""}]

    monkeypatch.setattr(puertos, "reconocer", nada)
    monkeypatch.setattr(puertos, "personas_por_nombre", personas_por_nombre)
    lista, _ = asyncio.run(verificacion.segun_directorio(None, {**BASE, "destinatario_cargo": "Directora"}, [], []))
    assert {p["clave"]: p["directorio"] for p in lista} == {"destinatario_cargo": "Jefa"}


def test_los_numeros_del_directorio_no_cambian_la_huella_de_lo_firmado():
    from qillqasqa.servicios.vigencia import huella_contenido

    impreso = {"destinatario_nombre": "Ana María Quispe Rojas", "asunto": "Pedido de información"}
    sin = huella_contenido(tipo="oficio", numero=1, periodo="2026", campos=impreso, cuerpo={}, adjuntos=[], imagenes=[])
    con = huella_contenido(tipo="oficio", numero=1, periodo="2026", campos={**impreso, **{k: v for k, v in BASE.items() if k.endswith(("_id", "_texto"))}},
                           cuerpo={}, adjuntos=[], imagenes=[])
    assert sin == con
