"""MENSAJES DE ENVÍO (2026-10-31). Edison: «no todo se envía por mesa de partes; algunos se envían por WhatsApp, por
correo o en físico», con un mensaje que el sistema prepara solo, desde los registros oficiales y nunca reescrito a mano.

Una PLANTILLA por finalidad (remisión, invitación, coordinación, respuesta, interna) es un texto con dos clases de
marcas entre llaves:

- DATOS protegidos (`DATOS`): el titular de la entidad, el documento con su número, el destinatario, su institución y
  cargo, el asunto, la referencia, el trabajador que envía (la cuenta con la que inició sesión) y su cargo. Salen del
  servidor y no se escriben a mano.
- VALORES editables (`EDITABLES`): el saludo, la presentación, el propósito, la coordinación, el agradecimiento y la
  despedida. Cada plantilla trae los suyos y la persona los ajusta antes de copiar.

Lo que va entre corchetes es una frase opcional: si alguna marca suya queda vacía, la frase entera se omite («[, mediante
el cual {proposito}]»). Las plantillas por omisión viven aquí; Administración puede cambiarlas (`qillqasqa_ajustes`,
clave `mensajes_envio`) y cada cambio sube su versión. Todo lo de este archivo es puro: lo prueba
`tests/test_mensajes_envio.py`.
"""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

# --- las marcas ------------------------------------------------------------------------------------------------------

DATOS = (
    "titular", "documento", "destinatario", "institucion", "cargo_destinatario", "asunto", "referencia",
    "trabajador", "cargo_trabajador", "reunion",
)
EDITABLES = ("saludo", "presentacion", "proposito", "coordinacion", "agradecimiento", "despedida")
# Lo que toda plantilla debe nombrar fuera de una frase opcional: sin el documento o sin quien lo envía, el mensaje no
# dice qué se manda ni quién lo manda.
OBLIGATORIOS = ("documento", "trabajador")

ETIQUETA_EDITABLE = {
    "saludo": "Saludo", "presentacion": "Presentación", "proposito": "Propósito", "coordinacion": "Coordinación",
    "agradecimiento": "Agradecimiento", "despedida": "Despedida",
}

FINALIDADES = ("remision", "invitacion", "coordinacion", "respuesta", "interna")
NOMBRE_FINALIDAD = {
    "remision": "Remisión", "invitacion": "Invitación", "coordinacion": "Coordinación", "respuesta": "Respuesta",
    "interna": "Interna",
}

_FIRMA = "[{agradecimiento}\n\n]{despedida},\n{trabajador}[\n{cargo_trabajador}]"
_PRESENTACION = "Me comunico con usted desde el despacho"

# `coordinacion_con_reunion` reemplaza a `coordinacion` cuando el documento tiene su reunión en la Agenda.
POR_OMISION: dict[str, dict] = {
    "remision": {
        "texto": "{saludo}.\n\n{presentacion} {titular} para hacerle llegar el {documento}[, mediante el cual {proposito}]. "
                 "Adjunto el documento para su conocimiento y atención.[ {coordinacion}]\n\n" + _FIRMA,
        "valores": {"presentacion": _PRESENTACION, "coordinacion": "",
                    "agradecimiento": "Agradezco de antemano su atención.", "despedida": "Saludos cordiales"},
    },
    "invitacion": {
        "texto": "{saludo}.\n\n{presentacion} {titular} para hacerle llegar el {documento}[, mediante el cual {proposito}]. "
                 "Adjunto el documento para su conocimiento y atención.[ {coordinacion}]\n\n" + _FIRMA,
        "valores": {"presentacion": _PRESENTACION,
                    "coordinacion": "Asimismo, quedo a su disposición para coordinar la fecha y el horario de la reunión.",
                    "coordinacion_con_reunion": "Asimismo, le recuerdo que la reunión está prevista para el {reunion}; "
                                                "quedo a su disposición para cualquier coordinación.",
                    "agradecimiento": "Agradezco de antemano su atención.", "despedida": "Saludos cordiales"},
    },
    "coordinacion": {
        "texto": "{saludo}.\n\n{presentacion} {titular} para coordinar lo referido al {documento}[, mediante el cual "
                 "{proposito}]. Adjunto el documento para su conocimiento.[ {coordinacion}]\n\n" + _FIRMA,
        "valores": {"presentacion": _PRESENTACION,
                    "coordinacion": "Le agradeceré indicarme la fecha y el horario que le resulten convenientes.",
                    "coordinacion_con_reunion": "Le confirmo que la reunión está prevista para el {reunion}.",
                    "agradecimiento": "Agradezco de antemano su atención.", "despedida": "Saludos cordiales"},
    },
    "respuesta": {
        "texto": "{saludo}.\n\n{presentacion} {titular} para hacerle llegar el {documento}[, en atención a {referencia}]"
                 "[, mediante el cual {proposito}]. Adjunto el documento para su conocimiento.[ {coordinacion}]\n\n" + _FIRMA,
        "valores": {"presentacion": _PRESENTACION, "coordinacion": "",
                    "agradecimiento": "Agradezco de antemano su atención.", "despedida": "Saludos cordiales"},
    },
    "interna": {
        "texto": "{saludo}.\n\n{presentacion} {titular} para remitirle el {documento}[, mediante el cual {proposito}], "
                 "para el trámite que corresponda.[ {coordinacion}]\n\n" + _FIRMA,
        "valores": {"presentacion": "Le escribo desde el despacho", "coordinacion": "",
                    "agradecimiento": "Gracias por su apoyo.", "despedida": "Atentamente"},
    },
}

_MARCA = re.compile(r"\{([a-z_]+)\}")
_OPCIONAL = re.compile(r"\[([^\[\]]*)\]")


# --- plantillas: las de aquí y las de Administración -----------------------------------------------------------------

def marcas(texto: str) -> list[str]:
    return _MARCA.findall(texto or "")


def validar(texto: str) -> list[str]:
    """Lo que está mal en una plantilla, en frases breves; [] = vale. Pura."""
    errores: list[str] = []
    if texto.count("[") != texto.count("]") or re.search(r"\[[^\]]*\[", texto):
        errores.append("Los corchetes de las frases opcionales no cierran.")
    desconocidas = sorted({m for m in marcas(texto) if m not in DATOS and m not in EDITABLES})
    if desconocidas:
        errores.append("Marcas desconocidas: " + ", ".join("{" + m + "}" for m in desconocidas) + ".")
    fuera = marcas(_OPCIONAL.sub("", texto))
    for m in OBLIGATORIOS:
        if m not in fuera:
            errores.append(f"Falta {{{m}}} fuera de los corchetes.")
    return errores


def plantillas(ajuste: dict | None) -> dict[str, dict]:
    """Las plantillas vigentes: las de aquí con lo que Administración cambió encima. Cada una:
    {clave, nombre, version, texto, valores, cambiada}. Una plantilla guardada que ya no valida se ignora. Pura."""
    ajuste = ajuste or {}
    salida: dict[str, dict] = {}
    for clave in FINALIDADES:
        base = POR_OMISION[clave]
        propia = ajuste.get(clave) if isinstance(ajuste.get(clave), dict) else {}
        texto = str(propia.get("texto") or "") or base["texto"]
        if validar(texto):
            texto, propia = base["texto"], {}
        valores = {**base["valores"], **{k: str(v) for k, v in (propia.get("valores") or {}).items()
                                         if k in EDITABLES or k == "coordinacion_con_reunion"}}
        salida[clave] = {"clave": clave, "nombre": NOMBRE_FINALIDAD[clave], "version": int(propia.get("version") or 1),
                         "texto": texto, "valores": valores,
                         "cambiada": bool(propia.get("texto") or propia.get("valores"))}
    return salida


def guardar(ajuste: dict | None, clave: str, texto: str, valores: dict) -> dict:
    """El ajuste con la plantilla `clave` cambiada y su versión subida. Lanza ValueError si no vale. Pura."""
    if clave not in FINALIDADES:
        raise ValueError("Esa finalidad no existe.")
    errores = validar(texto)
    if errores:
        raise ValueError(" ".join(errores))
    ajuste = dict(ajuste or {})
    anterior = ajuste.get(clave) if isinstance(ajuste.get(clave), dict) else {}
    ajuste[clave] = {
        "texto": texto,
        "valores": {k: str(v) for k, v in (valores or {}).items() if k in EDITABLES or k == "coordinacion_con_reunion"},
        "version": int(anterior.get("version") or 1) + 1,
    }
    return ajuste


def restaurar(ajuste: dict | None, clave: str) -> dict:
    """El ajuste sin los cambios de `clave` (vuelve a la de aquí), conservando la cuenta de versiones. Pura."""
    ajuste = dict(ajuste or {})
    anterior = ajuste.get(clave) if isinstance(ajuste.get(clave), dict) else {}
    if anterior:
        ajuste[clave] = {"version": int(anterior.get("version") or 1) + 1}
    return ajuste


# --- componer el mensaje ---------------------------------------------------------------------------------------------

def _llenar(texto: str, todo: dict[str, str], clase: dict[str, str]) -> list[dict]:
    """Un tramo de plantilla (ya sin corchetes) en partes {t, c}: c = '' (texto fijo), 'dato' o 'editable'."""
    partes: list[dict] = []
    pos = 0
    for m in _MARCA.finditer(texto):
        if m.start() > pos:
            partes.append({"t": texto[pos:m.start()], "c": ""})
        valor = (todo.get(m.group(1)) or "").strip()
        if valor:
            partes.append({"t": valor, "c": clase.get(m.group(1), "")})
        pos = m.end()
    if pos < len(texto):
        partes.append({"t": texto[pos:], "c": ""})
    return partes


# Las marcas de negrita mientras se limpia (los datos se marcan; las reglas las conservan): `_INI` dato `_FIN`.
_INI, _FIN = "\x01", "\x02"


def _solo_marcas(m: re.Match) -> str:
    return "".join(c for c in m.group(0) if c in (_INI, _FIN))


def _limpiar(t: str) -> str:
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" +([,.;:])", r"\1", t)
    # «Buenas tardes.» + «.» → un punto (la elipsis «…» no se toca); una marca entre los dos no lo impide.
    t = re.sub(r"\.([\s\x01\x02]*\.)+(?!\.)", lambda m: "." + _solo_marcas(m), t)
    t = re.sub(r",[\s\x01\x02]*,", lambda m: "," + _solo_marcas(m), t)
    t = re.sub(r" *\n *", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def componer(texto: str, datos: dict[str, str], valores: dict[str, str]) -> dict:
    """El mensaje de una plantilla con sus datos y valores: {texto, partes, whatsapp, html}. `partes` es lo mismo en
    tramos, para que la pantalla pinte los datos protegidos aparte; `whatsapp` y `html`, lo mismo con esos datos en
    negrita. Una frase opcional se omite si alguna de sus marcas queda vacía. Pura."""
    todo = {**{k: str(v or "") for k, v in valores.items() if k in EDITABLES},
            **{k: str(v or "") for k, v in datos.items() if k in DATOS}}
    clase = {**{k: "editable" for k in EDITABLES}, **{k: "dato" for k in DATOS}}

    def opcional(m: re.Match) -> str:
        dentro = m.group(1)
        return dentro if all((todo.get(n) or "").strip() for n in marcas(dentro)) else ""

    plano = _OPCIONAL.sub(opcional, texto)
    partes = _llenar(plano, todo, clase)
    final = _limpiar("".join(p["t"] for p in partes))
    marcado = _limpiar("".join(f"{_INI}{p['t']}{_FIN}" if p["c"] == "dato" else p["t"] for p in partes))
    if marcado.replace(_INI, "").replace(_FIN, "") != final:   # nunca debería: sin negritas antes que un texto distinto
        marcado = final
    # Las partes con el mismo limpiado en el texto fijo (los espacios dobles que deja una marca vacía).
    limpias: list[dict] = []
    for p in partes:
        t = p["t"] if p["c"] else re.sub(r"[ \t]+", " ", p["t"])
        if limpias and not p["c"] and not limpias[-1]["c"]:
            limpias[-1]["t"] += t
        else:
            limpias.append({"t": t, "c": p["c"]})
    return {"texto": final, "partes": limpias, "whatsapp": marcado.replace(_INI, "*").replace(_FIN, "*"),
            "html": como_html(marcado)}


# --- con formato: lo que pone el sistema va en negrita también al copiar (2026-10-31) --------------------------------
# Edison: «al copiar el mensaje, las negritas se pierden». WhatsApp las escribe con asteriscos (`*negrita*`); el correo
# y Word las reciben en HTML (el portapapeles lleva las dos formas: `text/html` y `text/plain`).

def como_html(marcado: str) -> str:
    """El mensaje (con sus datos marcados) en HTML para pegar en un correo o en Word: un párrafo por bloque, `<br>` por
    salto y `<b>` en los datos. Pura."""
    from html import escape

    cuerpo = escape(marcado).replace(_INI, "<b>").replace(_FIN, "</b>")
    return "".join(f"<p>{p.replace(chr(10), '<br>')}</p>" for p in cuerpo.split("\n\n"))


# --- con qué nombre firma quien envía (2026-10-31) -------------------------------------------------------------------
# Edison quiere el suyo como «segundo nombre + primer apellido». Las formas salen de los nombres y los apellidos de la
# cuenta (no se escriben a mano); cada cuenta elige la suya y se recuerda.

_PARTICULAS = {"de", "del", "la", "las", "los", "y", "da", "das", "do", "dos", "san", "santa", "van", "von"}


def _palabras(texto: str) -> list[str]:
    """Nombres o apellidos en piezas, con las partículas pegadas a lo que sigue: «María del Carmen» → [María, del
    Carmen]; «De la Cruz Pérez» → [De la Cruz, Pérez]. Pura."""
    piezas: list[str] = []
    pendiente: list[str] = []
    for p in (texto or "").split():
        pendiente.append(p)
        if p.lower() not in _PARTICULAS:
            piezas.append(" ".join(pendiente))
            pendiente = []
    if pendiente:
        piezas.append(" ".join(pendiente))
    return piezas


def separar_nombre(nombres: str, apellidos: str, completo: str) -> tuple[str, str]:
    """(nombres, apellidos) de una cuenta: los suyos o, sin apellidos, lo que sigue a los nombres en el nombre completo
    (el sistema lo arma como «nombres apellidos»). Pura."""
    nombres, apellidos, completo = (" ".join((x or "").split()) for x in (nombres, apellidos, completo))
    if not apellidos and nombres and completo.lower().startswith(nombres.lower() + " "):
        apellidos = completo[len(nombres):].strip()
    return nombres, apellidos


FIRMAS = ("completo", "segundo", "corto", "nombres", "apellidos")


def formas_de_firma(nombres: str, apellidos: str, completo: str) -> list[dict]:
    """Las formas del nombre de quien envía, sin repetidas: [{clave, texto}]. «completo» siempre va primero. Pura."""
    nombres, apellidos = separar_nombre(nombres, apellidos, completo)
    n, a = _palabras(nombres), _palabras(apellidos)
    completo = " ".join(completo.split()) or " ".join(x for x in (nombres, apellidos) if x)
    candidatas = {"completo": completo}
    if n and a:
        if len(n) > 1:
            candidatas["segundo"] = f"{n[1]} {a[0]}"
        candidatas["corto"] = f"{n[0]} {a[0]}"
        if len(n) > 1:
            candidatas["nombres"] = f"{' '.join(n)} {a[0]}"
        if len(a) > 1:
            candidatas["apellidos"] = f"{n[0]} {' '.join(a)}"
    salida: list[dict] = []
    for clave in FIRMAS:
        texto = candidatas.get(clave, "")
        if texto and all(x["texto"] != texto for x in salida):
            salida.append({"clave": clave, "texto": texto})
    return salida


def firma_de(formas: list[dict], clave: str) -> dict:
    """La forma elegida o, si ya no existe (la cuenta cambió de nombre), la completa. Pura."""
    return next((f for f in formas if f["clave"] == clave), formas[0] if formas else {"clave": "completo", "texto": ""})


# --- lo que cada cuenta cambia en el formulario se recuerda (2026-10-31) ---------------------------------------------
# Edison: «lo que se cambie, actualice o mejore en el formulario debe mantenerse para los documentos siguientes». Se
# guarda por cuenta (`qillqasqa_ajustes`, clave `mensajes_envio_cuenta:<id>`): la firma y, por finalidad, cada valor que
# difiere de la plantilla. El propósito es de cada documento y no se recuerda; la coordinación que nombra la reunión de
# un documento, tampoco.

RECORDABLES = ("saludo", "presentacion", "coordinacion", "agradecimiento", "despedida")


def preferencias(valor) -> dict:
    """{firma, valores: {finalidad: {campo: texto}}} limpio. Pura."""
    v = valor if isinstance(valor, dict) else {}
    firma = str(v.get("firma") or "")
    valores = {}
    for f, campos in (v.get("valores") or {}).items():
        if f in FINALIDADES and isinstance(campos, dict):
            limpios = {k: str(t)[:1000] for k, t in campos.items() if k in RECORDABLES and isinstance(t, str)}
            if limpios:
                valores[f] = limpios
    return {"firma": firma if firma in FIRMAS else "", "valores": valores}


def recordar(valor, plantilla: dict, valores: dict | None, con_reunion: bool) -> dict:
    """Las preferencias con los valores de `plantilla` puestos al día: se guarda lo que difiere de la plantilla y se
    quita lo que volvió a ser igual; `valores` vacío ({}) olvida esa finalidad (restablecer). Con reunión, la
    coordinación del documento no se guarda (se conserva la recordada). Pura."""
    prefs = preferencias(valor)
    clave = plantilla["clave"]
    if valores is None:
        return prefs
    base = dict(plantilla.get("valores") or {})
    base["saludo"] = ""
    antes = prefs["valores"].get(clave, {})
    nuevos: dict[str, str] = {}
    for k in RECORDABLES:
        if k == "coordinacion" and con_reunion:
            if k in antes:
                nuevos[k] = antes[k]
            continue
        if k in valores and str(valores[k]).strip() != str(base.get(k) or "").strip():
            nuevos[k] = str(valores[k])[:1000]
    prefs["valores"] = {**prefs["valores"], clave: nuevos} if nuevos else {
        f: c for f, c in prefs["valores"].items() if f != clave}
    return prefs


def valores_iniciales(plantilla: dict, datos: dict[str, str], proposito: str,
                      recordados: dict[str, str] | None = None) -> dict[str, str]:
    """Los valores editables con que abre la plantilla: los suyos (con lo que la cuenta cambió y se recuerda), el
    propósito propuesto y, si hay reunión registrada, la coordinación que la nombra. El saludo queda vacío salvo que la
    cuenta haya fijado uno: vacío, se pone según la hora al copiar. Pura."""
    v = dict(plantilla.get("valores") or {})
    con_reunion = v.pop("coordinacion_con_reunion", "")
    hay_reunion = bool((datos.get("reunion") or "").strip())
    v["saludo"] = ""
    for k, t in (recordados or {}).items():
        if k in RECORDABLES and not (k == "coordinacion" and hay_reunion):
            v[k] = t
    if hay_reunion and con_reunion:
        v["coordinacion"] = con_reunion.replace("{reunion}", datos["reunion"].strip())
    v["coordinacion"] = _MARCA.sub(lambda m: str(datos.get(m.group(1)) or ""), v.get("coordinacion") or "")
    v["proposito"] = proposito
    return {k: v.get(k, "") for k in EDITABLES}


# --- lo que se calcula solo ------------------------------------------------------------------------------------------

LIMA = ZoneInfo("America/Lima")


def saludo_por_hora(hora: int) -> str:
    """Buenos días hasta las 11:59, buenas tardes hasta las 18:59 y buenas noches después. Pura."""
    if 5 <= hora < 12:
        return "Buenos días"
    if 12 <= hora < 19:
        return "Buenas tardes"
    return "Buenas noches"


def saludo_ahora(ahora: datetime | None = None) -> str:
    return saludo_por_hora((ahora or datetime.now(LIMA)).astimezone(LIMA).hour)


def documento_en_texto(numero_completo: str) -> str:
    """«Oficio N°0186-2026-2027-SIGLAS» → «Oficio N.º 0186-2026-2027-SIGLAS» (la forma de un mensaje). Pura."""
    return re.sub(r"\bN\s*\.?\s*[°º]\s*", "N.º ", (numero_completo or "").strip(), count=1)


def titular_en_texto(autor: str, cargo: str) -> str:
    """«del diputado <nombre> …», «de la diputada …» o «de …» sin cargo conocido: lo que sigue a «desde el despacho».
    El cargo sale del perfil de la entidad («Diputado de la República»). Pura."""
    autor = (autor or "").strip()
    if not autor:
        return ""
    palabra = ((cargo or "").strip().split() or [""])[0].lower()
    if palabra in ("diputada", "senadora"):
        return f"de la {palabra} {autor}"
    if palabra in ("diputado", "senador", "congresista"):
        return f"del {palabra} {autor}"
    return f"de {autor}"


def _minuscula_inicial(t: str) -> str:
    t = t.strip().rstrip(".").strip()
    if len(t) > 1 and t[0].isupper() and not t[1].isupper():
        return t[0].lower() + t[1:]
    return t


# «… para invitarle a participar en …» → «se le invita a participar en …»: el propósito sale del primer párrafo que lo
# dice; si no lo dice, del asunto. Siempre queda a la vista para revisarlo.
_VERBOS_CUERPO = (
    (r"invitarl[eo]s?|invitarla", "se le invita"),
    (r"convocarl[eo]s?|convocarla", "se le convoca"),
    (r"solicitarl[eo]s?|solicitarla", "se le solicita"),
    (r"pedirl[eo]s?|pedirla", "se le pide"),
    (r"remitirl[eo]s?|remitirla", "se le remite"),
    (r"hacerl[eo]s? llegar", "se le hace llegar"),
    (r"comunicarl[eo]s?|comunicarla", "se le comunica"),
    (r"informarl[eo]s?|informarla", "se le informa"),
    (r"reiterarl[eo]s?|reiterarla", "se le reitera"),
    (r"exhortarl[eo]s?|exhortarla", "se le exhorta"),
)
_CORTE = re.compile(r"[.;](?:\s|$)")

_ASUNTO = (
    (r"invitaci[oó]n\s+a\s+(?:la\s+|una\s+)?reuni[oó]n\b(.*)", "se le invita a participar en una reunión {0}"),
    (r"invitaci[oó]n\s+(?:a|para)\s+(.*)", "se le invita a {0}"),
    (r"convocatoria\s+(?:a|para)\s+(.*)", "se le convoca a {0}"),
    (r"(?:solicitud|pedido)\s+de\s+(.*)", "se solicita {0}"),
    (r"solicit[oa]\s+(.*)", "se solicita {0}"),
    (r"remisi[oó]n\s+de\s+(.*)", "se remite {0}"),
    (r"remit[oe]\s+(.*)", "se remite {0}"),
    (r"reiteraci[oó]n\s+de\s+(.*)", "se reitera {0}"),
    (r"reiter[oa]\s+(.*)", "se reitera {0}"),
    (r"respuesta\s+a\s+(.*)", "se da respuesta a {0}"),
    (r"informe\s+(?:sobre|de)\s+(.*)", "se informa sobre {0}"),
    (r"comunicaci[oó]n\s+(?:sobre|de)\s+(.*)", "se comunica {0}"),
    (r"(?:saludo|felicitaci[oó]n)\s+(.*)", "se expresa un saludo {0}"),
)


def proposito_de_cuerpo(texto: str, limite: int = 260) -> str:
    """El propósito que dice el cuerpo («… para invitarle a …»), o ''. Pura."""
    for verbo, forma in _VERBOS_CUERPO:
        m = re.search(rf"\b(?:{verbo})\b\s*(.+)", texto or "", re.I | re.S)
        if not m:
            continue
        resto = _CORTE.split(m.group(1), maxsplit=1)[0].strip()
        resto = " ".join(resto.split())
        if not resto or len(resto) > limite:
            continue
        return f"{forma} {resto}".strip()
    return ""


def proposito_de_asunto(asunto: str) -> str:
    """El propósito que se lee en el asunto, o el asunto mismo como lo referido. Pura."""
    a = " ".join((asunto or "").split()).strip().rstrip(".")
    if not a:
        return ""
    for patron, forma in _ASUNTO:
        m = re.match(patron, a, re.I)
        if m:
            return forma.format(_minuscula_inicial(m.group(1)) if m.group(1).strip() else "").strip()
    return f"se trata lo referido a {_minuscula_inicial(a)}"


def proposito(cuerpo_texto: str, asunto: str) -> str:
    return proposito_de_cuerpo(cuerpo_texto) or proposito_de_asunto(asunto)


def finalidad_propuesta(asunto: str, proposito_texto: str, interno: bool, referencia: str = "") -> str:
    """La plantilla que mejor calza con el documento; la persona puede cambiarla. Pura."""
    if interno:
        return "interna"
    t = f"{asunto} {proposito_texto}".lower()
    if re.search(r"\binvit|\bconvoc", t):
        return "invitacion"
    if re.search(r"\bcoordina", t):
        return "coordinacion"
    if re.search(r"\brespuesta\b|\ben atenci[oó]n a\b", t) and referencia.strip():
        return "respuesta"
    return "remision"


# --- a dónde: el número de WhatsApp, el correo y el enlace -----------------------------------------------------------

def numero_whatsapp(texto: str) -> str:
    """Los dígitos para wa.me: un celular peruano (9 dígitos que empiezan en 9) va con 51; uno con +código, tal cual;
    lo demás (un fijo, un anexo), vacío. Pura."""
    t = (texto or "").strip()
    d = re.sub(r"\D", "", t)
    if len(d) == 9 and d.startswith("9"):
        return "51" + d
    if len(d) == 11 and d.startswith("519"):
        return d
    if t.startswith("+") and 8 <= len(d) <= 15:
        return d
    return ""


def es_correo(texto: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", (texto or "").strip()))


def asunto_correo(documento: str, asunto: str) -> str:
    return f"{documento}: {asunto}".strip(": ") if asunto else documento


def hora_de_lima(inicio: str) -> str:
    """Un instante ISO de la Agenda (que puede venir en UTC) en la hora de Lima, también ISO; lo que no se lee, tal
    cual. Sin esto, la reunión de las 09:00 salía «a las 14:00» (2026-10-31). Pura."""
    try:
        d = datetime.fromisoformat(inicio)
    except ValueError:
        return inicio
    return d.astimezone(LIMA).isoformat() if d.tzinfo else inicio


def fecha_reunion(inicio: str, todo_el_dia: bool = False) -> str:
    """«2026-11-12T10:00…» → «12/11/2026 a las 10:00» (o solo la fecha si es de todo el día). Pura."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?", inicio or "")
    if not m:
        return ""
    fecha = f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
    if todo_el_dia or not m.group(4):
        return fecha
    return f"{fecha} a las {m.group(4)}:{m.group(5)}"
