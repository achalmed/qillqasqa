"""Plazos de respuesta de lo que el despacho pide (2026-10-22, Edison: «que el sistema haga seguimiento de 15 y 7
días de los documentos presentados… para mandar un nuevo documento de reiteración en caso no responda o venza el
plazo; no todos los documentos deben tener esta función: identificar automáticamente y también activar a mano»).

La regla es la del pedido de información del Reglamento de la Cámara de Diputados, artículo 159, literal e), segundo
párrafo (la nota normativa `pedido_informacion_art159`, `servicios/notas_normativas.py`): la entidad responde dentro de
los QUINCE días; si no, se reitera, y transcurridos SIETE días después de la reiteración el titular responde ante el
Pleno o la comisión. Los días se cuentan HÁBILES (los del Perú: «calendario.v1»), como manda la Ley 27444 para los
plazos por días; se cuentan desde que la entidad recibió el documento (su cargo de recepción) o, sin cargo, desde su
fecha, y entonces el plazo se dice estimado.

Qué documentos llevan plazo:
- solos, los que la nota normativa reconoce como pedido de información (sus tipos y su señal en el asunto o el
  cuerpo), una vez enviados;
- solos también, con los mismos quince días hábiles pero sin la norma del art. 159, los oficios enviados cuyo asunto
  pide algo (solicita, convoca, reitera, pide intervenir…) y no es una respuesta, una remisión, una justificación ni
  un aviso (2026-10-26, Edison: «los plazos no deberían ser solo para pedidos de información, sino para la mayoría de
  los documentos»); las invitaciones y las solicitudes de visita, no: su respuesta es el evento mismo (y pasado este,
  47 de agosto y septiembre salían «Vencido · Reiterar»), se activan a mano si hace falta;
- a mano, cualquiera: `plazo_legal.activo = true` (y `false` lo apaga aunque la regla lo reconozca);
- la reiteración que crea el sistema lleva siete días (`plazo_legal.reitera`).

`plazo_legal` (JSONB del documento) guarda solo lo que la persona o el sistema decidieron: `activo`, `dias`, `desde`,
`vence` (fijado a mano o leído del pegado de un prompt), `norma`, `articulo`, `reitera` (el id del original) y
`reiteraciones` (los ids de las reiteraciones). Lo demás se calcula al listar: nada que se desactualice.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from datetime import date, timedelta

from qillqasqa.servicios import notas_normativas

PLAZO_PEDIDO = 15
PLAZO_REITERACION = 7
POR_VENCER = 3   # días hábiles: desde aquí la bandeja lo marca en ámbar
NORMA = "Reglamento de la Cámara de Diputados"
ARTICULO = "159, literal e)"
NORMA_SOLICITUD = "Seguimiento de la entidad"

_NOTA = next(n for n in notas_normativas.NOTAS if n["clave"] == "pedido_informacion_art159")
_PIDE = re.compile(_NOTA["aplica"], re.I)
_REITERA = re.compile(r"^\s*reiter", re.I)
# El asunto de un oficio que pide algo a quien lo recibe, y lo que no espera respuesta aunque lo nombre («Respuesta a
# solicitud de reunión», «Atención de su pedido»), ni las invitaciones y visitas, que se responden con el evento.
# Solo el asunto: casi todo cuerpo dice «solicito» en algún párrafo.
_SOLICITA = re.compile(
    r"solicit|\bpid[eo]\b|\bpedido\b|convoc|citaci|reiter|interced|intervenci|evaluaci|reuni[oó]n|audiencia"
    r"|atenci[oó]n|\batend|articulaci|coordinaci|requer|requier|exhort|\binsta\b|cambio\s+de\s+horario|capacitaci"
    r"|instalaci|traslado|fiscaliz|dispensa", re.I)
_NO_PIDE = re.compile(
    r"^\s*(?:en\s+)?respuesta\b|\brespuesta\s+(?:complementaria\s+)?al?\b|^\s*se\s+eleva|^\s*remit|^\s*remisi[oó]n"
    r"|^\s*justifica|^\s*inform(?:a|o|ar|e)\b|^\s*comunic|^\s*cancelaci|^\s*n[uú]mero\s+no\s+utilizado|^\s*acus"
    r"|^\s*agradec|^\s*felicit|^\s*saludo|^\s*condolenc|\b(?:de|a)\s+su\s+(?:pedido|solicitud)\b"
    r"|^\s*invit|\bvisitas?\s+de\s+trabajo\b", re.I)
ENVIADOS = ("ENVIADO", "ARCHIVADO")


def es_pedido(tipo: str, texto: str, tipos: Iterable[str] | None = None) -> bool:
    """¿Es un pedido de información que espera respuesta? Los tipos y la señal de la nota del art. 159 (pura)."""
    return tipo in tuple(tipos or _NOTA["tipos"]) and bool(_PIDE.search(texto or ""))


def es_solicitud(tipo: str, asunto: str, tipos: Iterable[str] | None = None) -> bool:
    """¿Es un oficio que pide algo (una reunión, una visita, una atención) y espera respuesta? (pura)."""
    a = asunto or ""
    return tipo in tuple(tipos or _NOTA["tipos"]) and bool(_SOLICITA.search(a)) and not _NO_PIDE.search(a)


def es_reiteracion(asunto: str, plazo_legal: dict | None) -> bool:
    return bool((plazo_legal or {}).get("reitera")) or bool(_REITERA.search(asunto or ""))


def habil(d: date, no_habiles: set[str]) -> bool:
    return d.weekday() < 5 and d.isoformat() not in no_habiles


def sumar_habiles(desde: date, dias: int, no_habiles: set[str]) -> date:
    """`dias` hábiles después de `desde` (el día de la recepción no cuenta)."""
    d = desde
    while dias > 0:
        d += timedelta(days=1)
        if habil(d, no_habiles):
            dias -= 1
    return d


def habiles_entre(desde: date, hasta: date, no_habiles: set[str]) -> int:
    """Días hábiles de `desde` (excluido) a `hasta` (incluido); negativo si `hasta` es anterior."""
    if hasta == desde:
        return 0
    paso, a, b = (1, desde, hasta) if hasta > desde else (-1, hasta, desde)
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if habil(d, no_habiles):
            n += 1
    return n * paso


_FECHA_LARGA = re.compile(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+del?\s+(\d{4})", re.I)


def _fecha(v) -> date | None:
    """ISO o, como la escribieron los documentos incorporados de agosto, «04 de agosto del 2026» (sin ella, el OM 11,
    un pedido enviado, se quedaba sin plazo)."""
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        pass
    m = _FECHA_LARGA.search(str(v))
    if m and (mes := m.group(2).lower().replace("setiembre", "septiembre")) in MESES:
        try:
            return date(int(m.group(3)), MESES.index(mes) + 1, int(m.group(1)))
        except ValueError:
            return None
    return None


def calcular(
    *,
    tipo: str,
    asunto: str,
    texto: str,
    estado: str,
    plazo_legal: dict | None,
    recepcion: str | None,
    fecha_documento: str | None,
    respondido: bool,
    reiteraciones: list[dict],
    hoy: date,
    no_habiles: set[str],
    tipos_pedido: Iterable[str] | None = None,
) -> dict | None:
    """El plazo de un documento, o None si no lleva (pura). `reiteraciones`: [{id, numero, fecha}] de las reiteraciones
    ya hechas (documentos del sistema o actuaciones), la más reciente al final."""
    p = plazo_legal or {}
    manual = p.get("activo")
    reitera = es_reiteracion(asunto, p)
    pedido = es_pedido(tipo, f"{asunto} {texto}", tipos_pedido) or reitera
    auto = pedido or es_solicitud(tipo, asunto, tipos_pedido)
    if manual is False or not (manual or auto or p.get("vence")):
        return None
    if estado not in ENVIADOS and not p.get("desde"):
        return None
    dias = int(p.get("dias") or (PLAZO_REITERACION if reitera else PLAZO_PEDIDO))
    fijado, del_cargo = _fecha(p.get("desde")), _fecha(recepcion)
    desde = fijado or del_cargo
    estimado = desde is None
    desde = desde or _fecha(fecha_documento)
    desde_origen = "fijado" if fijado else "cargo" if del_cargo else "documento"
    if desde is None:
        return None
    vence = _fecha(p.get("vence")) or sumar_habiles(desde, dias, no_habiles)
    restantes = habiles_entre(hoy, vence, no_habiles)
    if respondido:
        situacion = "respondido"
    elif restantes < 0:
        situacion = "vencido"
    elif restantes <= POR_VENCER:
        situacion = "por_vencer"
    else:
        situacion = "en_plazo"
    return {
        "dias": dias,
        "desde": desde.isoformat(),
        "vence": vence.isoformat(),
        "restantes": restantes,
        "situacion": situacion,
        "estimado": estimado,
        "desde_origen": desde_origen,
        "origen": "manual" if manual else "pegado" if p.get("vence") and not auto else "reiteracion" if reitera else "automatico",
        "reitera": p.get("reitera"),
        "reiterado": bool(reiteraciones),
        "reiteraciones": reiteraciones,
        # «pedido»: el art. 159 (y su reiteración); «solicitud»: lo demás que pide algo, o lo activado a mano.
        "regla": "pedido" if pedido else "solicitud",
        "norma": p.get("norma") or (NORMA if pedido else NORMA_SOLICITUD),
        "articulo": p.get("articulo") or (ARTICULO if pedido else ""),
    }


# --- La reiteración: asunto y cuerpo, en la forma de la casa (docs/redaccion-administrativa.md §11; sin rayas) --------

MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")


def fecha_larga(iso: str) -> str:
    d = _fecha(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}" if d else ""


def asunto_reiteracion(asunto: str) -> str:
    """«Solicito información sobre X» → «Reitero el pedido de información sobre X»; si no empieza pidiendo, el
    asunto original tras «Reitero el pedido del documento de la referencia:» (pura)."""
    a = (asunto or "").strip().rstrip(".")
    m = re.match(r"(?i)solicit\w*\s+(.+)", a)
    if m:
        return f"Reitero el pedido de {m.group(1)}"
    return f"Reitero el pedido del documento de la referencia: {a}" if a else "Reitero el pedido del documento de la referencia"


def saludo(tratamiento: str) -> str:
    """«saludarlo», «saludarla» o «saludarlos», según el tratamiento del destinatario."""
    t = (tratamiento or "").lower()
    if "señores" in t or "señoras" in t:
        return "saludarlos"
    return "saludarla" if "señora" in t or "doctora" in t or "ingeniera" in t or "licenciada" in t else "saludarlo"


def cuerpo_reiteracion(*, tratamiento: str, recibido: str, vence: str, estimado: bool, expediente: str = "",
                       pedido: bool = True) -> list[str]:
    """Los párrafos del oficio de reiteración (pura). `pedido`: el original es un pedido de información (art. 159);
    si no, la reiteración no cita esa norma y se hace en ejercicio de la función de representación."""
    plural = "s" if saludo(tratamiento) == "saludarlos" else ""
    recibido_txt = f"recibido por su despacho el {fecha_larga(recibido)}" if not estimado else f"de fecha {fecha_larga(recibido)}"
    exp = f", con expediente {expediente}" if expediente else ""
    funcion = "control político y fiscalización" if pedido else "representación"
    return [
        f"Es grato dirigirme a usted{plural and 'es'} para {saludo(tratamiento)} cordialmente y, en ejercicio de la "
        f"función de {funcion}, reiterar el pedido formulado mediante el documento de la "
        f"referencia, {recibido_txt}{exp}, cuyo plazo de atención venció el {fecha_larga(vence)} sin que a la fecha "
        "se haya recibido respuesta.",
        "En tal sentido, solicito se sirva atender lo requerido a la brevedad, en consideración a lo dispuesto en el "
        "artículo 159, literal e), del Reglamento de la Cámara de Diputados." if pedido else
        "En tal sentido, solicito se sirva atender lo requerido a la brevedad.",
        f"Sin otro particular, hago propicia la oportunidad para expresarle{plural} las muestras de mi especial "
        "consideración.",
    ]


def asunto_ampliacion(documento: str) -> str:
    """El asunto del oficio que pide más tiempo para atender un documento recibido (pura)."""
    d = (documento or "").strip().rstrip(".")
    return f"Solicito ampliación de plazo para la atención del {d}" if d else "Solicito ampliación de plazo para la atención del documento de la referencia"


def cuerpo_ampliacion(*, tratamiento: str, recibido: str, vence: str, dias: int, nuevo: str) -> list[str]:
    """Los párrafos del oficio de ampliación de plazo de un documento RECIBIDO (2026-10-22, Edison: «tenemos de 7 a
    15 días para responder un documento cuando corresponda; un botón para ampliar el plazo creando un nuevo documento,
    similar a reiterar»). Sin rayas: comas (docs/redaccion-administrativa.md §4) (pura)."""
    plural = "s" if saludo(tratamiento) == "saludarlos" else ""
    recibido_txt = f", recibido por este despacho el {fecha_larga(recibido)}," if recibido else ","
    vence_txt = f" cuyo plazo de atención vence el {fecha_larga(vence)}," if vence else ""
    return [
        f"Es grato dirigirme a usted{plural and 'es'} para {saludo(tratamiento)} cordialmente y, en atención al documento "
        f"de la referencia{recibido_txt}{vence_txt} solicitar la ampliación de dicho plazo por {dias} días hábiles "
        "adicionales.",
        "La ampliación permitirá recabar y analizar la información necesaria para brindar una atención completa a lo "
        f"solicitado, la que se remitirá a más tardar el {fecha_larga(nuevo)}.",
        f"Sin otro particular, hago propicia la oportunidad para expresarle{plural} las muestras de mi especial "
        "consideración.",
    ]


# --- Lo que la bandeja necesita, en pocas consultas ---------------------------------------------------------------

def no_habiles_entre(desde: date, hasta: date, entre: Callable[[date, date], list[dict]] | None) -> set[str]:
    """Las fechas no laborables (feriados y no laborables del Perú) de un rango, por «calendario.v1» (`entre`); sin él,
    vacío (solo sábados y domingos no son hábiles)."""
    if entre is None:
        return set()
    return {f["fecha"] for f in entre(desde, hasta) if f.get("tipo") in ("feriado", "no_laborable")}


async def con_respuesta_documental(sesion, ids: list[int]) -> set[int]:
    """Los documentos de `ids` que tienen un DOCUMENTO de respuesta (2026-10-26, Edison: «solo si hay un documento de
    por medio»): un externo registrado como «Respondido por» en Gestión documental o un recibido de Mesa de Partes
    que lo contesta. La bandeja lo dice «Respondido» bajo el asunto aunque el oficio no lleve plazo."""
    from sqlalchemy import select

    from qillqasqa.modelos import DocumentoRelacion, Relacion

    if not ids:
        return set()
    con = {o for (o,) in (await sesion.execute(select(DocumentoRelacion.origen_id).where(
        DocumentoRelacion.origen_id.in_(ids), DocumentoRelacion.tipo == "respondido"))).all()}
    for (destino,) in (await sesion.execute(select(Relacion.destino).where(
            Relacion.destino.in_([f"doc:{i}" for i in ids]), Relacion.tipo == "responde",
            Relacion.origen.like("entrada:%")))).all():
        con.add(int(destino.split(":")[1]))
    return con


async def de_documentos(sesion, docs: list, recepciones: dict[int, str]) -> dict[int, dict]:
    """El plazo de cada documento de `docs` que lo lleva: {id: plazo}. `recepciones`: id → la fecha (ISO) de su primer
    cargo de recepción. Cinco consultas para toda la bandeja: respuestas (vínculos con otros documentos, recibidos
    que lo contestan, actuaciones de respuesta), reiteraciones y los tipos donde rige la nota del art. 159."""
    from sqlalchemy import or_, select
    from qillqasqa.servicios.personal import opcional

    from qillqasqa.modelos import Actuacion, Documento, DocumentoRelacion, Relacion
    from qillqasqa.servicios.lectura_documental import hoy_local
    from qillqasqa.servicios.numeracion import numero_mostrado

    candidatos = [d for d in docs if d.estado in ENVIADOS or (d.plazo_legal or {}).get("activo") or (d.plazo_legal or {}).get("desde")]
    if not candidatos:
        return {}
    ids = [d.id for d in candidatos]
    claves = [f"doc:{i}" for i in ids]
    respondidos: set[int] = set()
    for origen_id, destino_id, tipo in (await sesion.execute(
        select(DocumentoRelacion.origen_id, DocumentoRelacion.destino_id, DocumentoRelacion.tipo).where(or_(
            (DocumentoRelacion.origen_id.in_(ids)) & (DocumentoRelacion.tipo == "respondido"),
            (DocumentoRelacion.destino_id.in_(ids)) & (DocumentoRelacion.tipo == "responde"),
        )))).all():
        respondidos.add(origen_id if tipo == "respondido" else destino_id)
    for (destino,) in (await sesion.execute(
        select(Relacion.destino).where(Relacion.destino.in_(claves), Relacion.tipo == "responde"))).all():
        respondidos.add(int(destino.split(":")[1]))
    reiteradas: dict[int, list[dict]] = {}
    for a in (await sesion.execute(select(Actuacion).where(
            Actuacion.entidad.in_(claves), Actuacion.clase.in_(("respuesta", "reiteracion")),
            Actuacion.retirada_en.is_(None)))).scalars():
        if a.origen == "pegado" and a.confirmada_por is None:
            continue
        i = int(a.entidad.split(":")[1])
        if a.clase == "respuesta":
            respondidos.add(i)
        else:
            reiteradas.setdefault(i, []).append({"id": None, "numero": "", "fecha": a.fecha})
    ids_reit = {int(r) for d in candidatos for r in ((d.plazo_legal or {}).get("reiteraciones") or [])}
    if ids_reit:
        por_id = {r.id: r for r in (await sesion.execute(select(Documento).where(Documento.id.in_(ids_reit)))).scalars()}
        for d in candidatos:
            for r in (d.plazo_legal or {}).get("reiteraciones") or []:
                if (doc := por_id.get(int(r))) is not None:
                    reiteradas.setdefault(d.id, []).append({
                        "id": doc.id, "numero": numero_mostrado(doc) if doc.numero is not None else "Borrador",
                        "fecha": str((doc.campos or {}).get("fecha") or "")[:10]})
    tipos = (await notas_normativas.tipos_vigentes(sesion)).get(_NOTA["clave"])
    hoy = date.fromisoformat(hoy_local())
    calendario = opcional("calendario.v1")
    no_habiles = no_habiles_entre(hoy - timedelta(days=730), hoy + timedelta(days=120),
                                  calendario.entre if calendario is not None else None)
    salida = {}
    for d in candidatos:
        campos = d.campos or {}
        p = calcular(
            tipo=d.tipo, asunto=str(campos.get("asunto") or ""), texto=notas_normativas.texto_de(d.cuerpo or {}),
            estado=d.estado, plazo_legal=d.plazo_legal, recepcion=recepciones.get(d.id),
            fecha_documento=str(campos.get("fecha") or ""), respondido=d.id in respondidos,
            reiteraciones=sorted(reiteradas.get(d.id, []), key=lambda r: r["fecha"]), hoy=hoy, no_habiles=no_habiles,
            tipos_pedido=tipos)
        if p is not None:
            salida[d.id] = p
    return salida
