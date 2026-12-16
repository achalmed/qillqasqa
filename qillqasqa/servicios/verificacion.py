"""Qué hay que MIRAR antes de numerar un documento (Edison 2026-09-05).

La primera versión solo exigía revisar las copias (c.c.). Edison lo amplió: «la
verificación debe ser con los datos más importantes, no solo con la con copia».
Tiene razón — un asunto mal escrito o una fecha equivocada pesan tanto como una
copia de más, y el número es igual de irreversible.

Lo que se pide confirmar es lo que, si está mal, obliga a rehacer el documento
con OTRO número:

    destinatario · asunto · fecha · copias

Y se MUESTRAN, sin exigir marca, los datos que se corrigen sin perder el número
(referencia, anexo, ámbito). La diferencia importa: si el sistema obligara a
marcar quince casillas, la gente marcaría quince casillas sin leer ninguna, que
es exactamente el hábito que Edison quiere evitar.

Este módulo NO valida contenido —no sabe si el asunto es bueno— ni escribe:
arma la lista de lo que hay que mirar y con qué valor está hoy.
"""

from qillqasqa.modelos import Documento
from qillqasqa.tipos import tipo_config

# Campos que se confirman uno por uno, en el orden en que se leen en el PDF.
# El primero que exista en el tipo gana (un memorando usa «para», no
# «destinatario_nombre»).
_CLAVES_DESTINATARIO = ("destinatario_nombre", "para", "dirigido_a")

_A_CONFIRMAR = (
    ("destinatario", "A quién va", _CLAVES_DESTINATARIO),
    ("asunto", "Asunto", ("asunto", "sumilla", "sumilla_solicito")),
    ("fecha", "Fecha del documento", ("fecha",)),
)

# Se muestran para dar contexto, pero no bloquean: se corrigen después sin
# perder el número.
_INFORMATIVOS = (
    ("referencia", "Referencia"),
    ("anexo", "Anexo (Adj.)"),
    ("destinatario_cargo", "Cargo del destinatario"),
)


def _primero(campos: dict, claves: tuple[str, ...]) -> tuple[str, str]:
    """(clave, valor) del primer campo con contenido; si ninguno lo tiene,
    devuelve la primera clave y cadena vacía (para que el aviso diga qué falta).
    """
    for clave in claves:
        valor = (campos.get(clave) or "").strip()
        if valor:
            return clave, valor
    return claves[0], ""


def puntos(doc: Documento, campos: dict) -> list[dict]:
    """Los datos a confirmar antes de numerar, con su valor actual.

    `vacio` marca los que están en blanco: no se rechaza el documento por eso
    —hay oficios sin referencia y sin anexo— pero quien confirma lo ve.
    """
    esquema = {c["clave"] for c in tipo_config(doc.tipo)["campos"]}
    salida: list[dict] = []
    usadas: set[str] = set()
    for ident, etiqueta, claves in _A_CONFIRMAR:
        # Solo las claves que el tipo TIENE: confirmar un «asunto» que el acta
        # no imprime, o escribirlo en una clave que la plantilla no lee, no
        # protege nada. La solicitud va dirigida a un cargo, no a un nombre.
        disponibles = tuple(c for c in claves if c in esquema)
        if not disponibles and ident == "destinatario" and "destinatario_cargo" in esquema:
            disponibles = ("destinatario_cargo",)
        if not disponibles:
            continue
        clave, valor = _primero(campos, disponibles)
        usadas.add(clave)
        salida.append(
            {
                "id": ident,
                "etiqueta": etiqueta,
                "clave": clave,
                "valor": valor,
                "vacio": not valor,
                # Estos hay que marcarlos uno por uno para poder numerar.
                "confirmar": True,
            }
        )
    for clave, etiqueta in _INFORMATIVOS:
        if clave not in esquema or clave in usadas:
            continue
        valor = (campos.get(clave) or "").strip()
        if not valor:
            continue
        salida.append(
            {
                "id": clave,
                "etiqueta": etiqueta,
                "clave": clave,
                "valor": valor,
                "vacio": False,
                "confirmar": False,
            }
        )
    return salida


# --- Lo que el directorio dice HOY (2026-10-12, «todo vinculado, nada suelto») -----------------
# En un BORRADOR, si el destinatario o una copia está en el directorio con otro cargo (o su nombre
# se corrigió), se OFRECE el valor vigente junto al guardado; nunca se aplica solo. Lo numerado,
# firmado o enviado es historia oficial: esta revisión solo corre antes de numerar.


def _norma(texto: str) -> str:
    import unicodedata

    t = unicodedata.normalize("NFD", (texto or "").lower())
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())


def _distinto(guardado: str, vigente: str) -> bool:
    return bool((vigente or "").strip()) and " ".join((guardado or "").split()) != " ".join(vigente.split())


def unica(personas: list[dict]) -> dict | None:
    """La persona del directorio que corresponde a un nombre, si es una sola (o todas dicen lo
    mismo). Pura."""
    distintas = {(p.get("nombre"), p.get("cargo"), p.get("institucion")) for p in personas}
    return personas[0] if len(distintas) == 1 else None


def diferencias_destinatario(campos: dict, persona: dict | None) -> dict[str, str]:
    """{clave: valor del directorio} para los datos del destinatario que difieren. Pura."""
    if not persona:
        return {}
    salida = {}
    # La institución no se ofrece: el documento la escribe a su manera (forma oficial completa).
    for clave, valor in (("destinatario_nombre", persona.get("nombre")), ("destinatario_cargo", persona.get("cargo"))):
        if clave in campos and _distinto(str(campos.get(clave) or ""), str(valor or "")):
            salida[clave] = str(valor)
    return salida


def anotar_puntos(lista: list[dict], diferencias: dict[str, str], campos: dict) -> list[dict]:
    """Cada punto con `directorio` (el valor vigente) si difiere; el cargo o la institución que no
    tenían punto se agregan como informativos para poder aceptarlos. Pura."""
    rotulos = {"destinatario_cargo": "Cargo del destinatario", "destinatario_nombre": "A quién va"}
    salida = [{**p, **({"directorio": diferencias[p["clave"]]} if p["clave"] in diferencias else {})} for p in lista]
    claves = {p["clave"] for p in salida}
    for clave, vigente in diferencias.items():
        if clave not in claves:
            salida.append({"id": clave, "etiqueta": rotulos.get(clave, clave), "clave": clave,
                           "valor": str(campos.get(clave) or ""), "vacio": not campos.get(clave), "confirmar": False,
                           "directorio": vigente})
    return salida


def anotar_copias(copias: list[dict], por_nombre: dict[str, list[dict]]) -> list[dict]:
    """Cada copia con `cargo_directorio` si el directorio le da hoy otro cargo. Pura."""
    salida = []
    for c in copias:
        p = unica(por_nombre.get(_norma(c.get("nombre", "")), []))
        extra = {"cargo_directorio": p["cargo"]} if p and _distinto(c.get("cargo", ""), p.get("cargo") or "") else {}
        salida.append({**c, **extra})
    return salida


async def segun_directorio(sesion, campos: dict, lista: list[dict], copias: list[dict]) -> tuple[list[dict], list[dict]]:
    """Puntos y copias anotados con lo que el directorio dice hoy (un solo destinatario: `directorio.v1.reconocer`;
    las copias, por nombre exacto sin tildes)."""
    nombre = str(campos.get("destinatario_nombre") or "").strip()
    buscados = {_norma(c.get("nombre", "")) for c in copias if c.get("nombre")}
    if nombre and "\n" not in nombre:
        buscados.add(_norma(nombre))
    buscados.discard("")
    if not buscados:
        return lista, copias
    from qillqasqa import puertos

    # El directorio es de la plataforma: por «directorio.v1» (Qillqasqa Q4c), con la misma normalización en la base.
    por_nombre: dict[str, list[dict]] = {}
    for p in await puertos.personas_por_nombre(buscados):
        n = _norma(p["nombre"])
        if n in buscados:
            por_nombre.setdefault(n, []).append(p)
    persona = unica(por_nombre.get(_norma(nombre), [])) if nombre and "\n" not in nombre else None
    # El destinatario, con el reconocedor único del Directorio (2026-11-12): primero la ficha elegida al redactar (aunque
    # el Directorio haya corregido después su nombre o su cargo: eso es justo lo que se ofrece), si no por su nombre con el
    # criterio del Directorio. Sin ese contrato, como antes (nombre exacto).
    if nombre and "\n" not in nombre:
        from qillqasqa.servicios.destinatario_vinculo import vinculo

        persona_id, institucion_id = vinculo(campos)
        r = await puertos.reconocer(nombre, str(campos.get("destinatario_institucion") or ""), persona_id, institucion_id)
        if r is not None:
            persona = r.get("persona")
    return anotar_puntos(lista, diferencias_destinatario(campos, persona), campos), anotar_copias(copias, por_nombre)


# --- Lo demás que conviene mirar antes de numerar (2026-10-26) ------------------------------------
# Edison: «en Generar oficial debe mostrarme más información relevante a revisar antes de generar».
# No se marca ni bloquea: es el resumen de cómo saldrá el documento, con lo que pide atención en `aviso`.


async def resumen(sesion, doc: Documento, campos: dict, cuerpo: dict | None = None) -> list[dict]:
    """[{etiqueta, valor, aviso}]: el número que recibirá, cómo sale el destinatario, los adjuntos, el plazo de
    respuesta y las observaciones sin levantar."""
    from qillqasqa.latex.generador import cargo_con_entidad
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import comentarios as svc_com
    from qillqasqa.servicios import exportar_md, plazos
    from qillqasqa.servicios.numeracion import numero_siguiente

    salida: list[dict] = []

    def poner(etiqueta: str, valor: str, aviso: bool = False) -> None:
        salida.append({"etiqueta": etiqueta, "valor": valor, "aviso": aviso})

    poner("Número que recibirá", f"{await numero_siguiente(sesion, doc)} (si nadie numera otro antes)")
    if doc.tipo == "mocion":
        # La moción (2026-10-26): su clase, las firmas que exige y quién le da el número oficial. Sin plazo de
        # respuesta ni línea «Adj.»: la tramita la Cámara.
        from qillqasqa.servicios import mociones
        clase = mociones.tipo_mocion(str(campos.get("tipo_mocion") or ""))
        poner("Tipo de moción", clase["nombre"] or "sin elegir", aviso=not campos.get("tipo_mocion"))
        aviso = mociones.aviso_firmas(campos)
        n = len(mociones.firmantes(campos))
        poner("Firmas", aviso or f"{n} entre autores y adherentes", aviso=bool(aviso))
        if clase.get("nota"):
            poner("Trámite", clase["nota"])
        poner("Número oficial", "Lo da la Cámara al recibirla en el STD (anótelo con el Registro Único); el MOC es de control")
        abiertas = await svc_com.pendientes(sesion, doc.id)
        if abiertas:
            poner("Observaciones sin levantar", f"{len(abiertas)}: revíselas antes de numerar", aviso=True)
        return salida
    cargo =str(campos.get("destinatario_cargo") or "").strip()
    inst = str(campos.get("destinatario_institucion") or "").strip()
    if cargo or inst:
        poner("Así sale el cargo", cargo_con_entidad(cargo, inst) if cargo and inst else cargo or inst)
    nombres = str(campos.get("destinatario_nombre") or "").splitlines()
    if len([n for n in nombres if n.strip()]) > 1:
        poner("Destinatarios", f"{len([n for n in nombres if n.strip()])}: uno por cada cargo de recepción")
    adjuntos = await svc_adjuntos.nombres_adjuntos(sesion, doc.id)
    manuales = svc_adjuntos.nombres_manuales(campos)
    todos = svc_adjuntos.combinar_adjuntos(manuales, adjuntos)
    poner("Adjuntos (línea «Adj.»)", "; ".join(todos) if todos else "ninguno")
    p = doc.plazo_legal or {}
    asunto = str(campos.get("asunto") or campos.get("sumilla_solicito") or "")
    if p.get("activo") is False:
        poner("Plazo de respuesta", "apagado a mano: no se contará")
    elif p.get("activo") or plazos.es_pedido(doc.tipo, f"{asunto} {exportar_md.cuerpo_a_md(cuerpo or doc.cuerpo)}") \
            or plazos.es_solicitud(doc.tipo, asunto) \
            or plazos.es_reiteracion(asunto, p):
        reitera = plazos.es_reiteracion(asunto, p)
        dias = int(p.get("dias") or (plazos.PLAZO_REITERACION if reitera else plazos.PLAZO_PEDIDO))
        poner("Plazo de respuesta", f"{dias} días hábiles desde que la entidad lo reciba (la fecha del cargo)")
    else:
        poner("Plazo de respuesta", "no lleva: el documento no pide nada (puede activarse a mano en el seguimiento)")
    abiertas = await svc_com.pendientes(sesion, doc.id)
    if abiertas:
        poner("Observaciones sin levantar", f"{len(abiertas)}: revíselas antes de numerar", aviso=True)
    return salida


# --- Las alertas de la revisión (2026-12-15, Semana de Representación) ------------------------------------------------
# Salieron oficios que INVITABAN a reuniones que una comisión había pedido por Mesa de Partes (con su hora y su sede), y a
# destinatarios que no eran los titulares de su organización: un asesor recibió dos. El prompt 17 y el skill de
# documentos administrativos ya lo exigían; ahora lo mira el sistema. Una alerta no bloquea a ciegas: sale en la revisión
# antes de numerar y quien numera la marca como leída (o corrige y vuelve). Puras, salvo `alertas`.

_RE_REUNION = r"\b(reunion(es)?|mesa (de )?trabajo|mesa tecnica|audiencia|visita de trabajo|sesion de trabajo|convoca\w*)\b"
# Lo que dice «pide una reunión» en un recibido: la naturaleza que confirmó la persona al registrarlo o, sin ella, su texto.
_NATURALEZAS_REUNION = ("solicitud_reunion", "citacion")
# Qué tan atrás se busca: un pedido de reunión de hace medio año ya no es el que este oficio responde.
DIAS_PEDIDO = 120
# Cargos que no son titulares de su organización: un oficio va al titular (prompt 17, 1.4.0).
_RE_NO_TITULAR = r"^(asesor|asesora|asistente|secretari[oa] (tecnic|de despacho)|especialista|coordinador(a)? de despacho)\b"


def es_reunion(asunto: str, cuerpo_texto: str = "") -> bool:
    """El oficio trata de una reunión (la invita, la confirma o la propone). Pura."""
    import re

    return bool(re.search(_RE_REUNION, _norma(f"{asunto} {cuerpo_texto}")))


def pide_reunion(f: dict) -> bool:
    """Un recibido de la Mesa de Partes («recibidos.v1») pide una reunión. Pura."""
    import re

    if f.get("naturaleza") in _NATURALEZAS_REUNION:
        return True
    if f.get("naturaleza"):
        # La persona dijo qué es (una invitación a un evento, un pedido, una respuesta): no se adivina encima.
        return False
    texto = _norma(" ".join(str(f.get(k) or "") for k in ("asunto", "resumen", "accion_requerida")))
    return bool(re.search(_RE_REUNION, texto)) or (f.get("atencion") == "agendar" and "reun" in texto)


def _reciente(fecha: str, hoy, dias: int = DIAS_PEDIDO) -> bool:
    from datetime import date

    try:
        d = date.fromisoformat(str(fecha or "")[:10])
    except ValueError:
        return True  # sin fecha legible, se muestra: mejor un aviso de más que un oficio de más
    return (hoy - d).days <= dias


def _palabras(texto: str) -> set[str]:
    return {p for p in _norma(texto).replace(",", " ").replace(".", " ").split() if len(p) > 3}


def es_del_remitente(f: dict, destino: dict) -> bool:
    """El recibido viene de la persona o la organización a la que va el oficio. Pura.

    `destino`: persona_id, institucion_id (del Directorio, si se reconocieron), nombre, institucion y siglas (lo escrito).
    Primero por el Directorio (mismo id); si el recibido no está vinculado, por el texto: la institución escrita dentro de
    lo que dice el remitente (su nombre, su cargo o el membrete que leyó la Mesa de Partes), o sus siglas como palabra."""
    import re

    if destino.get("persona_id") and f.get("remitente_persona_id") == destino["persona_id"]:
        return True
    if destino.get("institucion_id") and f.get("remitente_institucion_id") == destino["institucion_id"]:
        return True
    remite = _norma(" ".join(str(f.get(k) or "") for k in ("remitente", "remitente_cargo", "remitente_membrete")))
    if not remite:
        return False
    inst, membrete = _norma(destino.get("institucion") or ""), _norma(f.get("remitente_membrete") or "")
    if len(inst) >= 8 and (inst in remite or (len(membrete) >= 8 and membrete in inst)):
        return True
    siglas = _norma(destino.get("siglas") or "")
    if len(siglas) >= 3 and re.search(rf"\b{re.escape(siglas)}\b", remite):
        return True
    nombre = _palabras(destino.get("nombre") or "")
    return len(nombre) >= 2 and nombre <= _palabras(remite)


def alertas_reunion(asunto: str, cuerpo_texto: str, recibidos: list[dict], destino: dict,
                    hoy) -> list[dict]:
    """Los recibidos del mismo remitente que piden una reunión y no tienen respuesta, si el oficio trata de una. Pura."""
    if not es_reunion(asunto, cuerpo_texto):
        return []
    salida = []
    for f in recibidos:
        if f.get("respuesta_documento_id") or f.get("estado") in ("archivada", "papelera", "eliminada"):
            continue
        if not (pide_reunion(f) and _reciente(f.get("fecha") or "", hoy) and es_del_remitente(f, destino)):
            continue
        nombre = f.get("registro") or f.get("documento") or f.get("nombre_original") or f"el recibido {f.get('id')}"
        de_quien = f.get("remitente_membrete") or f.get("remitente") or "el mismo remitente"
        salida.append({
            "id": f"reunion_pedida:{f.get('id')}", "tipo": "reunion_pedida", "entrada_id": f.get("id"), "registro": nombre,
            "titulo": f"Este oficio parece responder a {nombre}",
            "texto": f"{de_quien} pidió la reunión por Mesa de Partes"
                     + (f" («{str(f.get('asunto'))[:120]}»)" if f.get("asunto") else "")
                     + ". Vincúlelo en «Documentos recibidos y relacionados» y confirme la reunión con la hora y el "
                       "lugar que fijó quien la pidió, en vez de invitar."})
    return salida


def alertas_destinatario(campos: dict, reconocido: dict | None, instituciones: dict[int, dict] | None = None) -> list[dict]:
    """El destinatario que el Directorio reconoce no es de la institución escrita, está «Por confirmar» o no es el
    titular. Pura. `reconocido`: lo que devuelve «directorio.v1».reconocer ({persona, institucion, motivo});
    `instituciones`: {id: {parent_id}} para aceptar una unidad de la institución escrita (o al revés)."""
    import re

    if not reconocido or not reconocido.get("persona"):
        return []
    p, inst, motivo = reconocido["persona"], reconocido.get("institucion"), reconocido.get("motivo") or {}
    nombre = p.get("nombre") or str(campos.get("destinatario_nombre") or "")
    salida = []
    if inst and motivo.get("institucion") in ("elegida", "nombre") and p.get("institucion_id") \
            and not _misma_rama(int(p["institucion_id"]), int(inst["id"]), instituciones or {}):
        de = (instituciones or {}).get(int(p["institucion_id"]), {}).get("nombre") or "otra institución"
        salida.append({"id": "destinatario_institucion", "tipo": "destinatario_institucion",
                       "titulo": "El destinatario no es de la institución escrita",
                       "texto": f"En el Directorio, {nombre} figura en {de}, no en {inst.get('nombre')}. Coteje con una "
                                "fuente oficial con fecha antes de numerar; si no se confirma, que salga solo el cargo."})
    etiquetas = {_norma(str(e)) for e in p.get("etiquetas") or []}
    if etiquetas & {"por confirmar", "por_confirmar", "verificar"}:
        salida.append({"id": "destinatario_por_confirmar", "tipo": "destinatario_por_confirmar",
                       "titulo": "El destinatario está «Por confirmar» en el Directorio",
                       "texto": f"La ficha de {nombre} no está cotejada con una fuente oficial. Confírmela antes de "
                                "numerar o deje solo el cargo."})
    cargo = _norma(p.get("cargo") or str(campos.get("destinatario_cargo") or ""))
    if re.search(_RE_NO_TITULAR, cargo):
        salida.append({"id": "destinatario_no_titular", "tipo": "destinatario_no_titular",
                       "titulo": "El destinatario no es el titular",
                       "texto": f"{nombre} figura como «{p.get('cargo') or campos.get('destinatario_cargo')}». Un oficio "
                                "va al titular de la organización; al asesor, a lo sumo en copia."})
    return salida


def _misma_rama(a: int, b: int, instituciones: dict[int, dict]) -> bool:
    """`a` y `b` son la misma institución o una cuelga de la otra (una comisión del Congreso, una UGEL de su DRE). Pura."""
    def ancestros(i: int) -> list[int]:
        cadena, vistos = [i], {i}
        while (padre := (instituciones.get(cadena[-1]) or {}).get("parent_id")) and padre not in vistos:
            cadena.append(int(padre))
            vistos.add(int(padre))
        return cadena
    return a == b or b in ancestros(a) or a in ancestros(b)


async def alertas(doc: Documento, campos: dict, cuerpo: dict | None = None) -> list[dict]:
    """Las alertas de la revisión antes de numerar: la reunión que ya pidió alguien por Mesa de Partes y el destinatario
    que el Directorio no respalda. Sin Mesa de Partes o sin Directorio, lo que se pueda; un fallo no impide numerar."""
    import logging
    from datetime import date

    from qillqasqa import puertos
    from qillqasqa.servicios import exportar_md
    from qillqasqa.servicios.destinatario_vinculo import vinculo
    from qillqasqa.servicios.recibidos_documento import recibidos

    log = logging.getLogger("qillqa.documentos")
    nombre = str(campos.get("destinatario_nombre") or "").strip()
    institucion = str(campos.get("destinatario_institucion") or "").strip()
    if "\n" in nombre:
        nombre = ""  # varios destinatarios: cada cargo de recepción es otro caso
    salida: list[dict] = []
    reconocido = None
    try:
        persona_id, institucion_id = vinculo(campos)
        if nombre or institucion or persona_id or institucion_id:
            reconocido = await puertos.reconocer(nombre, institucion, persona_id, institucion_id)
        instituciones = {int(i.id): {"nombre": i.nombre, "parent_id": getattr(i, "parent_id", None)}
                         for i in await puertos.instituciones()} if reconocido and reconocido.get("persona") else {}
        salida += alertas_destinatario(campos, reconocido, instituciones)
    except Exception:  # noqa: BLE001 (el Directorio no impide numerar)
        log.exception("alertas: el Directorio no respondió")
    mesa = recibidos()
    if mesa is not None:
        try:
            p = (reconocido or {}).get("persona") or {}
            i = (reconocido or {}).get("institucion") or {}
            destino = {"persona_id": p.get("id"), "institucion_id": i.get("id"), "nombre": nombre,
                       "institucion": institucion or i.get("nombre") or "", "siglas": i.get("siglas") or ""}
            asunto = str(campos.get("asunto") or campos.get("sumilla_solicito") or "")
            texto = exportar_md.cuerpo_a_md(cuerpo or doc.cuerpo)
            if es_reunion(asunto, texto):
                salida += alertas_reunion(asunto, texto, await mesa.todas(), destino, date.today())
        except Exception:  # noqa: BLE001 (la Mesa de Partes no impide numerar)
            log.exception("alertas: la Mesa de Partes no respondió")
    return salida
