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

Para el bot del chat (2026-11-10; consultar y gestionar desde una conversación). Los proyectos no tienen reserva: los
vigentes los ve todo el equipo, como en la web. Lo que no procede es un ValueError con el mensaje para la persona:

- `partes(proyecto)`: las partes del texto de un proyecto (por id o por código) con su estado, su encargado, quién la
  escribe ahora y lo dicho de cada una, y el avance del proyecto;
- `resumenes()`, `pendientes()` (siguen en el despacho), `observados()` (con alguna parte observada) y
  `por_tema(tema)`: los proyectos vigentes, con la cuenta de sus partes por estado;
- `observar_parte(proyecto, clave, texto, usuario_id)`: observa una parte por el camino de la web (comentario, aviso,
  bitácora y «pl.parte_estado»). Aprobar una parte NO se ofrece por aquí. Su propia sesión y commit.

Para Inteligencia Legislativa (2026-11-15; Ideas de ley): `crear_desde_idea(idea, datos, usuario_id)` crea el proyecto
con lo de una idea y la fuente `inteligencia:idea:<id>` que los une; `de_ideas(ids)` dice en qué proyecto está cada idea,
su estado y la fase en curso. El vínculo vive solo en esa fuente.

Para el Taller (T1, 2026-11-28; `../qillqa/docs/plataforma/propuesta-taller-de-produccion.md`):
`fases_de_ruta(ids=None)` entrega los proyectos de ley vigentes con sus fases **crudas** (la clave, el ámbito, el
estado y los requisitos con su fuente y su naturaleza). Aquí no se sabe nada de etapas ni de rutas: el que compone es
`yachay/rutas.py`, con su catálogo. Así el mismo tablero muestra un proyecto de ley y una tesis sin que Proyectos de
ley tenga que conocer al otro, ni al revés.

Las piezas del Taller, al texto (2026-11-29; misma propuesta, §8, brecha 7): `poner_bloque(proyecto, clave, bloque,
usuario_id, simular=False)` pone un cuadro (los objetivos, el costo-beneficio, las alternativas) en una parte de la
exposición de motivos, como una tabla del editor cuyo título lo identifica: al volver a llevarlo, se reemplaza. Crea
una versión con su nota, como «Restaurar», y se NIEGA cuando escribir por fuera pisaría a alguien: la parte ocupada
(por turnos), texto en compartido que todavía no es versión, alguien que escribió hace un momento, la fórmula legal o
un proyecto ya presentado. `simular=True` dice qué pasaría sin escribir nada.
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
        # `numero_oficial` (2026-11-12): con él el Mapa une el proyecto al mismo en el Congreso.
        "proyectos": [{"id": p.id, "codigo": p.codigo, "titulo": p.titulo, "estado": p.estado,
                       "responsable_id": p.responsable_id, "numero_oficial": p.numero_oficial or ""} for p in proyectos],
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


async def citables(limite: int = 2000) -> list[dict]:
    """Los proyectos de ley con sus partes como texto plano, para quien los indexa (Inteligencia Legislativa, Yachay
    Y1, 2026-10-27): {id, codigo, tipo, titulo, estado, numero_oficial, fecha_presentacion, sumilla, actualizado,
    secciones: [{clave, titulo, texto}]}, del más viejo al más nuevo. Campos y cuerpo del modelo, nunca el `.tex`."""
    from qillqasqa.modelos import Proyecto, ProyectoSeccion
    from qillqasqa.servicios.proyectos import texto_plano
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        proyectos = (await sesion.execute(select(Proyecto).order_by(Proyecto.id).limit(limite))).scalars().all()
        ids = [p.id for p in proyectos]
        secciones: dict[int, list[dict]] = {}
        if ids:
            for s in (await sesion.execute(select(ProyectoSeccion).where(ProyectoSeccion.proyecto_id.in_(ids))
                                           .order_by(ProyectoSeccion.proyecto_id, ProyectoSeccion.orden))).scalars():
                secciones.setdefault(s.proyecto_id, []).append({"clave": s.clave, "titulo": s.titulo, "texto": texto_plano(s.contenido or {})})
        return [{"id": p.id, "codigo": p.codigo, "tipo": p.tipo, "titulo": p.titulo, "estado": p.estado,
                 "numero_oficial": p.numero_oficial, "fecha_presentacion": p.fecha_presentacion,
                 "sumilla": str((p.datos or {}).get("sumilla") or ""),
                 "actualizado": p.actualizado_en.isoformat() if p.actualizado_en else "",
                 "secciones": secciones.get(p.id, [])} for p in proyectos]


async def fuentes() -> list[dict]:
    """Lo que Proyectos de ley aporta al MOTOR DE CONSOLIDADOS de Qillqa (2026-11-08; servicios/consolidados.py)."""
    from qillqasqa.servicios import consolidados

    return await consolidados.fuentes_proyectos()


async def consolidado(clave: str, filtros: list[dict] | None = None) -> list[dict]:
    from qillqasqa.servicios import consolidados

    return await consolidados.consolidado_proyectos(clave, filtros)


# --- para el bot del chat (2026-11-10): consultar los proyectos y sus partes, y observar una parte -------------

CAMPOS_DE_TEMA = ("materia", "titulo", "objetivo", "problema", "comisiones")
LARGO_MINIMO_OBSERVACION = 5      # el de una observación de documento (servicios/comentarios.py)
LARGO_MAXIMO_OBSERVACION = 4000   # el de `CambioSeccion.observacion` (api/proyectos.py)


def _llano(texto) -> str:
    from qillqasqa.servicios.lectura_documental import normalizar

    if isinstance(texto, (list, tuple)):
        texto = " ".join(str(x) for x in texto)
    return normalizar(str(texto or ""))


def es_pendiente(estado: str) -> bool:
    """¿El proyecto sigue en el despacho? Ni presentado al Congreso ni cerrado (archivado, retirado, ya ley)."""
    from qillqasqa.servicios import proyectos as reglas

    return estado not in reglas.ESTADOS_PRESENTADO and estado not in reglas.ESTADOS_CERRADOS


def filtrar_por_tema(filas, tema: str) -> list[dict]:
    """Las filas de proyecto en que están TODAS las palabras del tema (sin tildes ni mayúsculas), buscadas en la
    materia, el título, el objetivo, el problema y las comisiones. Pura."""
    palabras = _llano(tema).split()
    return [f for f in filas if palabras and all(p in _llano(" ".join(_llano(f.get(c)) for c in CAMPOS_DE_TEMA)) for p in palabras)]


def cuenta_de_partes(partes_) -> dict:
    """De [(estado, obligatoria)], cuántas partes hay en cada estado: {n_partes, n_partes_aprobadas,
    n_partes_observadas, n_partes_en_revision, n_partes_borrador}. Pura."""
    estados = [e for e, _ in partes_]
    return {"n_partes": len(estados), "n_partes_aprobadas": estados.count("aprobada"),
            "n_partes_observadas": estados.count("observada"), "n_partes_en_revision": estados.count("en_revision"),
            "n_partes_borrador": estados.count("borrador")}


def fila_de_parte(s, nombres: dict | None = None, momento=None) -> dict:
    """Una parte del texto como la muestra el chat: su estado en palabras, quién la tiene a cargo y, si alguien la está
    escribiendo ahora (el candado de edición sigue vigente), quién. Pura (`momento` es para las pruebas)."""
    from qillqasqa.servicios import proyectos as reglas

    nombres = nombres or {}
    escribe = s.editando_por if reglas.candado_vigente(s.editando_por, s.editando_desde, momento) else None
    return {"clave": s.clave, "titulo": s.titulo, "grupo": s.grupo or "", "orden": s.orden, "obligatoria": bool(s.obligatoria),
            "estado": s.estado, "estado_etiqueta": reglas.etiqueta(s.estado),
            "responsable_id": s.responsable_id, "responsable": nombres.get(s.responsable_id or 0, ""),
            "version": s.version or 0, "editando_por": escribe, "editando": nombres.get(escribe or 0, "") if escribe else ""}


async def _hallar(sesion, proyecto):
    """El proyecto vigente por su id o por su código (PL-2026-001, sin distinguir mayúsculas); ValueError si no está."""
    from sqlalchemy import func

    from qillqasqa.modelos import Proyecto

    texto = str(proyecto or "").strip()
    p = None
    if texto.isdigit():
        p = await sesion.get(Proyecto, int(texto))
    elif texto:
        p = (await sesion.execute(select(Proyecto).where(func.upper(Proyecto.codigo) == texto.upper()))).scalar_one_or_none()
    if p is None or p.eliminado_en is not None:
        raise ValueError(f"No encuentro el proyecto «{texto}»: use su código (PL-2026-001).")
    return p


async def _partes(sesion, p) -> dict:
    from qillqasqa import puertos
    from qillqasqa.modelos import ProyectoActividad, ProyectoFase, ProyectoSeccion, ProyectoTarea
    from qillqasqa.servicios import proyectos as reglas

    secciones_ = (await sesion.execute(select(ProyectoSeccion).where(ProyectoSeccion.proyecto_id == p.id)
                                       .order_by(ProyectoSeccion.orden, ProyectoSeccion.id))).scalars().all()
    fases = (await sesion.execute(select(ProyectoFase.estado).where(ProyectoFase.proyecto_id == p.id))).scalars().all()
    tareas = (await sesion.execute(select(ProyectoTarea.estado).where(ProyectoTarea.proyecto_id == p.id))).scalars().all()
    # Lo que se dijo de cada parte (las observaciones quedan como comentario de la parte): lo más reciente primero.
    dichos = (await sesion.execute(select(ProyectoActividad).where(
        ProyectoActividad.proyecto_id == p.id, ProyectoActividad.tipo == "comentario", ProyectoActividad.seccion != "")
        .order_by(ProyectoActividad.id.desc()).limit(200))).scalars().all()
    momento = reglas.ahora()
    ids = {p.responsable_id} | {s.responsable_id for s in secciones_} | {d.usuario_id for d in dichos}
    ids |= {s.editando_por for s in secciones_ if reglas.candado_vigente(s.editando_por, s.editando_desde, momento)}
    ids.discard(None)
    nombres = await puertos.nombres_de(ids) if ids else {}
    por_parte: dict[str, list[dict]] = {}
    for d in dichos:
        por_parte.setdefault(d.seccion, []).append({"texto": d.texto, "autor": nombres.get(d.usuario_id, ""), "resuelto": bool(d.resuelto),
                                                    "fecha": d.creado_en.isoformat() if d.creado_en else ""})
    return {
        "proyecto": {"id": p.id, "codigo": p.codigo, "titulo": p.titulo, "estado": p.estado, "estado_etiqueta": reglas.etiqueta(p.estado),
                     "numero_oficial": p.numero_oficial or "", "responsable_id": p.responsable_id,
                     "responsable": nombres.get(p.responsable_id or 0, ""), "pendiente": es_pendiente(p.estado),
                     "enlace": f"/proyectos/{p.id}"},
        "partes": [{**fila_de_parte(s, nombres, momento), "comentarios": por_parte.get(s.clave, [])[:5]} for s in secciones_],
        "avance": reglas.avance(list(fases), [(s.estado, bool(s.obligatoria)) for s in secciones_], list(tareas)),
    }


async def partes(proyecto) -> dict:
    """Las partes del texto de un proyecto (por su id o su código) con su estado: {"proyecto": {id, codigo, titulo,
    estado, estado_etiqueta, numero_oficial, responsable, pendiente, enlace}, "partes": [la fila de `fila_de_parte` más
    `comentarios` (lo dicho de esa parte, observaciones incluidas, lo último primero)], "avance": el de la web (fases,
    partes obligatorias aprobadas, tareas abiertas)}. ValueError si el proyecto no existe. Solo lee."""
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        return await _partes(sesion, await _hallar(sesion, proyecto))


def lineas_de(contenido) -> list[str]:
    """Las líneas de una parte: un bloque del editor (párrafo, título, ítem) por línea, en orden, sin las vacías. Pura."""
    from qillqasqa.servicios.referencias import texto_plano

    lineas: list[str] = []

    def rec(n) -> None:
        if not isinstance(n, dict):
            return
        hijos = n.get("content") or []
        # Un bloque de texto es el que tiene texto directo; los contenedores (listas, tablas) se recorren.
        if any(isinstance(h, dict) and h.get("type") in ("text", "referencia") for h in hijos):
            t = " ".join(texto_plano(n).split())
            if t:
                lineas.append(t)
            return
        for h in hijos:
            rec(h)

    rec(contenido or {})
    return lineas


async def textos(proyecto) -> dict:
    """El texto de un proyecto, parte por parte y línea por línea, para quien lo revisa sin editarlo (el verificador de
    técnica legislativa del Taller): {"proyecto": {id, codigo, titulo, enlace}, "partes": [{clave, titulo, grupo,
    estado, apagada, lineas}]}. ValueError si el proyecto no existe. Solo lee."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ProyectoSeccion

    async with SesionQillqasqa() as sesion:
        p = await _hallar(sesion, proyecto)
        secciones_ = (await sesion.execute(select(ProyectoSeccion).where(ProyectoSeccion.proyecto_id == p.id)
                                           .order_by(ProyectoSeccion.orden, ProyectoSeccion.id))).scalars().all()
        return {"proyecto": {"id": p.id, "codigo": p.codigo, "titulo": p.titulo, "enlace": f"/proyectos/{p.id}"},
                "partes": [{"clave": x.clave, "titulo": x.titulo, "grupo": x.grupo or "", "estado": x.estado,
                            # Una parte apagada conserva su texto y NO se imprime: quien revisa tiene que
                            # saberlo, o juzga un texto que no es el del PDF (2026-12-03: la matriz del
                            # PL-2026-010 daba «26 de 26» contando tres artículos del título preliminar que
                            # el autor había apagado).
                            "apagada": bool(x.apagada),
                            "lineas": lineas_de(x.contenido)} for x in secciones_]}


async def sustentos(proyecto) -> dict:
    """Qué evidencia sustenta cada artículo o disposición del proyecto, para el Taller (2026-12-02, propuesta del
    Taller §9.7.C): {"proyecto": {id, codigo, enlace}, "unidades": {clave de la unidad: [{clave, referencia, tipo}]}}.

    La clave de cada unidad es la que calcula `ley_taller.articulos` («7», «15-A», «II», «dcf:PRIMERA»), y la de cada
    evidencia es su clave estable o `pf:<id>` si esa fuente no tiene ninguna. Con esto el Taller puede decir «ningún
    artículo sin evidencia» al lado de «ningún artículo sin fila». ValueError si el proyecto no existe. Solo lee."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ProyectoFuente
    from qillqasqa.servicios import relaciones as svc_rel

    async with SesionQillqasqa() as sesion:
        p = await _hallar(sesion, proyecto)
        por_unidad = await svc_rel.sustentos(sesion, p.id)
        fuentes_ = (await sesion.execute(select(ProyectoFuente).where(ProyectoFuente.proyecto_id == p.id)
                                         .order_by(ProyectoFuente.id))).scalars().all()
        de_destino = {svc_rel.destino_de_fuente(f): f for f in fuentes_}
        unidades = {
            unidad: [{"clave": d, "referencia": (de_destino[d].referencia or "")[:300] if d in de_destino else "",
                      "tipo": de_destino[d].tipo if d in de_destino else ""}
                     for d in destinos]
            for unidad, destinos in por_unidad.items()}
        return {"proyecto": {"id": p.id, "codigo": p.codigo, "enlace": f"/proyectos/{p.id}"}, "unidades": unidades}


async def sustentar(proyecto, unidad: str, fuente_id: int, usuario_id: int, quitar: bool = False) -> dict:
    """Engancha una fuente del proyecto a un artículo o a una disposición, o lo deshace con `quitar` (2026-12-02,
    propuesta del Taller §9.7.C). Lo escribe el Taller, que es el único que tiene a la vez la matriz y el articulado;
    Qillqasqa no sabe calcular las unidades, que son de `ley_taller.articulos`.

    → {ok, nueva, quitadas, unidad}. Idempotente: engancharlo dos veces no duplica nada. ValueError si el proyecto no
    existe, si esa fuente no es suya o si no se dice la unidad. Hace su propio commit."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ProyectoFuente
    from qillqasqa.servicios import relaciones as svc_rel

    async with SesionQillqasqa() as sesion:
        p = await _hallar(sesion, proyecto)
        f = await sesion.get(ProyectoFuente, int(fuente_id))
        if f is None or f.proyecto_id != p.id:
            raise ValueError("Esa fuente no es de este proyecto.")
        if quitar:
            n = await svc_rel.quitar_sustento(sesion, p.id, f, unidad)
            await sesion.commit()
            return {"ok": True, "nueva": False, "quitadas": n, "unidad": svc_rel.limpiar_unidad(unidad)}
        nueva = await svc_rel.sustentar(sesion, p.id, f, unidad, usuario_id)
        await sesion.commit()
        return {"ok": True, "nueva": nueva, "quitadas": 0, "unidad": svc_rel.limpiar_unidad(unidad)}


async def _resumenes() -> list[dict]:
    """Los proyectos vigentes como filas del consolidado (servicios/consolidados.py), con el estado en palabras de las
    reglas del proyecto, `pendiente` y cuántas partes tienen en cada estado."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ProyectoSeccion
    from qillqasqa.servicios import consolidados
    from qillqasqa.servicios import proyectos as reglas

    filas = await consolidados._filas_proyectos()
    por_proyecto: dict[int, list[tuple[str, bool]]] = {}
    if filas:
        async with SesionQillqasqa() as sesion:
            for pid, estado, obligatoria in (await sesion.execute(
                    select(ProyectoSeccion.proyecto_id, ProyectoSeccion.estado, ProyectoSeccion.obligatoria)
                    .where(ProyectoSeccion.proyecto_id.in_([f["id"] for f in filas])))).all():
                por_proyecto.setdefault(pid, []).append((estado, bool(obligatoria)))
    return [{**f, "estado_etiqueta": reglas.etiqueta(f["estado"]), "pendiente": es_pendiente(f["estado"]),
             **cuenta_de_partes(por_proyecto.get(f["id"], []))} for f in reversed(filas)]


async def resumenes() -> list[dict]:
    """Todos los proyectos vigentes, del más nuevo al más viejo: la fila del consolidado (código, título, estado,
    número oficial, materia, comisiones, tareas…) más `pendiente` y la cuenta de sus partes por estado. Solo lee."""
    return await _resumenes()


async def pendientes() -> list[dict]:
    """Los proyectos que siguen en el despacho (ni presentados ni cerrados): las filas de `resumenes`."""
    return [f for f in await _resumenes() if f["pendiente"]]


async def observados() -> list[dict]:
    """Los proyectos con alguna parte observada (alguien tiene algo que corregir): las filas de `resumenes`."""
    return [f for f in await _resumenes() if f["n_partes_observadas"]]


async def por_tema(tema: str) -> list[dict]:
    """Los proyectos de un tema: las filas de `resumenes` que pasan `filtrar_por_tema`. ValueError si no llega tema."""
    if not _llano(tema):
        raise ValueError("Diga el tema: una o dos palabras de la materia o del título del proyecto.")
    return filtrar_por_tema(await _resumenes(), tema)


async def observar_parte(proyecto, clave: str, texto: str, usuario_id: int) -> dict:
    """Observa una parte del texto diciendo qué hay que corregir: el cambio de estado de la web (api/proyectos.py: la
    observación queda como comentario de la parte, se avisa a quien la redacta, bitácora y evento «pl.parte_estado»).
    Aprobar una parte NO se ofrece por aquí. → lo de `partes`, ya actualizado, con `hecho` {accion, clave, parte}.
    ValueError si no procede; PermissionError si la cuenta no puede. Su propia sesión y commit."""
    from fastapi import HTTPException

    from qillqasqa import puertos
    from qillqasqa.api.proyectos import CambioSeccion, cambiar_seccion
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ProyectoSeccion

    texto = str(texto or "").strip()
    if len(texto) < LARGO_MINIMO_OBSERVACION:
        raise ValueError("Escriba qué hay que corregir, para que quien redacta la parte sepa qué cambiar.")
    if len(texto) > LARGO_MAXIMO_OBSERVACION:
        raise ValueError(f"El texto es muy largo ({len(texto)} letras): el máximo es {LARGO_MAXIMO_OBSERVACION}.")
    usuario = await puertos.cuenta(usuario_id)
    if usuario is None or not usuario.activo:
        raise PermissionError("No reconozco su cuenta de Qillqa o está desactivada.")
    if usuario.rol == "invitado":
        raise PermissionError("La cuenta de invitado solo puede consultar.")
    async with SesionQillqasqa() as sesion:
        p = await _hallar(sesion, proyecto)
        s = (await sesion.execute(select(ProyectoSeccion).where(ProyectoSeccion.proyecto_id == p.id,
                                                                ProyectoSeccion.clave == str(clave or "").strip()))).scalar_one_or_none()
        if s is None:
            raise ValueError(f"{p.codigo} no tiene una parte «{clave}».")
        if s.estado == "observada":
            raise ValueError(f"«{s.titulo}» ya está observada.")
        try:
            await cambiar_seccion(p.id, s.clave, CambioSeccion(estado="observada", observacion=texto), usuario, sesion)
        except HTTPException as er:
            clase = PermissionError if er.status_code == 403 else ValueError
            raise clase(str(er.detail)) from None
        await sesion.refresh(p)
        return {**await _partes(sesion, p), "hecho": {"accion": "parte_observada", "clave": s.clave, "parte": s.titulo}}


# --- la idea de ley que se vuelve proyecto (2026-11-15; propuesta de Inteligencia Legislativa §9.13) -------------

CLAVE_IDEA = "inteligencia:idea:"     # la fuente que une un proyecto a su idea de Inteligencia Legislativa
LARGO_PARTE = 20000                   # lo más que lleva una parte que llega de una idea


def id_de_idea(clave: str) -> int | None:
    """«inteligencia:idea:12» → 12; otra clave, None. Pura."""
    c = (clave or "").strip()
    return int(c[len(CLAVE_IDEA):]) if c.startswith(CLAVE_IDEA) and c[len(CLAVE_IDEA):].isdigit() else None


def fase_actual(fases) -> dict | None:
    """De [(orden, nombre, estado)], la fase en que está el proyecto: la primera en curso; si no hay, la primera
    pendiente; si todas están hechas u omitidas, la última hecha. Pura."""
    orden = sorted(fases, key=lambda f: f[0])
    for buscado in ("en_curso", "pendiente"):
        f = next((x for x in orden if x[2] == buscado), None)
        if f:
            return {"nombre": f[1], "estado": f[2]}
    hechas = [x for x in orden if x[2] == "hecha"]
    return {"nombre": hechas[-1][1], "estado": "hecha"} if hechas else None


def doc_de_lineas(lineas) -> dict:
    """Un documento del editor con un párrafo por línea (lo que viaja de una idea a una parte). Pura."""
    parrafos = [{"type": "paragraph", "content": [{"type": "text", "text": " ".join(str(x).split())}]}
                for x in lineas or () if str(x or "").strip()]
    return {"type": "doc", "content": parrafos or [{"type": "paragraph"}]}


async def de_ideas(ids) -> dict[int, dict]:
    """{id de la idea: {id, codigo, titulo, estado, estado_etiqueta, fase, avance, enlace}} de los proyectos vigentes que
    tienen la fuente `inteligencia:idea:<id>` (el vínculo vive solo aquí). Si dos proyectos la tienen, manda el primero.
    Solo lee."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Proyecto, ProyectoFase, ProyectoFuente, ProyectoSeccion, ProyectoTarea
    from qillqasqa.servicios import proyectos as reglas

    pedidas = {f"{CLAVE_IDEA}{int(i)}" for i in ids or () if str(i).isdigit()}
    if not pedidas:
        return {}
    async with SesionQillqasqa() as sesion:
        filas = (await sesion.execute(select(ProyectoFuente.clave_externa, Proyecto).join(Proyecto, Proyecto.id == ProyectoFuente.proyecto_id)
                                      .where(ProyectoFuente.clave_externa.in_(pedidas), Proyecto.eliminado_en.is_(None))
                                      .order_by(Proyecto.id))).all()
        salida: dict[int, dict] = {}
        for clave, p in filas:
            iid = id_de_idea(clave)
            if iid is None or iid in salida:
                continue
            fases = (await sesion.execute(select(ProyectoFase.orden, ProyectoFase.nombre, ProyectoFase.estado)
                                          .where(ProyectoFase.proyecto_id == p.id))).all()
            secs = (await sesion.execute(select(ProyectoSeccion.estado, ProyectoSeccion.obligatoria).where(ProyectoSeccion.proyecto_id == p.id))).all()
            tareas = (await sesion.execute(select(ProyectoTarea.estado).where(ProyectoTarea.proyecto_id == p.id))).scalars().all()
            salida[iid] = {"id": p.id, "codigo": p.codigo, "titulo": reglas.titulo_ley(p.titulo), "estado": p.estado,
                           "estado_etiqueta": reglas.etiqueta(p.estado), "numero_oficial": p.numero_oficial or "",
                           "fase": fase_actual([tuple(f) for f in fases]),
                           "avance": reglas.avance([f[2] for f in fases], [(e, bool(o)) for e, o in secs], list(tareas)),
                           "enlace": f"/proyectos/{p.id}"}
    return salida


async def crear_desde_idea(idea: dict, datos: dict, usuario_id: int) -> dict:
    """Un proyecto de ley nuevo a partir de una idea de Inteligencia Legislativa, por el mismo camino que «Nuevo proyecto»
    (código, equipo, fases y partes de la plantilla). `idea`: {id, titulo, ruta}; `datos` (yachay/ideas.py::para_proyecto):
    {titulo, datos: {problema, propuesta}, partes: {clave: [líneas]}, tareas: [títulos]}. Cada parte llega como su
    versión 1 en borrador («Desde la idea de ley»); cada siguiente paso, una tarea de la fase «Idea y encargo»; la idea, una
    fuente `inteligencia:idea:<id>` y la bitácora. → {id, codigo, enlace}. ValueError si la idea ya está en un proyecto o
    no trae título; PermissionError si la cuenta no puede. Su propia sesión y commit."""
    from qillqasqa import puertos
    from qillqasqa.api.proyectos import NuevoProyecto, _registrar, nuevo_proyecto
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Proyecto, ProyectoFase, ProyectoFuente, ProyectoSeccion, ProyectoSeccionVersion, ProyectoTarea
    from qillqasqa.servicios import proyectos as reglas

    iid = int(idea.get("id") or 0)
    if iid <= 0:
        raise ValueError("Falta la idea de ley.")
    titulo = " ".join(str(datos.get("titulo") or idea.get("titulo") or "").split())
    if len(titulo) < 3:
        raise ValueError("La idea no tiene título: escríbalo antes de llevarla a Proyectos de ley.")
    usuario = await puertos.cuenta(usuario_id)
    if usuario is None or not usuario.activo:
        raise PermissionError("No reconozco su cuenta de Qillqa o está desactivada.")
    if usuario.rol == "invitado":
        raise PermissionError("La cuenta de invitado solo puede consultar.")
    clave = f"{CLAVE_IDEA}{iid}"
    async with SesionQillqasqa() as sesion:
        ya = (await sesion.execute(select(Proyecto.codigo).join(ProyectoFuente, ProyectoFuente.proyecto_id == Proyecto.id)
                                   .where(ProyectoFuente.clave_externa == clave, Proyecto.eliminado_en.is_(None)))).scalars().first()
        if ya:
            raise ValueError(f"Esta idea ya está en {ya}.")
        ficha = {k: str(v)[:LARGO_PARTE] for k, v in (datos.get("datos") or {}).items() if k in ("problema", "propuesta", "objetivo") and str(v or "").strip()}
        p = await nuevo_proyecto(sesion, NuevoProyecto(titulo=titulo[:2000], datos=ficha), usuario)
        nota = f"Desde la idea de ley «{titulo[:120]}»"[:200]
        ahora = reglas.ahora()
        partes = {k: v for k, v in (datos.get("partes") or {}).items() if v}
        secciones = (await sesion.execute(select(ProyectoSeccion).where(ProyectoSeccion.proyecto_id == p.id,
                                                                        ProyectoSeccion.clave.in_(list(partes) or [""])))).scalars().all()
        for s in secciones:
            doc = doc_de_lineas(str(x)[:LARGO_PARTE] for x in partes[s.clave])
            s.contenido, s.version, s.actualizado_por, s.actualizado_en = doc, (s.version or 0) + 1, usuario.id, ahora
            sesion.add(ProyectoSeccionVersion(seccion_id=s.id, version=s.version, contenido=doc, nota=nota, usuario_id=usuario.id,
                                              basada_en=None, estado=s.estado))
        fase = (await sesion.execute(select(ProyectoFase).where(ProyectoFase.proyecto_id == p.id, ProyectoFase.clave == "idea"))).scalar_one_or_none()
        for t in (datos.get("tareas") or [])[:20]:
            if str(t or "").strip():
                sesion.add(ProyectoTarea(proyecto_id=p.id, fase_id=fase.id if fase else None, titulo=" ".join(str(t).split())[:500],
                                         creado_por=usuario.id, responsable_id=usuario.id))
        sesion.add(ProyectoFuente(proyecto_id=p.id, tipo="idea", referencia=f"Idea de ley «{titulo[:200]}»", url=str(idea.get("ruta") or ""),
                                  clave_externa=clave, nota="De Yachay: el proyecto nació de esta idea.", creado_por=usuario.id))
        _registrar(sesion, p, usuario, "creo", f"Nació de la idea de ley «{titulo[:120]}» de Yachay"
                   + (f"; llegaron {len(secciones)} partes en borrador" if secciones else "") + ".")
        await sesion.commit()
        return {"id": p.id, "codigo": p.codigo, "enlace": f"/proyectos/{p.id}"}


async def ideas_de(fuentes) -> dict[int, dict]:
    """{id de la idea: {titulo, estado, ruta}} de las fuentes `inteligencia:idea:<id>` dadas, por «cuadernos.v1».
    `ideas_por_id` (el título vivo); sin Inteligencia Legislativa (o una anterior), vacío."""
    from qillqasqa.servicios.personal import opcional

    ids = {i for f in fuentes or () if (i := id_de_idea(getattr(f, "clave_externa", "") or ""))}
    cap = opcional("cuadernos.v1")
    pedir = getattr(cap, "ideas_por_id", None) if cap is not None else None
    if not ids or pedir is None:
        return {}
    try:
        return {int(k): v for k, v in (await pedir(sorted(ids))).items()}
    except Exception:  # noqa: BLE001 (sin la base de Yachay, la fuente se ve con lo que se guardó)
        return {}


async def fases_de_ruta(ids: list[int] | None = None) -> list[dict]:
    """Los proyectos de ley vigentes con sus fases crudas, para el Taller (T1, 2026-11-28).

    `ids`: los proyectos que se quieren; sin ellos, todos los vigentes. Cada fase sale como está guardada (clave,
    nombre, descripción, ámbito, estado y requisitos con su texto, su fuente, su naturaleza y si está hecho), en su
    orden. Quien arma la ruta decide qué etapa le toca a cada fase y qué falta para cerrarla: aquí no se interpreta
    nada, para que la regla del Reglamento viva en un solo lugar (`servicios/proyectos_plantillas.py::FASES_PL`).
    """
    from qillqasqa.modelos import Proyecto, ProyectoFase
    from qillqasqa.db import SesionQillqasqa

    salida = []
    async with SesionQillqasqa() as sesion:
        consulta = select(Proyecto).where(Proyecto.eliminado_en.is_(None))
        if ids:
            consulta = consulta.where(Proyecto.id.in_(list(ids)))
        proyectos = (await sesion.execute(consulta.order_by(Proyecto.id))).scalars().all()
        for p in proyectos:
            fases = (await sesion.execute(select(ProyectoFase).where(ProyectoFase.proyecto_id == p.id)
                                          .order_by(ProyectoFase.orden))).scalars().all()
            salida.append({
                "id": p.id, "codigo": p.codigo, "titulo": p.titulo, "tipo": p.tipo, "estado": p.estado,
                "numero_oficial": p.numero_oficial, "responsable_id": p.responsable_id,
                "fases": [{"id": f.id, "orden": f.orden, "clave": f.clave, "nombre": f.nombre,
                           "descripcion": f.descripcion, "ambito": f.ambito, "estado": f.estado,
                           "limite": f.limite, "responsable_id": f.responsable_id,
                           "requisitos": list(f.requisitos or [])} for f in fases],
            })
    return salida


# --- las piezas del Taller, al texto de una parte (2026-11-29; propuesta del Taller §8, brecha 7) ---------------------

CALMA_PARA_PONER = 120            # segundos sin que nadie escriba en la parte, en compartido, para tocarla por fuera
TOPE_FILAS_BLOQUE = 200
TOPE_COLUMNAS_BLOQUE = 12
TOPE_CELDA_BLOQUE = 2000


def _celda_de_bloque(texto: str, cabecera: bool = False) -> dict:
    t = " ".join(str(texto if texto is not None else "").split())[:TOPE_CELDA_BLOQUE]
    parrafo: dict = {"type": "paragraph"}
    if t:
        parrafo["content"] = [{"type": "text", "text": t, **({"marks": [{"type": "bold"}]} if cabecera else {})}]
    return {"type": "tableHeader" if cabecera else "tableCell", "attrs": {"colspan": 1, "rowspan": 1}, "content": [parrafo]}


def tabla_de_bloque(bloque: dict) -> dict:
    """La tabla del editor de un bloque {titulo, columnas: [rótulos], filas: [[celdas]], fuente?}: la cabecera y una
    fila por fila, con el título como rótulo (es lo que la identifica al volver a llevarla). Solo nodos y atributos que
    el esquema del editor ya tiene (`@qillqa/tiqsi/hoja`, TablaRotulada). ValueError si no hay título, columnas o filas,
    o si son demasiadas. Pura."""
    titulo = " ".join(str(bloque.get("titulo") or "").split())[:200]
    columnas = [" ".join(str(c or "").split())[:200] for c in bloque.get("columnas") or []]
    filas = [f for f in bloque.get("filas") or [] if isinstance(f, (list, tuple)) and any(str(x or "").strip() for x in f)]
    if len(titulo) < 3:
        raise ValueError("El cuadro necesita un título: es lo que lo identifica en el texto.")
    if not columnas or len(columnas) > TOPE_COLUMNAS_BLOQUE:
        raise ValueError(f"El cuadro necesita entre 1 y {TOPE_COLUMNAS_BLOQUE} columnas.")
    if not filas:
        raise ValueError("No hay nada que llevar: la pieza está vacía.")
    if len(filas) > TOPE_FILAS_BLOQUE:
        raise ValueError(f"Son demasiadas filas (máximo {TOPE_FILAS_BLOQUE}).")
    n = len(columnas)
    cuerpo = [{"type": "tableRow", "content": [_celda_de_bloque(c, True) for c in columnas]}]
    for f in filas:
        celdas = [*list(f)[:n], *[""] * (n - len(f))]
        cuerpo.append({"type": "tableRow", "content": [_celda_de_bloque(c) for c in celdas]})
    attrs = {"titulo": titulo}
    fuente = " ".join(str(bloque.get("fuente") or "").split())[:400]
    if fuente:
        attrs["fuente"] = fuente
    return {"type": "table", "attrs": attrs, "content": cuerpo}


def poner_en_doc(contenido: dict | None, tabla: dict) -> tuple[dict, str]:
    """El documento de la parte con la tabla puesta: reemplaza la tabla que ya tenía ese título (la primera, en el nivel
    de arriba) o la añade al final, tras un párrafo vacío de un documento en blanco que se quita. Lo demás no se toca.
    → (documento nuevo, "reemplaza" | "añade"). Pura (no cambia lo que recibe)."""
    titulo = (tabla.get("attrs") or {}).get("titulo") or ""
    nodos = list((contenido or {}).get("content") or [])
    for i, n in enumerate(nodos):
        if isinstance(n, dict) and n.get("type") == "table" and " ".join(str((n.get("attrs") or {}).get("titulo") or "").split()) == titulo:
            # Lo que la persona le dio a la tabla en el editor (estilo, líneas, anchos) se conserva.
            suyos = {k: v for k, v in (n.get("attrs") or {}).items() if k not in ("titulo", "fuente")}
            nodos[i] = {**tabla, "attrs": {**suyos, **(tabla.get("attrs") or {})}}
            return {"type": "doc", "content": nodos}, "reemplaza"
    if len(nodos) == 1 and nodos[0].get("type") == "paragraph" and not nodos[0].get("content"):
        nodos = []
    return {"type": "doc", "content": [*nodos, tabla]}, "añade"


def motivo_para_no_poner(*, estado_proyecto: str, colaboracion: bool, grupo: str, usuario_id: int, editando_por, editando_desde,
                         borrador, contenido, borrador_en, actualizado_en, actualizado_por, momento=None) -> str:
    """Por qué NO se puede poner un bloque en una parte desde fuera de su editor, o '' si se puede. Las reglas:

    - un proyecto ya presentado o cerrado no se toca: lo presentado es lo que se presentó;
    - la fórmula legal (título, articulado, disposiciones) no recibe cuadros del Taller: solo la exposición y los
      complementos;
    - por turnos, la parte tiene que estar libre o ser de quien la lleva (el candado de siempre);
    - en compartido no hay candado, y lo escrito tarda hasta medio minuto en llegar a la base: se niega si hay texto que
      todavía no es versión, o si alguien escribió o guardó en la parte hace menos de `CALMA_PARA_PONER` segundos.

    Pura (`momento` es para las pruebas)."""
    from datetime import timedelta

    from qillqasqa.servicios import colab
    from qillqasqa.servicios import proyectos as reglas

    if not es_pendiente(estado_proyecto):
        return "El proyecto ya se presentó o se cerró: su texto no se cambia desde el Taller."
    if (grupo or "") == "formula":
        return "La fórmula legal se escribe en su editor: los cuadros del Taller van en la exposición de motivos."
    ahora = momento or reglas.ahora()
    if not colaboracion:
        if not reglas.puede_tomar(usuario_id, editando_por, editando_desde, ahora):
            return "Otra persona está escribiendo en esta parte: se podrá llevar cuando termine."
        return ""
    if colab.sin_versionar(borrador, contenido):
        return "Esta parte tiene texto escrito que todavía no se guardó como versión: guárdelo en el proyecto y vuelva a llevar la pieza."
    calma = timedelta(seconds=CALMA_PARA_PONER)
    if borrador_en is not None and ahora - borrador_en < calma:
        return "Alguien escribió en esta parte hace un momento: espere un par de minutos y vuelva a llevar la pieza."
    if actualizado_en is not None and actualizado_por not in (None, usuario_id) and ahora - actualizado_en < calma:
        return "Otra persona acaba de guardar esta parte: espere un par de minutos y vuelva a llevar la pieza."
    return ""


async def poner_bloque(proyecto, clave: str, bloque: dict, usuario_id: int, simular: bool = False) -> dict:
    """Pone un cuadro del Taller en una parte del texto de un proyecto (por su id o su código). `bloque`: {titulo,
    columnas, filas, fuente?} (`tabla_de_bloque`); el título identifica el cuadro: si la parte ya tiene una tabla con
    ese título, se reemplaza; si no, se añade al final. Queda como una versión nueva de la parte («Desde el Taller: …»),
    con su bitácora; una parte aprobada vuelve a revisión, como con cualquier cambio; en un proyecto compartido el
    texto compartido se reinicia (`colab.reiniciar`), como al restaurar una versión.

    `simular=True` no escribe: dice qué pasaría. → {proyecto: {id, codigo, enlace}, parte: {clave, titulo, version,
    estado}, accion: "reemplaza" | "añade", filas, simulado}. ValueError con el motivo si no procede
    (`motivo_para_no_poner`, o el proyecto o la parte no existen); PermissionError si la cuenta no puede. Su propia
    sesión y commit; la parte se lee con candado de fila, para no cruzarse con un guardado."""
    from qillqasqa import puertos
    from qillqasqa.api.proyectos import _citas, _registrar
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ProyectoSeccion, ProyectoSeccionVersion
    from qillqasqa.servicios import colab
    from qillqasqa.servicios import proyectos as reglas

    tabla = tabla_de_bloque(bloque if isinstance(bloque, dict) else {})
    usuario = await puertos.cuenta(usuario_id)
    if usuario is None or not usuario.activo:
        raise PermissionError("No reconozco su cuenta de Qillqa o está desactivada.")
    if usuario.rol == "invitado":
        raise PermissionError("La cuenta de invitado solo puede consultar.")
    async with SesionQillqasqa() as sesion:
        p = await _hallar(sesion, proyecto)
        consulta = select(ProyectoSeccion).where(ProyectoSeccion.proyecto_id == p.id, ProyectoSeccion.clave == str(clave or "").strip())
        s = (await sesion.execute(consulta if simular else consulta.with_for_update())).scalar_one_or_none()
        if s is None:
            raise ValueError(f"{p.codigo} no tiene la parte «{clave}»: añádala en el proyecto, en «Partes».")
        motivo = motivo_para_no_poner(
            estado_proyecto=p.estado, colaboracion=bool(p.colaboracion), grupo=s.grupo or "", usuario_id=usuario.id,
            editando_por=s.editando_por, editando_desde=s.editando_desde, borrador=s.borrador, contenido=s.contenido,
            borrador_en=s.borrador_en, actualizado_en=s.actualizado_en, actualizado_por=s.actualizado_por)
        if motivo:
            raise ValueError(motivo)
        doc, accion = poner_en_doc(s.contenido, tabla)
        titulo = tabla["attrs"]["titulo"]
        salida = {"proyecto": {"id": p.id, "codigo": p.codigo, "enlace": f"/proyectos/{p.id}"}, "accion": accion,
                  "filas": len(tabla["content"]) - 1, "simulado": bool(simular)}
        if simular:
            return {**salida, "parte": {"clave": s.clave, "titulo": s.titulo, "version": s.version or 0, "estado": s.estado}}
        s.version = (s.version or 0) + 1
        s.contenido = doc
        s.actualizado_por = usuario.id
        await _citas(sesion, p.id, s.clave, doc, usuario.id)
        s.actualizado_en = reglas.ahora()
        if s.estado == "aprobada":
            s.estado = "en_revision"          # lo aprobado debe ser exactamente lo que se aprobó
        if p.colaboracion:
            await colab.reiniciar(sesion, p.id, [s])      # el contenido se reemplazó por fuera de Yjs
        nota = f"Desde el Taller: {titulo}"[:200]
        sesion.add(ProyectoSeccionVersion(seccion_id=s.id, version=s.version, contenido=doc, nota=nota, usuario_id=usuario.id,
                                          basada_en=s.version - 1, estado=s.estado))
        _registrar(sesion, p, usuario, "redacto", f"Llevó «{titulo[:120]}» del Taller a «{s.titulo}» (v{s.version}).", s.clave)
        await sesion.commit()
        return {**salida, "parte": {"clave": s.clave, "titulo": s.titulo, "version": s.version, "estado": s.estado}}


NOMBRES = ("etiquetas", "secciones", "mapa", "para_openproject", "cambiar_desde_openproject", "citables", "fuentes", "consolidado",
           "partes", "resumenes", "pendientes", "observados", "por_tema", "observar_parte", "de_ideas", "crear_desde_idea", "fases_de_ruta",
           "textos", "poner_bloque", "sustentos", "sustentar")


def _comisiones() -> list[str]:
    from qillqasqa.servicios.catalogos_legislativos import COMISIONES

    return list(COMISIONES)


# «catalogos.v1»: el catálogo legislativo (las comisiones del chat; antes lo ofrecía el núcleo, Rimay R3).
CATALOGOS_V1 = Superficie("catalogos.v1", {"comisiones": lambda: _comisiones}, donde="servicios/proyectos_contrato.py")
PROYECTOS_V1 = Superficie("proyectos.v1", {n: (lambda n=n: globals()[n]) for n in NOMBRES},
                          donde="servicios/proyectos_contrato.py")
