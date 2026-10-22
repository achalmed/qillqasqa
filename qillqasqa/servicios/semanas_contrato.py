"""Lo que la Semana de representación ofrece a los demás módulos: la capacidad «semanas.v1» y el resolutor
de «semana» (fase 10.2b de docs/plataforma/propuesta-repositorios.md, 2026-10-20).

La usa la Mediateca, que la APROVECHA: con la Semana, una foto subida para una actividad queda citada en la
semana, su álbum lleva el nombre de la actividad y los bancos viejos de las semanas se pueden importar; sin
ella (la Mediateca sola), esas partes no se ofrecen. Tres operaciones que abren su propia sesión: quien las
usa no necesita la base documental. Sin modelos: la Mediateca no ve las tablas de la Semana.

También la aprovecha Rendición de cuentas (2026-10-20): la ficha de la semana (fechas, lugar, carpeta), sus
actividades (para proponer la movilidad) y sus responsables (quién falta rendir).

Y el anfitrión (Qillqasqa Q3b, 2026-10-21), que rotula sin leer sus tablas: `etiquetas(ids)` → {id: código (SR-02)} de
cada semana y `pedidos(ids)` → {id: código} de cada pedido; y lo que el Mapa de relaciones dibuja (`mapa()`): las
semanas con su tema y su informe, y los pedidos con su oficio.
"""
from __future__ import annotations

FUNCIONES = ("actividad", "citar_fotos", "bancos", "ficha", "fichas", "actividades", "responsables", "etiquetas", "pedidos", "mapa")


async def _codigos(modelo, ids) -> dict[int, str]:
    from sqlalchemy import select

    from qillqasqa.db import SesionQillqasqa

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionQillqasqa() as sesion:
        return dict((await sesion.execute(select(modelo.id, modelo.codigo).where(modelo.id.in_(ids)))).all())


async def mapa() -> dict:
    from sqlalchemy import select

    from qillqasqa.modelos import PedidoSR, SemanaSR
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        semanas = (await sesion.execute(select(SemanaSR))).scalars().all()
        pedidos = (await sesion.execute(select(PedidoSR))).scalars().all()
    return {
        "semanas": [{"id": s.id, "codigo": s.codigo, "tema": (s.expediente or {}).get("tema") or s.carpeta.split("_", 2)[-1],
                     "estado": s.estado, "documento_id": s.documento_id} for s in semanas],
        "pedidos": [{"id": p.id, "semana_id": p.semana_id, "codigo": p.codigo, "pedido": str((p.datos or {}).get("pedido") or ""),
                     "documento_id": p.documento_id} for p in pedidos],
    }


async def etiquetas(ids) -> dict[int, str]:
    from qillqasqa.modelos import SemanaSR

    return await _codigos(SemanaSR, ids)


async def pedidos(ids) -> dict[int, str]:
    from qillqasqa.modelos import PedidoSR

    return await _codigos(PedidoSR, ids)


async def actividad(semana_id: int, codigo: str) -> dict | None:
    """{semana (SR-05), titulo, fecha} de una actividad; si la actividad no está, con título y fecha vacíos.
    None si la semana no existe."""
    from sqlalchemy import select

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ActividadSR, SemanaSR

    async with SesionQillqasqa() as doc:
        semana = await doc.get(SemanaSR, semana_id)
        if semana is None:
            return None
        act = (await doc.execute(
            select(ActividadSR).where(ActividadSR.semana_id == semana_id, ActividadSR.codigo == codigo)
        )).scalar_one_or_none()
    datos = (act.datos if act else None) or {}
    return {"semana": semana.codigo, "titulo": str(datos.get("titulo") or datos.get("nombre") or "").strip(),
            "fecha": str(datos.get("fecha") or "")[:10]}


async def citar_fotos(semana_id: int, ids: list[int], actividad: str, usuario, media) -> dict:
    """Cita en la semana fotos de la Mediateca (lo mismo que «Desde la Mediateca» de la semana). `media` es la
    sesión de la Mediateca de quien llama: la Semana confirma la suya y deja la otra como estaba."""
    from qillqasqa.api.semanas_sr import DesdeFototeca, fotos_desde_fototeca
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as doc:
        return await fotos_desde_fototeca(semana_id, DesdeFototeca(ids=ids, actividad=actividad), usuario, doc, media)


async def bancos(semana_id: int | None = None) -> list[dict]:
    """Las semanas con banco de fotos (todas, o una), en orden: {id, codigo, banco, tema, inicio, fotos: [{codigo,
    datos}]}. Lo usa la importación de los bancos viejos a la Mediateca."""
    from sqlalchemy import select

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import FotoSR, SemanaSR

    salida = []
    async with SesionQillqasqa() as doc:
        consulta = select(SemanaSR).order_by(SemanaSR.numero)
        if semana_id is not None:
            consulta = consulta.where(SemanaSR.id == semana_id)
        for s in (await doc.execute(consulta)).scalars().all():
            banco = ((s.resto or {}).get("fotos") or {}).get("_meta", {}).get("banco")
            if not banco:
                continue
            exp = s.expediente or {}
            fotos = (await doc.execute(
                select(FotoSR).where(FotoSR.semana_id == s.id).order_by(FotoSR.orden, FotoSR.id))).scalars().all()
            salida.append({
                "id": s.id, "codigo": s.codigo, "banco": str(banco),
                "tema": str(exp.get("tema") or s.carpeta.split("_", 2)[-1]).strip(),
                "inicio": str((exp.get("periodo") or {}).get("inicio") or "")[:10],
                "fotos": [{"codigo": f.codigo, "datos": f.datos or {}} for f in fotos],
            })
    return salida


def _ficha(s) -> dict:
    from qillqasqa.servicios import semanas_sr as sr

    exp = s.expediente or {}
    periodo = exp.get("periodo") or {}
    provincias = list((exp.get("ambito") or {}).get("provincias") or [])
    region = sr.region_de(str((s.informe or {}).get("ambito_texto") or ""))
    return {"id": s.id, "codigo": s.codigo, "tema": exp.get("tema") or s.carpeta.split("_", 2)[-1],
            "inicio": periodo.get("inicio") or "", "fin": periodo.get("fin") or "", "provincias": provincias,
            "region": region.replace("Región ", "").strip(), "carpeta": s.carpeta}


async def ficha(semana_id: int) -> dict | None:
    """{id, codigo, tema, inicio, fin, provincias, region, carpeta} de la semana vigente; None si no existe."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    async with SesionQillqasqa() as doc:
        s = await doc.get(SemanaSR, semana_id)
        return _ficha(s) if s is not None else None


async def fichas(ids) -> dict[int, dict]:
    """Las fichas de varias semanas, por id (las que no existen, no están)."""
    from sqlalchemy import select

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    ids = {int(i) for i in ids or () if i}
    if not ids:
        return {}
    async with SesionQillqasqa() as doc:
        return {s.id: _ficha(s) for s in (await doc.execute(select(SemanaSR).where(SemanaSR.id.in_(ids)))).scalars()}


async def actividades(semana_id: int) -> list[dict]:
    """Las actividades de la semana, en orden: {codigo, fecha, hora_inicio, hora_fin, titulo, lugar, localidad,
    distrito, provincia}."""
    from sqlalchemy import select

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ActividadSR

    async with SesionQillqasqa() as doc:
        filas = (await doc.execute(select(ActividadSR).where(ActividadSR.semana_id == semana_id)
                                   .order_by(ActividadSR.orden, ActividadSR.id))).scalars().all()
    return [{"codigo": a.codigo, "fecha": str(a.datos.get("fecha") or "")[:10], "hora_inicio": a.datos.get("hora_inicio") or "",
             "hora_fin": a.datos.get("hora_fin") or "", "titulo": a.datos.get("titulo") or a.datos.get("nombre") or "",
             "lugar": a.datos.get("lugar") or "", "localidad": a.datos.get("localidad") or "",
             "distrito": a.datos.get("distrito") or "", "provincia": a.datos.get("provincia") or ""} for a in filas]


async def responsables(semana_id: int) -> list | None:
    """Los responsables del expediente de la semana ([{nombre, rol}]); None si la semana no existe."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    async with SesionQillqasqa() as doc:
        s = await doc.get(SemanaSR, semana_id)
        return list((s.expediente or {}).get("responsables") or []) if s is not None else None


class _SemanasV1:
    """Resuelve cada nombre al usarlo y rechaza lo que no está en la lista (el contrato se cumple)."""

    def __getattr__(self, nombre: str):
        if nombre in FUNCIONES:
            return globals()[nombre]
        raise AttributeError(f"«{nombre}» no es parte de «semanas.v1» (servicios/semanas_contrato.py)")

    def __dir__(self):
        return sorted(FUNCIONES)


V1 = _SemanasV1()


async def resolver_semana(ident: str) -> dict | None:
    """«representacion:semana:<id>» → {titulo (su código, SR-02), estado}."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    if not ident.isdigit():
        return None
    async with SesionQillqasqa() as sesion:
        s = await sesion.get(SemanaSR, int(ident))
    return {"titulo": s.codigo, "estado": s.estado} if s else None
