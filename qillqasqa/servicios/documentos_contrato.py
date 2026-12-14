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
  tiene; si no, el PDF generado; `ruta` None si no hay PDF), o None; `archivos_del_envio(doc_id)`: lo que salió con un
  documento enviado, [{nombre, ruta, clase}]: el entregable, sus adjuntos y sus cargos de recepción, en ese orden (el
  aviso de Enviados en el chat y su copia en Telegram, 2026-11-10); `imagen_del_documento(doc_id, firmado=True)`: la
  primera página en PNG para el aviso de su estado, {nombre, ruta} o None (2026-11-12);
- `tabla_vinculada(doc_id, nodo, usuario_id=None, adoptar=False)` (2026-11-12): la tabla de un consolidado vinculado, al día
  en el documento por el camino del guardado, si nadie lo edita y no está firmado (servicios/tablas_vinculadas.py).
- `borrador_respuesta(usuario_id, campos, nota, parrafos=None)`: crea el borrador del oficio por el camino de siempre,
  le pone los campos (y el cuerpo, si llegan párrafos: textos o nodos del editor, como una tabla) y lo anota en su
  bitácora; → su breve;
- `borrador_ampliacion(usuario_id, campos, documento, recibido, vence, dias, nuevo)`: el oficio que pide más tiempo para
  atender un documento recibido, con el asunto y el cuerpo de la casa (servicios/plazos.py); → su breve;
- `respuesta_recibida(entrada_id, doc_id, fecha, texto, usuario_id)`: el recibido contesta este oficio: la relación y,
  la primera vez, la actuación «respuesta» en el seguimiento del oficio; → si la relación era nueva.

Para Inteligencia Legislativa (Yachay Y1, 2026-10-27), que indexa los documentos de la entidad con la visibilidad que
ya tienen aquí (lo oculto no sale), por campos y cuerpo del modelo, nunca por el `.tex`:

- `citables(limite=5000)`: los documentos visibles, del más viejo al más nuevo: la ficha de `ficha_documento` (texto =
  asunto y cuerpo) más `fecha`, `origen`, `actualizado` y los `campos` de texto.

Para el motor de consolidados de Qillqa (2026-11-08; servicios/consolidados.py): `fuentes()` y `consolidado(clave, filtros)`.

Para el Directorio (2026-11-14; la ficha de un contacto y la de una institución): `de_destinatario(persona, institucion,
usuario_id, limite)`: los documentos propios que van a esa persona o institución como destinatario o con copia, también
en un oficio a varios (por el número de su ficha, el vínculo a mano de la matriz o, de respaldo, el nombre;
servicios/documentos_de_contacto.py): {total, documentos: [{id, numero, estado, asunto, fecha, tipo, rol, por}]};
`rellenar_vinculos(personas, instituciones, aplicar=False)`: el número de la ficha en lo escrito antes de guardarlo (simula
por omisión).

Para el bot del chat (2026-11-10; consultar y gestionar desde una conversación, también por Telegram), siempre en nombre
de una cuenta y con lo que esa cuenta puede ver (servicios/visibilidad.py; lo oculto no sale por el chat). Un pedido que
no procede es un ValueError con el mensaje para la persona, y uno sin permiso, un PermissionError; nunca un None callado:

- `listar(filtros, usuario_id, limite)`: los documentos que pasan los filtros de `filtrar_filas` (estado, enviados, en
  seguimiento, con respuesta, plazo vencido, entidad destinataria, encargado, autor, fechas, texto).
- `ficha_completa(doc_id, usuario_id)`: lo que la web muestra del documento (historial, observaciones, encargos,
  actuaciones, plazo de respuesta, trámite, envíos) y las rutas del PDF, de los anexos y del expediente, para adjuntarlos.
- `registrar_actuacion(doc_id, texto, usuario_id)`, `observar(doc_id, texto, usuario_id)`,
  `mandar_a_revision(doc_id, usuario_id, revisor_id)` y `reasignar(doc_id, responsable_id, usuario_id, nota)`: lo que
  hoy se hace desde la web, por sus mismos endpoints (rol, mínimos, avisos, bitácora y eventos incluidos); devuelven la
  ficha completa ya actualizada con `hecho` y `visible` True. Si tras escribir esa cuenta ya no ve el documento (quien
  encarga a otro un borrador privado del que no es autor), solo {id, enlace, visible: False, hecho}; si la ficha no se
  pudo leer, lo mismo con `visible` True y `aviso`: una escritura confirmada nunca termina en excepción. Generar,
  aprobar, firmar, dar por enviado y eliminar NO se ofrecen por aquí.
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from sqlalchemy import delete, or_, select
from tiqsi import Superficie
from tiqsi.modulo import Perezosa, hay

log = logging.getLogger("qillqasqa.documentos_contrato")

# Lo que otros módulos ven: ni oculto ni privado (servicios/visibilidad.py, 2026-10-29). Importado al usarse, como lo demás.
def _publico():
    from qillqasqa.servicios.visibilidad import publico
    return publico()


def _es_publico(doc) -> bool:
    from qillqasqa.servicios.visibilidad import es_publico
    return es_publico(doc)


def _es_privado(doc) -> bool:
    from qillqasqa.servicios.visibilidad import es_privado
    return es_privado(doc)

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
        filas = (await sesion.execute(select(Documento).where(Documento.tipo == tipo, _publico())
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
    serie = (doc.serie if getattr(doc, "emisor_id", None) else None) or cfg.get("serie") or doc.serie
    vigente = numero_de(doc)
    return {"id": doc.id, "tipo": doc.tipo, "nombre_tipo": cfg.get("nombre") or "", "serie": serie or "",
            "numero": doc.numero, "origen": doc.origen, "estado": doc.estado, "oculto": bool(doc.oculto),
            "mostrado": numero_mostrado(doc) or "", "vigente": vigente,
            "corta": f"{serie}-{doc.numero:04d}" if doc.numero is not None else vigente,
            "asunto": asunto_de(doc.tipo, campos) or "", "destinatario": destinatario_de(campos),
            "institucion": str(campos.get("destinatario_institucion") or campos.get("institucion") or ""),
            "expediente_entidad": doc.expediente_entidad or "", "responsable_id": doc.responsable_id}


async def entrega(doc_id: int) -> list[dict]:
    """A quién del documento ya se entregó (2026-11-12, el aviso de Enviados mientras se va enviando):
    [{quien, rol, entregado, como, fecha}] por destinatario y por copia que devuelve cargo (servicios/destinos.py)."""
    from qillqasqa.modelos import Adjunto, Documento, EnvioDocumento
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.servicios import destinos as svc_destinos

    async with SesionQillqasqa() as sesion:
        doc = await sesion.get(Documento, int(doc_id))
        if doc is None:
            return []
        cargos = (await sesion.execute(select(Adjunto).where(
            Adjunto.documento_id == doc.id, Adjunto.categoria.in_(("recepcion", "recepcion_copia"))).order_by(Adjunto.id))).scalars().all()
        envios = (await sesion.execute(select(EnvioDocumento).where(
            EnvioDocumento.documento_id == doc.id, EnvioDocumento.anulado_en.is_(None)).order_by(EnvioDocumento.id))).scalars().all()
        return svc_destinos.entrega(
            svc_destinos.de_campos(doc.campos),
            [{"categoria": a.categoria, "etiqueta": a.etiqueta or "", "fecha_recepcion": a.fecha_recepcion or "", "medio": a.medio or ""}
             for a in cargos],
            [{"clave": e.destino_clave, "estado": e.estado, "via": e.via,
              "fecha": (e.confirmado_en or e.enviado_en).date().isoformat() if (e.confirmado_en or e.enviado_en) else ""}
             for e in envios])


def historial_de(actuaciones: list[dict]) -> list[dict]:
    """Los movimientos del documento para su HISTORIAL en el chat (2026-11-14; el aviso del seguimiento de Qillqa,
    `redaccion_chat.lineas_historial`): las actuaciones no retiradas, de la más antigua a la más reciente (como
    `actuaciones.ruta`), con el rótulo de su clase de la convención (`actuaciones.ETIQUETA_CLASE`). Pura."""
    from qillqasqa.servicios.actuaciones import ETAPAS, ETIQUETA_CLASE

    vivas = [a for a in actuaciones or [] if not a.get("retirada")]
    vivas.sort(key=lambda a: (str(a.get("fecha") or ""), ETAPAS.index(a["clase"]) if a.get("clase") in ETAPAS else len(ETAPAS),
                              a.get("id") or 0))
    return [{"fecha": a.get("fecha") or "", "clase": a.get("clase") or "nota",
             "clase_texto": a.get("clase_texto") or ETIQUETA_CLASE.get(a.get("clase") or "", a.get("clase") or ""),
             "texto": a.get("texto") or "", "oficina": a.get("oficina") or "", "destino": a.get("destino") or "",
             "funcionario": a.get("funcionario") or "", "confirmada": bool(a.get("confirmada", True))} for a in vivas]


async def historial(doc_id: int) -> list[dict]:
    """El historial del documento (`historial_de` de sus actuaciones vigentes); [] si no tiene o no existe."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.servicios import actuaciones as svc_act

    async with SesionQillqasqa() as sesion:
        return historial_de(await svc_act.listar(sesion, f"doc:{int(doc_id)}"))


async def descripciones(ids, con_papelera: bool = False) -> dict[int, dict]:
    """Lo que el anfitrión muestra de cada documento pedido, por su id.

    `con_papelera` es SOLO PARA NOMBRAR lo que ya está vinculado (2026-12-07): un evento de la Agenda ligado a un
    documento eliminado dibujaba «doc:386» en crudo, porque aquí no salía nada. Lo que devuelve entonces no es una
    descripción entera —la papelera guarda lo justo para reconocerlo— sino lo necesario para leerlo, con `estado` en
    «papelera» o «eliminado» según se pueda volver de él o no. Por omisión NO sale: lo eliminado no se cuela en una
    lista ni en una cuenta por descuido, que es justo lo que la papelera evita."""
    from qillqasqa.modelos import Asignacion, Documento, PapeleraDocumento
    from qillqasqa.db import SesionQillqasqa

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        vivos = {d.id: describir(d)
                 for d in (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars()}
        # Quién REVISA y quién RESPONDE por el documento (2026-12-11, Edison: «debería decir revisor, y responsable soy
        # yo»): si quien lo tiene lo recibió como revisor, `revisor_id` es él y `a_cargo_id`, quien lo envió a revisión.
        for a in (await sesion.execute(select(Asignacion).where(Asignacion.documento_id.in_(set(vivos)))
                                       .order_by(Asignacion.creado_en, Asignacion.id))).scalars():
            if getattr(a, "documento_id", None) in vivos:
                vivos[a.documento_id]["_ultima"] = a
        for d in vivos.values():
            a = d.pop("_ultima", None)
            if a is not None and a.funcion == "revisor" and a.responsable_id and a.responsable_id == d["responsable_id"]:
                d.update(revisor_id=a.responsable_id, a_cargo_id=a.asignado_por)
        if not con_papelera or len(vivos) == len(ids):
            return vivos
        # Sin filtrar por `restaurado_en`: restaurar crea un BORRADOR NUEVO con otro id, así que el id de antes NO
        # vuelve nunca a `documentos` (`modelos.py`: «el id que tenía (ya no existe)»). Pedir las no restauradas
        # dejaba fuera justo las filas que guardan el único nombre que queda: el 2026-12-07 eran cuatro (376, 383,
        # 384 y 396), y a `doc:384` lo cita un evento de la Agenda. Lo vivo ya gana antes, porque aquí solo se
        # pregunta por `ids - vivos`; y con varias filas del mismo documento gana la última, la más reciente.
        filas = (await sesion.execute(
            select(PapeleraDocumento).where(PapeleraDocumento.documento_id.in_(ids - set(vivos)))
            .order_by(PapeleraDocumento.id))).scalars().all()
    return {**vivos, **{f.documento_id: _describir_de_papelera(f) for f in filas}}


def _describir_de_papelera(f) -> dict:
    """Lo que la papelera sabe de un documento eliminado, con los nombres de `describir`. Pura (no toca la base).

    Las claves son las MISMAS que las de `describir`, vacías las que la papelera no guarda: quien lea esto no tiene
    por qué saber de dónde vino. Decían `expediente` y `encargado`, que no existen allá, así que el primero que
    leyera algo más que el nombre se llevaba un KeyError (2026-12-07).

    «papelera» y «eliminado» no se pueden decir igual: de la papelera se vuelve, y quien lea «en la papelera» irá a
    buscarlo allí para restaurarlo. De lo descartado solo queda el nombre."""
    from qillqasqa.servicios.papelera import solo_el_nombre

    return {"id": f.documento_id, "tipo": f.tipo, "nombre_tipo": "", "serie": "", "numero": None, "origen": "",
            "estado": "eliminado" if solo_el_nombre(f) else "papelera", "oculto": False,
            "mostrado": f.etiqueta or "", "vigente": f.etiqueta or "", "corta": "", "asunto": f.asunto or "",
            "destinatario": "", "institucion": "", "expediente_entidad": "", "responsable_id": None}


async def externos() -> list[dict]:
    """Los documentos visibles que NO van dentro del Congreso (lo interno va por el STD, no por mesa de partes)."""
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import ambito as svc_ambito
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        congreso = await svc_ambito.indice_congreso(sesion)
        docs = (await sesion.execute(select(Documento).where(_publico()))).scalars().all()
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
        if (d.oculto and not ver_ocultos) or _es_privado(d):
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
            if not _es_publico(d) or (es_externo(d.tipo) and not recibido):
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
    from qillqasqa.servicios import seguimiento_pegado as svc_seg

    async with SesionQillqasqa() as sesion:
        usuario = await puertos.cuenta(usuario_id)
        cifras = re.findall(r"\d{3,}", documento or "")
        doc = None
        if cifras:
            # Entre los documentos con ese número, el de la serie que nombra el bloque (2026-11-12: el Oficio 123 no es el
            # Memorando 123); a igualdad, el más reciente.
            serie = svc_seg.serie_dicha(documento)
            candidatos = (await sesion.execute(select(Documento).where(Documento.numero == int(cifras[0].lstrip("0") or 0))
                                               .order_by(Documento.id.desc()))).scalars().all()
            doc = next((d for d in candidatos if svc_seg.misma_serie(serie, d.tipo or "")), None)
        if doc is None:
            raise ValueError(f"No encuentro el documento «{documento}»: ábralo y pegue el seguimiento allí.")
        vista = await pegar_seguimiento(doc.id, PegarSeguimiento(texto=texto), usuario, sesion)
        cuerpo = AplicarSeguimiento(
            expediente_entidad=vista["propuesto"]["expediente_entidad"] or None, plazo_legal=vista["propuesto"]["plazo_legal"] or None,
            actuaciones=[ActuacionPegada(**{k: a.get(k) or "" for k in ("fecha", "clase", "texto", "fuente", "oficina", "funcionario",
                                                                        "codigo", "enlace", "destino")})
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


async def texto(doc_id: int) -> dict | None:
    """El documento propio con su cuerpo en texto llano (2026-11-07; la Mesa de Partes lo pone bajo el prompt de análisis
    como «el pedido original de la entidad», para cruzar la respuesta punto por punto): {id, numero, asunto, fecha, estado,
    parrafos, texto}. None si no existe o está oculto."""
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.servicios.referencias import texto_plano

    async with SesionQillqasqa() as sesion:
        d = await sesion.get(Documento, int(doc_id))
        if d is None or d.oculto:
            return None
        llano = texto_plano(d.cuerpo or {})
        parrafos = [x.strip() for x in llano.split("\n") if x.strip()]
        return {**breve(d), "fecha": ficha(d)["fecha"], "parrafos": parrafos, "texto": llano[:20000]}


async def citables(limite: int = 5000) -> list[dict]:
    """Los documentos visibles para quien los indexa (Inteligencia Legislativa): ficha, fecha, origen, cuándo cambió y
    sus campos de texto."""
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        filas = (await sesion.execute(select(Documento).where(_publico()).order_by(Documento.id).limit(limite))).scalars().all()
        return [{**ficha_documento(d), "fecha": ficha(d)["fecha"], "origen": d.origen,
                 "actualizado": d.actualizado_en.isoformat() if d.actualizado_en else "",
                 "campos": {k: v for k, v in (d.campos or {}).items() if isinstance(v, str)}} for d in filas]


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
            select(Documento).where(Documento.responsable_id.is_not(None), _publico()))).scalars()]


async def situaciones(ids) -> dict[int, dict]:
    """En qué va cada documento pedido, en breve: {id: {clave, texto, ayuda}} (`tramite.situacion_breve`). Es para
    quien CITA un documento desde otro módulo (la Agenda junto a cada vínculo, 2026-12-13). Lo eliminado no sale."""
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import ambito as svc_ambito
    from qillqasqa.servicios import tramite
    from qillqasqa.db import SesionQillqasqa

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        docs = (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars().all()
        if not docs:
            return {}
        cat = await svc_adjuntos.por_categoria(sesion, [d.id for d in docs])
        congreso = await svc_ambito.indice_congreso(sesion)
        return {d.id: tramite.situacion_breve(
            d.estado, d.numero,
            tramite.de_categoria(d, cat.get(d.id, {"firmado": None, "recepciones": []}), svc_ambito.clasificar(d, congreso)))
            for d in docs}


async def tramites(dias: int) -> list[dict]:
    """Los oficios numerados de los últimos `dias` con el paso del trámite que les toca (adjuntos, ámbito y
    servicios/tramite.py): la ficha más {paso, interno}; `paso` vacío si no le toca nada."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import and_, or_

    from qillqasqa.modelos import Asignacion, Documento
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import ambito as svc_ambito
    from qillqasqa.servicios import tramite
    from qillqasqa.db import SesionQillqasqa

    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    # Además de los recientes, los APROBADOS que alguien encargó firmar, tengan la antigüedad que tengan (2026-12-11):
    # quien recibe el encargo de firmar debe ver su tarea aunque el oficio se numerara hace meses.
    por_firmar = select(Asignacion.documento_id).where(Asignacion.funcion == "firmante")
    async with SesionQillqasqa() as sesion:
        docs = (await sesion.execute(select(Documento).where(
            Documento.numero.is_not(None), _publico(),
            Documento.estado.not_in(("ARCHIVADO", "ANULADO")),
            or_(Documento.creado_en >= desde, and_(Documento.estado == "APROBADO", Documento.id.in_(por_firmar)))))).scalars().all()
        cat = await svc_adjuntos.por_categoria(sesion, [d.id for d in docs])
        congreso = await svc_ambito.indice_congreso(sesion)
        salida = []
        for d in docs:
            c = cat.get(d.id, {"firmado": None, "recepciones": []})
            est = tramite.de_categoria(d, c, svc_ambito.clasificar(d, congreso))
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

    # Un número fuera del rango de la columna (INTEGER) no es nuestro: sin esta guarda, la base respondía con un 500
    # al registrar un recibido (2026-11-10, la IA leyó «0202-2026-2027» como un solo número).
    try:
        numero = int(cita.get("numero"))
    except (TypeError, ValueError):
        return None
    if not 0 < numero < 2**31:
        return None
    tipos_de_serie = [cod for cod, cfg in TIPOS.items() if cfg.get("serie") == cita["serie"]]
    q = select(Documento).where(Documento.numero == numero)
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
        docs = (await sesion.execute(select(Documento).where(_publico()).order_by(Documento.id))).scalars().all()
        return [{"id": d.id, "estado": d.estado, "referencia": str((d.campos or {}).get("referencia") or "")} for d in docs]


# EL PDF DEL AVISO, YA ESCRITO (2026-12-07, Edison: el aviso de un documento numerado llegaba a Telegram sin la imagen
# del documento, «antes mandaba el mensaje con una imagen»). Numerar emite el hecho y `compilar()` hace commit ANTES de
# ejecutar LaTeX (para no retener la fila mientras espera el candado, 2026-10-24): el repartidor entregaba el evento
# mientras LuaLaTeX seguía compilando (ocho segundos en el OF-0268), así que la carpeta no tenía aún el PDF numerado y
# `imagen_del_documento` devolvía None; cuando `principal()` caía en su respaldo («el PDF más reciente de la carpeta»),
# el aviso se llevaba el `oficio.pdf` a medio escribir, una vez de 0 bytes. Quien arma un aviso espera aquí a que la
# compilación en curso termine, como `GET /pdf` desde el 2026-11-17, y SIEMPRE fuera de la sesión: esperar con una
# conexión tomada agotó el pool el 2026-10-24. El tope es corto: un aviso no espera una escalera trabada, sale sin
# archivos como salía antes.
TOPE_ESPERA_PDF = 60.0


async def _pdf_escrito(doc_id: int) -> None:
    """Si el documento se está compilando, espera a que su PDF esté en disco (nunca falla ni bloquea para siempre)."""
    from qillqasqa.servicios.compilacion import esperar_compilacion

    await esperar_compilacion(int(doc_id), tope=TOPE_ESPERA_PDF)


async def entregable(doc_id: int) -> dict | None:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    await _pdf_escrito(doc_id)
    async with SesionQillqasqa() as sesion:
        doc = await sesion.get(Documento, int(doc_id))
        if doc is None:
            return None
        return {"id": doc.id, "estado": doc.estado, **await _pdf_de(sesion, doc)}


def en_orden_de_envio(pdf, adjuntos, cargos) -> list[dict]:
    """[{nombre, ruta, clase}] de lo que salió con el documento, en el orden en que se entrega (pura salvo el disco): el
    documento (firmado o su PDF), sus adjuntos y sus cargos de recepción. Lo que no está en disco o se repite, fuera."""
    salida, vistos = [], set()
    for clase, rutas in (("documento", [pdf]), ("adjunto", adjuntos), ("cargo", cargos)):
        for r in rutas or ():
            if not r or str(r) in vistos or not Path(str(r)).is_file():
                continue
            vistos.add(str(r))
            salida.append({"nombre": Path(str(r)).name, "ruta": str(r), "clase": clase})
    return salida


async def archivos_del_envio(doc_id: int) -> list[dict]:
    """Lo que lleva el aviso de un documento ENVIADO (2026-11-10, Edison: «si un documento fue enviado, también considerar
    enviar su cargo y sus adjuntos»): el entregable de `entregable`, los adjuntos que acompañan al documento (los de la
    línea «Adj.» y del expediente; las imágenes incrustadas ya van en el PDF) y los cargos vigentes, primero los del
    destinatario y después los de las copias. Los nombres son los de la convención (FIRM-, ADJ-, CR-; servicios/nombres.py).
    → [{nombre, ruta, clase}]; [] si el documento no existe."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import vigencia

    await _pdf_escrito(doc_id)
    async with SesionQillqasqa() as sesion:
        doc = await sesion.get(Documento, int(doc_id))
        if doc is None:
            return []
        pdf = (await _pdf_de(sesion, doc))["ruta"]
        adjuntos = [svc_adjuntos.ruta_en_disco(doc, a) for a in await svc_adjuntos.documentos_adjuntos(sesion, doc)]
        cargos = sorted(await vigencia.cargos_vigentes(sesion, doc), key=lambda a: (a.categoria != "recepcion", a.id))
        return en_orden_de_envio(pdf, adjuntos, [svc_adjuntos.ruta_en_disco(doc, a) for a in cargos])


ANCHO_IMAGEN_AVISO = 1240   # px de la primera página en el aviso del chat: se lee en el celular sin abrir el PDF


async def imagen_del_documento(doc_id: int, firmado: bool = True) -> dict | None:
    """La primera página del documento en PNG, la misma que da «Copiar como imagen» (servicios/imagen.py), para el aviso
    de su estado en el chat y en Telegram (2026-11-12, Edison: «el imagen debe ser ya el imagen que genera Qillqa»).
    `firmado=False`: la del PDF generado aunque ya haya firmado (lo que espera firma, lo que está en revisión).
    Se guarda en el caché de imágenes con su clave (un PDF recompilado da otra). → {nombre, ruta} o None (sin PDF)."""
    from qillqasqa.config import raiz_cache_imagenes
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import imagen
    from qillqasqa.servicios.pdf import principal

    await _pdf_escrito(doc_id)
    async with SesionQillqasqa() as sesion:
        doc = await sesion.get(Documento, int(doc_id))
        if doc is None:
            return None
        ruta = (await _pdf_de(sesion, doc))["ruta"] if firmado else principal(doc)
    if not ruta or not Path(str(ruta)).is_file():
        return None
    pdf = Path(str(ruta))
    carpeta = (raiz_cache_imagenes() or Path(pdf).parent / ".imagenes") / "avisos"
    clave = imagen.clave_de(pdf, 1, ANCHO_IMAGEN_AVISO)
    destino = imagen.ruta_cache(carpeta, clave)
    if not destino.is_file():
        datos = await asyncio.to_thread(imagen.png_de_pagina, pdf, 1, ANCHO_IMAGEN_AVISO)
        imagen.guardar_cache(carpeta, clave, "png", datos)
        if not destino.is_file():
            return None
    return {"nombre": f"{pdf.stem}.png", "ruta": str(destino)}


async def borrador_respuesta(usuario_id: int, campos: dict, nota: str, parrafos: list[str | dict] | None = None) -> dict:
    """Un oficio BORRADOR con esos campos y ese cuerpo (sin número). Cada párrafo es un texto o, desde el 2026-11-09, un
    nodo del editor ya armado (una tabla: el cuadro de proyectos de un oficio con varios CUI), que va tal cual."""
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
        if parrafos:
            doc.cuerpo = {"type": "doc", "content": [t if isinstance(t, dict) else {"type": "paragraph", "content": [{"type": "text", "text": t}]}
                                                     for t in parrafos]}
        doc.version_contenido = (doc.version_contenido or 0) + 1
        bitacora.registrar(sesion, doc.id, usuario, "editado", nota)
        await sesion.commit()
        return breve(doc)


async def tabla_vinculada(doc_id: int, nodo: dict, usuario_id: int | None = None, adoptar: bool = False) -> dict:
    """LA TABLA DE UN CONSOLIDADO, AL DÍA EN EL DOCUMENTO (2026-11-12; servicios/tablas_vinculadas.py). El anfitrión manda el
    nodo `table` nuevo de un consolidado vinculado y aquí se reemplaza el del mismo `consolidado`, por el camino del guardado
    (versión, bitácora, PDF). No se toca si alguien lo está editando (borrador vivo o texto compartido activo: lo hace su
    editor, que compara versiones; con `adoptar`, la primera tabla sin vínculo pasa a ser esta), si ya se firmó (`congelado`) o si no lo hace el sistema (`origen` distinto de «qillqa»).
    → {"estado": "actualizado" | "al_dia" | "en_edicion" | "congelado" | "sin_tabla" | "no_editable" | "no_existe"}."""
    from datetime import datetime, timedelta, timezone

    from qillqasqa import puertos
    from qillqasqa.api.documentos import _compilar_sin_perder
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ColabEstado, Documento
    from qillqasqa.servicios import bitacora, colab, tablas_vinculadas

    async with SesionQillqasqa() as sesion:
        doc = (await sesion.execute(select(Documento).where(Documento.id == int(doc_id)).with_for_update())).scalar_one_or_none()
        if doc is None:
            return {"estado": "no_existe"}
        if doc.estado in tablas_vinculadas.CONGELADOS:
            return {"estado": "congelado", "documento_estado": doc.estado}
        if doc.origen != "qillqa":
            return {"estado": "no_editable"}
        if doc.borrador is not None:
            return {"estado": "en_edicion"}
        hace_poco = datetime.now(timezone.utc) - timedelta(minutes=3)
        activo = (await sesion.execute(select(ColabEstado.documento).where(
            ColabEstado.documento.like(f"doc:{doc.id}:%"), ColabEstado.actualizado_en >= hace_poco))).first()
        if activo:
            return {"estado": "en_edicion"}
        cuerpo, n, cambio = tablas_vinculadas.reemplazar(doc.cuerpo, nodo, adoptar=adoptar)
        if not n:
            return {"estado": "sin_tabla"}
        if not cambio:
            return {"estado": "al_dia"}
        usuario = await puertos.cuenta(usuario_id)
        doc.cuerpo = cuerpo
        doc.version_contenido = (doc.version_contenido or 0) + 1
        await bitacora.versionar(sesion, doc, usuario, "Tabla al día con su consolidado")
        bitacora.registrar(sesion, doc.id, usuario, "editado", "tabla al día con su consolidado")
        # El contenido cambió por fuera de Yjs: el texto compartido viejo ya no corresponde.
        await colab.reiniciar_documento(sesion, doc)
        resultado = await _compilar_sin_perder(sesion, doc, rapido=True)
        await sesion.commit()
        return {"estado": "actualizado", "version": doc.version_contenido, "compilado": bool(resultado.get("compilado"))}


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


async def respuesta_retirada(entrada_id: int, doc_id: int) -> bool:
    """Deshace `respuesta_recibida` (2026-10-28: la Mesa de Partes vincula sola y lo automático se puede deshacer): quita
    la relación entrada:M → doc:N «responde» y aparta la actuación «Respuesta recibida» que dejó (no la borra)."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Actuacion, Relacion
    from qillqasqa.servicios import actuaciones

    origen, destino = f"entrada:{int(entrada_id)}", f"doc:{int(doc_id)}"
    async with SesionQillqasqa() as sesion:
        n = (await sesion.execute(delete(Relacion).where(
            Relacion.origen == origen, Relacion.destino == destino, Relacion.tipo == "responde"))).rowcount or 0
        for a in (await sesion.execute(select(Actuacion).where(
                Actuacion.entidad == destino, Actuacion.clase == "respuesta", Actuacion.fuente == origen,
                Actuacion.retirada_en.is_(None)))).scalars():
            actuaciones.retirar(a)
            n += 1
        await sesion.commit()
    return n > 0


def _destinatarios(d) -> dict:
    """Los destinatarios de un documento propio tal como están en sus campos (pura sobre la fila): cada línea entera
    («Nombre — Cargo») para reconocer a quién corresponde una respuesta, y la institución del destinatario si la hay.
    `copias`: las personas con copia, en el mismo formato (2026-11-08, Edison: «incluso nos puede responder una persona
    de la con copia»): pueden responder, pero no se espera su respuesta."""
    from qillqasqa.servicios import copias as svc_copias
    from qillqasqa.latex.redaccion import linea_por_elemento

    campos = d.campos or {}
    lineas = [ln.strip() for ln in str(linea_por_elemento(campos.get("destinatario_nombre")) or "").splitlines() if ln.strip()]
    cargo = str(campos.get("destinatario_cargo") or "").strip()
    if len(lineas) == 1 and cargo and " — " not in lineas[0]:
        lineas = [f"{lineas[0]} — {cargo}"]
    return {**breve(d), "tipo": d.tipo, "multiple": d.tipo.startswith("oficio_multiple") or len(lineas) > 1,
            "destinatarios": lineas, "institucion": str(campos.get("destinatario_institucion") or "").strip(),
            "copias": [f"{c['clave']} — {c['cargo']}" if c["cargo"] and c["cargo"] != c["clave"] else c["clave"]
                       for c in svc_copias.con_cargo(svc_copias.del_documento(campos))]}


async def destinatarios_de(doc_id: int) -> dict | None:
    """{id, numero, estado, asunto, tipo, multiple, destinatarios: [líneas], institucion} de un documento propio, para
    llevar quién respondió y quién falta (2026-10-28); None si no existe."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    async with SesionQillqasqa() as sesion:
        d = await sesion.get(Documento, int(doc_id))
        return _destinatarios(d) if d is not None else None


async def esperan_respuesta(limite: int = 400) -> list[dict]:
    """Los documentos enviados que llevan plazo de respuesta (servicios/plazos.py, el mismo cálculo de la bandeja), con
    sus destinatarios y su situación, los más recientes primero: lo que la Mesa de Partes cruza con las respuestas que
    llegaron para decir cuántas faltan (2026-10-28)."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import plazos

    async with SesionQillqasqa() as sesion:
        docs = (await sesion.execute(select(Documento).where(Documento.estado.in_(plazos.ENVIADOS))
                                     .order_by(Documento.id.desc()).limit(max(1, min(int(limite), 2000))))).scalars().all()
        if not docs:
            return []
        cat = await svc_adjuntos.por_categoria(sesion, [d.id for d in docs])
        calculo = await plazos.de_documentos(sesion, docs, svc_adjuntos.primera_recepcion(cat))
    return [{**_destinatarios(d), "situacion": calculo[d.id]["situacion"], "vence": calculo[d.id]["vence"]}
            for d in docs if calculo.get(d.id)]


async def borrador_ampliacion(usuario_id: int, campos: dict, documento: str, recibido: str, vence: str, dias: int,
                             nuevo: str) -> dict:
    from qillqasqa.servicios import plazos

    parrafos = plazos.cuerpo_ampliacion(tratamiento=str(campos.get("destinatario_tratamiento") or ""), recibido=recibido,
                                        vence=vence, dias=dias, nuevo=nuevo)
    campos = {**campos, "asunto": plazos.asunto_ampliacion(documento)}
    return await borrador_respuesta(usuario_id, campos, f"Borrador de ampliación de plazo ({dias} días hábiles) del documento recibido «{documento[:120]}»", parrafos)


async def por_estado(estados, limite: int = 20) -> dict:
    """Los documentos propios (públicos: ni ocultos ni privados) en esos estados, los más recientes primero, para el bot de
    Telegram (2026-11-09; solo lectura): {"total": n, "documentos": [{id, numero, estado, asunto, tipo, institucion,
    responsable_id, actualizado}]}."""
    from sqlalchemy import func

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    estados = [str(e) for e in (estados or [])]
    async with SesionQillqasqa() as sesion:
        base = select(Documento).where(Documento.estado.in_(estados), _publico())
        total = (await sesion.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
        docs = (await sesion.execute(base.order_by(Documento.actualizado_en.desc().nullslast(), Documento.id.desc())
                                     .limit(max(1, min(int(limite), 100))))).scalars().all()
    return {"total": total, "documentos": [{**breve(d), "tipo": d.tipo,
                                            "institucion": str((d.campos or {}).get("destinatario_institucion") or "").strip(),
                                            "responsable_id": d.responsable_id,
                                            "actualizado": d.actualizado_en.isoformat() if getattr(d, "actualizado_en", None) else ""}
                                           for d in docs]}


async def publicos(ids) -> set[int]:
    """De esos ids, los documentos que otros pueden ver (ni ocultos ni privados): lo que un canal externo, como el bot de
    Telegram, filtra antes de mostrar lo que dan `por_numero`, `por_expediente` o `esperan_respuesta` (2026-11-09)."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return set()
    async with SesionQillqasqa() as sesion:
        return set((await sesion.execute(select(Documento.id).where(Documento.id.in_(ids), _publico()))).scalars().all())


async def cuantos_por_estado() -> dict[str, int]:
    """Cuántos documentos propios públicos hay en cada estado (el tablero del bot; solo lectura)."""
    from sqlalchemy import func

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    async with SesionQillqasqa() as sesion:
        filas = (await sesion.execute(select(Documento.estado, func.count()).where(_publico()).group_by(Documento.estado))).all()
    return {e: n for e, n in filas}


async def fuentes() -> list[dict]:
    """Lo que Gestión documental aporta al MOTOR DE CONSOLIDADOS de Qillqa (2026-11-08; servicios/consolidados.py)."""
    from qillqasqa.servicios import consolidados

    return await consolidados.fuentes_documentos()


async def consolidado(clave: str, filtros: list[dict] | None = None) -> list[dict]:
    from qillqasqa.servicios import consolidados

    return await consolidados.consolidado_documentos(clave, filtros)


# --- para el bot del chat (2026-11-10): consultar y gestionar desde una conversación ---------------------------

# Lo que salió de la entidad y sigue en trámite: el enviado y el que se observó después de enviarlo.
ESTADOS_ENVIADOS = ("ENVIADO", "OBSERVADO_ENVIADO")
# Las situaciones del plazo de respuesta (servicios/plazos.py) en que el documento todavía espera.
SITUACIONES_EN_ESPERA = ("vencido", "por_vencer", "en_plazo")
FILTROS = ("estado", "estados", "enviados", "en_seguimiento", "con_respuesta", "vencido", "entidad", "responsable_id",
           "autor_id", "de", "tipo", "desde", "hasta", "texto", "es_pedido", "ambito", "numero", "anio")
AMBITOS = ("interno", "externo")
LARGO_MAXIMO = 4000   # el de una observación, una indicación o una actuación en la web


def _llano(texto) -> str:
    from qillqasqa.servicios.lectura_documental import normalizar

    return normalizar(str(texto or ""))


def _contiene(fila: dict, campos: tuple[str, ...], buscado) -> bool:
    """¿Están todas las palabras de `buscado` en esos campos de la fila? Sin tildes ni mayúsculas."""
    donde = _llano(" ".join(str(fila.get(c) or "") for c in campos))
    return all(p in donde for p in _llano(buscado).split())


def _dia(fila: dict) -> str:
    """El día de un documento para un rango: su fecha (la fila del consolidado la trae ya recortada a AAAA-MM-DD) si
    es una fecha; si no, el día en que se creó. Pura: no pasa por «pegado.v1»."""
    from datetime import date

    for valor in (fila.get("fecha"), fila.get("creado_en")):
        try:
            return date.fromisoformat(str(valor or "").strip()[:10]).isoformat()
        except ValueError:
            continue
    return ""


def numero_de_fila(fila: dict) -> int | None:
    """El número de serie de una fila por su código corto («OF-0204» → 204); None si aún no tiene número."""
    import re

    m = re.search(r"-(\d+)$", str(fila.get("corta") or ""))
    return int(m.group(1)) if m else None


def _entero(valor, nombre: str) -> int:
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise ValueError(f"El filtro «{nombre}» espera el número de una cuenta, no «{valor}».") from None


def filtrar_filas(filas, filtros: dict | None = None) -> list[dict]:
    """Las filas de `consolidados.fila_de_documento` que pasan TODOS los filtros (pura; los vacíos no cuentan):

    - `estado` / `estados`: uno o varios estados del flujo (BORRADOR, EN_REVISION…);
    - `enviados`, `en_seguimiento` (lleva plazo de respuesta y aún no la tiene), `con_respuesta`, `vencido` (el plazo ya
      pasó): True los pide, False los excluye;
    - `entidad`: palabras que deben estar en la institución, el destinatario o su cargo;
    - `responsable_id`, `autor_id`, `de` (la cuenta es su autora o su encargada);
    - `tipo`: uno o varios tipos (oficio, carta, acta…); `desde` / `hasta`: AAAA-MM-DD, ambos inclusive;
    - `texto`: palabras que deben estar en el número, el asunto, la sumilla, la referencia o el destinatario.
    - `es_pedido` (2026-11-12): True, los que piden información o respuesta; False, los demás (antes el chat traía mil y
      los separaba él);
    - `ambito` (2026-11-12): «interno» (al Congreso o un memorando) o «externo», el de servicios/ambito.py;
    - `numero` (2026-11-12): el número de su serie («OF-0204» es el 204); `anio`: AAAA, en su periodo o en su fecha.

    Un filtro que no existe o un valor que no se entiende es un ValueError, nunca un listado completo por descuido."""
    from datetime import date

    pedidos = {k: v for k, v in (filtros or {}).items() if v is not None and v != "" and v != [] and v != ()}
    ajenos = sorted(set(pedidos) - set(FILTROS))
    if ajenos:
        raise ValueError(f"No conozco el filtro «{ajenos[0]}». Los que hay: {', '.join(FILTROS)}.")

    def varios(clave: str) -> list:
        v = pedidos.get(clave, [])
        return [v] if isinstance(v, (str, int)) else list(v)

    def segun(clave: str, prueba):
        quiere = bool(pedidos[clave])
        return lambda f: bool(prueba(f)) == quiere

    pruebas = []
    estados = {str(e).strip().upper() for e in varios("estado") + varios("estados")}
    if estados:
        pruebas.append(lambda f: f.get("estado") in estados)
    tipos = {str(t).strip().lower() for t in varios("tipo")}
    if tipos:
        pruebas.append(lambda f: f.get("tipo") in tipos)
    if "enviados" in pedidos:
        pruebas.append(segun("enviados", lambda f: f.get("estado") in ESTADOS_ENVIADOS))
    if "en_seguimiento" in pedidos:
        pruebas.append(segun("en_seguimiento", lambda f: f.get("situacion") in SITUACIONES_EN_ESPERA))
    if "con_respuesta" in pedidos:
        pruebas.append(segun("con_respuesta", lambda f: f.get("con_respuesta")))
    if "vencido" in pedidos:
        pruebas.append(segun("vencido", lambda f: f.get("situacion") == "vencido"))
    if "es_pedido" in pedidos:
        pruebas.append(segun("es_pedido", lambda f: f.get("es_pedido")))
    if "ambito" in pedidos:
        ambito = str(pedidos["ambito"]).strip().lower()
        if ambito not in AMBITOS:
            raise ValueError(f"El ámbito es «interno» o «externo», no «{pedidos['ambito']}».")
        pruebas.append(lambda f: f.get("ambito") == ambito)
    if "numero" in pedidos:
        try:
            numero = int(str(pedidos["numero"]).strip())
        except ValueError:
            raise ValueError(f"El filtro «numero» espera el número del documento, no «{pedidos['numero']}».") from None
        pruebas.append(lambda f: numero_de_fila(f) == numero)
    if "anio" in pedidos:
        anio = str(pedidos["anio"]).strip()
        if not (len(anio) == 4 and anio.isdigit()):
            raise ValueError(f"El año se escribe con cuatro cifras (AAAA), no «{pedidos['anio']}».")
        pruebas.append(lambda f: anio in str(f.get("periodo") or "") or str(f.get("fecha") or "").startswith(anio))
    if "entidad" in pedidos:
        pruebas.append(lambda f: _contiene(f, ("institucion", "destinatario", "destinatario_cargo"), pedidos["entidad"]))
    if "texto" in pedidos:
        pruebas.append(lambda f: _contiene(f, ("numero", "corta", "asunto", "sumilla", "referencia", "destinatario", "institucion"),
                                           pedidos["texto"]))
    if "responsable_id" in pedidos:
        responsable = _entero(pedidos["responsable_id"], "responsable_id")
        pruebas.append(lambda f: f.get("responsable_id") == responsable)
    if "autor_id" in pedidos:
        autor = _entero(pedidos["autor_id"], "autor_id")
        pruebas.append(lambda f: f.get("creado_por") == autor)
    if "de" in pedidos:
        cuenta = _entero(pedidos["de"], "de")
        pruebas.append(lambda f: cuenta in (f.get("creado_por"), f.get("responsable_id")))
    for clave in ("desde", "hasta"):
        if clave not in pedidos:
            continue
        try:
            limite = date.fromisoformat(str(pedidos[clave]).strip()[:10]).isoformat()
        except ValueError:
            raise ValueError(f"No entiendo la fecha «{pedidos[clave]}»: escríbala como AAAA-MM-DD.") from None
        pruebas.append((lambda f, d=limite: bool(_dia(f)) and _dia(f) >= d) if clave == "desde"
                       else (lambda f, h=limite: bool(_dia(f)) and _dia(f) <= h))
    return [f for f in filas if all(p(f) for p in pruebas)]


def _mensaje_de(detalle) -> str:
    """El mensaje para la persona de un rechazo de la API: su texto, o el `mensaje` de un detalle con código (el de
    servicios/minimos.py: «faltan_datos»)."""
    if isinstance(detalle, dict):
        detalle = detalle.get("mensaje") or detalle.get("codigo")
    return str(detalle or "").strip() or "La operación no procede."


def _como_error(er) -> Exception:
    """El rechazo de un endpoint (HTTPException) como lo espera quien llama por contrato: PermissionError si es de
    permiso (403); ValueError con el mismo mensaje, lo demás."""
    clase = PermissionError if getattr(er, "status_code", 0) == 403 else ValueError
    return clase(_mensaje_de(getattr(er, "detail", "")))


def destino_de_observar(estado: str) -> str:
    """El estado al que pasa un documento al observarlo (el de servicios/revision.py); ValueError si desde ese estado
    no se observa."""
    from qillqasqa.flujo import ETIQUETA
    from qillqasqa.servicios.revision import _OBSERVAR

    destino = _OBSERVAR.get(estado)
    if destino is None:
        raise ValueError(f"Un documento «{ETIQUETA.get(estado, estado)}» no se puede observar: solo el que está en revisión "
                         "o el que ya se envió.")
    return destino


def _texto_pedido(texto, que: str, minimo: int = 1) -> str:
    """El texto que escribió la persona, recortado; ValueError si queda corto o no cabe."""
    texto = str(texto or "").strip()
    if len(texto) < minimo:
        raise ValueError(f"Escriba {que}" + (f" (al menos {minimo} letras)." if minimo > 1 else "."))
    if len(texto) > LARGO_MAXIMO:
        raise ValueError(f"El texto es muy largo ({len(texto)} letras): el máximo es {LARGO_MAXIMO}.")
    return texto


async def _quien(usuario_id, escribe: bool = False):
    """La cuenta en cuyo nombre se consulta o se escribe; PermissionError si no existe, está desactivada o, para
    escribir, es de invitado (la misma guarda de la web)."""
    from qillqasqa import puertos

    try:
        usuario = await puertos.cuenta(int(usuario_id))
    except (TypeError, ValueError):
        usuario = None
    if usuario is None or not usuario.activo:
        raise PermissionError("No reconozco su cuenta de Qillqa o está desactivada.")
    if escribe and usuario.rol == "invitado":
        raise PermissionError("La cuenta de invitado solo puede consultar.")
    return usuario


async def _visible(sesion, doc_id, usuario):
    """El documento, si esa cuenta lo puede ver POR EL CHAT: la regla de servicios/visibilidad.py (un borrador privado,
    solo su autor y su encargado) y, además, nada de lo oculto, tampoco al administrador (una conversación no es la
    bandeja). Como la web, no dice si existe: «El documento no existe.»"""
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios.visibilidad import visible_para

    try:
        doc = await sesion.get(Documento, int(doc_id))
    except (TypeError, ValueError):
        doc = None
    if doc is None or doc.oculto or not visible_para(doc, usuario):
        raise ValueError("El documento no existe.")
    return doc


async def _pdf_de(sesion, doc) -> dict:
    """{firmado, ruta}: el FIRMADO si lo tiene en disco; si no, el PDF generado; `ruta` None si no hay PDF."""
    from qillqasqa.modelos import Adjunto
    from qillqasqa.servicios.adjuntos import ruta_en_disco
    from qillqasqa.servicios.pdf import principal

    firmado = (await sesion.execute(select(Adjunto).where(Adjunto.documento_id == doc.id, Adjunto.categoria == "firmado")
                                    .order_by(Adjunto.id.desc()))).scalars().first()
    ruta = None
    if firmado is not None:
        r = ruta_en_disco(doc, firmado)
        ruta = r if r is not None and r.is_file() else None
    if ruta is None:
        ruta = principal(doc)
    return {"firmado": firmado is not None, "ruta": str(ruta) if ruta else None}


def _id_de_persona(valor) -> int:
    """El id de la cuenta que la persona eligió (encargado, revisor); ValueError en español si no es un número."""
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise ValueError("No reconozco a esa persona: elíjala de la lista.") from None


async def _ficha_tras_escribir(sesion, doc, usuario, hecho) -> dict:
    """La respuesta de una escritura YA confirmada: la ficha completa más `hecho` (lo calcula `hecho()`, con el
    documento releído) y `visible` True. Armarla nunca hace fallar lo hecho: si esa cuenta ya no ve el documento (el
    encargado que no es autor de un borrador privado y lo pasa a otra persona) sale solo {id, enlace, visible False,
    hecho}, sin nada del documento; si la lectura falla, lo mismo con `visible` True y `aviso`, y queda en el registro."""
    from qillqasqa.servicios.visibilidad import visible_para

    minimo = {"id": doc.id, "enlace": f"/documentos/{doc.id}"}
    try:
        await sesion.refresh(doc)
    except Exception:   # noqa: BLE001 (lo escrito ya está confirmado; sin releer queda lo que la sesión tiene)
        log.exception("No pude releer el documento %s tras escribir; la escritura quedó hecha.", doc.id)
    hecho = hecho()
    if doc.oculto or not visible_para(doc, usuario):
        return {**minimo, "visible": False, "hecho": hecho}
    try:
        return {**await _ficha_completa(sesion, doc, usuario), "visible": True, "hecho": hecho}
    except Exception:   # noqa: BLE001 (un fallo al leer no deshace ni niega la escritura)
        log.exception("No pude armar la ficha del documento %s tras escribir; la escritura quedó hecha.", doc.id)
        return {**minimo, "visible": True, "hecho": hecho,
                "aviso": "Quedó hecho, pero no pude leer la ficha actualizada: ábrala en Qillqa."}


async def _ficha_completa(sesion, doc, usuario) -> dict:
    """La ficha de `ficha_completa`, con lo que la web muestra en los paneles del documento (cada parte, leída por el
    mismo camino que su panel)."""
    from qillqasqa import puertos
    from qillqasqa.api import seguimiento as api_seguimiento
    from qillqasqa.api.documentos import historial
    from qillqasqa.flujo import ETIQUETA, transicion_permitida, ve_autoria
    from qillqasqa.servicios import actuaciones as svc_actuaciones
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import envios, expediente, tramite
    from qillqasqa.servicios.revision import _OBSERVAR

    nombres = await puertos.nombres_de({i for i in (doc.responsable_id, doc.creado_por) if i})
    comentarios = await api_seguimiento.listar_comentarios(doc.id, usuario, sesion)
    anexos = []
    for a in await svc_adjuntos.documentos_adjuntos(sesion, doc):
        r = svc_adjuntos.ruta_en_disco(doc, a)
        anexos.append({**svc_adjuntos.resumen(a), "ruta": str(r) if r is not None and r.is_file() else None})
    # El cargo de recepción (2026-11-12): los vigentes, primero el del destinatario y después los de las copias.
    from qillqasqa.servicios import vigencia

    cargos = []
    for a in sorted(await vigencia.cargos_vigentes(sesion, doc), key=lambda a: (a.categoria != "recepcion", a.id)):
        r = svc_adjuntos.ruta_en_disco(doc, a)
        cargos.append({**svc_adjuntos.resumen(a), "de_copia": a.categoria == "recepcion_copia",
                       "ruta": str(r) if r is not None and r.is_file() else None})
    exp = expediente.existente(doc)
    return {
        **describir(doc), "estado_etiqueta": ETIQUETA.get(doc.estado, doc.estado), "fecha": ficha(doc)["fecha"],
        "privado": _es_privado(doc), "responsable": nombres.get(doc.responsable_id or 0, ""),
        "autor_id": doc.creado_por, "autor": nombres.get(doc.creado_por or 0, "") if ve_autoria(usuario) else "",
        "enlace": f"/documentos/{doc.id}",
        # Lo que esta cuenta puede pedir desde el chat con el documento como está (nunca aprobar, firmar ni enviar).
        "puede": {"observar": doc.estado in _OBSERVAR and transicion_permitida(doc.estado, _OBSERVAR[doc.estado], usuario.rol),
                  "mandar_a_revision": transicion_permitida(doc.estado, "EN_REVISION", usuario.rol),
                  "escribir": usuario.rol != "invitado"},
        "historial": await historial(doc.id, usuario, sesion),
        "comentarios": comentarios, "observaciones": [c for c in comentarios if c.get("tipo") == "observacion"],
        "asignaciones": await api_seguimiento.listar_asignaciones(doc.id, usuario, sesion),
        "actuaciones": await svc_actuaciones.listar(sesion, f"doc:{doc.id}"),
        "plazo": await api_seguimiento._plazo_de(sesion, doc),
        "tramite": await tramite.de_documento(sesion, doc),
        "envios": await envios.listar(sesion, doc.id),
        "pdf": await _pdf_de(sesion, doc), "anexos": anexos, "cargos": cargos, "expediente": str(exp) if exp else None,
    }


async def listar(filtros: dict | None = None, usuario_id: int | None = None, limite: int = 200) -> dict:
    """Los documentos propios que pasan los filtros de `filtrar_filas`, del más nuevo al más viejo:
    {"total": n, "documentos": [fila]} con la fila del consolidado (servicios/consolidados.py: número, asunto,
    destinatario, institución, estado, situación del plazo, respuestas…) más `responsable` (su nombre) y el estado en
    palabras del flujo. Con `usuario_id`, lo que esa cuenta ve por el chat (lo público y sus borradores privados; lo
    oculto, nunca); sin él, solo lo público. Solo lee."""
    from types import SimpleNamespace

    from qillqasqa import puertos
    from qillqasqa.flujo import ETIQUETA
    from qillqasqa.servicios import consolidados
    from qillqasqa.servicios.visibilidad import condicion

    filtrar_filas([], filtros)   # un filtro mal escrito se rechaza antes de leer nada
    try:
        limite = max(1, min(int(limite), 1000))
    except (TypeError, ValueError):
        raise ValueError(f"El límite del listado es un número, no «{limite}».") from None
    quien = None
    if usuario_id:
        usuario = await _quien(usuario_id)
        quien = condicion(SimpleNamespace(id=usuario.id, rol=""))   # sin rol: lo oculto no sale ni al administrador
    filas = filtrar_filas(await consolidados._filas_documentos(quien), filtros)
    pagina = filas[:limite]
    encargados_ = {f["responsable_id"] for f in pagina if f.get("responsable_id")}
    nombres = await puertos.nombres_de(encargados_) if encargados_ else {}
    return {"total": len(filas),
            "documentos": [{**f, "estado_etiqueta": ETIQUETA.get(f.get("estado"), f.get("estado_etiqueta")),
                            "responsable": nombres.get(f.get("responsable_id") or 0, "")} for f in pagina]}


def leer_codigo(codigo: str) -> tuple[str, int, str] | None:
    """(serie, número, año) de un código como se escribe: «OF-0204», «OF-204-2026», «Oficio N.º 204-2026-2027», «204».
    La serie y el año pueden faltar («»); None si no hay número. Pura."""
    import re

    m = re.match(r"\s*([^\W\d_]+)?[\s.-]*(?:N\.?\s*[º°o]\.?\s*)?(\d+)(?:\s*[-/]\s*(\d{4}))?", str(codigo or ""))
    if not m:
        return None
    return (m.group(1) or "").strip(), int(m.group(2)), m.group(3) or ""


def de_la_serie(fila: dict, serie: str) -> bool:
    """¿La fila es de esa serie por su código («OF», «OM»)? Sin tildes ni mayúsculas."""
    s = _llano(serie)
    return _llano(fila.get("serie")) == s or _llano(fila.get("corta")).startswith(s + "-")


def del_tipo(fila: dict, nombre: str) -> bool:
    """¿La fila es de ese tipo por su nombre («oficio», «carta»)?"""
    s = _llano(nombre)
    return _llano(fila.get("tipo_nombre")).startswith(s) or str(fila.get("tipo") or "").startswith(s)


async def por_codigo(codigo: str, usuario_id: int | None = None, limite: int = 20) -> dict:
    """Los documentos que lleva ese código (2026-11-12; antes el chat listaba por texto y separaba la serie él):
    {"total", "documentos"} con las filas de `listar`, lo que esa cuenta ve. La serie se busca primero por su código
    («OF»); si ninguno lo lleva, por el nombre del tipo («oficio»). ValueError si el código no trae un número."""
    leido = leer_codigo(codigo)
    if leido is None:
        raise ValueError(f"No encuentro un número en «{codigo}»: escríbalo como OF-0204 o OF-204-2026.")
    serie, numero, anio = leido
    filtros = {"numero": numero, **({"anio": anio} if anio else {})}
    filas = (await listar(filtros, usuario_id=usuario_id, limite=1000))["documentos"]
    if serie:
        filas = [f for f in filas if de_la_serie(f, serie)] or [f for f in filas if del_tipo(f, serie)]
    try:
        limite = max(1, min(int(limite), 200))
    except (TypeError, ValueError):
        raise ValueError(f"El límite es un número, no «{limite}».") from None
    return {"total": len(filas), "documentos": filas[:limite]}


async def ficha_completa(doc_id: int, usuario_id: int) -> dict:
    """Todo lo que la web muestra de un documento, para quien lo pide desde el chat: la descripción de `describir`, el
    estado en palabras, `responsable`, `autor`, `puede` (lo que esa cuenta puede pedir aquí), `historial` (la bitácora),
    `comentarios` y `observaciones`, `asignaciones`, `actuaciones` (el seguimiento), `plazo` (el de respuesta, o None),
    `tramite`, `envios`, `pdf` {firmado, ruta}, `anexos` [{id, nombre, etiqueta…, ruta}], `cargos` (los de recepción
    vigentes, con `de_copia`; 2026-11-12) y `expediente` (su ruta, o
    None): las rutas son del disco, para adjuntar el archivo. ValueError si no existe o esa cuenta no lo puede ver."""
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        usuario = await _quien(usuario_id)
        return await _ficha_completa(sesion, await _visible(sesion, doc_id, usuario), usuario)


async def registrar_actuacion(doc_id: int, texto: str, usuario_id: int, clase: str = "nota", fecha: str | None = None) -> dict:
    """Anota una actuación en el seguimiento del documento (una llamada, una reiteración, una nota…), por el camino de
    la web (api/actuaciones.py: bitácora y evento «documento.actuacion»). `fecha` AAAA-MM-DD (hoy si no llega). → la
    ficha completa, con `hecho` {accion, actuacion}. Su propia sesión y commit."""
    from datetime import date

    from fastapi import HTTPException

    from qillqasqa.api.actuaciones import Nueva, crear
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.servicios.lectura_documental import hoy_local

    texto = _texto_pedido(texto, "qué pasó: la actuación no puede quedar vacía")
    try:
        dia = date.fromisoformat(str(fecha).strip()[:10]).isoformat() if fecha else hoy_local()
    except ValueError:
        raise ValueError(f"No entiendo la fecha «{fecha}»: escríbala como AAAA-MM-DD.") from None
    async with SesionQillqasqa() as sesion:
        usuario = await _quien(usuario_id, escribe=True)
        doc = await _visible(sesion, doc_id, usuario)
        try:
            actuacion = await crear(Nueva(entidad=f"doc:{doc.id}", fecha=dia, clase=str(clase or "nota"), texto=texto), usuario, sesion)
        except HTTPException as er:
            raise _como_error(er) from None
        return await _ficha_tras_escribir(sesion, doc, usuario, lambda: {"accion": "actuacion", "actuacion": actuacion})


async def observar(doc_id: int, texto: str, usuario_id: int) -> dict:
    """Observa el documento diciendo qué hay que corregir: en revisión pasa a «Observado»; ya enviado, a «Observado
    posterior». Es el cambio de estado de la web (api/documentos.py: valida el rol, guarda la observación, avisa y emite
    «documento.estado»). → la ficha completa, con `hecho` {accion, estado}. Su propia sesión y commit."""
    from fastapi import HTTPException

    from qillqasqa.api.documentos import CambioEstado, cambiar_estado
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.flujo import transicion_permitida
    from qillqasqa.servicios.comentarios import LARGO_MINIMO

    texto = _texto_pedido(texto, "qué hay que corregir, para que quien lo redactó sepa qué cambiar", LARGO_MINIMO)
    async with SesionQillqasqa() as sesion:
        usuario = await _quien(usuario_id, escribe=True)
        doc = await _visible(sesion, doc_id, usuario)
        destino = destino_de_observar(doc.estado)
        if not transicion_permitida(doc.estado, destino, usuario.rol):
            raise PermissionError(f"Su rol («{usuario.rol}») no puede observar este documento.")
        try:
            await cambiar_estado(doc.id, CambioEstado(estado=destino, comentario=texto), usuario, sesion)
        except HTTPException as er:
            raise _como_error(er) from None
        return await _ficha_tras_escribir(sesion, doc, usuario, lambda: {"accion": "observado", "estado": doc.estado})


async def aprobar_y_numerar(doc_id: int, usuario_id: int) -> dict:
    """Aprueba un documento EN REVISIÓN y le asigna su número oficial por el mismo camino de la web (`/generar`: mínimos
    del tipo, contador transaccional, bitácora, compilación, «documento.numerado»), con lo que tiene guardado. Es la
    aprobación con una reacción en Telegram (2026-11-12, Edison eligió «Aprobar y numerar»): la reacción de quien
    revisa vale como la verificación de destinatario, asunto, fecha y copias, y así queda en la bitácora.
    Solo quien revisa (diputado, asesor o administrador). → la ficha completa con `hecho` {accion, estado, numero}.
    ValueError / PermissionError en español. Su propia sesión y commit."""
    from fastapi import HTTPException

    from qillqasqa.api.documentos import DatosDocumento, generar_oficial
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.flujo import _ROLES_REVISOR
    from qillqasqa.servicios import bitacora

    async with SesionQillqasqa() as sesion:
        usuario = await _quien(usuario_id, escribe=True)
        doc = await _visible(sesion, doc_id, usuario)
        if doc.estado != "EN_REVISION":
            raise ValueError("Solo se aprueba un documento en revisión.")
        if usuario.rol not in _ROLES_REVISOR:
            raise PermissionError(f"Su rol («{usuario.rol}») no puede aprobar documentos.")
        try:
            r = await generar_oficial(doc.id, DatosDocumento(campos=dict(doc.campos or {}), cuerpo=doc.cuerpo or {},
                                                             copias_verificadas=True, version_base=doc.version_contenido),
                                      usuario, sesion)
        except HTTPException as er:
            await sesion.rollback()
            raise _como_error(er) from None
        bitacora.registrar(sesion, doc.id, usuario, "aprobado", "Aprobado con una reacción en Telegram")
        await sesion.commit()
        return await _ficha_tras_escribir(sesion, doc, usuario, lambda: {
            "accion": "aprobado", "estado": doc.estado, "numero": r.get("numero_completo")})


async def mandar_a_revision(doc_id: int, usuario_id: int, revisor_id: int | None = None) -> dict:
    """Pasa el documento a «En revisión» por el cambio de estado de la web (mínimos del tipo, rol, revisor, aviso y
    «documento.estado»). Desde borrador hace falta `revisor_id` (la web obliga a elegirlo; puede ser quien lo manda);
    al volver de observado no (levanta las observaciones abiertas). → la ficha completa, con `hecho`
    {accion, estado, observaciones_levantadas}. Su propia sesión y commit."""
    from fastapi import HTTPException

    from qillqasqa.api.documentos import CambioEstado, cambiar_estado
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.flujo import ETIQUETA, transicion_permitida

    async with SesionQillqasqa() as sesion:
        usuario = await _quien(usuario_id, escribe=True)
        doc = await _visible(sesion, doc_id, usuario)
        if doc.estado == "EN_REVISION":
            raise ValueError("El documento ya está en revisión.")
        if doc.estado not in ("BORRADOR", "OBSERVADO"):
            raise ValueError(f"Un documento «{ETIQUETA.get(doc.estado, doc.estado)}» no pasa a revisión: solo un borrador o uno observado.")
        if not transicion_permitida(doc.estado, "EN_REVISION", usuario.rol):
            raise PermissionError(f"Su rol («{usuario.rol}») no puede mandar este documento a revisión.")
        if doc.estado == "BORRADOR" and not revisor_id:
            raise ValueError("Elija quién revisa el documento (puede ser usted).")
        revisor = _id_de_persona(revisor_id) if revisor_id else None
        try:
            hecho = await cambiar_estado(doc.id, CambioEstado(estado="EN_REVISION", responsable_id=revisor), usuario, sesion)
        except HTTPException as er:
            raise _como_error(er) from None
        return await _ficha_tras_escribir(sesion, doc, usuario, lambda: {
            "accion": "a_revision", "estado": doc.estado,
            "observaciones_levantadas": (hecho or {}).get("observaciones_levantadas", 0)})


async def reasignar(doc_id: int, responsable_id: int, usuario_id: int, nota: str = "") -> dict:
    """Encarga el documento a otra persona, con la indicación de lo que debe hacer si llega `nota`: el cambio de
    responsable de la web (api/seguimiento.py: historial de encargos, indicación pendiente, aviso al encargado y
    bitácora). Desde el chat no se deja un documento sin encargado. → la ficha completa, con `hecho`
    {accion, responsable_id, responsable}. Su propia sesión y commit."""
    from fastapi import HTTPException

    from qillqasqa import puertos
    from qillqasqa.api.seguimiento import CambioResponsable, cambiar_responsable
    from qillqasqa.db import SesionQillqasqa

    nota = str(nota or "").strip()
    if len(nota) > LARGO_MAXIMO:
        raise ValueError(f"La indicación es muy larga ({len(nota)} letras): el máximo es {LARGO_MAXIMO}.")
    async with SesionQillqasqa() as sesion:
        usuario = await _quien(usuario_id, escribe=True)
        doc = await _visible(sesion, doc_id, usuario)
        destino = await puertos.cuenta(_id_de_persona(responsable_id))
        if destino is None or not destino.activo:
            raise ValueError("La persona indicada no es una cuenta activa.")
        if doc.responsable_id == destino.id:
            raise ValueError(f"{destino.nombre_completo} ya tiene a su cargo este documento.")
        try:
            hecho = await cambiar_responsable(doc.id, CambioResponsable(responsable_id=destino.id, nota=nota), usuario, sesion)
        except HTTPException as er:
            raise _como_error(er) from None
        # Quien encarga un borrador privado del que no es autor deja de verlo: la respuesta sale mínima (ver _ficha_tras_escribir).
        return await _ficha_tras_escribir(sesion, doc, usuario, lambda: {
            "accion": "reasignado", "responsable_id": hecho["responsable_id"], "responsable": hecho["responsable"]})


# --- para el Directorio (2026-11-14): lo enviado a una persona o a una institución ------------------------------------


def enviados_a(docs, persona: dict | None = None, institucion: dict | None = None, idx=None, ver=lambda d: True) -> list[dict]:
    """Los documentos propios de `docs` que van a esa persona ({id, nombre}) o a esa institución ({id, nombre, siglas})
    como destinatario o con copia (servicios/documentos_de_contacto.py), del más nuevo al más viejo: el breve
    {id, numero, estado, asunto} más `fecha` (AAAA-MM-DD), `tipo`, `rol` («destinatario» o «copia») y `por` («ficha»,
    «vinculo» o «nombre»: cómo se reconoció). Lo recibido de fuera, lo que `ver` no deja ver y un borrador descartado
    (archivado sin número) no salen. Pura sobre las filas."""
    from qillqasqa.servicios import documentos_de_contacto as ddc
    from qillqasqa.tipos import es_externo

    if not persona and not institucion:
        return []
    salida = []
    for d in docs:
        if es_externo(d.tipo) or not ver(d) or (d.estado == "ARCHIVADO" and d.numero is None):
            continue
        if persona:
            hallado = ddc.de_persona(d.campos, getattr(d, "vinculos", None), int(persona["id"]), str(persona.get("nombre") or ""))
        else:
            hallado = ddc.de_institucion(d.campos, int(institucion["id"]), str(institucion.get("nombre") or ""),
                                         str(institucion.get("siglas") or ""), idx)
        if hallado is None:
            continue
        b = breve(d)
        fecha = _fecha((d.campos or {}).get("fecha") or "") or (d.creado_en.date().isoformat() if getattr(d, "creado_en", None) else "")
        salida.append({**b, "asunto": b["asunto"].replace("\n", " "), "fecha": fecha, "tipo": d.tipo,
                       "rol": hallado[0], "por": hallado[1]})
    salida.sort(key=lambda f: (f["fecha"], f["id"]), reverse=True)
    return salida


async def de_destinatario(persona: dict | None = None, institucion: dict | None = None, usuario_id: int | None = None,
                          limite: int = 200) -> dict:
    """Lo que el despacho envió a una persona ({id, nombre}) o a una institución ({id, nombre, siglas}) del Directorio:
    {"total": n, "documentos": [fila de `enviados_a`]}, `limite` como mucho. Con `usuario_id`, lo que esa cuenta ve en
    la bandeja (servicios/visibilidad.py: lo oculto, solo el administrador; un borrador privado, su autor y su encargado);
    sin ella, solo lo público. Solo lee (2026-11-14, la ficha de un contacto y la de una institución)."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import instituciones_destino as svc_inst
    from qillqasqa.servicios.visibilidad import visible_para

    usuario = await _quien(usuario_id) if usuario_id else None
    ver = (lambda d: visible_para(d, usuario)) if usuario is not None else _es_publico
    try:
        limite = max(1, min(int(limite), 1000))
    except (TypeError, ValueError):
        limite = 200
    async with SesionQillqasqa() as sesion:
        docs = list((await sesion.execute(select(Documento))).scalars().all())
        idx = await svc_inst.indice(sesion) if institucion else None
        filas = enviados_a(docs, persona, institucion, idx, ver)
        total, filas = len(filas), filas[:limite]
        await _con_entrega(sesion, docs, filas)
    return {"total": total, "documentos": filas}


async def _con_entrega(sesion, docs, filas: list[dict]) -> None:
    """A cada fila de `enviados_a`, en qué va (`situacion`: {clave, texto, ayuda}), por qué medios salió (`medios`,
    claves de `tramite.MEDIOS`) y si tiene un documento de respuesta (`respondido`). 2026-12-13, Edison, en el historial
    de trato: «que me indique sutil y elegantemente el estado del documento y por qué medios se envió»."""
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import ambito as svc_ambito
    from qillqasqa.servicios import plazos, tramite

    if not filas:
        return
    ids = [f["id"] for f in filas]
    por_id = {d.id: d for d in docs}
    cat = await svc_adjuntos.por_categoria(sesion, ids)
    congreso = await svc_ambito.indice_congreso(sesion)
    respondidos = await plazos.con_respuesta_documental(sesion, ids)
    vacio = {"firmado": None, "recepciones": [], "envios": []}
    for f in filas:
        d = por_id[f["id"]]
        c = cat.get(d.id, vacio)
        f["situacion"] = tramite.situacion_breve(d.estado, d.numero, tramite.de_categoria(d, c, svc_ambito.clasificar(d, congreso)))
        f["medios"] = tramite.medios_de(c)
        f["respondido"] = d.id in respondidos


def documentos_de_personas(docs, personas: list[dict], ver=lambda d: True) -> dict[int, list]:
    """Los documentos propios que van a cada contacto del Directorio (destinatario o copia): {persona_id: [documento]},
    solo los que tienen alguno. Se reconoce como en su ficha (`enviados_a`): por el número, por el vínculo puesto a mano
    o por su nombre. Pura."""
    from qillqasqa.servicios import destinos as svc_destinos
    from qillqasqa.servicios import documentos_de_contacto as ddc
    from qillqasqa.servicios import matriz as svc_matriz
    from qillqasqa.servicios.destinatario_vinculo import vinculo
    from qillqasqa.tipos import es_externo

    # `ddc.misma_persona` para todas las fichas a la vez: es ella si el nombre es igual o si todas las palabras clave de
    # la ficha están en lo escrito. Cada ficha se guarda bajo su primera palabra clave, y de un nombre escrito solo se
    # miran las fichas guardadas bajo alguna de sus palabras (comparar una por una tardaba 20 s con 1700 contactos).
    por_palabra: dict[str, list[tuple[int, str, frozenset]]] = {}
    for x in personas or []:
        nombre = str(x.get("nombre") or "")
        claves = ddc.claves_de_nombre(nombre)
        if len(claves) >= 2 and svc_matriz.clave_persona(nombre):
            por_palabra.setdefault(claves[0], []).append((int(x["id"]), svc_matriz.clave_persona(nombre), frozenset(claves)))

    def fichas_de(escrito: str) -> list[int]:
        a = svc_matriz.clave_persona(escrito)
        if not a:
            return []
        palabras = set(ddc._palabras(a))
        return [i for w in palabras for i, b, claves in por_palabra.get(w, ()) if a == b or claves <= palabras]

    parecidos: dict[str, list[int]] = {}   # nombre del documento → fichas que se llaman así
    suyos_de: dict[int, list] = {}
    for d in docs:
        if es_externo(d.tipo) or not ver(d) or (d.estado == "ARCHIVADO" and d.numero is None):
            continue
        campos = ddc.campos_en_texto(d.campos)
        ids: set[int] = set()
        persona_doc, _ = vinculo(campos)
        if persona_doc is not None:
            ids.add(persona_doc)
        a_mano = {str(k): {int(x) for x in (v or []) if str(x).isdigit()} for k, v in (getattr(d, "vinculos", None) or {}).items()}
        for suyos in a_mano.values():
            ids |= suyos
        lista = svc_destinos.de_campos(campos)
        principales = sum(1 for x in lista if x["rol"] == "destinatario")
        for dest in lista:
            if dest["clave"] in a_mano:
                continue
            # La misma regla de la ficha (`ddc.de_persona`): toda persona que se llama así, salvo que el número del
            # documento diga que su único destinatario es otra (un homónimo). Antes solo contaba con un único contacto
            # de ese nombre exacto, y a quien tenía una ficha repetida o inactiva no le salía nada (2026-12-13).
            clave = dest["clave"]
            if clave not in parecidos:
                parecidos[clave] = fichas_de(clave)
            unico = dest["rol"] == "destinatario" and principales == 1
            for i in parecidos[clave]:
                if not (unico and persona_doc is not None and persona_doc != i):
                    ids.add(i)
        for i in ids:
            suyos_de.setdefault(i, []).append(d)
    return suyos_de


def conteo_de_personas(docs, personas: list[dict], ver=lambda d: True) -> dict[int, int]:
    """Cuántos documentos propios van a cada contacto: {persona_id: n} (2026-12-13, el indicador de la lista). Pura."""
    return {i: len(ds) for i, ds in documentos_de_personas(docs, personas, ver).items()}


def resumen_de_trato(filas: list[dict]) -> dict:
    """De las filas de un contacto (con `situacion`, `medios` y `respondido` de `_con_entrega`), lo que la lista dice de
    un vistazo: {n, por_enviar, enviados, respondidos, medios}. «Por enviar» = aún no salió (borrador a firmado);
    una respuesta solo cuenta en lo que salió. Pura."""
    from qillqasqa.servicios import tramite

    aun_no = {"borrador", "en_revision", "aprobado", "observado", "por_firmar", "firmado"}
    salio = [f for f in filas if (f.get("situacion") or {}).get("clave") not in aun_no]
    usados = {m for f in salio for m in f.get("medios") or []}
    return {"n": len(filas), "por_enviar": len(filas) - len(salio), "enviados": len(salio),
            "respondidos": sum(1 for f in salio if f.get("respondido")),
            "medios": [m for m in tramite.MEDIOS if m in usados]}


async def _docs_y_ver(usuario_id):
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios.visibilidad import visible_para

    usuario = await _quien(usuario_id) if usuario_id else None
    ver = (lambda d: visible_para(d, usuario)) if usuario is not None else _es_publico
    return SesionQillqasqa, Documento, ver


async def conteo_por_persona(personas: list[dict], usuario_id: int | None = None) -> dict[int, int]:
    """`conteo_de_personas` sobre todos los documentos, con lo que esa cuenta ve en la bandeja (sin ella, lo público)."""
    Sesion, Documento, ver = await _docs_y_ver(usuario_id)
    async with Sesion() as sesion:
        docs = list((await sesion.execute(select(Documento))).scalars().all())
    return conteo_de_personas(docs, personas, ver)


async def trato_por_persona(personas: list[dict], usuario_id: int | None = None) -> dict[int, dict]:
    """El trato con cada contacto, de un vistazo: {persona_id: `resumen_de_trato`} (2026-12-13, Edison: «¿cómo sé que he
    enviado un documento a un contacto sin abrirlo, si fue respondido y por qué medio?»). Una lectura de los documentos
    y otra de sus cargos y respuestas, para todos a la vez."""
    Sesion, Documento, ver = await _docs_y_ver(usuario_id)
    async with Sesion() as sesion:
        docs = list((await sesion.execute(select(Documento))).scalars().all())
        suyos = documentos_de_personas(docs, personas, ver)
        fila_de = {d.id: {"id": d.id} for ds in suyos.values() for d in ds}
        await _con_entrega(sesion, docs, list(fila_de.values()))
    return {i: resumen_de_trato([fila_de[d.id] for d in ds]) for i, ds in suyos.items()}


async def via_previa(persona: dict | None = None, institucion: dict | None = None, excepto: int | None = None) -> dict | None:
    """La vía que ya se usó con ese destinatario en sus documentos de antes (`tramite.via_previa`), sin contar el
    documento `excepto` (el que se está por enviar). Mira sus 40 más recientes."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import instituciones_destino as svc_inst
    from qillqasqa.servicios import tramite

    if not persona and not institucion:
        return None
    async with SesionQillqasqa() as sesion:
        docs = list((await sesion.execute(select(Documento))).scalars().all())
        idx = await svc_inst.indice(sesion) if institucion and not persona else None
        filas = [f for f in enviados_a(docs, persona, None if persona else institucion, idx) if f["id"] != excepto][:40]
        await _con_entrega(sesion, docs, filas)
    return tramite.via_previa(filas)


async def rellenar_vinculos(personas: list[dict], instituciones: list[dict], aplicar: bool = False) -> dict:
    """El número de la ficha del Directorio en los documentos escritos antes de que el formulario lo guardara
    (servicios/documentos_de_contacto.py::relleno): {simulado, documentos, cambios: [{id, numero, campos}]}. Simula por
    omisión; con `aplicar`, escribe solo esos campos ocultos, sin tocar la versión del contenido ni la fecha de
    actualización (la bandeja no se reordena y ninguna pestaña abierta pierde su `version_base`)."""
    from sqlalchemy.orm.attributes import flag_modified

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento
    from qillqasqa.servicios import documentos_de_contacto as ddc
    from qillqasqa.servicios import instituciones_destino as svc_inst
    from qillqasqa.tipos import es_externo

    por_persona, por_inst = ddc.indice_de_personas(personas), ddc.indice_de_instituciones(instituciones)
    cambios = []
    async with SesionQillqasqa() as sesion:
        idx = await svc_inst.indice(sesion)
        docs = (await sesion.execute(select(Documento).order_by(Documento.id))).scalars().all()
        for d in docs:
            if es_externo(d.tipo):
                continue
            nuevo = ddc.relleno(d.campos, por_persona, por_inst, idx)
            if not nuevo:
                continue
            cambios.append({"id": d.id, "numero": breve(d)["numero"], "campos": nuevo})
            if aplicar:
                antes = d.actualizado_en
                d.campos = {**(d.campos or {}), **nuevo}
                d.actualizado_en = antes
                flag_modified(d, "actualizado_en")   # sin esto, `onupdate` la pondría en ahora
        if aplicar and cambios:
            await sesion.commit()
    return {"simulado": not aplicar, "documentos": len(cambios), "cambios": cambios}


def contexto_emisor(usuario, valor: str | None) -> bool:
    """DESDE QUIÉN se trabaja en esta petición (2026-11-28). El anfitrión, al reconocer a la cuenta, pasa lo que la web
    mandó en `X-Qillqa-Emisor` (contextoEmisor.ts) y aquí se enciende el contexto:

        «» / «despacho»   la casa: nada cambia, se ve todo (como siempre)
        «personal»        el espacio personal, solo para su dueño (servicios/personal.py)
        «<id>»            ese emisor: la bandeja muestra lo suyo y lo nuevo nace con él (servicios/emisores.py)

    Devuelve si quedó encendido alguno. Un valor que no corresponde no hace nada y nada se dice: para cualquier otra
    cuenta, «personal» es un valor cualquiera."""
    from qillqasqa.servicios import emisores, personal

    v = (valor or "").strip().lower()
    if not v or v == "despacho":
        return False
    if v == "personal":
        return personal.entrar(usuario, "personal")
    return emisores.entrar(int(v)) if v.isdigit() else False


def espacio_personal(usuario, cabecera: str | None) -> bool:
    """La puerta de antes (2026-11-18): la cabecera `X-Qillqa-Espacio` de una pestaña que no se ha recargado. Desde el
    2026-11-28 la web manda `X-Qillqa-Emisor`; esto queda para que esa pestaña siga viendo lo suyo."""
    from qillqasqa.servicios import personal

    return personal.entrar(usuario, cabecera)


async def documentos_de_ruta(tipos: list[str] | None = None) -> list[dict]:
    """Los documentos que son producción legislativa, con sus pasos crudos, para el Taller (T5, 2026-11-29).

    Hoy, solo la **moción de orden del día**: tiene clase, firmas mínimas y trámite propio, y hasta ahora no aparecía
    en ningún tablero. Cada documento sale con sus pasos ya calculados por quien sabe la regla
    (`servicios/mociones.py::pasos_de_ruta`), cada uno con la etapa del catálogo común a la que pertenece; quien arma
    la ruta solo compone.

    **Qué NO sale**: lo oculto, lo del espacio personal y los borradores privados. El Taller es del equipo, y un
    borrador que su autor marcó privado no es de nadie más hasta que lo manda a revisión o lo numera.
    """
    from qillqasqa.modelos import Documento
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.servicios import mociones

    quiere = list(tipos or ["mocion"])
    salida = []
    async with SesionQillqasqa() as sesion:
        consulta = (select(Documento)
                    .where(Documento.tipo.in_(quiere), Documento.oculto.is_(False),
                           Documento.personal.is_(False), Documento.privado.is_(False))
                    .order_by(Documento.id.desc()))
        for d in (await sesion.execute(consulta)).scalars().all():
            campos = dict(d.campos or {})
            if d.tipo != "mocion":
                continue
            pasos = mociones.pasos_de_ruta(
                campos, estado=d.estado or "BORRADOR", numerada=d.numero is not None,
                con_cuerpo=bool((d.cuerpo or {}).get("content")))
            salida.append({
                "id": d.id, "tipo": d.tipo, "tipo_nombre": "Moción de orden del día",
                "codigo": d.numero_impreso or (f"MOC-{d.numero}" if d.numero else "Sin número"),
                "titulo": " ".join(str(campos.get("asunto") or "").split()) or "Moción sin sumilla",
                "estado": d.estado or "", "clase": str(campos.get("tipo_mocion") or ""),
                "fases": pasos,
            })
    return salida


NOMBRES = ("conteo_por_persona", "trato_por_persona", "documento", "recientes", "descripciones", "externos", "mapa", "archivos", "seguimiento_pegado", "para_openproject", "fichas", "encargados", "tramites", "situaciones", "breves", "citado", "por_expediente",
           "por_numero", "referencias", "entregable", "archivos_del_envio", "imagen_del_documento", "borrador_respuesta", "borrador_ampliacion", "tabla_vinculada", "respuesta_recibida",
           "citables", "respuesta_retirada", "destinatarios_de", "esperan_respuesta", "texto", "fuentes", "consolidado",
           "por_estado", "cuantos_por_estado", "publicos", "entrega", "historial",
           "listar", "por_codigo", "ficha_completa", "registrar_actuacion", "observar", "mandar_a_revision", "aprobar_y_numerar", "reasignar",
           "de_destinatario", "rellenar_vinculos", "espacio_personal", "contexto_emisor", "documentos_de_ruta")
# Cada nombre se resuelve al usarlo (una prueba con monkeypatch ve la función de hoy).
DOCUMENTOS_V1 = Superficie("documentos.v1", {n: (lambda n=n: globals()[n]) for n in NOMBRES},
                           donde="servicios/documentos_contrato.py")
