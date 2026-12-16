"""La lista de cotejo de la Mesa de revisión (2026-12-15).

En la Semana de representación de diciembre salieron seis oficios con un destinatario equivocado, una hora mal puesta,
el nombre de una organización sin verificar y uno firmado sobre una versión vieja. Para verlo hubo que comparar a mano
el firmado con el vigente (`pdfsig`, `pdftotext`), abrir el escaneo del recibido y la agenda. Aquí se junta todo eso por
documento, para que la Mesa de revisión lo muestre al lado de los PDF:

- tiene número;
- está firmado, la firma es válida y cubre todo el documento (`pdfsig`: quién firmó y a qué hora);
- el firmado dice lo mismo que el PDF vigente (`validar_firmado.cotejar_con_vigente`: si se firmó otra versión, qué
  palabras cambian);
- el día, la hora y el lugar del oficio coinciden con el evento de la agenda vinculado;
- el destinatario es quien firmó el recibido al que responde (`verificacion.es_del_remitente`), y lo que el Directorio
  dice de él (`verificacion.alertas_destinatario`);
- tiene su cargo de entrega.

Cada punto: {clave, titulo, estado, detalle}, con `estado` en «bien», «revisar», «falta» o «no_aplica». No escribe nada.
Las reglas son puras (pruebas en tests/test_cotejo.py); `de_documento` junta los datos por los contratos de siempre
(«recibidos.v1», «vinculos.v1», «agenda.v1», «directorio.v1»), y lo que falta (un módulo no montado) no tumba el resto.
"""
from __future__ import annotations

import logging
import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from qillqasqa.servicios.verificacion import _norma, es_del_remitente, es_reunion

log = logging.getLogger("qillqa.cotejo")

LIMA = ZoneInfo("America/Lima")
BIEN, REVISAR, FALTA, NO_APLICA = "bien", "revisar", "falta", "no_aplica"
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre",
         "diciembre")
_MES = {m: i + 1 for i, m in enumerate(MESES)} | {"septiembre": 9}


def punto(clave: str, titulo: str, estado: str, detalle: str = "") -> dict:
    return {"clave": clave, "titulo": titulo, "estado": estado, "detalle": detalle}


# --- La firma, según pdfsig ----------------------------------------------------------------------------------------------
_MES_EN = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}


def leer_pdfsig(salida: str) -> list[dict]:
    """Las firmas que lista `pdfsig` (con LC_ALL=C): [{firmante, hora, valida, total, validacion}]. `hora`: «17/12/2026
    10:12» (pdfsig la da en la hora local del equipo, la de Lima). Pura."""
    firmas: list[dict] = []
    actual: dict | None = None
    for linea in salida.splitlines():
        t = linea.strip()
        if re.match(r"^Signature #\d+:", t):
            actual = {"firmante": "", "hora": "", "valida": False, "total": False, "validacion": ""}
            firmas.append(actual)
            continue
        if actual is None or not t.startswith("- "):
            continue
        t = t[2:]
        clave, _, valor = t.partition(": ")
        if clave == "Signer Certificate Common Name":
            actual["firmante"] = valor.strip()
        elif clave == "Signing Time":
            m = re.match(r"(\w{3})\s+(\d{1,2})\s+(\d{4})\s+(\d{1,2}):(\d{2})", valor.strip())
            if m and m.group(1).lower() in _MES_EN:
                actual["hora"] = f"{int(m.group(2)):02d}/{_MES_EN[m.group(1).lower()]:02d}/{m.group(3)} {int(m.group(4)):02d}:{m.group(5)}"
        elif clave == "Signature Validation":
            actual["validacion"] = valor.strip()
            actual["valida"] = "is valid" in valor.lower()
        elif t == "Total document signed":
            actual["total"] = True
    return firmas


def firmas_de(ruta: Path) -> list[dict] | None:
    """Las firmas del PDF (`leer_pdfsig`), o None si pdfsig no está o no pudo leerlo."""
    try:
        r = subprocess.run(["pdfsig", "-nocert", str(ruta)], capture_output=True, timeout=60,
                           env={"LC_ALL": "C", "PATH": "/usr/bin:/bin:/usr/local/bin"})
    except (OSError, subprocess.SubprocessError):
        return None
    return leer_pdfsig(r.stdout.decode("utf-8", "replace"))


def punto_firma(firmado: bool, numerado: bool, firmas: list[dict] | None) -> dict:
    """¿Está firmado, la firma es válida y cubre todo? Pura."""
    t = "Firma digital"
    if not firmado:
        return punto("firma", t, FALTA if numerado else NO_APLICA,
                     "Aún no se subió el firmado." if numerado else "Se firma después de numerar.")
    if firmas is None:
        return punto("firma", t, REVISAR, "No se pudo leer la firma del PDF (pdfsig).")
    if not firmas:
        return punto("firma", t, REVISAR, "El PDF firmado no trae firma digital.")
    f = firmas[-1]
    quien = f"{f['firmante'] or 'Sin nombre'}" + (f", el {f['hora']}" if f["hora"] else "")
    if not f["valida"]:
        return punto("firma", t, REVISAR, f"{quien}: la firma no es válida ({f['validacion'] or 'sin validación'}).")
    if not f["total"]:
        return punto("firma", t, REVISAR, f"{quien}: la firma no cubre todo el documento (se añadió algo después).")
    return punto("firma", t, BIEN, f"{quien}; válida y cubre todo el documento.")


def punto_vigente(firmado: bool, cotejo: dict | None) -> dict:
    """¿El firmado es la versión vigente? Pura. `cotejo`: lo de `validar_firmado.cotejar_con_vigente`."""
    t = "El firmado es la versión vigente"
    if not firmado:
        return punto("vigente", t, NO_APLICA, "Sin firmado.")
    if not cotejo or cotejo["estado"] == "sin_cotejo":
        return punto("vigente", t, REVISAR, (cotejo or {}).get("motivo") or "No se pudo cotejar.")
    if cotejo["estado"] == "igual":
        return punto("vigente", t, BIEN, "El texto del firmado es idéntico al del PDF vigente.")
    # Las palabras que cambian van en el aviso de la Mesa (`cotejo_firmado`), no aquí: dichas dos veces, se leen ninguna.
    return punto("vigente", t, REVISAR, cotejo["motivo"])


# --- El día, la hora y el lugar frente a la agenda ----------------------------------------------------------------------
_RE_FECHA = re.compile(r"\b(\d{1,2})\s+de\s+(" + "|".join(_MES) + r")(?:\s+(?:de|del)\s+(\d{4}))?\b")
_RE_FECHA_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_SUFIJO = r"(a\.?\s?m\.?|p\.?\s?m\.?|m\.(?!\w)|horas|hrs?\.?|h\b)"
_RE_HORA = re.compile(r"\b(\d{1,2}):(\d{2})\b\s*" + _SUFIJO + r"?")
_RE_HORA_SUELTA = re.compile(r"(?<![:.\d])\b(\d{1,2})(?:\.(\d{2}))?\s*" + _SUFIJO)


def fechas_en(texto: str) -> set[tuple[int, int]]:
    """Los (día, mes) que el texto nombra («17 de diciembre», «17/12/2026»). Pura."""
    t = _norma(texto)
    salida = {(int(d), _MES[m]) for d, m, _ in _RE_FECHA.findall(t)}
    salida |= {(int(d), int(m)) for d, m, _ in _RE_FECHA_NUM.findall(t) if 1 <= int(m) <= 12}
    return {(d, m) for d, m in salida if 1 <= d <= 31}


def _a_24(h: int, m: int, sufijo: str) -> tuple[int, int] | None:
    s = (sufijo or "").replace(" ", "").replace(".", "")
    if s == "pm" and h < 12:
        h += 12
    elif s == "am" and h == 12:
        h = 0
    elif s == "m" and h != 12:
        return None   # «m.» es el mediodía: solo con las 12
    return (h, m) if 0 <= h <= 23 and 0 <= m <= 59 else None


def horas_en(texto: str) -> set[tuple[int, int]]:
    """Las horas que el texto nombra, en 24 h («10:00 horas», «3 p. m.», «12:00 m.», «15:30 h»). Una cifra sola sin
    «:» ni sufijo no es hora (puede ser un monto o un artículo). Pura."""
    t = _norma(texto)
    salida = set()
    for h, m, s in _RE_HORA.findall(t):
        if (x := _a_24(int(h), int(m), s)) is not None:
            salida.add(x)
    for h, m, s in _RE_HORA_SUELTA.findall(t):
        if (x := _a_24(int(h), int(m or 0), s)) is not None:
            salida.add(x)
    return salida


_VACIAS = {"local", "auditorio", "sala", "calle", "avenida", "jiron", "plaza", "distrito", "provincia", "region", "peru",
           "sede", "oficina", "salon", "frente", "altura", "cuadra", "para", "esta", "este", "desde"}


def lugar_en(lugar: str, texto: str) -> float:
    """Qué parte de las palabras que distinguen el lugar de la agenda aparece en el texto (1.0 si no hay ninguna). Pura."""
    palabras = [p for p in re.findall(r"\w{4,}", _norma(lugar)) if p not in _VACIAS]
    if not palabras:
        return 1.0
    t = set(re.findall(r"\w{4,}", _norma(texto)))
    return sum(1 for p in palabras if p in t) / len(palabras)


def hora_local(valor) -> datetime | None:
    if isinstance(valor, datetime):
        return valor.astimezone(LIMA) if valor.tzinfo else valor
    try:
        d = datetime.fromisoformat(str(valor or ""))
    except ValueError:
        return None
    return d.astimezone(LIMA) if d.tzinfo else d


def comparar_con_evento(texto: str, evento: dict) -> dict:
    """Día, hora y lugar del evento frente al texto del oficio: {dia, hora, lugar} con BIEN, REVISAR o NO_APLICA y lo que
    dice cada lado. Pura."""
    inicio = hora_local(evento.get("inicio"))
    salida: dict = {}
    if inicio is None:
        return {"dia": (NO_APLICA, ""), "hora": (NO_APLICA, ""), "lugar": (NO_APLICA, "")}
    fechas = fechas_en(texto)
    dia_agenda = f"{inicio.day} de {MESES[inicio.month - 1]}"
    if (inicio.day, inicio.month) in fechas:
        salida["dia"] = (BIEN, dia_agenda)
    elif fechas:
        dice = ", ".join(f"{d} de {MESES[m - 1]}" for d, m in sorted(fechas, key=lambda x: (x[1], x[0])))
        salida["dia"] = (REVISAR, f"la agenda dice {dia_agenda}; el oficio, {dice}")
    else:
        salida["dia"] = (REVISAR, f"el oficio no nombra el día; la agenda dice {dia_agenda}")
    if evento.get("todo_el_dia"):
        salida["hora"] = (NO_APLICA, "todo el día")
    else:
        horas = horas_en(texto)
        hora_agenda = f"{inicio.hour:02d}:{inicio.minute:02d}"
        if (inicio.hour, inicio.minute) in horas:
            salida["hora"] = (BIEN, hora_agenda)
        elif horas:
            dice = ", ".join(f"{h:02d}:{m:02d}" for h, m in sorted(horas))
            salida["hora"] = (REVISAR, f"la agenda dice {hora_agenda}; el oficio, {dice}")
        else:
            salida["hora"] = (REVISAR, f"el oficio no dice la hora; la agenda, {hora_agenda}")
    lugar = str(evento.get("lugar") or "").strip()
    if not lugar:
        salida["lugar"] = (NO_APLICA, "la agenda no tiene lugar")
    elif lugar_en(lugar, texto) >= 0.5:
        salida["lugar"] = (BIEN, lugar)
    else:
        salida["lugar"] = (REVISAR, f"la agenda dice «{lugar}» y el oficio no lo nombra")
    return salida


def punto_agenda(texto: str, asunto: str, eventos: list[dict]) -> dict:
    """El evento que mejor coincide, con lo que no cuadra. Sin evento: falta si el oficio trata de una reunión. Pura."""
    t = "Día, hora y lugar como en la agenda"
    vivos = [e for e in eventos if str(e.get("estado") or "") not in ("cancelado", "anulado")]
    if not vivos:
        if es_reunion(asunto, texto):
            return punto("agenda", t, FALTA, "Trata de una reunión y no tiene un evento vinculado en la agenda.")
        return punto("agenda", t, NO_APLICA, "Sin evento en la agenda.")
    mejor = max(vivos, key=lambda e: sum(v[0] == BIEN for v in comparar_con_evento(texto, e).values()))
    c = comparar_con_evento(texto, mejor)
    mal = [f"{n}: {c[k][1]}" for k, n in (("dia", "día"), ("hora", "hora"), ("lugar", "lugar")) if c[k][0] == REVISAR]
    if mal:
        return punto("agenda", t, REVISAR, f"«{mejor.get('titulo') or 'Evento'}»: " + "; ".join(mal) + ".")
    bien = [c[k][1] for k in ("dia", "hora", "lugar") if c[k][0] == BIEN]
    return punto("agenda", t, BIEN, f"«{mejor.get('titulo') or 'Evento'}»: " + ", ".join(bien) + ".")


# --- El destinatario frente a quien firmó el recibido --------------------------------------------------------------------
def _palabras(t: str) -> set[str]:
    return {p for p in re.findall(r"\w{4,}", _norma(t))}


def punto_destinatario(campos: dict, recibidos: list[dict], reconocido: dict | None, alertas: list[dict]) -> dict:
    """¿El oficio va a quien firmó el recibido que responde? Y lo que el Directorio advierte del destinatario. Pura.
    `recibidos`: las fichas de «recibidos.v1» que este documento atiende (vínculo «responde»)."""
    t = "El destinatario es quien firmó el recibido"
    nombre = str(campos.get("destinatario_nombre") or "").strip()
    avisos = " ".join(a["titulo"] + "." for a in alertas)
    if not recibidos:
        if alertas:
            return punto("destinatario", "El destinatario, según el Directorio", REVISAR, avisos)
        return punto("destinatario", t, NO_APLICA, "No responde a un recibido.")
    p = (reconocido or {}).get("persona") or {}
    i = (reconocido or {}).get("institucion") or {}
    destino = {"persona_id": p.get("id"), "institucion_id": i.get("id"), "nombre": nombre,
               "institucion": str(campos.get("destinatario_institucion") or "") or i.get("nombre") or "",
               "siglas": i.get("siglas") or ""}
    for f in recibidos:
        firmo = ", ".join(x for x in (f.get("remitente"), f.get("remitente_cargo")) if x) or "sin remitente"
        misma_persona = (p.get("id") and f.get("remitente_persona_id") == p.get("id")) or (
            len(_palabras(nombre)) >= 2 and _palabras(nombre) <= _palabras(f.get("remitente") or ""))
        if misma_persona:
            return punto("destinatario", t, REVISAR if alertas else BIEN,
                         f"El recibido es de {firmo} ({f.get('registro') or f.get('documento') or 'sin número'})."
                         + (f" {avisos}" if alertas else ""))
    f = recibidos[0]
    firmo = ", ".join(x for x in (f.get("remitente"), f.get("remitente_cargo")) if x) or "sin remitente"
    if any(es_del_remitente(r, destino) for r in recibidos):
        return punto("destinatario", t, REVISAR,
                     f"Va a la misma organización, pero el recibido es de {firmo} y el oficio va a {nombre or 'otro'}."
                     + (f" {avisos}" if alertas else ""))
    return punto("destinatario", t, REVISAR,
                 f"El recibido es de {firmo}; el oficio va a {nombre or 'otro destinatario'}, de otra organización."
                 + (f" {avisos}" if alertas else ""))


def punto_cargo(numerado: bool, estado: str, cargos: int, total: int) -> dict:
    """¿Tiene su cargo de entrega (uno por destinatario)? Pura."""
    t = "Cargo de entrega"
    if not numerado:
        return punto("cargo", t, NO_APLICA, "Se entrega después de numerar y firmar.")
    if cargos >= max(total, 1):
        return punto("cargo", t, BIEN, "Tiene su cargo." if cargos == 1 else
                     f"{cargos} cargos" + (f" para {total} destinatarios." if total > 1 else "."))
    return punto("cargo", t, FALTA if estado in ("enviado", "recibido", "archivado") or cargos else REVISAR,
                 f"{cargos} de {max(total, 1)} destinatarios." if total > 1 or cargos else "Aún sin cargo.")


def resumen(puntos: list[dict]) -> str:
    """El peor estado de la lista: lo que se ve en la cabecera de la columna. Pura."""
    orden = {FALTA: 0, REVISAR: 1, BIEN: 2, NO_APLICA: 3}
    peor = min((p["estado"] for p in puntos), key=lambda e: orden.get(e, 9), default=NO_APLICA)
    return peor if peor != NO_APLICA else BIEN


# --- Juntar los datos de un documento -----------------------------------------------------------------------------------
async def eventos_de(doc_id: int) -> list[dict]:
    """Los eventos de la agenda vinculados al documento, con los otros documentos de cada evento (`documentos`)."""
    from qillqasqa.servicios.personal import opcional

    vinculos, agenda = opcional("vinculos.v1"), opcional("agenda.v1")
    if vinculos is None or agenda is None:
        return []
    nodo = f"doc:{int(doc_id)}"
    ids = sorted({int(x.split(":", 1)[1]) for v in await vinculos.de_nodo(nodo) for x in (v["origen"], v["destino"])
                  if x.startswith("evento:") and x.split(":", 1)[1].isdigit()})
    salida = []
    for i in ids:
        e = await agenda.evento(i)
        if not e:
            continue
        otros = sorted({int(x.split(":", 1)[1]) for v in await vinculos.de_nodo(f"evento:{i}") for x in (v["origen"], v["destino"])
                        if x.startswith("doc:") and x.split(":", 1)[1].isdigit() and x != nodo})
        inicio, fin = hora_local(e.get("inicio")), hora_local(e.get("fin"))
        salida.append({"id": e["id"], "titulo": e.get("titulo") or "", "estado": e.get("estado") or "",
                       "inicio": inicio.isoformat() if inicio else "", "fin": fin.isoformat() if fin else "",
                       "todo_el_dia": bool(e.get("todo_el_dia")), "lugar": e.get("lugar") or "",
                       "modalidad": e.get("modalidad") or "", "documentos": otros})
    return salida


async def de_documento(sesion, doc) -> dict:
    """Todo lo que la Mesa de revisión muestra de un documento: sus piezas (PDF, firmado, cargos, recibidos, eventos), la
    versión anterior para comparar y la lista de cotejo."""
    from sqlalchemy import func, select

    from qillqasqa import puertos
    from qillqasqa.modelos import Adjunto, VersionDocumento
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import exportar_md, validar_firmado, verificacion
    from qillqasqa.servicios import pdf as svc_pdf
    from qillqasqa.servicios.destinatario_vinculo import vinculo
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.servicios.recibidos_documento import recibidos as mesa
    from qillqasqa.tipos import asunto_de, tipo_config

    campos = dict(doc.campos or {})
    asunto = asunto_de(doc.tipo, campos) or ""
    texto = f"{asunto}\n{exportar_md.cuerpo_a_md(doc.cuerpo)}"
    numerado = bool(doc.numero)
    cat = (await svc_adjuntos.por_categoria(sesion, [doc.id])).get(doc.id, {"firmado": None, "recepciones": []})
    firmado_id = cat.get("firmado")
    vigente = svc_pdf.principal(doc)

    puntos = [punto("numero", "Tiene número", BIEN if numerado else FALTA,
                    numero_mostrado(doc) if numerado else "Es un borrador: aún no se numeró.")]
    firmas = cotejo = None
    if firmado_id:
        adj = await sesion.get(Adjunto, firmado_id)
        ruta = svc_adjuntos.ruta_en_disco(doc, adj) if adj else None
        if ruta and ruta.is_file():
            firmas = firmas_de(ruta)
            cotejo = validar_firmado.cotejar_con_vigente(ruta.read_bytes(), vigente)
        else:
            cotejo = {"estado": "sin_cotejo", "motivo": "El archivo firmado no está en la carpeta.", "faltan": [], "sobran": []}
    puntos.append(punto_firma(bool(firmado_id), numerado, firmas))
    puntos.append(punto_vigente(bool(firmado_id), cotejo))

    eventos: list[dict] = []
    try:
        eventos = await eventos_de(doc.id)
    except Exception:  # noqa: BLE001 (la agenda no tumba la revisión)
        log.exception("cotejo: la agenda no respondió para el documento %s", doc.id)
    puntos.append(punto_agenda(texto, asunto, eventos))

    fichas: list[dict] = []
    m = mesa()
    if m is not None:
        try:
            fichas = await m.de_documento(int(doc.id), [])
        except Exception:  # noqa: BLE001
            log.exception("cotejo: la Mesa de Partes no respondió para el documento %s", doc.id)
    reconocido, alertas = None, []
    nombre = str(campos.get("destinatario_nombre") or "").strip()
    if nombre and "\n" not in nombre:
        try:
            persona_id, institucion_id = vinculo(campos)
            reconocido = await puertos.reconocer(nombre, str(campos.get("destinatario_institucion") or ""), persona_id,
                                                 institucion_id)
            if reconocido and reconocido.get("persona"):
                inst = {int(i.id): {"nombre": i.nombre, "parent_id": getattr(i, "parent_id", None)}
                        for i in await puertos.instituciones()}
                alertas = verificacion.alertas_destinatario(campos, reconocido, inst)
        except Exception:  # noqa: BLE001 (el Directorio no tumba la revisión)
            log.exception("cotejo: el Directorio no respondió para el documento %s", doc.id)
    atiende = [f for f in fichas if f.get("vinculo") == "responde"]
    puntos.append(punto_destinatario(campos, atiende, reconocido, alertas))

    total = len([n for n in nombre.splitlines() if n.strip()]) or 1
    puntos.append(punto_cargo(numerado, str(doc.estado or ""), len(cat.get("recepciones") or []), total))

    versiones = (await sesion.execute(select(func.count()).select_from(VersionDocumento)
                                      .where(VersionDocumento.documento_id == doc.id))).scalar() or 0
    return {
        "documento": {"id": doc.id, "numero_completo": numero_mostrado(doc) if numerado else f"Borrador #{doc.id}",
                      "tipo_nombre": tipo_config(doc.tipo)["nombre"], "asunto": asunto, "estado": doc.estado,
                      "destinatario": nombre, "tiene_pdf": vigente is not None},
        "firmado_id": firmado_id,
        "firmas": firmas or [],
        "cotejo_firmado": cotejo,
        "recepciones": [{"id": r["id"], "etiqueta": r.get("etiqueta") or "", "fecha": r.get("fecha") or ""}
                        for r in cat.get("recepciones") or []],
        "recibidos": [{"id": f["id"], "registro": f.get("registro") or "", "documento": f.get("documento") or "",
                       "asunto": f.get("asunto") or "", "remitente": f.get("remitente") or "",
                       "remitente_cargo": f.get("remitente_cargo") or "", "fecha": f.get("fecha") or "",
                       "vinculo": f.get("vinculo") or "", "pdf": f.get("pdf") or "", "enlace": f.get("enlace") or ""}
                      for f in fichas],
        "eventos": eventos,
        "versiones": int(versiones),
        "puntos": puntos,
        "resumen": resumen(puntos),
    }
