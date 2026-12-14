"""Seguimiento del TRÁMITE de un documento: los cuatro hitos de la ruta del
oficio y el «check verde» que indica que el proceso está completo.

Pedido de Edison 2026-09-04. La ruta real del oficio en la Cámara de Diputados
(Reglamento, arts. 31.º, 102.º, 34.º inc. i) tiene cuatro hitos verificables
dentro del sistema:

    1. GENERADO   — el documento tiene número oficial (lo asignó /generar).
    2. ENVIADO    — salió de la entidad a la entidad destinataria.
    3. CONSTANCIA — está el cargo/constancia de recepción sellada, una por
                    destinatario (mismo criterio que el n/m de la bandeja).
    4. STD        — quedó registrado en el Sistema de Trámite Documentario del
                    Congreso, con su número de expediente.

El ORDEN importa y el sistema lo hace cumplir: no se puede marcar el registro
en el STD sin tener antes la constancia de recepción (`puede_registrar_std`),
porque en Mesa de Partes / Oficialía Mayor se registra el cargo, no el oficio
suelto. Cuando los cuatro hitos están, `completo` es True: es el check verde.

Además de esos cuatro hitos —que son los del OFICIO ya nacido—, `etapas()`
devuelve la ruta COMPLETA del proceso, desde que alguien se sienta a redactar
hasta el registro en el STD (Edison 2026-09-05). Es lo que numera los botones
del sistema: cada botón lleva el número del paso que ejecuta, los pasos ya
hechos se ven atenuados y el que toca ahora, resaltado. Al entrar, cualquiera
ve por dónde empezar y qué sigue.

Este módulo NO decide estados (eso es flujo.py) ni escribe: solo LEE y calcula,
para que la bandeja, el editor y las estadísticas usen exactamente el mismo
criterio.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import Documento
from qillqasqa.servicios import ambito as svc_ambito
from qillqasqa.servicios import minimos

# Estados en los que el documento ya salió de la entidad hacia la entidad.
# ARCHIVADO no basta por sí solo (se puede archivar un borrador): exige que el
# documento esté numerado y tenga al menos una constancia.
_ESTADOS_ENVIADO = {"ENVIADO", "OBSERVADO_ENVIADO"}

# Etiqueta de cada hito, en el orden de la ruta.
HITOS = ("generado", "enviado", "constancia", "std")
ETIQUETA_HITO = {
    "generado": "Generado y numerado",
    "enviado": "Enviado a la entidad",
    "constancia": "Constancia de recepción",
    "std": "Registrado en el STD del Congreso",
}


def destinatarios(doc: Documento) -> list[str]:
    """Destinatarios del documento (mismo criterio que la bandeja y envio.py):
    líneas «Nombre — Cargo» de `destinatario_nombre`, tomando lo anterior a
    « — ». Tolera un valor que no es texto (una lista guardada por un script
    tumbó el GET de cada documento el 2026-10-26): la lista cuenta como sus
    líneas y cualquier otro valor, como su texto."""
    from qillqasqa.servicios.destinos import principales

    return principales(doc.campos)


def estado(
    doc: Documento,
    firmado_id: int | None,
    recepciones: int,
    ambito: str = svc_ambito.EXTERNO,
) -> dict:
    """Los hitos de un documento, ya con sus adjuntos contados.

    `firmado_id` y `recepciones` vienen de `adjuntos.por_categoria` (una sola
    consulta para toda la bandeja). Devuelve el dict que consume el frontend.

    Los hitos que APLICAN dependen del ámbito (Edison 2026-09-05): un documento
    INTERNO circula por el STD del Congreso y no devuelve cargo sellado, así
    que la constancia no cuenta para darlo por completo. Uno EXTERNO sí la
    necesita: es la única prueba de que la entidad lo recibió.
    """
    requeridas = max(1, len(destinatarios(doc)))
    generado = doc.numero is not None
    con_constancia = recepciones >= requeridas
    std = bool(doc.std_registrado)
    interno = ambito == svc_ambito.INTERNO
    enviado = doc.estado in _ESTADOS_ENVIADO or (
        doc.estado == "ARCHIVADO" and generado and (recepciones > 0 or (interno and std))
    )
    hitos = {
        "generado": generado,
        "enviado": enviado,
        "constancia": con_constancia,
        "std": std,
    }
    # En los internos la constancia queda fuera de la cuenta: ni suma ni falta.
    aplican = [h for h in HITOS if not (interno and h == "constancia")]
    hechos = sum(1 for h in aplican if hitos[h])
    return {
        **hitos,
        "ambito": ambito,
        "ambito_automatico": svc_ambito.es_automatico(doc),
        # Qué hitos cuentan para este documento (el frontend pinta solo esos).
        "hitos_aplicables": aplican,
        # Detalle del avance de constancias (n/m), para el tooltip.
        "recepciones": recepciones,
        "recepciones_requeridas": requeridas,
        "firmado": firmado_id is not None,
        "hechos": hechos,
        "total": len(aplican),
        # El check verde: la ruta documental está completa.
        "completo": hechos == len(aplican),
        # Siguiente paso pendiente (lo que el usuario debe hacer ahora).
        "siguiente": next((h for h in aplican if not hitos[h]), ""),
        "std_numero": doc.std_numero or "",
        "std_fecha": doc.std_fecha or "",
        # El n.º que le dio la entidad destinataria (leído del cargo o escrito a mano).
        "expediente_entidad": doc.expediente_entidad or "",
    }


# --------------------------------------------------------------------------
# RUTA COMPLETA DEL PROCESO (los pasos numerados de la interfaz)
# --------------------------------------------------------------------------
# Los cuatro HITOS de arriba miden el oficio ya numerado. Estas ETAPAS miden
# todo el proceso de la entidad, incluidos los pasos previos que el usuario
# tiene que dar (redactar, mandar a revisar, aprobar) y la firma. El orden es
# el real: cada paso supone hecho el anterior.
#
# `accion` es la clave con la que el frontend empareja cada BOTÓN con su paso;
# si un botón no tiene etapa, simplemente no lleva número.
# Ayudas breves (Edison 2026-10-06: «breves, precisos y fáciles de entender»).
ETAPAS = (
    {
        "clave": "redactar",
        "titulo": "Redactar",
        # No hay botón numerado para este paso: el paso ES el formulario
        # (sub-numerales 1.1…1.7). «Guardar» es una acción transversal, no una
        # etapa (Edison 2026-09-05).
        "accion": "redactar",
        "ayuda": "Llene destinatario, asunto y cuerpo, y guarde.",
    },
    # Paso OPCIONAL: se puede hacer cuantas veces se quiera y no detiene el
    # flujo. Lleva número propio para que quede claro que es distinto de
    # Guardar y de Generar (Edison 2026-09-05), pero el «paso que toca» lo
    # salta si está pendiente.
    {
        "clave": "previsualizar",
        "titulo": "Vista previa",
        "accion": "previsualizar",
        "opcional": True,
        "ayuda": "Opcional: ver el PDF sin asignar número.",
    },
    {
        "clave": "revisar",
        "titulo": "Enviar a revisión",
        "accion": "revision",
        "ayuda": "Pasarlo al diputado o al asesor.",
    },
    {
        "clave": "generado",
        "titulo": "Generar oficial",
        "accion": "generar",
        "ayuda": "Asigna el número oficial. Es irreversible.",
    },
    {
        "clave": "firmado",
        "titulo": "Firmar",
        "accion": "firmado",
        "ayuda": "Suba el PDF firmado (escaneado o digital).",
    },
    {
        "clave": "enviado",
        "titulo": "Enviar",
        "accion": "enviar",
        # 2026-10-10 (Edison): el botón ABRE la mesa de partes; «enviado» lo marca el cargo. 2026-10-31: primero se
        # elige la vía (mesa de partes, WhatsApp, correo o en físico); un envío declarado también lo marca.
        "ayuda": "Elija la vía y haga el envío; queda «enviado» con el cargo o al marcarlo enviado.",
    },
    {
        "clave": "constancia",
        "titulo": "Cargo de recepción",
        "accion": "recepcion",
        "ayuda": "Suba el cargo sellado o marque que el destinatario confirmó la recepción.",
    },
    {
        "clave": "std",
        "titulo": "Registrar en el STD",
        "accion": "std",
        "ayuda": "Anote el n.º de expediente del STD (en los internos, con eso queda enviado).",
    },
)

# Estados que prueban que el documento YA salió de la mesa de redacción.
_ESTADOS_REVISADOS = {
    "EN_REVISION", "OBSERVADO", "APROBADO", "FIRMADO",
    "ENVIADO", "OBSERVADO_ENVIADO", "ARCHIVADO",
}


def _cuerpo_con_texto(cuerpo: dict | None) -> bool:
    """¿El cuerpo TipTap tiene algún texto? El borrador recién creado trae un
    párrafo VACÍO (CUERPO_VACIO), así que mirar solo `content` daba «Redactar»
    por hecho en un documento sin una sola letra (Edison 2026-09-05)."""
    pila = list((cuerpo or {}).get("content", []) or [])
    while pila:
        n = pila.pop()
        if not isinstance(n, dict):
            continue
        if n.get("type") == "text" and (n.get("text") or "").strip():
            return True
        pila.extend(n.get("content", []) or [])
    return False


def _redactado(doc: Documento) -> bool:
    """¿Está redactado? Hace falta el ASUNTO y un cuerpo con TEXTO, guardados.
    Es lo mínimo que hace de un documento algo revisable; con menos, el paso
    sigue pendiente aunque se haya guardado."""
    campos = doc.campos or {}
    asunto = (campos.get("asunto") or campos.get("sumilla_solicito") or "").strip()
    # Un documento del archivo (.tex a mano) o elaborado fuera del sistema
    # (PDF de Word) tiene el cuerpo FUERA del editor: su `cuerpo` TipTap está
    # vacío a propósito. Exigirle texto dejaba «Redactar» pendiente para
    # siempre y la ruta señalaba el paso 1 en un documento ya numerado.
    if doc.origen != "qillqa":
        return bool(asunto)
    # Sin número, lo mínimo de su tipo para pasar a revisión (servicios/minimos.py, 2026-10-29): el paso dice lo
    # mismo que su ayuda («Llene destinatario, asunto y cuerpo») y lo que exige el servidor. Un numerado conserva la
    # regla de antes: uno viejo sin destinatario no vuelve a señalar el paso 1.
    if doc.numero is None:
        return not minimos.faltantes(doc.tipo, doc.campos, doc.cuerpo)
    return bool(asunto) and _cuerpo_con_texto(doc.cuerpo)


def etapas(doc: Documento, hitos: dict) -> list[dict]:
    """La ruta completa del proceso con el avance de ESTE documento.

    Devuelve, por etapa, `hecho` (ya pasó) y `actual` (es la que toca ahora).
    El frontend numera los botones con `orden`, atenúa los `hecho` y resalta
    el `actual`. Un documento archivado no tiene «paso que toca»: el trámite
    se cortó ahí a propósito.
    """
    logrado = {
        "redactar": _redactado(doc),
        # Vista previa: hay un PDF compilado (con o sin número).
        "previsualizar": bool(doc.pdf_archivo),
        "revisar": doc.estado in _ESTADOS_REVISADOS,
        "generado": hitos["generado"],
        "firmado": hitos["firmado"],
        "enviado": hitos["enviado"],
        "constancia": hitos["constancia"],
        "std": hitos["std"],
    }
    # Un documento INTERNO no lleva el paso del cargo de recepción: su ruta
    # tiene seis pasos en vez de siete, y se renumeran para que no quede un
    # hueco (Edison 2026-09-05).
    # Un INTERNO tampoco lleva «Enviar» (2026-10-10): sale por el STD del Congreso, no por
    # una mesa de partes, y registrarlo ahí es lo que lo da por enviado.
    interno = hitos.get("ambito") == svc_ambito.INTERNO
    aplican = [e for e in ETAPAS if not (interno and e["clave"] in ("constancia", "enviado"))]
    # El primer paso pendiente es el que toca; si el documento está archivado
    # o ya terminó, no se resalta ninguno.
    # El paso que toca es el primer pendiente NO opcional: la vista previa
    # nunca «detiene» el flujo.
    pendiente = next(
        (e["clave"] for e in aplican if not logrado[e["clave"]] and not e.get("opcional")),
        "",
    )
    if doc.estado == "ARCHIVADO":
        pendiente = ""
    # Paso OBSERVADO (Edison 2026-09-05): el documento volvió atrás con una
    # observación. Se marca la etapa donde ocurrió —la revisión, o el envío si
    # fue después de enviado— para que la ruta lo diga sin abrir el panel.
    observada = (
        "revisar" if doc.estado == "OBSERVADO"
        else "enviado" if doc.estado == "OBSERVADO_ENVIADO"
        else ""
    )
    return [
        {
            **e,
            "opcional": bool(e.get("opcional")),
            "orden": i + 1,
            "hecho": logrado[e["clave"]],
            "actual": e["clave"] == pendiente,
            "estado": "observado" if e["clave"] == observada else "",
        }
        for i, e in enumerate(aplican)
    ]


def de_categoria(doc: Documento, c: dict, ambito: str) -> dict:
    """`estado()` con lo que `adjuntos.por_categoria` trae del documento: sus constancias son los cargos más los envíos
    que el destinatario confirmó por WhatsApp, correo o en persona (2026-10-31)."""
    from qillqasqa.servicios import adjuntos as svc_adjuntos

    return estado(doc, c.get("firmado"), svc_adjuntos.constancias(c, len(destinatarios(doc))), ambito)


async def de_documento(sesion: AsyncSession, doc: Documento) -> dict:
    """`estado()` para UN documento (editor y vista heredada)."""
    from qillqasqa.servicios import adjuntos as svc_adjuntos

    c = (await svc_adjuntos.por_categoria(sesion, [doc.id])).get(doc.id, {})
    ambito = svc_ambito.clasificar(doc, await svc_ambito.indice_congreso(sesion))
    hitos = de_categoria(doc, c, ambito)
    # La vista interna del documento numera sus botones con esta ruta.
    return {**hitos, "etapas": etapas(doc, hitos)}


# Lo que le falta a un oficio ya numerado, en breve (lo mismo que dice la tarjeta de la bandeja).
_FALTA = {"enviado": "Falta enviarlo", "constancia": "Falta el cargo de recepción", "std": "Falta registrarlo en el STD"}
_ANTES_DEL_NUMERO = {
    "EN_REVISION": ("en_revision", "En revisión", "Lo está viendo el revisor"),
    "APROBADO": ("aprobado", "Aprobado", "Aprobado: falta numerarlo"),
}


MEDIOS = ("mesa_partes", "correo", "whatsapp", "presencial")
TEXTO_MEDIO = {"mesa_partes": "mesa de partes", "correo": "correo", "whatsapp": "WhatsApp", "presencial": "en físico"}


def medios_de(cat: dict | None) -> list[str]:
    """POR QUÉ MEDIOS SALIÓ un documento hacia su destinatario (2026-12-13, Edison: «que me indique… por qué medios se
    envió»): primero los que tienen su cargo de recepción (su `medio`), después los solo declarados (la `via` de un
    envío marcado enviado o confirmado); sin repetir, y sin las copias. `cat` es la entrada de
    `adjuntos.por_categoria`. Un cargo de antes del 2026-10-26 no dice su medio: no suma ninguno. Pura."""
    cat = cat or {}
    con_cargo = [str(c.get("medio") or "") for c in cat.get("recepciones") or []]
    declarados = [str(e.get("via") or "") for e in cat.get("envios") or [] if e.get("rol", "destinatario") != "copia"]
    return list(dict.fromkeys(m for m in con_cargo + declarados if m in MEDIOS))


def via_previa(anteriores: list[dict]) -> dict | None:
    """LA VÍA QUE YA FUNCIONÓ con un destinatario (2026-12-13, Edison: «la recomendada debe ser la que ya se usó
    anteriormente y fue respondida»). `anteriores`: sus documentos de antes, del más nuevo al más viejo, cada uno
    {numero, fecha, medios, respondido}. Gana el más reciente RESPONDIDO que salió por algún medio conocido; si ninguno
    fue respondido, el más reciente enviado (sin recomendarlo: `respondida` falso). Devuelve {via, respondida, numero,
    fecha, usadas: {medio: veces}} o None si nunca salió nada por un medio conocido. Pura."""
    con_medio = [a for a in anteriores if a.get("medios")]
    if not con_medio:
        return None
    usadas: dict[str, int] = {}
    for a in con_medio:
        for m in a["medios"]:
            usadas[m] = usadas.get(m, 0) + 1
    elegido = next((a for a in con_medio if a.get("respondido")), con_medio[0])
    return {"via": elegido["medios"][0], "respondida": bool(elegido.get("respondido")),
            "numero": elegido.get("numero") or "", "fecha": elegido.get("fecha") or "", "usadas": usadas}


def situacion_breve(estado_doc: str, numero, hitos: dict) -> dict:
    """EN QUÉ VA un documento, en una palabra, para quien lo cita desde otro módulo (2026-12-13, Edison: «agregar el
    estado de cada documento: firmado, enviado…, de manera elegante y sutil»; lo pinta la Agenda junto a cada vínculo).
    `hitos` es lo que devuelve `estado()`. Devuelve {clave, texto, ayuda}: la `clave` es estable (la pantalla elige el
    tono con ella) y la `ayuda`, lo que le falta. Pura."""
    def con(clave: str, texto: str, ayuda: str) -> dict:
        return {"clave": clave, "texto": texto, "ayuda": ayuda}

    if estado_doc in ("OBSERVADO", "OBSERVADO_ENVIADO"):
        return con("observado", "Observado", "Tiene observaciones por atender")
    if numero is None:
        return con(*_ANTES_DEL_NUMERO.get(estado_doc, ("borrador", "Borrador", "Aún no tiene número oficial")))
    paso = f"paso {hitos.get('hechos', 0)} de {hitos.get('total', 0)}"
    falta = _FALTA.get(hitos.get("siguiente") or "", "")
    ayuda = f"{falta} ({paso})" if falta else f"Trámite en el {paso}"
    if hitos.get("completo"):
        return con("completo", "Completo", "Trámite completo: enviado, con cargo y registrado")
    if estado_doc == "ARCHIVADO":
        return con("archivado", "Archivado", "Trámite cerrado")
    if hitos.get("constancia"):
        return con("recibido", "Recibido", f"La entidad lo recibió: tiene cargo. {ayuda}")
    if hitos.get("enviado"):
        return con("enviado", "Enviado", ayuda)
    if hitos.get("firmado"):
        return con("firmado", "Firmado", ayuda)
    return con("por_firmar", "Por firmar", "Numerado: falta la firma")


def puede_registrar_std(tramite: dict) -> tuple[bool, str]:
    """¿Se puede marcar el registro en el STD? Regla de la entidad: primero la
    constancia de recepción; sin ella no hay nada que registrar.

    Devuelve (permitido, motivo). El motivo es el mensaje que ve el usuario.
    """
    if not tramite["generado"]:
        return False, "Primero genere el número oficial."
    # En un documento INTERNO el registro en el STD ES la constancia: pedirle
    # antes un cargo sellado sería pedir algo que nadie devuelve.
    if tramite.get("ambito") == svc_ambito.INTERNO:
        return True, ""
    if not tramite["constancia"]:
        # Breve (Edison 2026-10-06): el motivo sale como ayuda del botón.
        return False, (
            f"Falta el cargo de recepción ({tramite['recepciones']}/"
            f"{tramite['recepciones_requeridas']})."
        )
    return True, ""
