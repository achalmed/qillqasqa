"""ENVÍOS por WhatsApp, correo o en físico (2026-10-31; las reglas puras, en servicios/mensajes_envio.py).

Edison: «no todo se envía por mesa de partes; algunos se envían por WhatsApp, por correo o en físico; esas opciones
deben salir justo después de pulsar el botón 06 Enviar», con un mensaje que el sistema prepara desde los registros
oficiales: el titular del perfil, quien envía (la cuenta con la que inició sesión, resuelta aquí y nunca por
plantilla), el documento con su número, el destinatario con su institución y cargo, el asunto, el propósito, la
reunión si está en la Agenda, el contacto del Directorio y el PDF oficial o el firmado.

La traza es `envios_documento` (modelos.EnvioDocumento): copiar o abrir WhatsApp deja el envío «pendiente», que no
prueba nada; «enviado» y «confirmado» los declara una persona (confirmación manual). Declararlo anota la actuación y la
bitácora, y puede pasar el documento a ENVIADO (servicios/envio.py): un envío declarado cubre a su destinatario como
lo cubre un cargo, y uno confirmado cuenta como su constancia (adjuntos.constancias).
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from qillqasqa.servicios.personal import opcional
from tiqsi.puertos import Usuario

from qillqasqa import puertos
from qillqasqa.modelos import Actuacion, AjusteQillqasqa, Documento, EnvioDocumento
from qillqasqa.servicios import actuaciones, bitacora, envio
from qillqasqa.servicios import ambito as svc_ambito
from qillqasqa.servicios import matriz as svc_matriz
from qillqasqa.servicios import mensajes_envio as msj
from qillqasqa.servicios.instituciones_destino import plano
from qillqasqa.servicios.numeracion import numero_mostrado
from qillqasqa.servicios.referencias import texto_plano
from qillqasqa.tipos import asunto_de, tipo_config

CLAVE_AJUSTE = "mensajes_envio"
VIAS = ("whatsapp", "correo", "presencial")
TEXTO_VIA = {"whatsapp": "por WhatsApp", "correo": "por correo", "presencial": "en físico"}
ESTADOS = ("pendiente", "enviado", "confirmado")


# --- las plantillas ------------------------------------------------------------------------------------------------

async def ajuste(sesion: AsyncSession) -> dict:
    fila = await sesion.get(AjusteQillqasqa, CLAVE_AJUSTE)
    return dict(fila.valor) if fila else {}


async def plantillas(sesion: AsyncSession) -> dict[str, dict]:
    return msj.plantillas(await ajuste(sesion))


async def guardar_ajuste(sesion: AsyncSession, valor: dict, clave: str = CLAVE_AJUSTE) -> None:
    fila = await sesion.get(AjusteQillqasqa, clave)
    if fila is None:
        sesion.add(AjusteQillqasqa(clave=clave, valor=valor))
    else:
        fila.valor = valor


# --- lo que cada cuenta cambió y se recuerda (2026-10-31; las reglas, en mensajes_envio.py) ------------------------

def clave_cuenta(usuario_id: int) -> str:
    return f"{CLAVE_AJUSTE}_cuenta:{usuario_id}"


async def preferencias(sesion: AsyncSession, usuario_id: int) -> dict:
    fila = await sesion.get(AjusteQillqasqa, clave_cuenta(usuario_id))
    return msj.preferencias(fila.valor if fila else None)


def firmas(cuenta) -> list[dict]:
    """Las formas del nombre de la cuenta para firmar el mensaje."""
    return msj.formas_de_firma(getattr(cuenta, "nombres", "") or "", getattr(cuenta, "apellidos", "") or "",
                               getattr(cuenta, "nombre_completo", "") or "")


# --- los datos protegidos ------------------------------------------------------------------------------------------

async def _titular(sesion: AsyncSession) -> str:
    """«del diputado …»: el autor y el cargo del perfil de la entidad; sin perfil, el titular de la mesa de partes."""
    from qillqasqa.servicios.catalogos_legislativos import perfil

    p = perfil()
    autor = p.get("autor", "")
    if not autor:
        fila = await sesion.get(AjusteQillqasqa, "titular")
        d = dict(fila.valor) if fila else {}
        autor = " ".join(str(d.get(k) or "") for k in ("nombres", "apellido_paterno", "apellido_materno")).strip()
    return msj.titular_en_texto(autor, p.get("cargo", ""))


async def _reunion(doc_id: int) -> str:
    """La próxima reunión del documento en la Agenda (los eventos vinculados a `doc:N`), o ''."""
    vinculos, agenda = opcional("vinculos.v1"), opcional("agenda.v1")
    if vinculos is None or agenda is None:
        return ""
    nodo = f"doc:{doc_id}"
    ids = {int(x.split(":", 1)[1]) for v in await vinculos.de_nodo(nodo) for x in (v["origen"], v["destino"])
           if x.startswith("evento:") and x.split(":", 1)[1].isdigit()}
    hoy = datetime.now(msj.LIMA).date().isoformat()
    proximos = []
    for i in ids:
        e = await agenda.evento(i)
        inicio = msj.hora_de_lima(str((e or {}).get("inicio") or ""))
        if e and str(e.get("estado") or "") not in ("cancelado", "anulado") and inicio[:10] >= hoy:
            proximos.append((inicio, e))
    if not proximos:
        return ""
    inicio, e = min(proximos, key=lambda x: x[0])
    return msj.fecha_reunion(inicio, bool(e.get("todo_el_dia")))


def _contactos_de(personas: list, inst: dict | None) -> tuple[list[dict], list[dict]]:
    """Los números de WhatsApp y los correos del destinatario: los de sus contactos del Directorio primero, después los
    de recepción de su institución. Sin repetidos."""
    whatsapp: list[dict] = []
    correos: list[dict] = []

    def agregar(lista, clave, valor, etiqueta, origen):
        if valor and all(x[clave] != valor for x in lista):
            lista.append({clave: valor, "etiqueta": etiqueta, "origen": origen})

    for p in personas:
        nombre = getattr(p, "nombre", "") or ""
        for campo in ("celular", "celular2", "telefono"):
            agregar(whatsapp, "numero", msj.numero_whatsapp(str(getattr(p, campo, "") or "")), nombre, "persona")
        for campo in ("email", "email_alterno"):
            valor = str(getattr(p, campo, "") or "").strip()
            agregar(correos, "correo", valor if msj.es_correo(valor) else "", nombre, "persona")
    if inst:
        nombre = inst.get("siglas") or inst.get("nombre") or ""
        canal, dato = inst.get("recepcion_canal") or "", str(inst.get("recepcion_dato") or "")
        if canal == "whatsapp":
            agregar(whatsapp, "numero", msj.numero_whatsapp(dato), f"{nombre} (recepción)", "institucion")
        if canal == "correo" and msj.es_correo(dato):
            agregar(correos, "correo", dato.strip(), f"{nombre} (recepción)", "institucion")
        email = str(inst.get("email") or "").strip()
        agregar(correos, "correo", email if msj.es_correo(email) else "", nombre, "institucion")
    return whatsapp, correos


def copias_como_destinos(campos: dict | None) -> list:
    """Las copias del documento como destinos de la ventana «Enviar» (2026-11-12, Edison: «el sistema solo me mostró la
    mesa de partes del remitente principal; debería mostrarme también la de las copias»): `svc_matriz.Destino` con su
    clave (la etiqueta de su cargo), su nombre de persona si lo hay y su cargo como institución escrita. Pura."""
    from qillqasqa.servicios import copias as svc_copias

    salida = []
    for c in svc_copias.con_cargo(svc_copias.del_documento(campos)):
        nombre = c["nombre"] if c["nombre"] and not svc_matriz.parece_organizacion(c["nombre"]) else ""
        cargo = c["cargo"] if nombre else (c["cargo"] or c["nombre"])
        institucion = cargo if nombre else (c["nombre"] or c["cargo"])
        salida.append(svc_matriz.Destino(clave=c["clave"], nombre=svc_matriz.sin_tratamiento(nombre), cargo=cargo,
                                         institucion=institucion))
    return salida


async def destinos(sesion: AsyncSession, doc: Documento, usuario: Usuario) -> list[dict]:
    """Los destinatarios del documento Y sus copias (2026-11-12; `rol`), cada uno con su contacto (el vinculado a mano o
    el que se reconoce por el nombre, como la matriz de seguimiento), sus números, sus correos y si su institución tiene
    mesa de partes."""
    from qillqasqa.servicios import instituciones_destino as svc_inst

    principales = svc_matriz.destinos(doc.campos)
    copias = copias_como_destinos(doc.campos)
    lista = principales + copias
    if not lista:
        return []
    contactos = svc_matriz.Contactos.de(await puertos.contactos(usuario.id))
    idx = await svc_inst.indice(sesion)
    d = opcional("directorio.v1")
    del_directorio = await d.destinos(doc.campos or {}) if d is not None else []
    if len(del_directorio) != len(principales):
        del_directorio = [{}] * len(principales)
    # Las copias, por la lista (el Directorio no lee `con_copia`); un Directorio sin `lista` (otra versión) las deja sin mesa.
    de_copias: list[dict] = []
    if copias and d is not None:
        try:
            de_copias = await d.destinos({}, [{"nombre": c.nombre, "cargo": c.cargo, "institucion": c.institucion,
                                               "rol": "copia", "clave": c.clave} for c in copias])
        except TypeError:
            de_copias = []
    if len(de_copias) != len(copias):
        de_copias = [{}] * len(copias)
    del_directorio = list(del_directorio) + list(de_copias)
    vinculos = doc.vinculos or {}
    elegidos: list[list[int]] = []
    for dest in lista:
        org, siglas = (svc_matriz.organizacion_de_texto(dest.institucion, contactos, idx)[:2]
                       if dest.institucion else ("", ""))
        a_mano = [int(x) for x in vinculos.get(dest.clave, []) if int(x) in contactos.por_id]
        elegidos.append(a_mano or svc_matriz.elegir_contacto(dest, contactos, plano(siglas) or plano(org))[0])
    fichas = await puertos.personas({i for ids in elegidos for i in ids})
    salida = []
    for dest, ids, dd in zip(lista, elegidos, del_directorio):
        personas = [fichas[i] for i in ids if i in fichas]
        inst = dd.get("institucion") or None
        whatsapp, correos = _contactos_de(personas, inst)
        texto = ", ".join(x for x in (dest.nombre, dest.cargo) if x) or dest.institucion
        salida.append({
            "rol": "copia" if len(salida) >= len(principales) else "destinatario",
            "clave": dest.clave, "texto": texto, "nombre": dest.nombre, "cargo": dest.cargo if dest.nombre else "",
            "institucion": dest.institucion if dest.institucion != dest.cargo or not dest.nombre else "",
            "personas": [{"id": getattr(p, "id", 0), "nombre": getattr(p, "nombre", "")} for p in personas],
            "whatsapp": whatsapp, "correos": correos,
            "mesa_partes": bool(dd.get("mesa_partes")),
            "canal": (inst or {}).get("recepcion_canal") or "",
            # Su ficha de institución en el Directorio (para buscar lo enviado antes a esa entidad).
            "institucion_ficha": ({"id": inst["id"], "nombre": inst.get("nombre") or "", "siglas": inst.get("siglas") or ""}
                                  if inst and inst.get("id") else None),
        })
    return salida


def datos_protegidos(doc: Documento, dest: dict, titular: str, cuenta, reunion: str, firma: str = "") -> dict[str, str]:
    """Los datos que el mensaje no deja reescribir, para un destinatario; quien envía, con la forma de su nombre que
    eligió (`firma`, una de `firmas`; vacía, el nombre completo). Pura."""
    campos = doc.campos or {}
    return {
        "titular": titular,
        "documento": msj.documento_en_texto(numero_mostrado(doc)),
        "destinatario": dest.get("nombre") or "",
        "institucion": dest.get("institucion") or "",
        "cargo_destinatario": dest.get("cargo") or "",
        "asunto": asunto_de(doc.tipo, campos) or "",
        "referencia": str(campos.get("referencia") or "").strip(),
        "trabajador": (msj.firma_de(firmas(cuenta), firma)["texto"] if cuenta else "").strip(),
        "cargo_trabajador": (getattr(cuenta, "cargo", "") or "").strip(),
        "reunion": reunion,
    }


async def preparacion(sesion: AsyncSession, doc: Documento, usuario: Usuario) -> dict:
    """Todo lo que la ventana «Enviar» necesita para un documento, ya resuelto en el servidor."""
    from qillqasqa.servicios import vigencia

    cuenta = await puertos.cuenta(usuario.id)
    titular = await _titular(sesion)
    reunion = await _reunion(doc.id)
    prefs = await preferencias(sesion, usuario.id)
    formas = firmas(cuenta) if cuenta else []
    firma = msj.firma_de(formas, prefs["firma"])
    lista = await destinos(sesion, doc, usuario)
    # La vía que ya se usó con cada destinatario, y si por ella respondió (2026-12-13): la ventana la propone primero.
    from qillqasqa.servicios import documentos_contrato

    for d in lista:
        persona = d["personas"][0] if len(d["personas"]) == 1 else None
        try:
            d["previa"] = await documentos_contrato.via_previa(persona=persona, institucion=d.get("institucion_ficha"), excepto=doc.id)
        except Exception:  # noqa: BLE001 — sin ese dato la ventana propone como antes
            d["previa"] = None
    campos = doc.campos or {}
    asunto = asunto_de(doc.tipo, campos) or ""
    propuesto = msj.proposito(texto_plano(doc.cuerpo), asunto)
    interno = svc_ambito.clasificar(doc, await svc_ambito.indice_congreso(sesion)) == svc_ambito.INTERNO
    vigentes = await plantillas(sesion)
    finalidad = msj.finalidad_propuesta(asunto, propuesto, interno, str(campos.get("referencia") or ""))
    firmado = await vigencia.firmado_vigente(sesion, doc)
    base = {"titular": titular, "reunion": reunion}
    return {
        "documento": {
            "id": doc.id, "tipo": doc.tipo, "tipo_nombre": tipo_config(doc.tipo)["nombre"],
            "numero": numero_mostrado(doc), "numerado": doc.numero is not None, "asunto": asunto,
            # El texto del documento, para el prompt que redacta el mensaje en otra IA (con su tope).
            "texto": texto_plano(doc.cuerpo)[:6000],
            "estado": doc.estado, "interno": interno,
            "pdf": ({"url": f"/api/documentos/{doc.id}/adjuntos/{firmado.id}", "nombre": firmado.nombre_original,
                     "firmado": True, "adjunto_id": firmado.id} if firmado else
                    {"url": f"/api/documentos/{doc.id}/pdf", "nombre": "", "firmado": False, "adjunto_id": None,
                     "hay": bool(doc.pdf_archivo)}),
        },
        "remitente": {"nombre": firma["texto"], "cargo": getattr(cuenta, "cargo", "") or ""},
        # Con qué nombre firma (la forma elegida por la cuenta) y las que puede elegir.
        "firma": firma["clave"], "firmas": formas,
        "titular": titular,
        "reunion": reunion,
        "proposito": propuesto,
        "finalidad": finalidad,
        "saludo": msj.saludo_ahora(),
        "destinos": lista,
        # Cada plantilla con lo que la cuenta cambió y se recuerda (`valores`) y como viene (`fabrica`, para restablecer).
        "plantillas": [
            {"clave": p["clave"], "nombre": p["nombre"], "version": p["version"],
             "valores": msj.valores_iniciales(p, base, propuesto, prefs["valores"].get(p["clave"])),
             "fabrica": msj.valores_iniciales(p, base, propuesto),
             "recordada": bool(prefs["valores"].get(p["clave"]))}
            for p in vigentes.values()
        ],
        "etiquetas": msj.ETIQUETA_EDITABLE,
        "envios": await listar(sesion, doc.id),
    }


async def componer(sesion: AsyncSession, doc: Documento, usuario: Usuario, clave: str, finalidad: str,
                   valores: dict, firma: str = "") -> tuple[dict, dict, dict]:
    """(mensaje {texto, partes, whatsapp, html}, plantilla, destinatario) con los datos del servidor; el saludo vacío
    va según la hora. `firma` vacía: la que la cuenta eligió."""
    vigentes = await plantillas(sesion)
    plantilla = vigentes.get(finalidad) or vigentes["remision"]
    lista = await destinos(sesion, doc, usuario)
    # La clave pedida, de un destinatario o de una copia; sin ella, el primer destinatario (nunca una copia a ciegas).
    dest = next((d for d in lista if d["clave"] == clave), next((d for d in lista if d.get("rol") != "copia"), None)
                or {"clave": svc_matriz.SIN_NOMBRE})
    prefs = await preferencias(sesion, usuario.id)
    datos = datos_protegidos(doc, dest, await _titular(sesion), await puertos.cuenta(usuario.id), await _reunion(doc.id),
                             firma or prefs["firma"])
    # Lo que no viajó toma el valor de la plantilla (con lo recordado); lo que viajó vacío, se respeta (la persona
    # borró esa frase).
    base = msj.valores_iniciales(plantilla, datos, msj.proposito(texto_plano(doc.cuerpo), datos["asunto"]),
                                 prefs["valores"].get(plantilla["clave"]))
    v = {k: str((valores or {})[k] if k in (valores or {}) else base[k]) for k in msj.EDITABLES}
    if not v["saludo"].strip():
        v["saludo"] = msj.saludo_ahora()
    mensaje = msj.componer(plantilla["texto"], datos, v)
    mensaje["asunto_correo"] = msj.asunto_correo(datos["documento"], datos["asunto"])
    return mensaje, plantilla, dest


# --- la traza ------------------------------------------------------------------------------------------------------

def como_dict(e: EnvioDocumento, nombres: dict[int, str] | None = None) -> dict:
    nombres = nombres or {}
    return {
        "id": e.id, "documento_id": e.documento_id, "clave": e.destino_clave, "destinatario": e.destinatario,
        "via": e.via, "via_texto": TEXTO_VIA.get(e.via, e.via), "contacto": e.contacto, "finalidad": e.finalidad,
        "plantilla_version": e.plantilla_version, "estado": e.estado, "confirmacion": e.confirmacion,
        "texto": e.texto, "adjunto_id": e.adjunto_id,
        "creado_por": nombres.get(e.creado_por or 0, ""), "enviado_por": nombres.get(e.enviado_por or 0, ""),
        "confirmado_por": nombres.get(e.confirmado_por or 0, ""),
        "creado_en": e.creado_en.isoformat() if e.creado_en else None,
        "enviado_en": e.enviado_en.isoformat() if e.enviado_en else None,
        "confirmado_en": e.confirmado_en.isoformat() if e.confirmado_en else None,
    }


async def listar(sesion: AsyncSession, doc_id: int) -> list[dict]:
    filas = (await sesion.execute(select(EnvioDocumento).where(
        EnvioDocumento.documento_id == doc_id, EnvioDocumento.anulado_en.is_(None)).order_by(EnvioDocumento.id)
    )).scalars().all()
    ids = {i for e in filas for i in (e.creado_por, e.enviado_por, e.confirmado_por) if i}
    nombres = await puertos.nombres_de(ids) if ids else {}
    return [como_dict(e, nombres) for e in filas]


async def registrar(sesion: AsyncSession, doc: Documento, usuario: Usuario, *, clave: str, destinatario: str, via: str,
                    contacto: str = "", finalidad: str = "", plantilla_version: int = 1, texto: str = "",
                    adjunto_id: int | None = None, persona_id: int | None = None) -> EnvioDocumento:
    """El envío de ese destinatario por esa vía (el vigente, si ya hay uno) con lo último que se preparó. No cambia su
    estado: copiar otra vez un mensaje ya enviado no lo devuelve a pendiente. Sin commit."""
    e = (await sesion.execute(select(EnvioDocumento).where(
        EnvioDocumento.documento_id == doc.id, EnvioDocumento.destino_clave == clave, EnvioDocumento.via == via,
        EnvioDocumento.anulado_en.is_(None)).order_by(EnvioDocumento.id.desc()))).scalars().first()
    if e is None:
        e = EnvioDocumento(documento_id=doc.id, destino_clave=clave, via=via, estado="pendiente", creado_por=usuario.id)
        sesion.add(e)
    e.destinatario = destinatario[:300]
    e.contacto = (contacto or e.contacto or "")[:200]
    e.finalidad = finalidad or e.finalidad or ""
    e.plantilla_version = plantilla_version or e.plantilla_version or 1
    if texto:
        e.texto = texto
    e.adjunto_id = adjunto_id if adjunto_id is not None else e.adjunto_id
    e.persona_id = persona_id if persona_id is not None else e.persona_id
    await sesion.flush()
    return e


def _hoy() -> str:
    return datetime.now(msj.LIMA).date().isoformat()


async def declarar(sesion: AsyncSession, doc: Documento, e: EnvioDocumento, usuario: Usuario, estado: str) -> bool:
    """Cambia lo declarado de un envío (pendiente, enviado, confirmado o anulado) con su actuación y su bitácora; si
    con eso el documento queda entregado, pasa a ENVIADO (servicios/envio.py). Devuelve si pasó. Sin commit.

    Copiar o abrir WhatsApp no prueba el envío: «enviado» y «confirmado» solo los declara una persona, y quedan con
    `confirmacion='manual'`. Volver a pendiente o anular retira la actuación que se anotó; el estado del documento no
    retrocede solo (la regla de envio.py nunca revierte)."""
    ahora = datetime.now(timezone.utc)
    # Sin rayas en lo que se lee (contrato de voz): «Nombre, Cargo».
    quien = (e.destinatario or "el destinatario").replace(" — ", ", ") + (f" ({e.contacto})" if e.contacto else "")
    via = TEXTO_VIA.get(e.via, e.via)
    # La fuente de la actuación dice de dónde vino y permite retirarla al deshacer el envío.
    fuente = f"Ventana «Enviar», registro {e.id}"
    previas = (await sesion.execute(select(Actuacion).where(
        Actuacion.entidad == f"doc:{doc.id}", Actuacion.fuente == fuente, Actuacion.retirada_en.is_(None)))).scalars().all()
    if estado in ("pendiente", "anulado"):
        for a in previas:
            actuaciones.retirar(a)
        if estado == "anulado":
            e.anulado_en = ahora
        e.estado, e.enviado_por, e.enviado_en, e.confirmado_por, e.confirmado_en = "pendiente", None, None, None, None
        bitacora.registrar(sesion, doc.id, usuario, "envio_declarado",
                           f"{'Anuló' if estado == 'anulado' else 'Volvió a pendiente'} el envío {via} a {quien}")
        return False
    if estado not in ("enviado", "confirmado"):
        raise ValueError("Estado de envío desconocido.")
    if e.enviado_en is None:
        e.enviado_por, e.enviado_en = usuario.id, ahora
        actuaciones.crear(sesion, entidad=f"doc:{doc.id}", fecha=_hoy(), clase="envio", fuente=fuente,
                          texto=f"Enviado {via} a {quien}. Confirmación manual.", usuario=usuario)
    if estado == "confirmado" and e.confirmado_en is None:
        e.confirmado_por, e.confirmado_en = usuario.id, ahora
        actuaciones.crear(sesion, entidad=f"doc:{doc.id}", fecha=_hoy(), clase="envio", fuente=fuente,
                          texto=f"{quien[0].upper() + quien[1:]} confirmó la recepción {via}. Confirmación manual.",
                          usuario=usuario)
    if estado == "enviado" and e.confirmado_en is not None:
        e.confirmado_por, e.confirmado_en = None, None
    nuevo = e.estado != estado
    e.estado, e.confirmacion = estado, "manual"
    bitacora.registrar(sesion, doc.id, usuario, "envio_declarado",
                       f"Marcó {'confirmado por el destinatario' if estado == 'confirmado' else 'enviado'} el envío "
                       f"{via} a {quien} (confirmación manual)")
    await sesion.flush()
    pasa = await envio.verificar(sesion, doc, usuario)
    # Una entrega a un destino (2026-11-12): si con ella no se completó el envío, su aviso dice a quién ya llegó.
    if nuevo and not pasa and doc.estado in (*envio.ESTADOS_DE_ENTREGA_PARCIAL, "ENVIADO"):
        await envio.anunciar_entrega(sesion, doc, usuario, f"envio:{e.id}:{estado}", categoria=f"envio_{e.via}")
    return pasa
