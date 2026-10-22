"""«proyectos.v1»: lo que Proyectos de ley ofrece a los demás módulos (Qillqasqa Q3b, fase 10.2b, 2026-10-21). Cada
función abre su propia sesión de la base de Qillqasqa: quien la usa no ve sus tablas.

- `etiquetas(ids)`: {id: {codigo, titulo, estado}} de cada proyecto (lo que ya no existe no aparece);
- `secciones(ids)`: {id: {codigo, secciones: {clave: titulo}}}: el código de cada proyecto y el título de sus partes
  (la presencia: «En PL-2026-001 · Fundamentos»);
- `mapa()`: lo que el Mapa de relaciones dibuja: los proyectos vigentes, sus documentos, sus fuentes y sus miembros;
- `para_openproject()`: lo que OpenProject refleja de cada proyecto de ley vigente: {proyecto, fases, tareas};
- `cambiar_desde_openproject(tipo, ident, nuevo_de)`: una fase o una tarea («fase»/«tarea») cerrada o reabierta en
  OpenProject: `nuevo_de(estado)` dice su estado nuevo (o None si ya coincide); queda en la bitácora del proyecto.
  → True si cambió, False si no, None si ya no existe. Su propia sesión y commit.
"""
from __future__ import annotations

from sqlalchemy import select
from tiqsi import Superficie


def _ids(ids) -> set[int]:
    return {int(i) for i in ids or () if i}


async def etiquetas(ids) -> dict[int, dict]:
    from qillqasqa.modelos import Proyecto
    from qillqasqa.db import SesionQillqasqa

    ids = _ids(ids)
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        filas = (await sesion.execute(select(Proyecto.id, Proyecto.codigo, Proyecto.titulo, Proyecto.estado)
                                      .where(Proyecto.id.in_(ids)))).all()
    return {i: {"codigo": c or "", "titulo": t or "", "estado": e} for i, c, t, e in filas}


async def secciones(ids) -> dict[int, dict]:
    from qillqasqa.modelos import Proyecto, ProyectoSeccion
    from qillqasqa.db import SesionQillqasqa

    ids = _ids(ids)
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        salida = {i: {"codigo": c, "secciones": {}} for i, c in (await sesion.execute(
            select(Proyecto.id, Proyecto.codigo).where(Proyecto.id.in_(ids)))).all()}
        for pid, clave, titulo in (await sesion.execute(select(ProyectoSeccion.proyecto_id, ProyectoSeccion.clave,
                                                                ProyectoSeccion.titulo).where(ProyectoSeccion.proyecto_id.in_(ids)))).all():
            salida.setdefault(pid, {"codigo": None, "secciones": {}})["secciones"][clave] = titulo
    return salida


async def mapa() -> dict:
    from qillqasqa.modelos import Proyecto, ProyectoDocumento, ProyectoFuente, ProyectoMiembro
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        proyectos = (await sesion.execute(select(Proyecto).where(Proyecto.eliminado_en.is_(None)))).scalars().all()
        documentos = (await sesion.execute(select(ProyectoDocumento))).scalars().all()
        fuentes = (await sesion.execute(select(ProyectoFuente))).scalars().all()
        miembros = (await sesion.execute(select(ProyectoMiembro))).scalars().all()
    return {
        "proyectos": [{"id": p.id, "codigo": p.codigo, "titulo": p.titulo, "estado": p.estado,
                       "responsable_id": p.responsable_id} for p in proyectos],
        "documentos": [{"proyecto_id": d.proyecto_id, "documento_id": d.documento_id, "rol": d.rol} for d in documentos],
        "fuentes": [{"proyecto_id": f.proyecto_id, "clave_externa": f.clave_externa} for f in fuentes],
        "miembros": [{"proyecto_id": m.proyecto_id, "usuario_id": m.usuario_id} for m in miembros],
    }


async def para_openproject() -> list[dict]:
    from qillqasqa.modelos import Proyecto, ProyectoFase, ProyectoTarea
    from qillqasqa.db import SesionQillqasqa

    salida = []
    async with SesionQillqasqa() as sesion:
        proyectos = (await sesion.execute(select(Proyecto).where(Proyecto.eliminado_en.is_(None)).order_by(Proyecto.id))).scalars().all()
        for p in proyectos:
            if p.tipo != "proyecto_de_ley":
                continue
            fases = (await sesion.execute(select(ProyectoFase).where(ProyectoFase.proyecto_id == p.id).order_by(ProyectoFase.orden))).scalars().all()
            tareas = (await sesion.execute(select(ProyectoTarea).where(ProyectoTarea.proyecto_id == p.id).order_by(ProyectoTarea.id))).scalars().all()
            salida.append({
                "proyecto": {"id": p.id, "codigo": p.codigo, "titulo": p.titulo, "estado": p.estado, "responsable_id": p.responsable_id,
                             "numero_oficial": p.numero_oficial, "comisiones": (p.datos or {}).get("comisiones", "")},
                "fases": [{"id": f.id, "nombre": f.nombre, "estado": f.estado, "responsable_id": f.responsable_id, "inicio": f.inicio,
                           "limite": f.limite} for f in fases],
                "tareas": [{"id": t.id, "fase_id": t.fase_id, "titulo": t.titulo, "estado": t.estado, "responsable_id": t.responsable_id,
                            "limite": t.limite} for t in tareas],
            })
    return salida


async def cambiar_desde_openproject(tipo: str, ident: int, nuevo_de) -> bool | None:
    from datetime import datetime, timezone

    from qillqasqa.modelos import Proyecto, ProyectoActividad, ProyectoFase, ProyectoTarea
    from qillqasqa.servicios import proyectos as reglas
    from qillqasqa.db import SesionQillqasqa

    modelo = ProyectoTarea if tipo == "tarea" else ProyectoFase
    async with SesionQillqasqa() as sesion:
        obj = await sesion.get(modelo, int(ident))
        if obj is None:
            return None
        nuevo = nuevo_de(obj.estado)
        if not nuevo:
            return False
        ahora = datetime.now(timezone.utc)
        anterior = obj.estado
        obj.estado = nuevo
        if modelo is ProyectoTarea:
            obj.hecha_en = ahora if nuevo == "hecha" else None
        p = await sesion.get(Proyecto, obj.proyecto_id)
        if p is not None:
            quien = p.responsable_id or p.creado_por
            nombre = getattr(obj, "titulo", None) or getattr(obj, "nombre", "")
            sesion.add(ProyectoActividad(proyecto_id=p.id, usuario_id=quien, tipo="openproject",
                                         texto=f"En OpenProject, «{nombre}»: {reglas.etiqueta(anterior)} → {reglas.etiqueta(nuevo)}."))
            p.actualizado_en = ahora
        await sesion.commit()
    return True


NOMBRES = ("etiquetas", "secciones", "mapa", "para_openproject", "cambiar_desde_openproject")


def _comisiones() -> list[str]:
    from qillqasqa.servicios.catalogos_legislativos import COMISIONES

    return list(COMISIONES)


# «catalogos.v1»: el catálogo legislativo (las comisiones del chat; antes lo ofrecía el núcleo, Rimay R3).
CATALOGOS_V1 = Superficie("catalogos.v1", {"comisiones": lambda: _comisiones}, donde="servicios/proyectos_contrato.py")
PROYECTOS_V1 = Superficie("proyectos.v1", {n: (lambda n=n: globals()[n]) for n in NOMBRES},
                          donde="servicios/proyectos_contrato.py")
