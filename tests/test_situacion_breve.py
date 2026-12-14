"""En qué va un documento, en una palabra, para quien lo cita desde otro módulo (`tramite.situacion_breve`,
2026-12-13): la Agenda lo pinta junto a cada vínculo. Pruebas puras."""
from qillqasqa.servicios.tramite import situacion_breve


def _hitos(**k):
    base = {"generado": True, "firmado": False, "enviado": False, "constancia": False, "std": False,
            "completo": False, "hechos": 1, "total": 4, "siguiente": "enviado"}
    return {**base, **k}


def test_antes_del_numero_manda_el_estado():
    assert situacion_breve("BORRADOR", None, {})["clave"] == "borrador"
    assert situacion_breve("EN_REVISION", None, {})["texto"] == "En revisión"
    assert situacion_breve("APROBADO", None, {})["clave"] == "aprobado"


def test_lo_observado_gana_a_todo():
    assert situacion_breve("OBSERVADO", None, {})["clave"] == "observado"
    assert situacion_breve("OBSERVADO_ENVIADO", 12, _hitos(enviado=True))["clave"] == "observado"


def test_numerado_avanza_por_firma_envio_y_cargo():
    assert situacion_breve("APROBADO", 12, _hitos())["clave"] == "por_firmar"
    firmado = situacion_breve("FIRMADO", 12, _hitos(firmado=True))
    assert (firmado["texto"], firmado["ayuda"]) == ("Firmado", "Falta enviarlo (paso 1 de 4)")
    enviado = situacion_breve("ENVIADO", 12, _hitos(firmado=True, enviado=True, hechos=2, siguiente="constancia"))
    assert (enviado["clave"], enviado["ayuda"]) == ("enviado", "Falta el cargo de recepción (paso 2 de 4)")
    recibido = situacion_breve("ENVIADO", 12, _hitos(firmado=True, enviado=True, constancia=True, hechos=3, siguiente="std"))
    assert recibido["clave"] == "recibido" and "STD" in recibido["ayuda"]


def test_completo_y_archivado():
    assert situacion_breve("ENVIADO", 12, _hitos(completo=True, hechos=4, siguiente=""))["clave"] == "completo"
    assert situacion_breve("ARCHIVADO", 12, _hitos(completo=True, hechos=4, siguiente=""))["clave"] == "completo"
    assert situacion_breve("ARCHIVADO", 12, _hitos())["clave"] == "archivado"


def test_medios_de_un_documento_con_cargo_primero_y_sin_copias():
    from qillqasqa.servicios.tramite import medios_de

    cat = {"recepciones": [{"medio": "mesa_partes"}, {"medio": ""}],
           "envios": [{"via": "whatsapp", "rol": "destinatario"}, {"via": "correo", "rol": "copia"},
                      {"via": "mesa_partes"}, {"via": "paloma"}]}
    assert medios_de(cat) == ["mesa_partes", "whatsapp"]
    assert medios_de(None) == [] and medios_de({}) == []


def test_via_previa_prefiere_la_que_fue_respondida():
    from qillqasqa.servicios.tramite import via_previa

    assert via_previa([]) is None
    assert via_previa([{"numero": "OF-9", "medios": [], "respondido": True}]) is None
    anteriores = [
        {"numero": "OF-3", "fecha": "2026-12-01", "medios": ["whatsapp"], "respondido": False},
        {"numero": "OF-2", "fecha": "2026-11-03", "medios": ["mesa_partes", "whatsapp"], "respondido": True},
        {"numero": "OF-1", "fecha": "2026-10-01", "medios": ["correo"], "respondido": True},
    ]
    r = via_previa(anteriores)
    assert (r["via"], r["respondida"], r["numero"]) == ("mesa_partes", True, "OF-2")
    assert r["usadas"] == {"whatsapp": 2, "mesa_partes": 1, "correo": 1}
    sin = via_previa(anteriores[:1])
    assert (sin["via"], sin["respondida"]) == ("whatsapp", False)


def test_conteo_de_documentos_por_contacto():
    from types import SimpleNamespace as D

    from qillqasqa.servicios.documentos_contrato import conteo_de_personas

    personas = [{"id": 7, "nombre": "Juan Pérez Gómez"}, {"id": 8, "nombre": "María Quispe Rojas"}, {"id": 9, "nombre": "Sin Documentos Nadie"}]
    def doc(campos, estado="ENVIADO", numero=1, vinculos=None):
        return D(tipo="oficio", estado=estado, numero=numero, campos=campos, vinculos=vinculos, oculto=False)
    docs = [
        doc({"destinatario_nombre": "Juan Pérez Gómez", "destinatario_persona_id": "7", "destinatario_persona_texto": "Juan Pérez Gómez"}),
        doc({"destinatario_nombre": "María Quispe Rojas"}),
        doc({"destinatario_nombre": "Juan Pérez Gómez"}, estado="ARCHIVADO", numero=None),
    ]
    cuenta = conteo_de_personas(docs, personas)
    assert cuenta.get(7) == 1 and cuenta.get(8) == 1 and 9 not in cuenta


def test_la_lista_cuenta_como_la_ficha_y_resume_el_trato():
    """Una ficha repetida (o una inactiva del mismo nombre) no deja a nadie sin su cuenta: la lista reconoce los
    documentos igual que la ficha (`enviados_a`)."""
    from types import SimpleNamespace as D

    from qillqasqa.servicios.documentos_contrato import conteo_de_personas, enviados_a, resumen_de_trato

    personas = [{"id": 7, "nombre": "Juan Pérez Gómez"}, {"id": 70, "nombre": "Juan Pérez Gómez"},
                {"id": 8, "nombre": "María Quispe Rojas"}, {"id": 9, "nombre": "Angelino Alfonso Santana Yangali"}]
    def doc(i, campos, estado="ENVIADO", numero=1):
        return D(id=i, tipo="oficio", estado=estado, numero=numero, campos=campos, vinculos=None, oculto=False,
                 fecha=None, asunto="", creado_en=None, anio=2026, serie="", sufijo="", siglas="")
    docs = [
        doc(1, {"destinatario_nombre": "Juan Pérez Gómez", "destinatario_persona_id": "7", "destinatario_persona_texto": "Juan Pérez Gómez"}),
        doc(2, {"destinatario_nombre": "Juan Pérez Gómez"}),
        doc(3, {"destinatario_nombre": "Angelino Alfonso Santana Yangali"}),
        doc(4, {"destinatario_nombre": "María Quispe Rojas"}),
    ]
    cuenta = conteo_de_personas(docs, personas)
    assert cuenta == {7: 2, 70: 1, 9: 1, 8: 1}
    r = resumen_de_trato([{"situacion": {"clave": "firmado"}, "medios": [], "respondido": True},
                          {"situacion": {"clave": "recibido"}, "medios": ["mesa_partes"], "respondido": True},
                          {"situacion": {"clave": "enviado"}, "medios": ["whatsapp", "mesa_partes"], "respondido": False}])
    assert (r["n"], r["por_enviar"], r["enviados"], r["respondidos"]) == (3, 1, 2, 1)
    assert set(r["medios"]) == {"mesa_partes", "whatsapp"}


def test_la_lista_reconoce_igual_que_misma_persona():
    """El índice por palabras da lo mismo que comparar ficha por ficha con `misma_persona`."""
    from types import SimpleNamespace as D

    from qillqasqa.servicios import documentos_de_contacto as ddc
    from qillqasqa.servicios.documentos_contrato import documentos_de_personas

    nombres = ["Juan Pérez Gómez", "Juan Pérez", "María del Carmen Quispe Rojas", "Ana", "Pérez Gómez Juan", "Carmen Quispe", "José De la Cruz Huamán"]
    personas = [{"id": i + 1, "nombre": n} for i, n in enumerate(nombres)]
    escritos = ["Juan Pérez Gómez", "Ing. Juan Alberto Pérez Gómez", "María del Carmen Quispe Rojas", "Carmen Quispe", "José de la Cruz Huamán", "Ana", "Nadie Conocido"]
    for k, escrito in enumerate(escritos):
        d = D(id=k, tipo="oficio", estado="ENVIADO", numero=1, campos={"destinatario_nombre": escrito}, vinculos=None)
        esperado = {p["id"] for p in personas if ddc.misma_persona(escrito, p["nombre"])}
        assert set(documentos_de_personas([d], personas)) == esperado, escrito
