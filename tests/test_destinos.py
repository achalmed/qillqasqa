"""tests/test_destinos.py — cada destinatario y cada copia con su seguimiento propio (servicios/destinos.py, 2026-11-12):
la lista, de quién parece un cargo y en qué está cada destino. Sin base de datos.
Uso: .venv/bin/python -m pytest -q tests/test_destinos.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import destinos as d  # noqa: E402

CAMPOS = {"destinatario_nombre": "Wilfredo Oscorima Núñez", "destinatario_cargo": "Gobernador Regional",
          "destinatario_institucion": "Gobierno Regional de Ayacucho",
          "con_copia": "Señor:\nDirector de la Dirección Regional de Educación de Ayacucho (DREA)"}
DREA = "Director de la Dirección Regional de Educación de Ayacucho (DREA)"


def test_la_lista_de_destinos():
    lista = d.de_campos(CAMPOS)
    assert [(x["clave"], x["rol"]) for x in lista] == [("Wilfredo Oscorima Núñez", "destinatario"), (DREA, "copia")]
    assert d.principales({"destinatario_nombre": "Ana Ríos — Alcaldesa\nLuis Soto — Alcalde"}) == ["Ana Ríos", "Luis Soto"]
    assert d.principales({"destinatario_nombre": ["Ana Ríos — Alcaldesa", "Luis Soto"]}) == ["Ana Ríos", "Luis Soto"]
    assert d.principales({}) == []


def test_el_cargo_de_la_drea_no_es_del_gobernador():
    """El caso del 2026-11-12: la constancia de SIDWARI de la DREA se subió como cargo del Gobernador."""
    sello = ("Dirección Regional de Educación de Ayacucho\nSIDWARI\nRecepcionado\nNº de documento: 2026-0017518\n"
             "Oficina receptora: DREA-MESA DE PARTES")
    s = d.sugerir(sello, d.de_campos(CAMPOS))
    assert s and s["clave"] == DREA and s["rol"] == "copia"
    gore = "GOBIERNO REGIONAL DE AYACUCHO\nTRÁMITE DOCUMENTARIO\nRECIBIDO 12 NOV 2026 Reg. 45123"
    assert d.sugerir(gore, d.de_campos(CAMPOS))["rol"] == "destinatario"
    # Un sello que no nombra a nadie, o un documento con un solo destino: no se sugiere.
    assert d.sugerir("RECIBIDO 12/11/2026 10:06 Firma: ____", d.de_campos(CAMPOS)) is None
    assert d.sugerir(sello, d.de_campos({"destinatario_nombre": "Ana Ríos"})) is None


def test_la_situacion_de_cada_destino():
    lista = d.de_campos(CAMPOS)
    cargos = [{"id": 1, "categoria": "recepcion", "etiqueta": "", "fecha_recepcion": "2026-11-11", "medio": "mesa_partes",
               "expediente": "", "nombre": "CR-1.pdf"},
              {"id": 2, "categoria": "recepcion_copia", "etiqueta": DREA, "fecha_recepcion": "2026-11-11", "medio": "mesa_partes",
               "expediente": "2026-0017518", "nombre": "CR-2.pdf"}]
    acts = [{"id": 5, "fecha": "2026-11-12", "clase": "derivacion", "texto": "Remitido a DREA-DIRECCION", "destino": DREA,
             "oficina": "DREA-DIRECCION", "codigo": "2026-0017518", "enlace": "https://sidwari.ejemplo/seg?nu_exp=2026-0017518"},
            {"id": 3, "fecha": "2026-11-12", "clase": "nota", "texto": "retirada", "destino": DREA, "retirada": True}]
    s = d.situacion(lista, cargos, acts, expediente_doc="EXP-GORE-1")
    gore, drea = s
    assert gore["etapa"] == "recibido" and gore["expediente"] == "EXP-GORE-1" and gore["cargo_recepcion"]["id"] == 1
    assert gore["ultimo"] is None and gore["movimientos"] == 0
    assert drea["etapa"] == "en_tramite" and drea["expediente"] == "2026-0017518" and drea["cargo_recepcion"]["id"] == 2
    assert drea["ultimo"]["oficina"] == "DREA-DIRECCION" and drea["enlace"].startswith("https://") and drea["movimientos"] == 1
    # Sin cargo ni movimientos: sin_cargo; la copia que no devuelve cargo (Oficial Mayor): no_devuelve.
    otra = d.situacion(d.de_campos({**CAMPOS, "con_copia": "Señor:\nJuan Pérez\nOficial Mayor"}), [], [])
    assert [x["etapa"] for x in otra] == ["sin_cargo", "no_devuelve"]


def test_misma_clave():
    assert d.misma_clave("Director de la DREA", "director de la drea ")
    assert not d.misma_clave("", "x") and not d.misma_clave("Ana", "Ana María Ríos")


def test_una_constancia_aparte_se_lee_entera():
    """La constancia de SIDWARI repite una línea del oficio (la de la copia); el oficio sellado, casi todo."""
    oficio = "Señor\nWilfredo Oscorima Núñez\nGobernador Regional\nCon copia a:\nDirección Regional de Educación de Ayacucho\nAsunto: reunión"
    constancia = "Dirección Regional de Educación de Ayacucho\nSIDWARI\nRecepcionado\nNº de documento: 2026-0017518\nOficina receptora: MESA DE PARTES"
    from qillqasqa.servicios.expediente_externo import lo_agregado

    agregado = lo_agregado(constancia, oficio)
    assert "Dirección Regional" not in agregado
    assert d.texto_para_sugerir(constancia, agregado) == constancia
    sellado = oficio + "\nRECIBIDO 12 NOV 2026"
    assert d.texto_para_sugerir(sellado, lo_agregado(sellado, oficio)) == "RECIBIDO 12 NOV 2026"
    lista = d.de_campos(CAMPOS)
    assert d.sugerir(d.texto_para_sugerir(constancia, agregado), lista)["rol"] == "copia"


def test_el_membrete_con_las_dos_entidades_es_de_la_mas_especifica():
    lista = d.de_campos(CAMPOS)
    membrete = "GOBIERNO REGIONAL DE AYACUCHO\nDIRECCIÓN REGIONAL DE EDUCACIÓN\nMESA DE PARTES - RECIBIDO"
    assert d.sugerir(membrete, lista)["rol"] == "copia"


def test_a_quien_ya_se_entrego():
    """El aviso de Enviados mientras se va enviando (2026-11-12)."""
    lista = d.de_campos(CAMPOS)
    nada = d.entrega(lista, [], [])
    assert [(x["quien"], x["entregado"]) for x in nada] == [("Wilfredo Oscorima Núñez", False), (DREA, False)]
    por_whatsapp = d.entrega(lista, [], [{"clave": DREA, "estado": "enviado", "via": "whatsapp", "fecha": "2026-11-11"}])
    assert [x["entregado"] for x in por_whatsapp] == [False, True] and por_whatsapp[1]["como"] == "por WhatsApp"
    con_cargo = d.entrega(lista, [{"categoria": "recepcion", "etiqueta": "", "fecha_recepcion": "2026-11-11", "medio": "mesa_partes"}], [])
    assert con_cargo[0]["entregado"] and con_cargo[0]["como"] == "en mesa de partes" and not con_cargo[1]["entregado"]
    # El cargo de la copia no es el del destinatario, ni al revés.
    solo_copia = d.entrega(lista, [{"categoria": "recepcion_copia", "etiqueta": DREA, "fecha_recepcion": "2026-11-12", "medio": ""}], [])
    assert [x["entregado"] for x in solo_copia] == [False, True]
    # Un envío preparado (pendiente) no es una entrega; la copia que no devuelve cargo no se cuenta.
    assert not d.entrega(lista, [], [{"clave": DREA, "estado": "pendiente", "via": "correo"}])[1]["entregado"]
    assert len(d.entrega(d.de_campos({**CAMPOS, "con_copia": "Señor:\nJuan Pérez\nOficial Mayor"}), [], [])) == 1


def test_la_entrega_parcial_y_las_copias_en_enviar():
    from qillqasqa.servicios import envio, envios
    from qillqasqa.servicios.adjuntos import cubiertos

    assert envio.entrega_parcial("recepcion_copia", "FIRMADO", False)
    assert not envio.entrega_parcial("recepcion", "FIRMADO", True)      # con él pasó a ENVIADO: ya lo avisa el estado
    assert not envio.entrega_parcial("recepcion", "ENVIADO", False)     # eso es el cargo tardío
    assert not envio.entrega_parcial("firmado", "FIRMADO", False)
    copias = envios.copias_como_destinos(CAMPOS)
    assert [(c.clave, c.nombre) for c in copias] == [(DREA, "")] and "Educación" in copias[0].institucion
    persona = envios.copias_como_destinos({"con_copia": "Señora:\nAna Quispe Huamán\nDirectora Regional de Educación"})
    assert persona[0].nombre == "Ana Quispe Huamán" and persona[0].cargo == "Directora Regional de Educación"
    # El envío a una copia no cubre al destinatario.
    c = {"recepciones": [], "envios": [{"clave": DREA, "estado": "enviado", "rol": "copia"}]}
    assert cubiertos(c, 1) == 0
    assert cubiertos({"recepciones": [], "envios": [{"clave": "Wilfredo Oscorima Núñez", "estado": "enviado", "rol": "destinatario"}]}, 1) == 1


def test_la_ruta_de_cada_destino_para_el_laboratorio():
    lista = d.de_campos(CAMPOS)
    cargos = [{"id": 2, "categoria": "recepcion_copia", "etiqueta": DREA, "fecha_recepcion": "2026-11-11", "medio": "mesa_partes",
               "expediente": "2026-0017518", "nombre": "CR-2.pdf"}]
    acts = [{"id": 5, "fecha": "2026-11-12", "clase": "derivacion", "texto": "Remitido", "destino": DREA, "oficina": "DREA-DIRECCION",
             "confirmada": True},
            {"id": 6, "fecha": "2026-11-12", "clase": "nota", "texto": "por ver", "destino": DREA, "confirmada": False}]
    gore, drea = d.situacion(lista, cargos, acts, hoy="2026-11-14")
    assert gore["ruta"]["sin_informacion"] and gore["lista"] == []
    # El cargo cuenta como la recepción: recepción (11/11, 1 día) → derivación (12/11, 2 días hasta hoy).
    assert [e["clase"] for e in drea["ruta"]["etapas"]] == ["recepcion", "derivacion"]
    assert [e["dias"] for e in drea["ruta"]["etapas"]] == [1, 2] and drea["ruta"]["actual"]["oficina"] == "DREA-DIRECCION"
    assert drea["por_confirmar"] == 1 and [m["id"] for m in drea["lista"]] == [6, 5]
    # Sin `hoy`, lo de siempre (la fila «Después del envío»).
    assert "ruta" not in d.situacion(lista, cargos, acts)[1]


def test_sin_cc_las_copias_no_son_destinos():
    """El caso del 2026-12-11 (oficio 0283): el documento sale sin c.c. (`fmt_copia_mostrar='no'`) y su campo de copias
    sigue escrito; el cargo del destinatario, entregado por correo, quedó tres veces en el Presidente de la Mesa
    Directiva, porque el correo decía «Complejo Arqueológico Wari» y la copia traía esas palabras."""
    campos = {"destinatario_nombre": "Ana Ejemplo Uno", "destinatario_cargo": "Directora de Cultura",
              "con_copia": "Señor:\nJuan Ejemplo Dos\nOficial mayor\nSeñor:\nLuis Ejemplo Tres\n"
                           "Presidente de la Mesa Directiva Con copia a la jefatura del complejo arqueológico Wari."}
    correo = "De: despacho\nAsunto: Solicita reunión sobre el Complejo Arqueológico Wari\nEnviado el 11/12/2026"
    # Con las copias a la vista ya no se propone a quien no devuelve cargo…
    assert [x["devuelve_cargo"] for x in d.de_campos(campos)] == [True, False, False]
    assert d.sugerir(correo, d.de_campos(campos)) is None
    # …y sin c.c. el único destino es el destinatario.
    oculto = {**campos, "fmt_copia_mostrar": "no"}
    assert [(x["clave"], x["rol"]) for x in d.de_campos(oculto)] == [("Ana Ejemplo Uno", "destinatario")]
    assert d.sugerir(correo, d.de_campos(oculto)) is None


def test_un_documento_por_varios_canales():
    """2026-12-11 (Edison: «enviar un documento por sus diferentes canales y registrar la constancia de cada uno; no
    siempre por todos»): el mismo destinatario con varios cargos es UN destinatario cubierto; su expediente es el del
    cargo que lo trae (la mesa de partes) aunque después suba el del correo; y el aviso dice todos los canales."""
    from qillqasqa.servicios.adjuntos import constancias, cubiertos

    GORE = "Wilfredo Oscorima Núñez"
    dos = {"recepciones": [{"etiqueta": GORE, "fecha": "2026-12-10"}, {"etiqueta": GORE, "fecha": "2026-12-11"}], "envios": []}
    assert cubiertos(dos, 2) == 1 and constancias(dos, 2) == 1        # antes 2: el oficio pasaba a ENVIADO sin el segundo
    assert cubiertos(dos, 1) == 1 and constancias(dos, 1) == 1
    # El envío declarado por otro canal al mismo destinatario no suma otro; el del segundo destinatario, sí.
    mas = {**dos, "envios": [{"clave": GORE, "estado": "enviado", "rol": "destinatario"},
                             {"clave": "Otra Persona", "estado": "enviado", "rol": "destinatario"}]}
    assert cubiertos(mas, 2) == 2 and constancias(mas, 2) == 1
    # Los cargos sin etiqueta (subidos en lote) cuentan cada uno, sin pasar del total.
    assert cubiertos({"recepciones": [{"etiqueta": ""}, {"etiqueta": ""}, {"etiqueta": ""}], "envios": []}, 2) == 2
    assert cubiertos({"recepciones": [], "envios": []}, 1) == 0

    lista = d.de_campos(CAMPOS)
    cargos = [
        {"id": 1, "categoria": "recepcion", "etiqueta": "", "fecha_recepcion": "2026-12-10", "medio": "mesa_partes", "expediente": "177347-2026", "nombre": "CR-1.pdf"},
        {"id": 2, "categoria": "recepcion", "etiqueta": "", "fecha_recepcion": "2026-12-11", "medio": "correo", "expediente": "", "nombre": "CR-1-2.pdf"},
    ]
    gore = d.situacion(lista, cargos, [], hoy="2026-12-12")[0]
    assert gore["expediente"] == "177347-2026" and gore["cargo_recepcion"]["id"] == 2
    assert [c["medio"] for c in gore["cargos"]] == ["mesa_partes", "correo"] and gore["etapa"] == "recibido"
    # La recepción del seguimiento es la primera de sus cargos (de ahí corre el plazo), no la del último subido.
    assert "2026-12-10" in str(gore["ruta"]) and "2026-12-11" not in str(gore["ruta"])

    envios = [{"clave": GORE, "estado": "enviado", "via": "whatsapp", "fecha": "2026-12-09"},
              {"clave": GORE, "estado": "confirmado", "via": "correo", "fecha": "2026-12-11"}]
    e = d.entrega(lista, cargos, envios)[0]
    assert e["entregado"] and e["como"] == "en mesa de partes, por correo y por WhatsApp" and e["fecha"] == "2026-12-10"
    assert d.entrega(lista, [], envios)[0]["como"] == "por WhatsApp y por correo"
    assert d.en_lista([]) == "" and d.en_lista(["a"]) == "a" and d.en_lista(["a", "b"]) == "a y b"
