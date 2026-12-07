"""servicios/consolidados.py — lo que Gestión documental, Proyectos de ley y la Semana de representación APORTAN al motor
de consolidados de Qillqa (2026-11-08; el contrato vive en `tiqsi/consolidados.py` y el anfitrión reúne las fuentes como
reúne el catálogo de prompts). Cada capacidad ofrece `fuentes()` y `consolidado(clave, filtros)`:

- «documentos.v1» → `documentos`: los documentos propios visibles (ni ocultos ni privados), con su número, tipo, fecha,
  asunto, destinatario, institución, estado, responsable, expediente en la entidad, plazo de respuesta (situación y
  vencimiento, como en la bandeja), respuestas registradas y etiquetas;
- «proyectos.v1» → `proyectos_ley`: los proyectos de ley vigentes con su código, título, estado, número oficial, los
  datos de su ficha (autor, grupo, materia, objetivo, comisiones) y cuántos documentos, fuentes y tareas tienen;
- «semanas.v1» → `actividades_sr` y `pedidos_sr`: las actividades de cada Semana (fecha, lugar, distrito, provincia,
  sector, participantes, hallazgos, pedidos) y sus pedidos (lo pedido, la actuación propuesta, las entidades, el estado,
  la prioridad y el oficio con que se derivó).

Nada se inventa: lo que no consta viaja como None y el motor lo cuenta como faltante. Cada fila lleva `_id`,
`_procedencia` y `_enlace`. Lo puro (las fuentes declaradas, la fila de un documento, de una actividad y de un pedido)
lo prueba tests/test_consolidados.py.
"""
from __future__ import annotations

import logging
from collections import defaultdict

from sqlalchemy import select
from tiqsi.consolidados import Campo, Fuente

log = logging.getLogger(__name__)

ESTADO_DOCUMENTO = {"BORRADOR": "Borrador", "EN_REVISION": "En revisión", "OBSERVADO": "Observado", "APROBADO": "Aprobado", "FIRMADO": "Firmado",
                    "ENVIADO": "Enviado", "ARCHIVADO": "Archivado"}
SITUACION_PLAZO = {"respondido": "Respondido", "vencido": "Vencido sin respuesta", "por_vencer": "Por vencer", "en_plazo": "En plazo"}
ESTADO_PROYECTO = {"en_elaboracion": "En elaboración", "en_revision": "En revisión", "listo": "Listo", "presentado": "Presentado",
                   "en_comision": "En comisión", "dictaminado": "Dictaminado", "aprobado": "Aprobado", "archivado": "Archivado", "retirado": "Retirado"}
# Las etiquetas de los estados de un pedido: los de ESTADOS_PEDIDO del generador del informe (marco_documental/generadores/
# informe-sr/config.py), la fuente que usa la web; una prueba vigila que coincidan.
ESTADO_PEDIDO = {"registrado": "Registrado", "derivado": "Derivado", "respondido": "Respondido", "cerrado": "Cerrado"}

FUENTE_DOCUMENTOS = Fuente(
    clave="documentos", nombre="Documentos propios", modulo="documentos", objeto="documento", ruta="/documentos/{_id}",
    descripcion="Los oficios y demás documentos de la entidad (los visibles para todos): número, tipo, fecha, destinatario, institución, estado, plazo y respuestas.",
    campos=(
        Campo("id", "N.º interno", "numero", agrupable=False), Campo("numero", "Número", agrupable=False), Campo("corta", "Código corto"),
        Campo("tipo_nombre", "Tipo de documento"), Campo("tipo", "Tipo (clave)"), Campo("serie", "Serie"), Campo("periodo", "Periodo"),
        Campo("fecha", "Fecha del documento", "fecha"), Campo("asunto", "Asunto", agrupable=False), Campo("sumilla", "Sumilla", agrupable=False),
        Campo("destinatario", "Destinatario", agrupable=False), Campo("destinatario_cargo", "Cargo del destinatario"), Campo("institucion", "Institución destinataria"),
        Campo("multiple", "Oficio múltiple", "booleano"), Campo("con_copia", "Con copia a", "lista", agrupable=False), Campo("referencia", "Referencia", agrupable=False),
        Campo("lugar", "Lugar"), Campo("estado_etiqueta", "Estado"), Campo("estado", "Estado (clave)"), Campo("origen", "Origen"),
        Campo("responsable_id", "Responsable", "usuario"), Campo("creado_por", "Creado por", "usuario"), Campo("etiquetas", "Etiquetas", "lista"),
        Campo("expediente_entidad", "Expediente en la entidad", agrupable=False), Campo("std_numero", "N.º STD", agrupable=False),
        Campo("std_fecha", "Fecha STD", "fecha"), Campo("es_pedido", "Pide información o respuesta", "booleano"),
        Campo("ambito", "Ámbito (interno o externo)", procedencia="el ámbito elegido o, si no, el destinatario frente al Congreso"),
        Campo("situacion_etiqueta", "Situación del plazo", procedencia="el plazo legal y las respuestas registradas"), Campo("situacion", "Situación (clave)"),
        Campo("vence", "Vence", "fecha"), Campo("n_respuestas", "Respuestas registradas", "numero", procedencia="relaciones y actuaciones de respuesta"),
        Campo("con_respuesta", "Con respuesta", "booleano"), Campo("n_actuaciones", "Actuaciones de seguimiento", "numero"),
        Campo("ultima_actuacion", "Última actuación", "fecha"), Campo("cui", "CUI que cita", "lista", procedencia="las relaciones del grafo"),
        Campo("creado_en", "Creado", "fecha"), Campo("actualizado_en", "Actualizado", "fecha"),
    ),
    enlaces={"numero": "oficio", "institucion": "entidad", "cui": "cui"},
    predeterminadas=("numero", "fecha", "tipo_nombre", "institucion", "destinatario", "asunto", "estado_etiqueta", "situacion_etiqueta", "n_respuestas", "responsable_id"),
    orden="-fecha",
)
FUENTE_PROYECTOS = Fuente(
    clave="proyectos_ley", nombre="Proyectos de ley de la entidad", modulo="proyectos", objeto="proyecto", ruta="/proyectos/{_id}",
    descripcion="Las iniciativas legislativas que elabora el despacho: código, título, estado, número oficial, materia, comisiones y lo que reúnen.",
    campos=(
        Campo("id", "N.º interno", "numero", agrupable=False), Campo("codigo", "Código"), Campo("titulo", "Título", agrupable=False),
        Campo("estado_etiqueta", "Estado"), Campo("estado", "Estado (clave)"), Campo("numero_oficial", "Número oficial", agrupable=False),
        Campo("fecha_presentacion", "Presentado", "fecha"), Campo("autor", "Autor", agrupable=False), Campo("grupo", "Grupo parlamentario"),
        Campo("camara", "Cámara"), Campo("materia", "Materia"), Campo("objetivo", "Objetivo", agrupable=False), Campo("problema", "Problema", agrupable=False),
        Campo("comisiones", "Comisiones", "lista"), Campo("responsable_id", "Responsable", "usuario"), Campo("n_documentos", "Documentos", "numero"),
        Campo("n_fuentes", "Fuentes", "numero"), Campo("n_tareas", "Tareas", "numero"), Campo("n_tareas_pendientes", "Tareas pendientes", "numero"),
        Campo("creado_en", "Creado", "fecha"), Campo("actualizado_en", "Actualizado", "fecha"),
    ),
    enlaces={"codigo": "pl", "numero_oficial": "pl"},
    predeterminadas=("codigo", "titulo", "estado_etiqueta", "numero_oficial", "fecha_presentacion", "materia", "comisiones", "responsable_id"),
    orden="-actualizado_en",
)
FUENTE_ACTIVIDADES = Fuente(
    clave="actividades_sr", nombre="Actividades de la Semana de representación", modulo="representacion", objeto="actividad", ruta="/informes/{semana_id}",
    descripcion="Cada actividad de cada Semana: fecha, lugar, distrito y provincia, sector, instituciones y participantes, hallazgos y los pedidos que dejó.",
    campos=(
        Campo("id", "N.º interno", "numero", agrupable=False), Campo("semana", "Semana"), Campo("semana_id", "Semana (id)", "numero", agrupable=False),
        Campo("semana_tema", "Tema de la semana"), Campo("codigo", "Actividad"), Campo("fecha", "Fecha", "fecha"), Campo("titulo", "Título", agrupable=False),
        Campo("tipo", "Tipo de actividad"), Campo("sector", "Sector"), Campo("lugar", "Lugar", agrupable=False), Campo("localidad", "Localidad"),
        Campo("distrito", "Distrito"), Campo("provincia", "Provincia"), Campo("hora_inicio", "Inicio"), Campo("hora_fin", "Fin"),
        Campo("participantes", "Participantes", "lista", agrupable=False), Campo("instituciones", "Instituciones", "lista"),
        Campo("hallazgos", "Hallazgos", "lista", agrupable=False), Campo("n_hallazgos", "Hallazgos (cantidad)", "numero"),
        Campo("pedidos", "Pedidos", "lista"), Campo("n_pedidos", "Pedidos (cantidad)", "numero"), Campo("documentos", "Documentos", "lista", agrupable=False),
        Campo("n_fotos", "Fotos", "numero"), Campo("contexto", "Contexto", agrupable=False), Campo("observaciones", "Observaciones", agrupable=False),
    ),
    enlaces={"distrito": "distrito", "provincia": "provincia", "instituciones": "entidad"},
    predeterminadas=("semana", "codigo", "fecha", "titulo", "distrito", "provincia", "sector", "n_hallazgos", "pedidos"),
    orden="fecha",
)
FUENTE_PEDIDOS = Fuente(
    clave="pedidos_sr", nombre="Pedidos y compromisos de la Semana de representación", modulo="representacion", objeto="pedido", ruta="/informes/{semana_id}",
    descripcion="Lo que cada actividad dejó por hacer: el pedido, la actuación propuesta, las entidades, su estado, su prioridad y el oficio con que se derivó.",
    campos=(
        Campo("id", "N.º interno", "numero", agrupable=False), Campo("semana", "Semana"), Campo("semana_id", "Semana (id)", "numero", agrupable=False),
        Campo("codigo", "Pedido"), Campo("actividad", "Actividad"), Campo("actividad_titulo", "Título de la actividad", agrupable=False),
        Campo("fecha", "Fecha", "fecha"), Campo("distrito", "Distrito"), Campo("provincia", "Provincia"), Campo("sector", "Sector"),
        Campo("pedido", "Pedido", agrupable=False), Campo("actuacion", "Actuación propuesta", agrupable=False), Campo("entidades", "Entidades", "lista"),
        Campo("estado_etiqueta", "Estado"), Campo("estado", "Estado (clave)"), Campo("prioridad", "Prioridad"), Campo("plazo", "Plazo", "fecha"),
        Campo("responsable", "Responsable"), Campo("documento_salida", "Oficio con que se derivó", agrupable=False), Campo("documento_id", "Documento (id)", "numero", agrupable=False),
        Campo("con_oficio", "Con oficio", "booleano"), Campo("observaciones", "Observaciones", agrupable=False),
    ),
    enlaces={"distrito": "distrito", "provincia": "provincia", "entidades": "entidad", "documento_salida": "oficio"},
    predeterminadas=("semana", "codigo", "actividad", "fecha", "distrito", "pedido", "entidades", "estado_etiqueta", "prioridad", "documento_salida"),
    orden="fecha",
)
FUENTES_DOCUMENTOS = (FUENTE_DOCUMENTOS,)
FUENTES_PROYECTOS = (FUENTE_PROYECTOS,)
FUENTES_SEMANAS = (FUENTE_ACTIVIDADES, FUENTE_PEDIDOS)


def _nulo(v):
    return None if v in ("", None, [], {}) else v


# --- documentos ----------------------------------------------------------------------------------------------------


def fila_de_documento(d, descripcion: dict, plazo: dict | None, n_respuestas: int, actuaciones: list, etiquetas: dict[int, str], cuis: list[str],
                      es_pedido: bool, ambito: str | None = None) -> dict:
    """La fila de un documento propio (pura sobre la fila y lo ya calculado). `ambito` (2026-11-12): «interno» o «externo»
    según servicios/ambito.py, o None si no se pudo clasificar."""
    campos = d.campos or {}
    copia = campos.get("con_copia")
    con_copia = [str(x).strip() for x in (copia if isinstance(copia, list) else str(copia or "").splitlines()) if str(x).strip()]
    sit = (plazo or {}).get("situacion") or ""
    fechas_act = sorted(a for a in actuaciones if a)
    return {
        "id": d.id, "numero": descripcion.get("vigente") or descripcion.get("mostrado"), "corta": _nulo(descripcion.get("corta")),
        "tipo_nombre": _nulo(descripcion.get("nombre_tipo")) or d.tipo, "tipo": d.tipo, "serie": _nulo(descripcion.get("serie")), "periodo": d.periodo,
        "fecha": _nulo(str(campos.get("fecha") or "")[:10]) or (d.creado_en.date().isoformat() if d.creado_en else None),
        "asunto": _nulo(descripcion.get("asunto")), "sumilla": _nulo(campos.get("sumilla")), "destinatario": _nulo(descripcion.get("destinatario")),
        "destinatario_cargo": _nulo(campos.get("destinatario_cargo")), "institucion": _nulo(descripcion.get("institucion")),
        "multiple": d.tipo.startswith("oficio_multiple"),
        "con_copia": con_copia or None, "referencia": _nulo(campos.get("referencia")), "lugar": _nulo(campos.get("lugar")),
        "estado_etiqueta": ESTADO_DOCUMENTO.get(d.estado, d.estado), "estado": d.estado, "origen": d.origen,
        "responsable_id": d.responsable_id, "creado_por": d.creado_por, "etiquetas": [etiquetas[i] for i in (d.etiquetas or []) if i in etiquetas] or None,
        "expediente_entidad": _nulo(d.expediente_entidad), "std_numero": _nulo(d.std_numero), "std_fecha": _nulo(d.std_fecha), "es_pedido": es_pedido,
        "ambito": ambito or None,
        "situacion_etiqueta": SITUACION_PLAZO.get(sit) if sit else None, "situacion": sit or None, "vence": _nulo(str((plazo or {}).get("vence") or "")[:10]),
        "n_respuestas": n_respuestas, "con_respuesta": n_respuestas > 0, "n_actuaciones": len(actuaciones),
        "ultima_actuacion": fechas_act[-1] if fechas_act else None, "cui": cuis or None,
        "creado_en": d.creado_en.isoformat() if d.creado_en else None, "actualizado_en": d.actualizado_en.isoformat() if d.actualizado_en else None,
        "_id": d.id, "_procedencia": f"documento propio {descripcion.get('vigente') or d.id} (Gestión documental)", "_enlace": f"/documentos/{d.id}",
    }


async def _filas_documentos(condicion=None) -> list[dict]:
    """Las filas de los documentos propios. Sin `condicion`, los públicos (ni ocultos ni privados): lo que ve el motor de
    consolidados. Con ella (una condición SQL de servicios/visibilidad.py), lo que ve UNA cuenta: `documentos.v1.listar`
    la pasa para que el bot del chat muestre a cada quien también sus borradores privados (2026-11-10)."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Actuacion, Documento, EtiquetaDocumento, Relacion
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import plazos
    from qillqasqa.servicios.documentos_contrato import describir
    from qillqasqa.servicios.visibilidad import publico

    async with SesionQillqasqa() as sesion:
        docs = (await sesion.execute(select(Documento).where(publico() if condicion is None else condicion)
                                     .order_by(Documento.id.desc()).limit(5000))).scalars().all()
        if not docs:
            return []
        ids = [d.id for d in docs]
        etiquetas = dict((await sesion.execute(select(EtiquetaDocumento.id, EtiquetaDocumento.nombre))).all())
        cat = await svc_adjuntos.por_categoria(sesion, ids)
        calculo = await plazos.de_documentos(sesion, docs, svc_adjuntos.primera_recepcion(cat))
        refs = [f"doc:{i}" for i in ids]
        actuaciones: dict[int, list] = defaultdict(list)
        respuestas: dict[int, int] = defaultdict(int)
        for ent, clase, fecha in (await sesion.execute(select(Actuacion.entidad, Actuacion.clase, Actuacion.fecha)
                                                     .where(Actuacion.entidad.in_(refs), Actuacion.retirada_en.is_(None)))).all():
            did = int(ent[4:])
            actuaciones[did].append(fecha or "")
            if clase == "respuesta":
                respuestas[did] += 1
        # Las respuestas que llegaron por la Mesa de Partes quedan en el grafo como relación «responde» hacia el documento.
        cuis: dict[int, set] = defaultdict(set)
        for origen, destino, tipo in (await sesion.execute(select(Relacion.origen, Relacion.destino, Relacion.tipo)
                                                          .where((Relacion.origen.in_(refs)) | (Relacion.destino.in_(refs))))).all():
            if destino in refs and tipo in ("responde", "respuesta") and not origen.startswith("doc:"):
                respuestas[int(destino[4:])] = max(respuestas[int(destino[4:])], 1) if respuestas[int(destino[4:])] == 0 else respuestas[int(destino[4:])]
            for lado in (origen, destino):
                if lado.startswith("cui:"):
                    otro = destino if lado == origen else origen
                    if otro in refs:
                        cuis[int(otro[4:])].add(lado[4:])
        # El ámbito como la bandeja (2026-11-12): un Directorio que no responde deja la columna vacía, no el consolidado.
        from qillqasqa.servicios import ambito as svc_ambito

        try:
            congreso = await svc_ambito.indice_congreso(sesion)
        except Exception:   # noqa: BLE001 (el ámbito es un dato más de la fila; sin él, todo lo demás sigue)
            log.warning("Consolidados: no pude leer el índice del Congreso; el ámbito queda vacío", exc_info=True)
            congreso = None
        salida = []
        for d in docs:
            texto = f"{(d.campos or {}).get('asunto') or ''}"
            salida.append(fila_de_documento(d, describir(d), calculo.get(d.id), respuestas.get(d.id, 0), actuaciones.get(d.id, []), etiquetas,
                                            sorted(cuis.get(d.id, set())), plazos.es_pedido(d.tipo, texto) if hasattr(plazos, "es_pedido") else False,
                                            svc_ambito.clasificar(d, congreso) if congreso is not None else None))
        return salida


# --- proyectos de ley -----------------------------------------------------------------------------------------------


def fila_de_proyecto(p, n_documentos: int, n_fuentes: int, n_tareas: int, n_pendientes: int) -> dict:
    datos = p.datos or {}
    comisiones = datos.get("comisiones") or datos.get("comision")
    return {
        "id": p.id, "codigo": p.codigo, "titulo": p.titulo, "estado_etiqueta": ESTADO_PROYECTO.get(p.estado, p.estado), "estado": p.estado,
        "numero_oficial": _nulo(p.numero_oficial), "fecha_presentacion": _nulo(str(p.fecha_presentacion or "")[:10]),
        "autor": _nulo(datos.get("autor")), "grupo": _nulo(datos.get("grupo")), "camara": _nulo(datos.get("camara")), "materia": _nulo(datos.get("materia")),
        "objetivo": _nulo(datos.get("objetivo")), "problema": _nulo(datos.get("problema")),
        "comisiones": ([str(x) for x in comisiones] if isinstance(comisiones, list) else [str(comisiones)]) if comisiones else None,
        "responsable_id": p.responsable_id, "n_documentos": n_documentos, "n_fuentes": n_fuentes, "n_tareas": n_tareas, "n_tareas_pendientes": n_pendientes,
        "creado_en": p.creado_en.isoformat() if p.creado_en else None, "actualizado_en": p.actualizado_en.isoformat() if p.actualizado_en else None,
        "_id": p.id, "_procedencia": f"proyecto de ley {p.codigo} (Proyectos de ley)", "_enlace": f"/proyectos/{p.id}",
    }


async def _filas_proyectos() -> list[dict]:
    from sqlalchemy import func

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Proyecto, ProyectoDocumento, ProyectoFuente, ProyectoTarea

    async with SesionQillqasqa() as sesion:
        proyectos = (await sesion.execute(select(Proyecto).where(Proyecto.eliminado_en.is_(None)).order_by(Proyecto.id))).scalars().all()
        if not proyectos:
            return []
        ids = [p.id for p in proyectos]
        docs = dict((await sesion.execute(select(ProyectoDocumento.proyecto_id, func.count()).where(ProyectoDocumento.proyecto_id.in_(ids))
                                          .group_by(ProyectoDocumento.proyecto_id))).all())
        fuentes_ = dict((await sesion.execute(select(ProyectoFuente.proyecto_id, func.count()).where(ProyectoFuente.proyecto_id.in_(ids))
                                             .group_by(ProyectoFuente.proyecto_id))).all())
        tareas = (await sesion.execute(select(ProyectoTarea.proyecto_id, ProyectoTarea.estado).where(ProyectoTarea.proyecto_id.in_(ids)))).all()
        n_t: dict[int, int] = defaultdict(int)
        n_p: dict[int, int] = defaultdict(int)
        for pid, estado in tareas:
            n_t[pid] += 1
            if estado not in ("hecha", "cerrada", "done", "completada"):
                n_p[pid] += 1
        return [fila_de_proyecto(p, docs.get(p.id, 0), fuentes_.get(p.id, 0), n_t.get(p.id, 0), n_p.get(p.id, 0)) for p in proyectos]


# --- la Semana de representación ------------------------------------------------------------------------------------


def _lista(v) -> list[str] | None:
    if not v:
        return None
    if isinstance(v, list):
        salida = [str(x.get("nombre") or x.get("institucion") or x) if isinstance(x, dict) else str(x) for x in v if x]
        return salida or None
    return [str(v)]


def fila_de_actividad(a, semana: dict) -> dict:
    d = a.datos or {}
    participantes = d.get("participantes") or []
    instituciones = sorted({str(p.get("institucion") or p.get("entidad") or "") for p in participantes if isinstance(p, dict)} - {""}) or None
    return {
        "id": a.id, "semana": semana.get("codigo"), "semana_id": semana.get("id"), "semana_tema": _nulo(semana.get("tema")), "codigo": a.codigo,
        "fecha": _nulo(str(d.get("fecha") or "")[:10]), "titulo": _nulo(d.get("titulo") or d.get("nombre")), "tipo": _nulo(d.get("tipo")),
        "sector": _nulo(d.get("sector")), "lugar": _nulo(d.get("lugar")), "localidad": _nulo(d.get("localidad")), "distrito": _nulo(d.get("distrito")),
        "provincia": _nulo(d.get("provincia")), "hora_inicio": _nulo(d.get("hora_inicio")), "hora_fin": _nulo(d.get("hora_fin")),
        "participantes": _lista(participantes), "instituciones": instituciones, "hallazgos": _lista(d.get("hallazgos")),
        "n_hallazgos": len(d.get("hallazgos") or []), "pedidos": _lista(d.get("pedidos")), "n_pedidos": len(d.get("pedidos") or []),
        "documentos": _lista(d.get("documentos")), "n_fotos": len(d.get("fotos") or []), "contexto": _nulo(d.get("contexto")),
        "observaciones": _nulo(d.get("observaciones")),
        "_id": a.id, "_procedencia": f"actividad {a.codigo} de la {semana.get('codigo')} (Semana de representación)", "_enlace": f"/informes/{semana.get('id')}",
    }


def fila_de_pedido(p, semana: dict, actividad: dict | None, oficio: str | None) -> dict:
    d = p.datos or {}
    act = actividad or {}
    estado = str(d.get("estado") or "")
    return {
        "id": p.id, "semana": semana.get("codigo"), "semana_id": semana.get("id"), "codigo": p.codigo, "actividad": _nulo(d.get("actividad")),
        "actividad_titulo": _nulo(act.get("titulo")), "fecha": _nulo(str(d.get("fecha") or act.get("fecha") or "")[:10]),
        "distrito": _nulo(act.get("distrito")), "provincia": _nulo(act.get("provincia")), "sector": _nulo(act.get("sector")),
        "pedido": _nulo(d.get("pedido")), "actuacion": _nulo(d.get("actuacion")), "entidades": _lista(d.get("entidades")),
        "estado_etiqueta": ESTADO_PEDIDO.get(estado, estado) if estado else None, "estado": estado or None,
        "prioridad": _nulo(d.get("prioridad") or d.get("prioridad_propuesta")), "plazo": _nulo(str(d.get("plazo") or "")[:10]),
        "responsable": _nulo(d.get("responsable")), "documento_salida": oficio or _nulo(d.get("documento_salida")), "documento_id": p.documento_id,
        "con_oficio": bool(p.documento_id or d.get("documento_salida")), "observaciones": _nulo(d.get("observaciones")),
        "_id": p.id, "_procedencia": f"pedido {p.codigo} de la {semana.get('codigo')} (Semana de representación)", "_enlace": f"/informes/{semana.get('id')}",
    }


async def _semanas(sesion) -> dict[int, dict]:
    from qillqasqa.modelos import SemanaSR

    return {s.id: {"id": s.id, "codigo": s.codigo, "tema": (s.expediente or {}).get("tema") or s.carpeta.split("_", 2)[-1], "estado": s.estado}
            for s in (await sesion.execute(select(SemanaSR).where(SemanaSR.estado != "archivado"))).scalars().all()}


async def _filas_actividades() -> list[dict]:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ActividadSR

    async with SesionQillqasqa() as sesion:
        semanas = await _semanas(sesion)
        filas = (await sesion.execute(select(ActividadSR).where(ActividadSR.semana_id.in_(list(semanas) or [0]))
                                      .order_by(ActividadSR.semana_id, ActividadSR.orden, ActividadSR.id))).scalars().all()
        return [fila_de_actividad(a, semanas[a.semana_id]) for a in filas]


async def _filas_pedidos() -> list[dict]:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ActividadSR, Documento, PedidoSR
    from qillqasqa.servicios.numeracion import numero_de

    async with SesionQillqasqa() as sesion:
        semanas = await _semanas(sesion)
        ids = list(semanas) or [0]
        actividades = {(a.semana_id, a.codigo): a.datos or {} for a in (await sesion.execute(select(ActividadSR).where(ActividadSR.semana_id.in_(ids)))).scalars()}
        pedidos = (await sesion.execute(select(PedidoSR).where(PedidoSR.semana_id.in_(ids)).order_by(PedidoSR.semana_id, PedidoSR.orden, PedidoSR.id))).scalars().all()
        dids = {p.documento_id for p in pedidos if p.documento_id}
        docs = {d.id: numero_de(d) for d in (await sesion.execute(select(Documento).where(Documento.id.in_(dids)))).scalars()} if dids else {}
        return [fila_de_pedido(p, semanas[p.semana_id], actividades.get((p.semana_id, str((p.datos or {}).get("actividad") or ""))), docs.get(p.documento_id))
                for p in pedidos]


# --- lo que cada capacidad ofrece -----------------------------------------------------------------------------------

_LECTORES = {"documentos": _filas_documentos, "proyectos_ley": _filas_proyectos, "actividades_sr": _filas_actividades, "pedidos_sr": _filas_pedidos}


def _ofrecer(fuentes_: tuple[Fuente, ...]):
    async def fuentes() -> list[dict]:
        return [f.como_dict() for f in fuentes_]

    async def consolidado(clave: str, filtros: list[dict] | None = None) -> list[dict]:
        if clave not in {f.clave for f in fuentes_}:
            return []
        return await _LECTORES[clave]()

    return fuentes, consolidado


fuentes_documentos, consolidado_documentos = _ofrecer(FUENTES_DOCUMENTOS)
fuentes_proyectos, consolidado_proyectos = _ofrecer(FUENTES_PROYECTOS)
fuentes_semanas, consolidado_semanas = _ofrecer(FUENTES_SEMANAS)
