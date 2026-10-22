"""«documentos.v1»: lo que Gestión documental ofrece a los demás módulos (fase 10.2b; vive aquí desde Qillqasqa Q3,
2026-10-21: antes, en servicios/contratos_plataforma.py, del anfitrión). Cada función abre su propia sesión de la base
de Qillqasqa: quien la usa no ve sus tablas.

Para todos, un documento como ficha {id, tipo, numero, fecha, asunto, estado, numerado, referencia, texto}:

- `documento(id)`: el vigente, o None; `recientes(tipo, limite)`: los visibles de un tipo, del más nuevo al más viejo.

Para el anfitrión, que rotula y cuenta lo que pasa con un documento sin leer su tabla (Qillqasqa Q3b, 2026-10-21):

- `descripciones(ids)`: {id: la descripción de `describir`}: el número mostrado y el vigente, el código corto
  (OF-0012), el asunto, el destinatario, la institución, el expediente de la entidad, el encargado…;
- `externos()`: los documentos visibles que van FUERA del Congreso, {id, numero, campos} (las mesas de partes que
  faltan en el Directorio);
- `mapa(ver_ocultos)`: lo que el Mapa de relaciones dibuja de los documentos: cada uno con su rótulo, a quién va, sus
  copias y su referencia, y las relaciones guardadas entre documentos (y con los externos) (Q3c);
- `archivos(ids, foco)`: los adjuntos de esos documentos y, si `foco` es uno de ellos, el nombre de su expediente en
  disco (el mapa local);
- `para_openproject()`: lo que OpenProject refleja de cada documento visible (los externos, solo los recibidos), por id;
- `seguimiento_pegado(texto, documento, usuario_id)`: el seguimiento pegado en el chat, aplicado al documento propio
  cuyo número cita `documento` (lo nuevo, por confirmar; sus respuestas, vinculadas): {numero, actuaciones,
  vinculadas, tarea_id, entidad, aplicados}; ValueError si no se encuentra el documento. Su propia sesión y commit.

Para Tareas y Agenda (sus detectores), con la ficha de `ficha_documento` (número mostrado, serie, asunto, texto,
plazo…; Qillqasqa se la pasa al llamarlos con lo recién guardado, en su misma transacción, y el contrato la da para lo
que se lee después):

- `fichas(ids)`, `encargados()` (los visibles con alguien encargado) y `tramites(dias)` (los oficios numerados de los
  últimos días con el paso del trámite que les toca: {…, paso, interno}).

Para la Mesa de Partes (proyecto Punku P1b, 2026-10-20), que ya no lee la tabla `documentos` ni sus adjuntos ni crea
el oficio de respuesta por dentro:

- `breves(ids)`: {id: {id, numero, estado, asunto}} (el número oficial, o «Borrador sin número»);
- `citado(cita)`: el documento propio que cita una referencia ({serie, numero, anio} de
  `servicios/entradas.referencia_citada`), por serie, número y año; `por_expediente(expediente)`: el que lleva ese
  expediente; `por_numero(numero)`: el último con ese número, de cualquier serie (la mesa virtual); todos → breve o None;
- `referencias()`: [{id, estado, referencia}] de los visibles con Referencia (la conciliación de la bandeja);
- `entregable(doc_id)`: lo que se entrega al remitente de la mesa virtual: {id, estado, firmado, ruta} (el FIRMADO si lo
  tiene; si no, el PDF generado; `ruta` None si no hay PDF), o None;
- `borrador_respuesta(usuario_id, campos, nota)`: crea el borrador del oficio por el camino de siempre, le pone los
  campos y lo anota en su bitácora; → su breve;
- `respuesta_recibida(entrada_id, doc_id, fecha, texto, usuario_id)`: el recibido contesta este oficio: la relación y,
  la primera vez, la actuación «respuesta» en el seguimiento del oficio; → si la relación era nueva.
"""
from __future__ import annotations

from sqlalchemy import or_, select
from tiqsi import Superficie
from tiqsi.modulo import Perezosa, hay

pegado = Perezosa("pegado.v1")


# --- para todos ----------------------------------------------------------------------------------------------


def _fecha(v) -> str:
    """La fecha escrita (`campos.fecha`) como AAAA-MM-DD: la lee «pegado.v1» (cualquier forma razonable); sin él, solo
    la ISO."""
    if hay("pegado.v1"):
        return pegado.fecha(v)
    from datetime import date

    try:
        return date.fromisoformat(str(v or "").strip()[:10]).isoformat()
    except ValueError:
        return ""


def ficha(doc) -> dict:
    from qillqasqa.servicios.numeracion import numero_de
    from qillqasqa.tipos import asunto_de

    campos = doc.campos or {}
    f = _fecha(campos.get("fecha") or "") or (doc.creado_en.date().isoformat() if doc.creado_en else "")
    return {"id": doc.id, "tipo": doc.tipo, "numero": numero_de(doc), "fecha": f,
            "asunto": asunto_de(doc.tipo, campos) or "", "estado": doc.estado,
            "numerado": doc.numero is not None or doc.origen != "qillqa",
            "referencia": str(campos.get("referencia") or ""),
            "texto": " ".join(str(v) for v in campos.values() if isinstance(v, str))}


async def documento(documento_id: int) -> dict | None:
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        doc = await sesion.get(Documento, documento_id)
        return ficha(doc) if doc is not None else None


async def recientes(tipo: str, limite: int = 200) -> list[dict]:
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        filas = (await sesion.execute(select(Documento).where(Documento.tipo == tipo, Documento.oculto.is_(False))
                                      .order_by(Documento.creado_en.desc()).limit(limite))).scalars().all()
        return [ficha(d) for d in filas]


def describir(doc) -> dict:
    """Lo que el anfitrión muestra de un documento: el número mostrado (`mostrado`, el impreso de un heredado), el
    vigente (`vigente`: el mostrado o «<tipo> (borrador)»), el código corto (`corta`: «OF-0012»), el asunto, a quién va,
    su institución, el expediente de la entidad y el encargado."""
    from qillqasqa.servicios.numeracion import numero_de, numero_mostrado
    from qillqasqa.tipos import asunto_de, destinatario_de, tipo_config

    campos = doc.campos or {}
    cfg = tipo_config(doc.tipo)
    serie = cfg.get("serie") or doc.serie
    vigente = numero_de(doc)
    return {"id": doc.id, "tipo": doc.tipo, "nombre_tipo": cfg.get("nombre") or "", "serie": serie or "",
            "numero": doc.numero, "origen": doc.origen, "estado": doc.estado, "oculto": bool(doc.oculto),
            "mostrado": numero_mostrado(doc) or "", "vigente": vigente,
            "corta": f"{serie}-{doc.numero:04d}" if doc.numero is not None else vigente,
            "asunto": asunto_de(doc.tipo, campos) or "", "destinatario": destinatario_de(campos),
            "institucion": str(campos.get("destinatario_institucion") or campos.get("institucion") or ""),
            "expediente_entidad": doc.expediente_entidad or "", "responsable_id": doc.responsable_id}


async def descripciones(ids) -> dict[int, dict]:
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        return {d.id: describir(d) for d in (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars()}


async def externos() -> list[dict]:
    """Los documentos visibles que NO van dentro del Congreso (lo interno va por el STD, no por mesa de partes)."""
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import ambito as svc_ambito
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        congreso = await svc_ambito.indice_congreso(sesion)
        docs = (await sesion.execute(select(Documento).where(Documento.oculto.is_(False)))).scalars().all()
        return [{"id": d.id, "numero": numero_mostrado(d) if d.numero is not None else f"Borrador {d.id}",
                 "campos": dict(d.campos or {})}
                for d in docs if svc_ambito.clasificar(d, congreso) != svc_ambito.INTERNO]


async def mapa(ver_ocultos: bool) -> dict:
    """{documentos: [...], relaciones: [...]}, en el orden de la base (el Mapa une lo demás: servicios/grafo.py)."""
    from qillqasqa.latex.generador import parsear_copias
    from qillqasqa.modelos import Documento, DocumentoRelacion, Relacion
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.tipos import asunto_de, tipo_config

    async with SesionQillqasqa() as sesion:
        docs = (await sesion.execute(select(Documento))).scalars().all()
        relaciones = (await sesion.execute(select(DocumentoRelacion))).scalars().all()
    documentos = []
    for d in docs:
        if d.oculto and not ver_ocultos:
            continue
        campos = d.campos or {}
        nombre = tipo_config(d.tipo)["nombre"]
        documentos.append({
            "id": d.id, "numerado": d.numero is not None, "subtipo": nombre,
            "etiqueta": numero_mostrado(d) if d.numero is not None or d.origen != "qillqa" else f"{nombre} (borrador)",
            "titulo": asunto_de(d.tipo, d.campos) or "", "estado": d.estado, "fecha": campos.get("fecha") or "",
            "destinatario_nombre": campos.get("destinatario_nombre", ""),
            "destinatario_institucion": campos.get("destinatario_institucion", ""),
            "copias": [c["nombre"] for c in parsear_copias(campos.get("con_copia", ""))],
            "referencia": campos.get("referencia", ""), "responsable_id": d.responsable_id, "creado_por": d.creado_por,
        })
    async with SesionQillqasqa() as sesion:
        genericas = (await sesion.execute(select(Relacion))).scalars().all()
    return {"documentos": documentos, "relaciones": [
        {"id": r.id, "origen_id": r.origen_id, "destino_id": r.destino_id, "tipo": r.tipo,
         "externo_tipo": r.externo_tipo, "externo_numero": r.externo_numero, "externo_asunto": r.externo_asunto,
         "externo_fecha": r.externo_fecha, "externo_institucion": r.externo_institucion} for r in relaciones],
        # Las relaciones genéricas (lo que cita un texto, lo que responde a qué; Q4c: la tabla es de Gestión documental).
        "genericas": [{"origen": r.origen, "destino": r.destino, "tipo": r.tipo, "texto": r.texto, "datos": r.datos or {}}
                      for r in genericas]}


async def archivos(ids, foco: int | None = None) -> dict:
    """{adjuntos: [{id, documento_id, relacion_id, categoria, etiqueta, nombre_original, subido_en}], expediente}: los
    adjuntos de esos documentos (por fecha de subida) y el nombre del expediente de `foco` si está en disco."""
    from qillqasqa.modelos import Adjunto, Documento
    from qillqasqa.servicios import expediente as svc_expediente
    from qillqasqa.db import SesionQillqasqa

    ids = [int(i) for i in ids or () if i]
    async with SesionQillqasqa() as sesion:
        adjuntos = (await sesion.execute(select(Adjunto).where(Adjunto.documento_id.in_(ids))
                                         .order_by(Adjunto.subido_en))).scalars().all() if ids else []
        expediente = None
        if foco is not None:
            doc = await sesion.get(Documento, int(foco))
            salida = svc_expediente.existente(doc) if doc is not None else None
            if salida is not None and salida.is_file():
                expediente = salida.name
    return {"adjuntos": [{"id": a.id, "documento_id": a.documento_id, "relacion_id": a.relacion_id,
                          "categoria": a.categoria, "etiqueta": a.etiqueta, "nombre_original": a.nombre_original,
                          "subido_en": a.subido_en} for a in adjuntos], "expediente": expediente}


async def para_openproject() -> list[dict]:
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.tipos import asunto_de, es_externo, tipo_config

    salida = []
    async with SesionQillqasqa() as sesion:
        for d in (await sesion.execute(select(Documento).order_by(Documento.id))).scalars():
            recibido = d.tipo == "recibido"
            if d.oculto or (es_externo(d.tipo) and not recibido):
                continue
            salida.append({"id": d.id, "tipo": d.tipo, "tipo_nombre": tipo_config(d.tipo)["nombre"], "numero": d.numero,
                           "periodo": d.periodo, "estado": d.estado, "asunto": asunto_de(d.tipo, d.campos),
                           "responsable_id": d.responsable_id, "recibido": recibido})
    return salida


async def seguimiento_pegado(texto: str, documento: str, usuario_id: int) -> dict:
    import re

    from qillqasqa.api.seguimiento import (
        ActuacionPegada, AplicarSeguimiento, PegarSeguimiento, aplicar_seguimiento, pegar_seguimiento,
    )
    from qillqasqa.modelos import Documento
    from qillqasqa import puertos
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        usuario = await puertos.cuenta(usuario_id)
        cifras = re.findall(r"\d{3,}", documento or "")
        doc = None
        if cifras:
            doc = (await sesion.execute(select(Documento).where(Documento.numero == int(cifras[0].lstrip("0") or 0))
                                        .order_by(Documento.id.desc()))).scalars().first()
        if doc is None:
            raise ValueError(f"No encuentro el documento «{documento}»: ábralo y pegue el seguimiento allí.")
        vista = await pegar_seguimiento(doc.id, PegarSeguimiento(texto=texto), usuario, sesion)
        cuerpo = AplicarSeguimiento(
            expediente_entidad=vista["propuesto"]["expediente_entidad"] or None, plazo_legal=vista["propuesto"]["plazo_legal"] or None,
            actuaciones=[ActuacionPegada(fecha=a["fecha"], clase=a["clase"], texto=a["texto"], fuente=a.get("fuente") or "")
                         for a in vista["actuaciones"] if a["estado"] == "nuevo"],
            vincular_entradas=[r["entrada"]["id"] for r in vista["respuestas"] if r["estado"] == "hallada"], tarea=vista["tarea"],
            pegado=None, situacion=vista["propuesto"],
        )
        hecho = await aplicar_seguimiento(doc.id, cuerpo, usuario, sesion)
        await sesion.commit()
    return {"numero": vista["numero"], "actuaciones": hecho["actuaciones"], "vinculadas": hecho["vinculadas"],
            "tarea_id": hecho.get("tarea_id"), "entidad": f"doc:{doc.id}", "aplicados": cuerpo.model_dump(exclude={"pegado"})}


def datos_evento(doc, usuario) -> dict:
    """Los campos que viajan con los eventos de un documento (el cambio manual de estado en api/documentos.py y los
    automáticos de servicios/envio.py: un solo lugar; antes, eventos_sistema.datos_documento)."""
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.tipos import asunto_de

    return {"numero": numero_mostrado(doc) or "", "tipo": doc.tipo, "asunto": asunto_de(doc.tipo, doc.campos) or "",
            "responsable_id": doc.responsable_id, "autor_id": getattr(doc, "creado_por", None) or (usuario.id if usuario else None)}


# --- para Tareas y Agenda (sus detectores) --------------------------------------------------------------------


def ficha_documento(doc) -> dict:
    """Lo que la agenda detectada y las tareas automáticas leen de un documento (sin que importen nada de Qillqasqa)."""
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.servicios.proyectos import texto_plano
    from qillqasqa.tipos import asunto_de, tipo_config

    campos = doc.campos or {}
    return {"id": doc.id, "tipo": doc.tipo, "estado": doc.estado, "numero": doc.numero, "mostrado": numero_mostrado(doc),
            "serie": tipo_config(doc.tipo).get("serie") or "", "asunto": asunto_de(doc.tipo, campos) or "",
            "asunto_campo": str(campos.get("asunto") or ""), "fecha_campo": str(campos.get("fecha") or ""),
            "destinatario_institucion": str(campos.get("destinatario_institucion") or ""),
            "texto": f"{campos.get('asunto') or ''}\n{texto_plano(doc.cuerpo or {})}",
            "responsable_id": doc.responsable_id, "creado_por": doc.creado_por, "oculto": bool(doc.oculto)}


async def fichas(ids) -> dict[int, dict]:
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        return {d.id: ficha_documento(d) for d in (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars()}


async def encargados() -> list[dict]:
    """Los documentos visibles con alguien encargado (para su tarea automática)."""
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        return [ficha_documento(d) for d in (await sesion.execute(
            select(Documento).where(Documento.responsable_id.is_not(None), Documento.oculto.is_(False)))).scalars()]


async def tramites(dias: int) -> list[dict]:
    """Los oficios numerados de los últimos `dias` con el paso del trámite que les toca (adjuntos, ámbito y
    servicios/tramite.py): la ficha más {paso, interno}; `paso` vacío si no le toca nada."""
    from datetime import datetime, timedelta, timezone

    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import ambito as svc_ambito
    from qillqasqa.servicios import tramite
    from qillqasqa.db import SesionQillqasqa

    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    async with SesionQillqasqa() as sesion:
        docs = (await sesion.execute(select(Documento).where(
            Documento.numero.is_not(None), Documento.oculto.is_(False),
            Documento.estado.not_in(("ARCHIVADO", "ANULADO")), Documento.creado_en >= desde))).scalars().all()
        cat = await svc_adjuntos.por_categoria(sesion, [d.id for d in docs])
        congreso = await svc_ambito.indice_congreso(sesion)
        salida = []
        for d in docs:
            c = cat.get(d.id, {"firmado": None, "recepciones": []})
            est = tramite.estado(d, c["firmado"], len(c["recepciones"]), svc_ambito.clasificar(d, congreso))
            paso = "firmar" if not c["firmado"] and not est["enviado"] else est["siguiente"]
            salida.append({**ficha_documento(d), "paso": paso or "", "interno": est["ambito"] == svc_ambito.INTERNO})
        return salida


# --- para la Mesa de Partes (Punku P1b) ------------------------------------------------------------------------


def breve(d) -> dict | None:
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.tipos import asunto_de

    if d is None:
        return None
    numero = numero_mostrado(d) if d.numero is not None or d.origen != "qillqa" else "Borrador sin número"
    return {"id": d.id, "numero": numero, "estado": d.estado, "asunto": (asunto_de(d.tipo, d.campos) or "")[:200]}


async def breves(ids) -> dict[int, dict]:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        return {d.id: breve(d) for d in (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars()}


async def citado(cita: dict) -> dict | None:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.tipos import TIPOS

    tipos_de_serie = [cod for cod, cfg in TIPOS.items() if cfg.get("serie") == cita["serie"]]
    q = select(Documento).where(Documento.numero == cita["numero"])
    if tipos_de_serie:
        q = q.where(Documento.tipo.in_(tipos_de_serie))
    if cita.get("anio"):
        q = q.where(Documento.periodo.like(f"%{cita['anio']}%"))
    async with SesionQillqasqa() as sesion:
        return breve((await sesion.execute(q.order_by(Documento.id.desc()))).scalars().first())


async def por_expediente(expediente: str) -> dict | None:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    digitos = "".join(ch for ch in expediente if ch.isdigit())
    cond = [Documento.expediente_entidad.ilike(f"%{expediente.strip()}%")]
    if len(digitos) >= 4:
        cond += [Documento.std_numero.ilike(f"%{digitos}%"), Documento.expediente_entidad.ilike(f"%{digitos}%")]
    async with SesionQillqasqa() as sesion:
        return breve((await sesion.execute(select(Documento).where(or_(*cond)).order_by(Documento.id.desc()))).scalars().first())


async def por_numero(numero: int) -> dict | None:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    async with SesionQillqasqa() as sesion:
        return breve((await sesion.execute(select(Documento).where(Documento.numero == int(numero))
                                           .order_by(Documento.id.desc()))).scalars().first())


async def referencias() -> list[dict]:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    async with SesionQillqasqa() as sesion:
        docs = (await sesion.execute(select(Documento).where(Documento.oculto.is_(False)).order_by(Documento.id))).scalars().all()
        return [{"id": d.id, "estado": d.estado, "referencia": str((d.campos or {}).get("referencia") or "")} for d in docs]


async def entregable(doc_id: int) -> dict | None:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Adjunto, Documento
    from qillqasqa.servicios.adjuntos import ruta_en_disco
    from qillqasqa.servicios.pdf import principal

    async with SesionQillqasqa() as sesion:
        doc = await sesion.get(Documento, int(doc_id))
        if doc is None:
            return None
        firmado = (await sesion.execute(select(Adjunto).where(Adjunto.documento_id == doc.id, Adjunto.categoria == "firmado")
                                        .order_by(Adjunto.id.desc()))).scalars().first()
        ruta = None
        if firmado is not None:
            r = ruta_en_disco(doc, firmado)
            ruta = r if r is not None and r.is_file() else None
        if ruta is None:
            ruta = principal(doc)
        return {"id": doc.id, "estado": doc.estado, "firmado": firmado is not None, "ruta": str(ruta) if ruta else None}


async def borrador_respuesta(usuario_id: int, campos: dict, nota: str) -> dict:
    from qillqasqa.api.documentos import NuevoDocumento, crear
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import bitacora
    from qillqasqa import puertos

    async with SesionQillqasqa() as sesion:
        usuario = await puertos.cuenta(usuario_id)
        nuevo = await crear(NuevoDocumento(tipo="oficio"), usuario, sesion)
        doc = await sesion.get(Documento, nuevo["id"])
        doc.campos = {**(doc.campos or {}), **campos}
        doc.version_contenido = (doc.version_contenido or 0) + 1
        bitacora.registrar(sesion, doc.id, usuario, "editado", nota)
        await sesion.commit()
        return breve(doc)


async def respuesta_recibida(entrada_id: int, doc_id: int, fecha: str, texto: str, usuario_id: int | None) -> bool:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa import puertos
    from qillqasqa.servicios import actuaciones, relaciones
    from qillqasqa.servicios.relaciones_contrato import existe_en

    origen, destino = f"entrada:{int(entrada_id)}", f"doc:{int(doc_id)}"
    async with SesionQillqasqa() as sesion:
        if await sesion.get(Documento, int(doc_id)) is None:
            return False
        if await existe_en(sesion, origen, destino, "responde", "recibidos", "auto"):
            return False
        await relaciones.registrar(sesion, origen=origen, destino=destino, tipo="responde", contexto="recibidos",
                                   fuente="auto", texto=texto, usuario_id=usuario_id)
        usuario = await puertos.cuenta(usuario_id)
        actuaciones.crear(sesion, entidad=destino, fecha=fecha, clase="respuesta", texto=f"Respuesta recibida: {texto}",
                          fuente=origen, origen="sistema", usuario=usuario)
        await sesion.commit()
    return True


NOMBRES = ("documento", "recientes", "descripciones", "externos", "mapa", "archivos", "seguimiento_pegado", "para_openproject", "fichas", "encargados", "tramites", "breves", "citado", "por_expediente",
           "por_numero", "referencias", "entregable", "borrador_respuesta", "respuesta_recibida")
# Cada nombre se resuelve al usarlo (una prueba con monkeypatch ve la función de hoy).
DOCUMENTOS_V1 = Superficie("documentos.v1", {n: (lambda n=n: globals()[n]) for n in NOMBRES},
                           donde="servicios/documentos_contrato.py")
