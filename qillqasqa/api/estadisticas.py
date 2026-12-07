"""Panel de estadísticas del sistema documental.

Un solo endpoint de LECTURA que agrega todo lo que el panel pinta: totales,
por estado/tipo/mes, top de instituciones y destinatarios (con el MISMO
criterio de derivación que la columna «Institución destino» de la bandeja),
conteos de adjuntos y actividad reciente. El volumen es chico (decenas de
documentos), así que se agrega en Python sobre una sola consulta — igual que
hace la bandeja — en vez de SQL complejo sobre JSONB.

Vinculado al MAPA DE RELACIONES (Edison 2026-10-19: «que estadísticas y el módulo de
relaciones trabajen de manera colaborativa»): la correspondencia (respondidos, días de
respuesta, oficios sin respuesta) se calcula sobre el mismo grafo del mapa
(`servicios/grafo.correspondencia`), y cada institución o destinatario trae el `foco` de su
nodo para abrirse en el mapa (`/mapa?foco=inst:N`).
"""

from collections import Counter
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.api.documentos import _instituciones
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.flujo import ve_autoria
from qillqasqa.modelos import Adjunto, Documento, Evento
from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.servicios.lectura_documental import hoy_local as hoy_lima
from qillqasqa.tipos import tipo_config
from qillqasqa.servicios.personal import opcional

router = APIRouter(prefix="/api/estadisticas", tags=["estadisticas"])


def foco_por_nombre(mapa: dict, nombre_de_persona) -> tuple[dict[str, str], dict[str, str]]:
    """Para que una fila de Estadísticas abra su nodo del mapa: institución por nombre plano (el formato de la
    bandeja, servicios/instituciones_destino.py) y persona por nombre comparable (`nombre_de_persona` del Mapa, el
    mismo que une destinatarios con el directorio)."""
    from qillqasqa.servicios import instituciones_destino as svc_inst

    inst: dict[str, str] = {}
    pers: dict[str, str] = {}
    for n in mapa["nodos"]:
        if n.get("tipo") == "institucion":
            for texto in (n.get("titulo"), n.get("etiqueta")):
                if texto:
                    inst.setdefault(svc_inst.plano(svc_inst.nombre_propio(texto)), n["id"])
        elif n.get("tipo") == "persona" and n.get("etiqueta"):
            pers.setdefault(nombre_de_persona(n["etiqueta"]), n["id"])
    return inst, pers

# «En trámite» = todo lo que no está ni enviado ni archivado (incluye el
# observado posterior: es un pendiente activo aunque ya se haya enviado).
_FINALES = {"ENVIADO", "ARCHIVADO"}


def _destinatarios(doc: Documento) -> list[str]:
    """Mismo criterio que la bandeja: líneas de destinatario_nombre, tomando
    el nombre antes de « — »."""
    from qillqasqa.servicios.destinos import principales

    return principales(doc.campos)


@router.get("")
async def estadisticas(
    todo: bool = False,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    docs = (await sesion.execute(select(Documento))).scalars().all()

    # ----- totales y por estado ------------------------------------------
    por_estado = Counter(d.estado for d in docs)
    enviados = por_estado.get("ENVIADO", 0)
    archivados = por_estado.get("ARCHIVADO", 0)
    en_tramite = sum(n for e, n in por_estado.items() if e not in _FINALES)

    # ----- por tipo (con nombre legible y avance de envío) ---------------
    por_tipo: dict[str, dict] = {}
    for d in docs:
        fila = por_tipo.setdefault(
            d.tipo,
            {"tipo": d.tipo, "nombre": tipo_config(d.tipo)["nombre"], "total": 0,
             "numerados": 0, "enviados": 0},
        )
        fila["total"] += 1
        if d.numero is not None:
            fila["numerados"] += 1
        if d.estado == "ENVIADO":
            fila["enviados"] += 1

    # ----- por mes (creados; últimos 12 meses con hueco en 0; con `todo`, desde el primero) ---------------
    # `todo` (2026-10-22, Edison: «solo muestra los últimos o relevantes; que tenga la capacidad de mostrar todo»):
    # todos los meses, todas las instituciones y destinatarios, toda la actividad y todos los pendientes.
    ahora = datetime.now(timezone.utc)
    meses = []
    a, m = ahora.year, ahora.month
    primero = min((d.creado_en for d in docs if d.creado_en), default=ahora)
    n_meses = max(12, (ahora.year - primero.year) * 12 + ahora.month - primero.month + 1) if todo else 12
    for _ in range(n_meses):
        meses.append(f"{a:04d}-{m:02d}")
        m -= 1
        if m == 0:
            a, m = a - 1, 12
    meses.reverse()
    creados = Counter(d.creado_en.strftime("%Y-%m") for d in docs if d.creado_en)
    por_mes = [{"mes": mes, "total": creados.get(mes, 0)} for mes in meses]

    # ----- top instituciones y destinatarios -----------------------------
    inst = Counter()
    dest = Counter()
    from qillqasqa.servicios import instituciones_destino as svc_inst

    idx_inst = await svc_inst.indice(sesion)
    for d in docs:
        for i in set(_instituciones(d, idx_inst)):
            inst[i] += 1
        for x in set(_destinatarios(d)):
            dest[x] += 1
    # El mismo grafo del mapa: cada fila sabe qué nodo abrir y la correspondencia sale de él. El Mapa es del
    # anfitrión: por «mapa.v1» (Qillqasqa Q3c); sin él, sin foco ni correspondencia.
    de_mapa = opcional("mapa.v1")
    if de_mapa is not None:
        mapa = await de_mapa.construir(usuario.rol == "administrador", ve_autoria(usuario))
        foco_inst, foco_pers = foco_por_nombre(mapa, de_mapa.nombre_de_persona)
        corresp = de_mapa.correspondencia(mapa, date.fromisoformat(hoy_lima()))
        por_persona = de_mapa.nombre_de_persona
    else:
        foco_inst, foco_pers, por_persona = {}, {}, (lambda n: n)
        corresp = {"enviados": 0, "respondidos": 0, "sin_respuesta": 0, "dias_promedio": None, "por_institucion": [],
                   "pendientes": [], "por_nodo": {}, "por_doc": {}}
    top_inst = [
        {"nombre": n, "total": t, "foco": foco_inst.get(svc_inst.plano(svc_inst.normalizar(n)[0]), "")}
        for n, t in inst.most_common(None if todo else 12)
    ]
    top_dest = [
        {"nombre": n, "total": t, "foco": foco_pers.get(por_persona(n), "")}
        for n, t in dest.most_common(None if todo else 12)
    ]
    for interno in ("por_nodo", "por_doc"):
        corresp.pop(interno)
    if not todo:
        corresp["por_institucion"] = corresp["por_institucion"][:12]
        corresp["pendientes"] = corresp["pendientes"][:10]

    # ----- adjuntos por categoría ----------------------------------------
    # Firmados: DOCUMENTOS con su firmado (no archivos), comparable con «Firmado» y
    # «Enviado» de por estado (2026-10-19: «Firmados subidos 160» frente a «Firmado 9»).
    filas_adj = (
        await sesion.execute(
            select(Adjunto.categoria, func.count(), func.count(func.distinct(Adjunto.documento_id)))
            .group_by(Adjunto.categoria)
        )
    ).all()
    adj = {"anexos": 0, "firmados": 0, "constancias": 0}
    for categoria, n, docs_con in filas_adj:
        if categoria == "firmado":
            adj["firmados"] = docs_con
        elif categoria == "recepcion":
            adj["constancias"] = n
        else:
            adj["anexos"] += n  # categoría vacía/None = adjuntos genéricos

    # ----- actividad (eventos por día, últimos 30) -----------------------
    desde = ahora - timedelta(days=30)
    filtro_desde = [] if todo else [Evento.fecha >= desde]
    filas_ev = (
        await sesion.execute(
            select(func.date(Evento.fecha), func.count())
            .where(*filtro_desde)
            .group_by(func.date(Evento.fecha))
            .order_by(func.date(Evento.fecha))
        )
    ).all()
    actividad = [{"dia": str(dia), "eventos": n} for dia, n in filas_ev]
    total_eventos = (
        await sesion.execute(select(func.count()).select_from(Evento))
    ).scalar()

    return {
        "totales": {
            "documentos": len(docs),
            "en_tramite": en_tramite,
            "enviados": enviados,
            "archivados": archivados,
            "numerados": sum(1 for d in docs if d.numero is not None),
            "borradores": sum(1 for d in docs if d.numero is None),
            **adj,
            "eventos": total_eventos,
        },
        "por_estado": dict(por_estado),
        "por_tipo": sorted(por_tipo.values(), key=lambda f: -f["total"]),
        "por_mes": por_mes,
        "top_instituciones": top_inst,
        "top_destinatarios": top_dest,
        "actividad": actividad,
        "correspondencia": corresp,
    }
