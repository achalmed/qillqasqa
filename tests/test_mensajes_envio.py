"""tests/test_mensajes_envio.py — el mensaje de envío por WhatsApp o correo y lo que cuenta como entregado
(2026-10-31, servicios/mensajes_envio.py, servicios/adjuntos.py, servicios/matriz.py). Pruebas puras."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from datetime import datetime  # noqa: E402

from qillqasqa.servicios import adjuntos, matriz  # noqa: E402
from qillqasqa.servicios import mensajes_envio as msj  # noqa: E402

_DATOS = {
    "titular": "del diputado Nombre Apellido Titular",
    "documento": "Oficio N.º 0186-2026-2027-SIGLAS",
    "destinatario": "Juan Pérez Quispe",
    "asunto": "Invitación a reunión de trabajo",
    "trabajador": "Nombre Apellido Trabajador",
    "cargo_trabajador": "",
    "reunion": "",
}


def _invitacion(**otros):
    p = msj.plantillas({})["invitacion"]
    datos = {**_DATOS, **otros}
    valores = msj.valores_iniciales(p, datos, "se le invita a participar en una reunión de trabajo con las bases de su "
                                              "organización sindical, en el marco de la próxima Semana de Representación")
    valores["saludo"] = "Buenas tardes"
    return msj.componer(p["texto"], datos, valores)


def test_el_mensaje_del_ejemplo_de_edison():
    m = _invitacion()
    assert m["texto"] == (
        "Buenas tardes.\n\n"
        "Me comunico con usted desde el despacho del diputado Nombre Apellido Titular para hacerle llegar el "
        "Oficio N.º 0186-2026-2027-SIGLAS, mediante el cual se le invita a participar en una reunión de trabajo con "
        "las bases de su organización sindical, en el marco de la próxima Semana de Representación. Adjunto el documento "
        "para su conocimiento y atención. Asimismo, quedo a su disposición para coordinar la fecha y el horario de la "
        "reunión.\n\n"
        "Agradezco de antemano su atención.\n\n"
        "Saludos cordiales,\nNombre Apellido Trabajador"
    )


def test_la_firma_es_la_de_quien_envia():
    m = _invitacion(trabajador="Roxana Quispe Huamán", cargo_trabajador="Secretaria")
    assert m["texto"].endswith("Saludos cordiales,\nRoxana Quispe Huamán\nSecretaria")
    assert "Trabajador" not in m["texto"]


def test_los_datos_van_aparte_de_lo_editable():
    partes = _invitacion()["partes"]
    datos = [p["t"] for p in partes if p["c"] == "dato"]
    assert "Oficio N.º 0186-2026-2027-SIGLAS" in datos and "Nombre Apellido Trabajador" in datos
    assert any(p["c"] == "editable" and p["t"] == "Buenas tardes" for p in partes)


def test_con_reunion_registrada_la_coordinacion_la_nombra():
    m = _invitacion(reunion="12/11/2026 a las 10:00")
    assert "la reunión está prevista para el 12/11/2026 a las 10:00" in m["texto"]
    assert "coordinar la fecha y el horario" not in m["texto"]


def test_la_frase_sin_datos_se_omite():
    p = msj.plantillas({})["remision"]
    valores = {**msj.valores_iniciales(p, _DATOS, ""), "saludo": "Buenos días", "agradecimiento": ""}
    texto = msj.componer(p["texto"], _DATOS, valores)["texto"]
    assert "mediante el cual" not in texto
    assert "Agradezco" not in texto
    assert "SIGLAS. Adjunto el documento" in texto
    assert "  " not in texto and ".." not in texto


def test_un_saludo_con_punto_no_duplica_el_punto():
    p = msj.plantillas({})["remision"]
    texto = msj.componer(p["texto"], _DATOS, {**p["valores"], "saludo": "Buenas tardes, señor Pérez."})["texto"]
    assert texto.startswith("Buenas tardes, señor Pérez.\n")


def test_saludo_por_hora():
    assert msj.saludo_por_hora(8) == "Buenos días"
    assert msj.saludo_por_hora(12) == "Buenas tardes"
    assert msj.saludo_por_hora(19) == "Buenas noches"
    assert msj.saludo_por_hora(2) == "Buenas noches"
    assert msj.saludo_ahora(datetime.fromisoformat("2026-10-31T20:30:00+00:00")) == "Buenas tardes"  # 15:30 en Lima


def test_documento_y_titular_en_texto():
    assert msj.documento_en_texto("Oficio N°0186-2026-2027-SIGLAS") == "Oficio N.º 0186-2026-2027-SIGLAS"
    assert msj.documento_en_texto("Carta N.° 012-2026") == "Carta N.º 012-2026"
    assert msj.titular_en_texto("Ana Rojas", "Diputada de la República") == "de la diputada Ana Rojas"
    assert msj.titular_en_texto("Luis Soto", "Diputado de la República") == "del diputado Luis Soto"
    assert msj.titular_en_texto("Luis Soto", "") == "de Luis Soto"
    assert msj.titular_en_texto("", "Diputado") == ""


def test_proposito_del_cuerpo_y_del_asunto():
    cuerpo = ("Es grato dirigirme a usted para saludarle cordialmente y, a la vez, invitarle a participar en una reunión "
              "de trabajo con las bases de su organización sindical. La reunión se realizará en horario a coordinar.")
    assert msj.proposito(cuerpo, "x") == ("se le invita a participar en una reunión de trabajo con las bases de su "
                                          "organización sindical")
    assert msj.proposito("", "Invitación a reunión de trabajo con el sindicato") == (
        "se le invita a participar en una reunión de trabajo con el sindicato")
    assert msj.proposito("", "Solicito información sobre la obra") == "se solicita información sobre la obra"
    assert msj.proposito("", "Ejecución de la obra del puente") == "se trata lo referido a ejecución de la obra del puente"
    assert msj.proposito("", "SUNASS: tarifa") == "se trata lo referido a SUNASS: tarifa"
    assert msj.proposito("", "") == ""


def test_finalidad_propuesta():
    assert msj.finalidad_propuesta("Invitación a reunión", "", False) == "invitacion"
    assert msj.finalidad_propuesta("Remito informe", "", True) == "interna"
    assert msj.finalidad_propuesta("Respuesta al Oficio 12", "", False, "Oficio N.º 12") == "respuesta"
    assert msj.finalidad_propuesta("Pedido de información", "se solicita", False) == "remision"


def test_numero_whatsapp_y_correo():
    assert msj.numero_whatsapp("966 555 444") == "51966555444"
    assert msj.numero_whatsapp("+51 966555444") == "51966555444"
    assert msj.numero_whatsapp("066-312345") == ""
    assert msj.numero_whatsapp("") == ""
    assert msj.es_correo("mesa@institucion.gob.pe") and not msj.es_correo("mesa de partes")
    assert msj.fecha_reunion("2026-11-12T10:00:00") == "12/11/2026 a las 10:00"
    assert msj.fecha_reunion("2026-11-12", True) == "12/11/2026"


def test_plantillas_de_administracion_validan_y_suben_de_version():
    assert msj.validar("{saludo}. {documento}, {trabajador}") == []
    assert any("desconocidas" in e for e in msj.validar("{documento} {trabajador} {numero}"))
    assert any("{documento}" in e for e in msj.validar("[{documento}] {trabajador}"))
    ajuste = msj.guardar({}, "remision", "{saludo}. Le envío el {documento}.\n{trabajador}", {"despedida": "Atte."})
    p = msj.plantillas(ajuste)["remision"]
    assert p["version"] == 2 and p["cambiada"] and p["valores"]["despedida"] == "Atte."
    ajuste = msj.guardar(ajuste, "remision", "{documento} {trabajador}", {})
    assert msj.plantillas(ajuste)["remision"]["version"] == 3
    vuelta = msj.plantillas(msj.restaurar(ajuste, "remision"))["remision"]
    assert vuelta["version"] == 4 and not vuelta["cambiada"] and vuelta["texto"] == msj.POR_OMISION["remision"]["texto"]
    # Una guardada que ya no valida no rompe el mensaje: vale la de aquí.
    assert msj.plantillas({"remision": {"texto": "sin documento"}})["remision"]["texto"] == msj.POR_OMISION["remision"]["texto"]


def test_las_plantillas_por_omision_validan():
    for clave, p in msj.POR_OMISION.items():
        assert msj.validar(p["texto"]) == [], clave


# --- lo que cuenta como entregado y como constancia ----------------------------------------------------------------

def test_un_destinatario_con_envio_declarado_queda_cubierto_y_con_confirmado_tiene_constancia():
    c = {"recepciones": [], "envios": [{"clave": "Juan Pérez", "estado": "enviado"}]}
    assert adjuntos.cubiertos(c, 1) == 1 and adjuntos.constancias(c, 1) == 0
    c["envios"][0]["estado"] = "confirmado"
    assert adjuntos.constancias(c, 1) == 1


def test_varios_destinatarios_cargo_y_envio_no_se_cuentan_dos_veces():
    c = {"recepciones": [{"etiqueta": "A"}], "envios": [{"clave": "A", "estado": "confirmado"},
                                                         {"clave": "B", "estado": "enviado"}]}
    assert adjuntos.cubiertos(c, 3) == 2
    assert adjuntos.constancias(c, 3) == 1


def test_primera_recepcion_toma_el_envio_confirmado():
    cat = {1: {"recepciones": [], "envios": [{"estado": "confirmado", "fecha": "2026-10-30"},
                                             {"estado": "enviado", "fecha": "2026-10-29"}]}}
    assert adjuntos.primera_recepcion(cat) == {1: "2026-10-30"}


def test_matriz_envio_declarado_antes_del_estado_enviado():
    assert matriz.estado_envio("FIRMADO", True, False, False, declarado=True) == "enviado"
    assert matriz.estado_envio("FIRMADO", True, True, False, declarado=True) == "recibido"
    assert matriz.estado_envio("FIRMADO", True, False, False) == "por_enviar"
    d = matriz.Destino(clave="B", nombre="B")
    assert matriz.envios_de(d, [{"clave": "A"}, {"clave": "B"}], 2) == [{"clave": "B"}]


# --- 2026-10-31: negritas al copiar, la firma y lo que la cuenta recuerda ---------------------------------------------

def test_copiar_con_negritas_whatsapp_y_html():
    m = _invitacion(cargo_trabajador="Asesor")
    # Las negritas son lo que pone el sistema; el texto plano no cambia.
    assert "*Oficio N.º 0186-2026-2027-SIGLAS*" in m["whatsapp"]
    assert "*Nombre Apellido Trabajador*\n*Asesor*" in m["whatsapp"]
    assert m["whatsapp"].replace("*", "") == m["texto"]
    assert "<b>Oficio N.º 0186-2026-2027-SIGLAS</b>" in m["html"]
    assert m["html"].startswith("<p>Buenas tardes.</p><p>")
    assert "<br><b>Asesor</b></p>" in m["html"]


def test_negrita_sin_confundir_lo_escrito_a_mano():
    # El propósito repite el nombre del destinatario ANTES de que aparezca como dato: la negrita va solo en el dato.
    p = {"texto": "{saludo}. Sobre {proposito}, escribo a {destinatario}.\n\n{despedida},\n{trabajador}"}
    m = msj.componer(p["texto"], {"destinatario": "Juan Pérez", "trabajador": "Ana"},
                     {"saludo": "Hola", "proposito": "lo que pidió Juan Pérez", "despedida": "Saludos"})
    assert m["whatsapp"] == "Hola. Sobre lo que pidió Juan Pérez, escribo a *Juan Pérez*.\n\nSaludos,\n*Ana*"
    # Un dato que termina en punto seguido de otro punto: un solo punto, también con la negrita.
    m = msj.componer("Para {institucion}. Gracias,\n{trabajador}", {"institucion": "Empresa S.A.", "trabajador": "Ana"}, {})
    assert m["texto"] == "Para Empresa S.A. Gracias,\nAna"
    assert m["whatsapp"] == "Para *Empresa S.A.* Gracias,\n*Ana*"
    assert "&" not in msj.componer("{institucion}", {"institucion": "A < B"}, {})["texto"]
    assert msj.componer("{institucion}", {"institucion": "A & B"}, {})["html"] == "<p><b>A &amp; B</b></p>"


def test_formas_de_firma():
    formas = msj.formas_de_firma("Primero Segundo", "Paterno Materno", "Primero Segundo Paterno Materno")
    assert formas == [
        {"clave": "completo", "texto": "Primero Segundo Paterno Materno"},
        {"clave": "segundo", "texto": "Segundo Paterno"},
        {"clave": "corto", "texto": "Primero Paterno"},
        {"clave": "nombres", "texto": "Primero Segundo Paterno"},
        {"clave": "apellidos", "texto": "Primero Paterno Materno"},
    ]
    # Sin apellidos en la cuenta: salen del nombre completo (el sistema lo arma «nombres apellidos»).
    assert msj.formas_de_firma("Primero Segundo", "", "Primero Segundo Paterno Materno")[1]["texto"] == "Segundo Paterno"
    # Partículas: «María del Carmen», «De la Cruz».
    f = {x["clave"]: x["texto"] for x in msj.formas_de_firma("María del Carmen", "De la Cruz Rojas", "María del Carmen De la Cruz Rojas")}
    assert f["segundo"] == "del Carmen De la Cruz" and f["corto"] == "María De la Cruz"
    # Un solo nombre y un solo apellido: sin repetidas.
    assert [x["clave"] for x in msj.formas_de_firma("Ana", "Quispe", "Ana Quispe")] == ["completo"]
    assert msj.formas_de_firma("", "", "") == []
    # La elegida que ya no existe vuelve a la completa.
    assert msj.firma_de(formas, "segundo")["texto"] == "Segundo Paterno"
    assert msj.firma_de(formas[:1], "segundo")["clave"] == "completo"


def test_lo_cambiado_se_recuerda_por_finalidad():
    p = msj.plantillas({})["remision"]
    base = msj.valores_iniciales(p, _DATOS, "se remite el informe")
    cambiados = {**base, "despedida": "Un abrazo", "saludo": "Estimado colega", "proposito": "otro propósito"}
    prefs = msj.recordar(None, p, cambiados, con_reunion=False)
    # Solo lo que difiere de la plantilla; el propósito es del documento y no se recuerda.
    assert prefs == {"firma": "", "valores": {"remision": {"saludo": "Estimado colega", "despedida": "Un abrazo"}}}
    # El documento siguiente abre con lo recordado (el propósito, el suyo).
    otro = msj.valores_iniciales(p, _DATOS, "se remite el acta", prefs["valores"]["remision"])
    assert otro["despedida"] == "Un abrazo" and otro["saludo"] == "Estimado colega" and otro["proposito"] == "se remite el acta"
    # Volver al texto de la plantilla lo olvida; {} olvida toda la finalidad.
    assert msj.recordar(prefs, p, {**cambiados, "despedida": p["valores"]["despedida"]}, False)["valores"]["remision"] == {
        "saludo": "Estimado colega"}
    assert msj.recordar(prefs, p, {}, False)["valores"] == {}
    assert msj.recordar(prefs, p, None, False) == prefs


def test_la_coordinacion_de_una_reunion_no_se_recuerda():
    p = msj.plantillas({})["invitacion"]
    con = {**_DATOS, "reunion": "12/11/2026 a las 10:00"}
    v = msj.valores_iniciales(p, con, "se le invita")
    assert "12/11/2026" in v["coordinacion"]
    prefs = msj.recordar(None, p, {**v, "coordinacion": v["coordinacion"] + " Gracias."}, con_reunion=True)
    assert prefs["valores"] == {}
    # Sin reunión, la coordinación cambiada sí; y en un documento con reunión manda la de la reunión.
    prefs = msj.recordar(None, p, {**v, "coordinacion": "Coordinemos por este medio."}, con_reunion=False)
    assert prefs["valores"]["invitacion"]["coordinacion"] == "Coordinemos por este medio."
    assert msj.valores_iniciales(p, _DATOS, "x", prefs["valores"]["invitacion"])["coordinacion"] == "Coordinemos por este medio."
    assert "12/11/2026" in msj.valores_iniciales(p, con, "x", prefs["valores"]["invitacion"])["coordinacion"]


def test_preferencias_limpias():
    assert msj.preferencias({"firma": "inventada", "valores": {"remision": {"proposito": "x", "despedida": 3,
                                                                              "saludo": "Hola"}, "otra": {"saludo": "y"}}}) == {
        "firma": "", "valores": {"remision": {"saludo": "Hola"}}}


def test_la_reunion_en_hora_de_lima():
    # La Agenda da el instante en UTC: la reunión de las 09:00 de Lima no es «a las 14:00».
    assert msj.fecha_reunion(msj.hora_de_lima("2026-10-31T14:00:00+00:00")) == "31/10/2026 a las 09:00"
    assert msj.hora_de_lima("2026-11-02T03:30:00+00:00")[:10] == "2026-11-01"
    assert msj.hora_de_lima("2026-11-12") == "2026-11-12"   # sin hora ni zona (todo el día): tal cual
    assert msj.hora_de_lima("no es fecha") == "no es fecha"
