"""Lo que la Semana de representación ofrece a los demás módulos: la capacidad «semanas.v1» y el resolutor
de «semana» (fase 10.2b de docs/plataforma/propuesta-repositorios.md, 2026-10-20).

La usa la Mediateca, que la APROVECHA: con la Semana, una foto subida para una actividad queda citada en la
semana, su álbum lleva el nombre de la actividad y los bancos viejos de las semanas se pueden importar; sin
ella (la Mediateca sola), esas partes no se ofrecen. Tres operaciones que abren su propia sesión: quien las
usa no necesita la base documental. Sin modelos: la Mediateca no ve las tablas de la Semana.

También la aprovecha Rendición de cuentas (2026-10-20): la ficha de la semana (fechas, lugar, carpeta), sus
actividades (para proponer la movilidad) y sus responsables (quién falta rendir). Desde el 2026-11-09 las actividades
salen al día con la Agenda (servicios/semana_agenda.py), con `agenda(id)` (qué entró, qué quedó fuera y qué está por
revisar) y `cambiar_actividad` (lo compartido se corrige desde la rendición y se escribe en la Agenda).

Y la Agenda (Minka, 2026-10-31): `periodos(desde, hasta)`, los días de cada semana, porque dentro de la Semana de
representación no hay sesión ordinaria (la Agenda las omite).

Y el anfitrión (Qillqasqa Q3b, 2026-10-21), que rotula sin leer sus tablas: `etiquetas(ids)` → {id: código (SR-02)} de
cada semana y `pedidos(ids)` → {id: código} de cada pedido; y lo que el Mapa de relaciones dibuja (`mapa()`): las
semanas con su tema y su informe, y los pedidos con su oficio.

Y el bot del chat (2026-11-10; consultar y gestionar desde una conversación): `pedidos_de(semana, estado, distrito,
con_oficio)`, `actividades_por_distrito(distrito, semana)`, `actas(desde, hasta, texto, usuario_id)` (los documentos de
tipo «acta»: la Semana no tiene actas propias) y `derivar_pedido(semana, codigo, usuario_id)`, que crea el oficio
BORRADOR por el camino de la web (no numera). Lo que no procede es un ValueError con el mensaje para la persona.

Y el aviso del informe aprobado (2026-11-10): `informe_pdf(semana_id, version)`, la ruta del PDF aprobado de la edición
pública (dos columnas) en `salida/`, para que el aviso «sr.informe_aprobado» lo lleve adjunto; None si no está.
"""
from __future__ import annotations

FUNCIONES = ("actividad", "citar_fotos", "bancos", "ficha", "fichas", "actividades", "responsables", "etiquetas", "pedidos", "mapa",
             "periodos", "fuentes", "consolidado", "agenda", "cambiar_actividad",
             "pedidos_de", "actividades_por_distrito", "actas", "derivar_pedido", "informe_pdf")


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
    from qillqasqa.servicios import semana_agenda

    # El título vigente: el de la agenda si la actividad viene de ella (2026-11-09).
    datos = ((await semana_agenda.vigentes([act], con_excluidas=True))[0] if act else None) or {}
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


def ruta_informe_aprobado(carpeta_semana, numero: int, carpeta: str, version: str):
    """La ruta del PDF aprobado (edición pública, dos columnas) de esa versión, si está en `salida/` (puro salvo mirar el
    disco). Una versión que no es «1.0» o mayor no es aprobada: None."""
    import re
    from pathlib import Path

    if not re.match(r"^\d+\.\d+$", str(version or "")) or int(str(version).split(".")[0]) < 1:
        return None
    ruta = Path(carpeta_semana) / "salida" / f"ISR-{int(numero):02d}_{carpeta[:7]}_v{version}.pdf"
    return str(ruta) if ruta.is_file() else None


async def informe_pdf(semana_id: int, version: str | None = None) -> str | None:
    """La ruta del PDF aprobado de la semana (la versión dada o la última aprobada); None si no existe."""
    from qillqasqa.config import raiz_informes_sr
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    async with SesionQillqasqa() as doc:
        s = await doc.get(SemanaSR, int(semana_id))
    if s is None:
        return None
    version = version or str(((s.expediente or {}).get("informe_aprobado") or {}).get("version") or "")
    return ruta_informe_aprobado(raiz_informes_sr() / s.carpeta, s.numero, s.carpeta, version)


async def periodos(desde: str, hasta: str) -> list[dict]:
    """Las semanas cuyo periodo toca [desde, hasta] (fechas ISO, incluidas): {id, codigo, inicio, fin}, en orden. Una
    semana sin periodo completo no está."""
    from sqlalchemy import select

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    async with SesionQillqasqa() as doc:
        filas = (await doc.execute(select(SemanaSR).order_by(SemanaSR.numero))).scalars().all()
    salida = []
    for s in filas:
        periodo = (s.expediente or {}).get("periodo") or {}
        inicio, fin = str(periodo.get("inicio") or "")[:10], str(periodo.get("fin") or "")[:10]
        if len(inicio) == len(fin) == 10 and inicio <= hasta[:10] and fin >= desde[:10]:
            salida.append({"id": s.id, "codigo": s.codigo, "inicio": inicio, "fin": fin})
    return salida


async def _al_dia(doc, semana_id: int) -> tuple[list, dict | None]:
    """(filas de actividades, resumen de la agenda) de la semana, puesta al día con la Agenda (2026-11-09). Hace commit."""
    from datetime import date

    from sqlalchemy import select

    from qillqasqa.modelos import ActividadSR, SemanaSR
    from qillqasqa.servicios import semana_agenda

    semana = await doc.get(SemanaSR, semana_id)
    if semana is None:
        return [], None
    resumen = await semana_agenda.sincronizar(doc, semana, date.today().isoformat())
    await doc.commit()
    if resumen:
        await semana_agenda.renombrar_albumes(resumen["albumes"])
    filas = (await doc.execute(select(ActividadSR).where(ActividadSR.semana_id == semana_id)
                               .order_by(ActividadSR.orden, ActividadSR.id))).scalars().all()
    return list(filas), resumen


async def actividades(semana_id: int) -> list[dict]:
    """Las actividades de la semana que se rinden, en orden: {codigo, fecha, hora_inicio, hora_fin, titulo, lugar, localidad,
    distrito, provincia, evento (id en la Agenda o None), estado (el del evento: confirmado, realizado…), por_revisar}.

    Desde el 2026-11-09 la Agenda las alimenta (servicios/semana_agenda.py): las de sus eventos que entran se crean solas,
    lo compartido (título, día, horas, lugar) es el del evento vigente y las excluidas no están."""
    from datetime import date

    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.servicios import semana_agenda

    async with SesionQillqasqa() as doc:
        filas, _ = await _al_dia(doc, semana_id)
        vigentes = await semana_agenda.vigentes(filas)
    hoy = date.today().isoformat()
    salida = []
    for d in sorted(vigentes, key=lambda d: (str(d.get("fecha") or ""), int(d.get("orden_dia") or 0))):
        agenda = d.get("agenda") or {}
        fecha = str(d.get("fecha") or "")[:10]
        salida.append({"codigo": d.get("id") or "", "fecha": fecha, "hora_inicio": d.get("hora_inicio") or "",
                       "hora_fin": d.get("hora_fin") or "", "titulo": d.get("titulo") or d.get("nombre") or "",
                       "lugar": d.get("lugar") or "", "localidad": d.get("localidad") or "",
                       "distrito": d.get("distrito") or "", "provincia": d.get("provincia") or "",
                       "evento": semana_agenda.evento_de(d), "estado": agenda.get("estado") or "",
                       "por_revisar": agenda.get("estado") == "confirmado" and fecha < hoy})
    return salida


async def agenda(semana_id: int) -> dict | None:
    """Lo que la Agenda aporta a la semana, para mostrarlo donde se rinde (2026-11-09): {automatica, entran, fuera,
    por_revisar} (cada uno, fichas del evento con su motivo o su código A-NN). None sin la Agenda o sin periodo."""
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as doc:
        _, resumen = await _al_dia(doc, semana_id)
    return resumen


async def cambiar_actividad(semana_id: int, codigo: str, campos: dict, usuario_id: int | None) -> dict:
    """Cambia lo compartido de una actividad (título, día, horas, lugar) desde otro módulo (la rendición): con evento, en la
    Agenda, que es su lugar de verdad; sin él, en la actividad. Devuelve la actividad como `actividades`. ValueError si la
    actividad no existe o la Agenda rechaza el cambio."""
    from sqlalchemy import select

    from qillqasqa.api.semanas_sr import cambiar_actividad_datos
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import ActividadSR
    from qillqasqa.servicios import semana_agenda
    from fastapi import HTTPException

    campos = {k: v for k, v in (campos or {}).items() if k in semana_agenda.COMPARTIDOS}
    async with SesionQillqasqa() as doc:
        a = (await doc.execute(select(ActividadSR).where(ActividadSR.semana_id == semana_id, ActividadSR.codigo == codigo)
                               .with_for_update())).scalar_one_or_none()
        if a is None:
            raise ValueError(f"{codigo} no existe en esa semana.")
        try:
            a.datos = await cambiar_actividad_datos(a.datos, {**a.datos, **campos}, usuario_id)
        except HTTPException as er:
            raise ValueError(str(er.detail)) from er
        await doc.commit()
    return next((x for x in await actividades(semana_id) if x["codigo"] == codigo), {"codigo": codigo})


async def responsables(semana_id: int) -> list | None:
    """Los responsables del expediente de la semana ([{nombre, rol}]); None si la semana no existe."""
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    async with SesionQillqasqa() as doc:
        s = await doc.get(SemanaSR, semana_id)
        return list((s.expediente or {}).get("responsables") or []) if s is not None else None


async def fuentes() -> list[dict]:
    """Lo que la Semana de representación aporta al MOTOR DE CONSOLIDADOS de Qillqa (2026-11-08; servicios/consolidados.py):
    las actividades y los pedidos de cada semana."""
    from qillqasqa.servicios import consolidados

    return await consolidados.fuentes_semanas()


async def consolidado(clave: str, filtros: list[dict] | None = None) -> list[dict]:
    from qillqasqa.servicios import consolidados

    return await consolidados.consolidado_semanas(clave, filtros)


# --- para el bot del chat (2026-11-10): los pedidos, las actividades por distrito, las actas y derivar un pedido ---


def _llano(texto) -> str:
    from qillqasqa.servicios.lectura_documental import normalizar

    return normalizar(str(texto or ""))


def _de_la_semana(fila: dict, semana) -> bool:
    """¿La fila es de esa semana? `semana` es su id o su código (SR-02, sin distinguir mayúsculas); vacío = cualquiera."""
    if semana is None or str(semana).strip() == "":
        return True
    texto = str(semana).strip()
    return str(fila.get("semana_id")) == texto or str(fila.get("semana") or "").upper() == texto.upper()


def estados_pedido() -> tuple[str, ...]:
    """Los estados que puede tener un pedido: ESTADOS_PEDIDO del generador del informe (registrado, derivado,
    respondido, cerrado), la misma fuente con que la web los ofrece y los exige al guardar (servicios/semanas_sr.py).
    ValueError (ErrorSemana) si el generador no está donde dice MDD_RUTA."""
    from qillqasqa.config import config
    from qillqasqa.servicios import semanas_sr

    return tuple(semanas_sr.config_generador(config.mdd_ruta).ESTADOS_PEDIDO)


def filtrar_pedidos(filas, semana=None, estado: str | None = None, distrito: str | None = None, con_oficio: bool | None = None,
                    estados: tuple[str, ...] | None = None) -> list[dict]:
    """Los pedidos (filas de `consolidados.fila_de_pedido`) de esa semana, en ese estado (uno de `estados`; si no
    llegan, los de `estados_pedido()`), recogidos en ese distrito y con o sin oficio. Pura cuando llegan `estados` o no
    se filtra por estado; un estado que no existe es un ValueError."""
    estado = str(estado or "").strip().lower()
    if estado:
        conocidos = tuple(estados) if estados is not None else estados_pedido()
        if estado not in conocidos:
            raise ValueError(f"No conozco el estado de pedido «{estado}». Los que hay: {', '.join(conocidos)}.")
    lugar = _llano(distrito)
    return [f for f in filas
            if _de_la_semana(f, semana) and (not estado or f.get("estado") == estado)
            and (not lugar or lugar in _llano(f.get("distrito")))
            and (con_oficio is None or bool(f.get("con_oficio")) == bool(con_oficio))]


def agrupar_por_distrito(filas, distrito: str | None = None, semana=None) -> dict[str, list[dict]]:
    """Las actividades (filas de `consolidados.fila_de_actividad`) agrupadas por su distrito, en orden alfabético; las
    que no lo dicen, al final, bajo «(sin distrito)». Con `distrito`, solo las de ese (sin tildes ni mayúsculas). Pura."""
    lugar = _llano(distrito)
    grupos: dict[str, list[dict]] = {}
    for f in filas:
        if not _de_la_semana(f, semana) or (lugar and lugar not in _llano(f.get("distrito"))):
            continue
        grupos.setdefault(str(f.get("distrito") or "").strip() or "(sin distrito)", []).append(f)
    return dict(sorted(grupos.items(), key=lambda par: (par[0] == "(sin distrito)", _llano(par[0]))))


async def pedidos_de(semana=None, estado: str | None = None, distrito: str | None = None, con_oficio: bool | None = None) -> list[dict]:
    """Los pedidos recogidos en las Semanas de representación (las no archivadas), filtrados como `filtrar_pedidos`: la
    fila del consolidado (semana, código, pedido, actividad, distrito, entidades, estado, prioridad, plazo, su oficio).
    `semana` es su id o su código. Solo lee."""
    from qillqasqa.servicios import consolidados

    estados = estados_pedido() if str(estado or "").strip() else None
    filtrar_pedidos([], semana, estado, distrito, con_oficio, estados)   # un estado mal escrito se rechaza antes de leer
    return filtrar_pedidos(await consolidados._filas_pedidos(), semana, estado, distrito, con_oficio, estados)


async def actividades_por_distrito(distrito: str | None = None, semana=None) -> dict[str, list[dict]]:
    """Las actividades de las Semanas de representación (las no archivadas) por distrito: {distrito: [fila del
    consolidado: semana, código, fecha, título, tipo, lugar, horas, hallazgos, pedidos…]}, como `agrupar_por_distrito`.
    Solo lee."""
    from qillqasqa.servicios import consolidados

    return agrupar_por_distrito(await consolidados._filas_actividades(), distrito, semana)


async def actas(desde: str | None = None, hasta: str | None = None, texto: str | None = None, usuario_id: int | None = None,
                limite: int = 50) -> dict:
    """Las actas de la entidad: los DOCUMENTOS de tipo «acta» de la gestión documental (la Semana no tiene actas propias
    ni un vínculo con ellas: se buscan por fechas o por texto). → lo de `documentos.v1.listar`. Solo lee."""
    from qillqasqa.servicios import documentos_contrato

    return await documentos_contrato.listar({"tipo": "acta", "desde": desde, "hasta": hasta, "texto": texto}, usuario_id, limite)


async def derivar_pedido(semana, codigo: str, usuario_id: int) -> dict:
    """Crea el oficio BORRADOR que deriva un pedido (sin número: se numera al generarlo, que no se hace por aquí) y lo
    deja enlazado: el pedido pasa a «derivado». Es el botón de la web (api/semanas_sr.py: redacta el oficio, bitácora y
    evento «sr.pedido_derivado»); un pedido unido a otro se deriva desde el principal. `semana` es su id o su código.
    → {documento_id, pedidos: [códigos], semana_id, enlace}. ValueError si no procede; PermissionError si la cuenta no
    puede. Su propia sesión y commit."""
    from fastapi import HTTPException
    from sqlalchemy import func, select

    from qillqasqa import puertos
    from qillqasqa.api.semanas_sr import derivar
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import SemanaSR

    usuario = await puertos.cuenta(usuario_id)
    if usuario is None or not usuario.activo:
        raise PermissionError("No reconozco su cuenta de Qillqa o está desactivada.")
    if usuario.rol == "invitado":
        raise PermissionError("La cuenta de invitado solo puede consultar.")
    texto, codigo = str(semana or "").strip(), str(codigo or "").strip().upper()
    if not texto or not codigo:
        raise ValueError("Diga la semana y el código del pedido (por ejemplo: SR-02 P-003).")
    async with SesionQillqasqa() as sesion:
        if texto.isdigit():
            s = await sesion.get(SemanaSR, int(texto))
        else:
            s = (await sesion.execute(select(SemanaSR).where(func.upper(SemanaSR.codigo) == texto.upper()))).scalars().first()
        if s is None:
            raise ValueError(f"No encuentro la semana «{texto}»: use su código (SR-02).")
        try:
            hecho = await derivar(s.id, codigo, usuario, sesion)
        except HTTPException as er:
            clase = PermissionError if er.status_code == 403 else ValueError
            detalle = er.detail.get("mensaje") if isinstance(er.detail, dict) else er.detail
            raise clase(str(detalle or "El pedido no se pudo derivar.")) from None
        return {**hecho, "semana_id": s.id, "semana": s.codigo, "enlace": f"/documentos/{hecho['documento_id']}"}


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
