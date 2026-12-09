"""RELACIONES GENÉRICAS en la base (2026-10-06): sincronizar las citas de un texto, buscar lo
citable, asociar el informe SR a su oficio de presentación. Es de Gestión documental (Qillqasqa Q3f, 2026-10-21); la
tabla `relaciones` es de la plataforma, que la ofrece a todos por «relaciones.v1». Las reglas puras (qué se
busca, cómo se puntúa, qué se agrega o se quita) están en servicios/referencias.py; aquí
solo se lee y se escribe la tabla `relaciones` (modelos.Relacion) y se reutilizan las
puertas de siempre (adjuntar pasa por api/adjuntos.subir: vigencia y bitácora incluidas).
"""

from __future__ import annotations

import asyncio
import io
import logging
from pathlib import Path

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from qillqasqa.servicios.personal import opcional

from qillqasqa.modelos import Documento, PedidoSR, Proyecto, ProyectoFuente, Relacion, SemanaSR
from tiqsi.puertos import Usuario
from qillqasqa.servicios import referencias as ref
from qillqasqa.servicios.busqueda import MINIMO_PARECIDO
from qillqasqa.servicios.numeracion import numero_mostrado
# Crear una relación es de la plataforma, dueña de la tabla («relaciones.v1»); se reexporta para quien la llama de aquí.
from qillqasqa.servicios import relaciones_contrato
from qillqasqa.servicios.relaciones_contrato import registrar  # noqa: F401
from qillqasqa.tipos import asunto_de, tipo_config
from qillqasqa.servicios import visibilidad as svc_vis

log = logging.getLogger("qillqa.relaciones")

# Nota con que se marca una fuente que el sistema agregó al citarla en el texto: solo esas
# se retiran solas cuando la cita desaparece (las que alguien agregó a mano, nunca).
NOTA_FUENTE_AUTO = "Citada en el texto (automática)."


# --- sincronizar las citas de un texto ----------------------------------------------------


async def sincronizar(
    sesion: AsyncSession, origen: str, contexto: str, contenido, usuario_id: int | None
) -> dict:
    """Las relaciones `fuente='editor'` de (origen, contexto) quedan IGUAL a los nodos
    `referencia` del texto: se agregan las nuevas y se quitan las que ya no están. No hace
    commit (va dentro del guardado que la llama)."""
    deseadas = ref.extraer(contenido)
    filas = (
        await sesion.execute(
            select(Relacion).where(
                Relacion.origen == origen, Relacion.contexto == contexto, Relacion.fuente == "editor"
            )
        )
    ).scalars().all()
    agregar, quitar = ref.plan([(r.destino, r.tipo) for r in filas], deseadas)
    for r in filas:
        if (r.destino, r.tipo) in quitar:
            await sesion.delete(r)
    for d in agregar:
        datos = {}
        if d.get("nota"):
            datos["cita"] = d["nota"]
        if d["tipo"] == "norma":
            n = next((x for x in ref.normas_catalogo() if x["clave"] == d["id"]), None)
            if n and n.get("url"):
                datos["url"] = n["url"]
        sesion.add(Relacion(
            origen=origen, destino=d["destino"], tipo=ref.TIPO_RELACION.get(d["tipo"], "menciona"),
            contexto=contexto, fuente="editor", automatica=True, texto=d["texto"], datos=datos,
            creado_por=usuario_id,
        ))
    if agregar or quitar:
        await sesion.flush()
    return {"agregadas": len(agregar), "quitadas": len(quitar)}


async def fuentes_del_proyecto(sesion: AsyncSession, pid: int, usuario_id: int, seccion: str) -> int:
    """Una norma o una obra citada en una parte del proyecto se vuelve FUENTE del proyecto
    (clave `norma:…`, `zotero:KEY` o, las citas antiguas, `calibre:N`), sin escribirla dos veces; la que agregó el sistema se
    retira cuando ya ninguna parte la cita. Devuelve cuántas cambió."""
    citas = (
        await sesion.execute(
            select(Relacion).where(Relacion.origen == f"pl:{pid}", Relacion.fuente == "editor",
                                   or_(Relacion.destino.like("norma:%"), Relacion.destino.like("libro:%"),
                                       Relacion.destino.like("zotero:%")))
        )
    ).scalars().all()
    queridas: dict[str, Relacion] = {}
    for r in citas:
        clave = r.destino.replace("libro:", "calibre:", 1) if r.destino.startswith("libro:") else r.destino
        queridas.setdefault(clave, r)
    fuentes = (await sesion.execute(select(ProyectoFuente).where(ProyectoFuente.proyecto_id == pid))).scalars().all()
    por_clave = {f.clave_externa: f for f in fuentes if f.clave_externa}
    cambios = 0
    for clave, r in queridas.items():
        if clave in por_clave:
            continue
        es_libro = clave.startswith(("calibre:", "zotero:"))
        referencia = (r.datos or {}).get("cita") or r.texto
        sesion.add(ProyectoFuente(
            proyecto_id=pid, tipo="estudio" if es_libro else "norma", referencia=referencia[:2000],
            url=(r.datos or {}).get("url", ""), clave_externa=clave, seccion=seccion, nota=NOTA_FUENTE_AUTO,
            creado_por=usuario_id,
        ))
        cambios += 1
    for clave, f in por_clave.items():
        if f.nota == NOTA_FUENTE_AUTO and clave not in queridas and clave.startswith(("norma:", "calibre:", "zotero:")):
            await sesion.delete(f)
            cambios += 1
    return cambios


# --- la fuente que sustenta un artículo (2026-12-02) ------------------------------------------------------------------
# `../qillqa/docs/plataforma/propuesta-taller-de-produccion.md` §9.7.C. Una fuente se pegaba a una PARTE del proyecto
# (`ProyectoFuente.seccion`) y nunca al artículo que sostiene, de modo que la matriz de trazabilidad decía qué artículo
# realiza cada objetivo pero nada decía qué libro o qué glosa lo sustenta. Se resuelve con la tabla `relaciones`, sin
# columna nueva ni migración, y con tres propiedades que ya están en el modelo: su clave única hace la operación
# idempotente, `fuente='manual'` nunca la toca la sincronización de las citas del texto (un enganche hecho a mano tiene
# que sobrevivir a cada guardado), y el Mapa de relaciones la dibuja sin una línea de código más.
TIPO_SUSTENTA = "sustenta"
#: El `contexto` de una relación de sustento: la clave de la unidad del articulado que `ley_taller.articulos` calcula
#: («7», «15-A», «II», «dcf:PRIMERA»), no un número suelto, para que una final PRIMERA y una transitoria PRIMERA no se
#: confundan.
CONTEXTO_ARTICULO = "articulo:"
LARGO_UNIDAD = 60


def destino_de_fuente(f: ProyectoFuente) -> str:
    """A qué apunta el sustento: la EVIDENCIA, no la fila. Su clave estable si la tiene (`calibre:10517`,
    `lectura:glosa:…`), y si no, la fila misma (`pf:<id>`), que es lo único estable que le queda. Así dos filas con la
    misma clave comparten el sustento, que es lo correcto: lo que sostiene el artículo es la obra, no el renglón."""
    return (f.clave_externa or "").strip() or f"pf:{f.id}"


def unidad_de_contexto(contexto: str) -> str:
    """«articulo:dcf:PRIMERA» → «dcf:PRIMERA»; '' si ese contexto no es de un sustento. Pura."""
    c = (contexto or "").strip()
    return c[len(CONTEXTO_ARTICULO):] if c.startswith(CONTEXTO_ARTICULO) else ""


def limpiar_unidad(unidad: str) -> str:
    """La clave de unidad como se guarda: sin espacios de más y acotada. '' si no dice nada. Pura."""
    return " ".join(str(unidad or "").split())[:LARGO_UNIDAD]


async def sustentos(sesion: AsyncSession, pid: int) -> dict[str, list[str]]:
    """{clave de la unidad: [destinos que la sustentan]} de un proyecto, en el orden en que se engancharon."""
    filas = (await sesion.execute(
        select(Relacion).where(Relacion.origen == f"pl:{pid}", Relacion.tipo == TIPO_SUSTENTA,
                               Relacion.contexto.like(f"{CONTEXTO_ARTICULO}%")).order_by(Relacion.id)
    )).scalars().all()
    salida: dict[str, list[str]] = {}
    for r in filas:
        unidad = unidad_de_contexto(r.contexto)
        if unidad and r.destino not in salida.setdefault(unidad, []):
            salida[unidad].append(r.destino)
    return salida


async def sustentos_por_fuente(sesion: AsyncSession, fuentes) -> dict[int, list[str]]:
    """{id de la fuente: [claves de unidad que sustenta]}, para la pantalla del proyecto. Dos filas con la misma clave
    comparten sus sustentos, como dice `destino_de_fuente`."""
    fuentes = list(fuentes or ())
    if not fuentes:
        return {}
    pid = fuentes[0].proyecto_id
    por_unidad = await sustentos(sesion, pid)
    por_destino: dict[str, list[str]] = {}
    for unidad, destinos in por_unidad.items():
        for d in destinos:
            por_destino.setdefault(d, []).append(unidad)
    return {f.id: list(por_destino.get(destino_de_fuente(f), ())) for f in fuentes}


async def sustentar(sesion: AsyncSession, pid: int, f: ProyectoFuente, unidad: str, usuario_id: int | None) -> bool:
    """Deja dicho que esta fuente sustenta esa unidad del articulado. Idempotente (la clave única de `relaciones`):
    → si era nueva. No hace commit.

    `datos` guarda lo que la pantalla y el Mapa muestran sin volver a buscar, y de qué fecha es lo que se enganchó:
    un escenario de costo no tiene versión y su modelo se recalcula, así que sin esto no habría forma de saber que la
    pieza se quedó con una cifra vieja (§9.7.B)."""
    from datetime import datetime, timezone

    unidad = limpiar_unidad(unidad)
    if not unidad:
        raise ValueError("Hay que decir qué artículo o disposición sustenta.")
    existia = await relaciones_contrato.existe_en(
        sesion, f"pl:{pid}", destino_de_fuente(f), TIPO_SUSTENTA, f"{CONTEXTO_ARTICULO}{unidad}", "manual")
    await registrar(sesion, origen=f"pl:{pid}", destino=destino_de_fuente(f), tipo=TIPO_SUSTENTA,
                    contexto=f"{CONTEXTO_ARTICULO}{unidad}", fuente="manual", texto=f.referencia or "",
                    datos={"enganchada_en": datetime.now(timezone.utc).date().isoformat()}, usuario_id=usuario_id)
    return not existia


async def quitar_sustento(sesion: AsyncSession, pid: int, f: ProyectoFuente, unidad: str) -> int:
    """Deshace ese sustento; → cuántas relaciones quitó. No hace commit."""
    unidad = limpiar_unidad(unidad)
    n = (await sesion.execute(delete(Relacion).where(
        Relacion.origen == f"pl:{pid}", Relacion.destino == destino_de_fuente(f), Relacion.tipo == TIPO_SUSTENTA,
        Relacion.contexto == f"{CONTEXTO_ARTICULO}{unidad}", Relacion.fuente == "manual"))).rowcount or 0
    return n


async def olvidar_sustentos(sesion: AsyncSession, pid: int, f: ProyectoFuente) -> int:
    """Al quitar una fuente, sus sustentos se van con ella; → cuántos. `relaciones` no tiene clave foránea hacia
    `proyecto_fuentes`, así que sin esto quedarían huérfanos y el Mapa dibujaría una evidencia que ya no está.

    Si otra fila del proyecto lleva la MISMA clave, los sustentos se quedan: apuntan a la evidencia, no a la fila."""
    destino = destino_de_fuente(f)
    if f.clave_externa:
        otra = (await sesion.execute(select(ProyectoFuente.id).where(
            ProyectoFuente.proyecto_id == pid, ProyectoFuente.clave_externa == f.clave_externa,
            ProyectoFuente.id != f.id).limit(1))).first()
        if otra is not None:
            return 0
    n = (await sesion.execute(delete(Relacion).where(
        Relacion.origen == f"pl:{pid}", Relacion.destino == destino, Relacion.tipo == TIPO_SUSTENTA))).rowcount or 0
    return n


async def depurar_textos(sesion: AsyncSession, origen: str, texto: str) -> int:
    """Relaciones insertadas en un texto plano (`fuente='texto'`, p. ej. los textos del
    informe SR): se quitan las cuyo texto ya no aparece. No hace commit."""
    filas = (await sesion.execute(select(Relacion).where(Relacion.origen == origen, Relacion.fuente == "texto"))).scalars().all()
    vivas = ref.presentes_en_texto([(r.destino, r.texto) for r in filas], texto)
    quitadas = 0
    for r in filas:
        if r.destino not in vivas:
            await sesion.delete(r)
            quitadas += 1
    return quitadas


def texto_de_valores(valor) -> str:
    """Todo el texto de un dict/list de textos (los del informe SR), en una cadena."""
    if isinstance(valor, str):
        return valor
    if isinstance(valor, dict):
        return " ".join(texto_de_valores(v) for v in valor.values())
    if isinstance(valor, list):
        return " ".join(texto_de_valores(v) for v in valor)
    return ""


async def de_origen(sesion: AsyncSession, origen: str) -> list[dict]:
    """Las relaciones de `origen`. `texto` es lo que se escribió al citar (historia del texto);
    `etiqueta`, el nombre VIGENTE del otro extremo (por «etiquetas.v1» de la plataforma; vacío si no se resuelve)."""
    filas = [{"id": r.id, "origen": r.origen, "destino": r.destino, "tipo": r.tipo, "contexto": r.contexto,
              "fuente": r.fuente, "texto": r.texto, "datos": r.datos or {}} for r in (await sesion.execute(
                  select(Relacion).where(or_(Relacion.origen == origen, Relacion.destino == origen)))).scalars().all()]
    # Los vínculos de las tareas y los eventos son de Tareas y Agenda (fase 10.2b): llegan por «vinculos.v1».
    vinculos = opcional("vinculos.v1")
    if vinculos is not None:
        filas += await vinculos.de_nodo(origen)
    otros = {f["destino"] if f["origen"] == origen else f["origen"] for f in filas}
    etiquetas = opcional("etiquetas.v1")
    vigentes = await etiquetas.de(otros) if etiquetas is not None and otros else {}
    return [{**f, "etiqueta": vigentes.get(f["destino"] if f["origen"] == origen else f["origen"], "")} for f in filas]


# --- buscar lo citable --------------------------------------------------------------------


def _sin_tildes(col):
    return func.translate(func.lower(col), "áéíóúüñ", "aeiouun")


async def _obras_zotero(q: str, limite: int) -> list[dict]:
    """Obras de Zotero (autoridad de referencias y citas; Calibre es solo el archivo)."""
    from qillqasqa import puertos   # Zotero, por «biblioteca.v1» (Qillqasqa Q4c)
    try:
        return await asyncio.wait_for(asyncio.to_thread(puertos.buscar_obras, q, limite), timeout=6)
    except Exception as e:  # Zotero cerrado y sin copia, lento: el resto de la búsqueda sigue
        log.info("Zotero no disponible para referencias: %s", e)
        return []


async def buscar(sesion: AsyncSession, q: str, contexto: str = "", ver_ocultos: bool = False, por_grupo: int = 6,
                 usuario=None) -> list[dict]:
    """Lo citable que coincide con `q`, en grupos (normas, documentos, proyectos…). Cada
    resultado: {tipo, id, texto (lo que se inserta), etiqueta, detalle, grupo, puntaje,
    nota (referencia de Zotero que va en nota al pie), url, modo, tambien}. `contexto`
    ('documento', 'parte', 'informe') solo cambia el orden de los grupos.

    Edison, 2026-12-09: «no encuentra lo que se está buscando; el usuario busca solo con
    palabras clave, porque no se acuerda de muchos datos: busca con siglas, asunto, número
    o nombre incompletos». Desde entonces cada término vale por sus FORMAS equivalentes
    —su sigla, su nombre entero, su sinónimo, su raíz (`servicios/busqueda.py`)—, así que
    «MINEDU» halla al Ministerio de Educación; y lo buscado se exige en TRES intentos, el
    primero que deje algo: `exacta` (todos los términos), `aproximada` (los que cada uno
    cumpla, el que más arriba) y `parecida` (algo que se le PAREZCA: «Manrrique» por
    «Manrique»). Cada resultado dice en `modo` cuál de los tres lo halló y en `tambien` con
    qué otras formas se buscó, para que la lista lo cuente en una línea."""
    preferidos, palabras = ref.interpretar(q)
    # Las palabras del disparador («ley», «oficio») ayudan a ordenar, no a filtrar: un
    # documento se llama «Oficio N° 0095…» y la norma «Ley N° 27795, Ley de…».
    resultados: list[dict] = []

    def poner(tipo: str, ident, texto: str, etiqueta: str, detalle: str, medida: tuple[int, int], **extra) -> None:
        """Un candidato con lo que vale y cuántos términos cumple. El que no cumple ninguno se guarda igual, sin
        bonificaciones: es la cantera del tercer intento y se descarta en cuanto otro cumpla algo."""
        puntos, cumplidos = medida
        if cumplidos or not grupos:
            puntos += 25 if tipo in preferidos else 0
            # Coinciden también las palabras del disparador («Informe SR-02» → la semana cuyo
            # texto dice «Informe … SR-02»): es lo que se quiso decir.
            if filtrar != palabras and ref.puntuar(con_disparador, f"{texto} {etiqueta} {detalle}") > 0:
                puntos += 12
        resultados.append({"tipo": tipo, "id": str(ident), "texto": texto, "etiqueta": etiqueta, "detalle": detalle,
                           "grupo": ref.GRUPO[tipo], "puntaje": puntos, "cumplidos": cumplidos, **extra})

    filtrar = [p for p in palabras if p not in ("ley", "decreto", "supremo", "oficio", "informe", "pl", "proyecto", "pedido", "semana", "sr", "isr", "d", "s",
                                          "obra", "cita", "articulo", "zotero", "libro")]
    filtrar = filtrar or palabras
    # Lo que exige cada término, con todas las formas en que puede estar escrito (2026-12-09).
    grupos = ref.grupos_de_busqueda(filtrar)
    con_disparador = ref.grupos_de_busqueda(palabras)
    exige = len(grupos)
    solo = set(preferidos) if preferidos and filtrar != palabras else set()

    def mide(principal: str, secundario: str = "") -> tuple[int, int]:
        return ref.medir(grupos, principal, secundario)

    def quiere(tipo: str) -> bool:
        return not solo or tipo in solo

    # Normas: catálogo + fuentes de tipo norma de los proyectos.
    if quiere("norma"):
        normas = {n["clave"]: n for n in ref.normas_catalogo()}
        for f in (await sesion.execute(select(ProyectoFuente).where(ProyectoFuente.tipo == "norma"))).scalars().all():
            n = ref.norma_de_fuente(f.referencia, f.url)
            if n and n["clave"] not in normas:
                normas[n["clave"]] = n
        for n in normas.values():
            texto = ref.texto_norma(n)
            poner("norma", n["clave"], texto, texto, n.get("fuente", ""),
                  mide(f"{n['tipo']} {n['numero']} {n['titulo']}", n.get("fuente", "")), url=n.get("url", ""))

    # Documentos (numerados o borradores), sin los ocultos salvo para el administrador.
    if quiere("documento"):
        docs = (await sesion.execute(select(Documento).order_by(Documento.id.desc()).limit(3000))).scalars().all()
        for d in docs:
            if d.oculto and not ver_ocultos:
                continue
            # Un borrador privado solo lo encuentra su autor (2026-10-29, servicios/visibilidad.py).
            if svc_vis.es_privado(d) and not svc_vis.es_suyo(d, usuario):
                continue
            numero = numero_mostrado(d) if d.numero is not None or d.origen != "qillqa" else f"{tipo_config(d.tipo)['nombre']} (borrador)"
            asunto = asunto_de(d.tipo, d.campos) or ""
            medida = mide(numero, asunto)
            if d.numero is None and d.origen == "qillqa":
                medida = (medida[0] // 2, medida[1])  # un borrador sin número rara vez se cita
            poner("documento", d.id, numero, numero, asunto[:160], medida, estado=d.estado, doc_tipo=d.tipo)

    # Documentos RECIBIDOS (bandeja de entrada, 2026-10-06): se ofrecen junto con los
    # documentos («Oficio 456» busca en los dos). Citarlos en la Referencia de un oficio lo
    # vincula como su respuesta al guardar (servicios/entradas.conciliar_documento).
    # Lo recibido es de la Mesa de Partes: por «recibidos.v1» (Punku P2); sin ella, no se ofrece.
    recibidos = opcional("recibidos.v1") if quiere("documento") or quiere("entrada") else None
    if recibidos is not None:
        for e in await recibidos.citables(2000):
            cita = e["cita"]
            detalle = " · ".join(x for x in (e["remitente"], (e["asunto"] or "")[:120]) if x)
            poner("entrada", e["id"], cita, cita, detalle,
                  mide(f"{cita} {e['std_numero']}", f"{e['remitente']} {e['asunto']}"), estado=e["estado"])

    if quiere("proyecto"):
        for p in (await sesion.execute(select(Proyecto).where(Proyecto.eliminado_en.is_(None)))).scalars().all():
            # En el texto, el código (el título es largo y va en el detalle de la lista).
            texto = f"Proyecto de Ley {p.codigo}" if p.codigo else p.titulo
            poner("proyecto", p.id, texto, p.codigo or "Proyecto", p.titulo[:160], mide(f"{p.codigo} {p.titulo}"))

    if quiere("semana") or quiere("pedido"):
        semanas = {s.id: s for s in (await sesion.execute(select(SemanaSR))).scalars().all()}
        for s in semanas.values():
            exp = s.expediente or {}
            periodo = exp.get("periodo") or {}
            cuando = ref.periodo_texto(str(periodo.get("inicio") or ""), str(periodo.get("fin") or ""))
            tema = str(exp.get("tema") or s.carpeta.split("_", 2)[-1].replace("-", " "))
            texto = f"Informe de la Semana de Representación {s.codigo}" + (f" ({cuando})" if cuando else "")
            if quiere("semana"):
                poner("semana", s.id, texto, f"{s.codigo} · {cuando}".strip(" ·"), tema[:160],
                      mide(f"{s.codigo} ISR {s.numero} semana de representacion {cuando}", tema))
        if quiere("pedido"):
            for pe in (await sesion.execute(select(PedidoSR))).scalars().all():
                s = semanas.get(pe.semana_id)
                pedido = str((pe.datos or {}).get("pedido") or "")
                codigo_sr = s.codigo if s else ""
                poner("pedido", pe.id, f"pedido {pe.codigo} de la {codigo_sr}".strip(), f"{pe.codigo} · {codigo_sr}",
                      pedido[:160], mide(f"{pe.codigo} {codigo_sr}", pedido))

    # Directorio: lo filtra en SQL el anfitrión, por una palabra y sin tildes; aquí se puntúa. Se le pregunta por el
    # término más largo y por sus formas equivalentes (2026-12-09), para que «MINEDU» traiga al Ministerio de
    # Educación aunque esté registrado con su nombre entero.
    puestos: set[tuple[str, int]] = set()

    async def directorio(claves: list[str]) -> None:
        from types import SimpleNamespace

        from qillqasqa import puertos

        # El directorio es de la plataforma: por «directorio.v1» (Qillqasqa Q4c), con el mismo filtro.
        insts: dict[int, object] = {}
        personas: dict[int, object] = {}
        for clave in claves:
            hallado = await puertos.buscar(clave, 200)
            for i in hallado["instituciones"]:
                insts.setdefault(i["id"], SimpleNamespace(**i))
            for p in hallado["personas"]:
                personas.setdefault(p["id"], SimpleNamespace(**p))
        for i in insts.values():
            if ("institucion", i.id) in puestos:
                continue
            puestos.add(("institucion", i.id))
            poner("institucion", i.id, i.nombre, i.siglas or i.nombre, i.nombre if i.siglas else (i.tipo or ""),
                  mide(f"{i.siglas or ''} {i.nombre}"))
        faltan = {p.institucion_id for p in personas.values() if p.institucion_id and p.institucion_id not in insts}
        if faltan:
            insts.update(await puertos.instituciones_por_id(faltan))
        for p in personas.values():
            if ("persona", p.id) in puestos:
                continue
            puestos.add(("persona", p.id))
            inst = insts.get(p.institucion_id) if p.institucion_id else None
            # El cargo en la institución o, sin él, el de la organización con su sigla (Qillqa, 2026-10-27: dos cargos).
            org_cargo = getattr(p, "organizacion_cargo", "") or ""
            org = getattr(p, "organizacion_siglas", "") or getattr(p, "organizacion", "") or ""
            if p.cargo or not org_cargo:
                detalle = ", ".join(x for x in (p.cargo, inst.siglas or inst.nombre if inst else "") if x)
            else:
                detalle = ", ".join(x for x in (org_cargo, org) if x)
            poner("persona", p.id, p.nombre, p.nombre, detalle, mide(p.nombre, detalle))

    mas_largo = max(grupos, key=lambda g: len(g[0])) if grupos else None
    if mas_largo and not solo:
        await directorio([f for f in ref.formas_de(mas_largo) if len(f) >= 3][:3])

    # Obras de Zotero: se inserta SU cita en el texto («(Cotler, 1978)») y su referencia va en
    # nota al pie, ambas formateadas por Zotero (servicios/zotero.py). Calibre ya no da citas.
    if (not solo or "zotero" in solo) and len(" ".join(filtrar)) >= 3:
        for b in await _obras_zotero(" ".join(filtrar), por_grupo):
            autores = "; ".join(b.get("autores") or [])
            detalle = " · ".join(x for x in (autores, str(b.get("anio") or ""), b.get("citekey") and f"@{b['citekey']}") if x)
            puntos, cumplidos = mide(b.get("titulo", ""), autores)
            # Lo que Zotero halló ya coincide con lo buscado aunque su título no repita las palabras (busca también en
            # el resumen y en las etiquetas): cuenta como cumplido, o caería al montón del parecido.
            poner("zotero", b.get("zotero_key"), b.get("cita_corta") or b.get("titulo", ""), b.get("titulo", ""),
                  detalle, (puntos + 5, cumplidos or exige),
                  nota=b.get("cita", ""), citekey=b.get("citekey", ""), calibre_id=b.get("calibre_id"),
                  formateado_por=b.get("formateado_por", ""))

    # Cuál de los tres intentos manda: el primero que deje algo (2026-12-09).
    modo, elegidos = ref.elegir_modo(resultados, exige)
    if modo == "parecida":
        # Para parecerse hay que estar en la lista: al directorio se le piden los que EMPIEZAN como lo buscado
        # («manr…»), porque su filtro es literal y «Manrrique» no trae a nadie.
        if mas_largo and not solo:
            await directorio([f[:4] for f in ref.formas_de(mas_largo) if len(f) >= MINIMO_PARECIDO][:2])
        elegidos = ref.por_parecido(resultados, grupos)

    elegidos = ref.ordenar_resultados(elegidos, preferidos, contexto, por_grupo)
    # Con qué otras formas se buscó cada término («MINEDU» → «ministerio de educacion»): las que no escribió la
    # persona y le dicen algo, no la raíz, que es un cabo de la suya («puelles» → «puell»). Van en cada resultado, que
    # es lo único que este endpoint devuelve desde siempre.
    tambien = ref.formas_que_decir(grupos)
    for r in elegidos:
        r.pop("cumplidos", None)
        r["modo"] = modo
        if tambien:
            r["tambien"] = tambien
    return elegidos


# --- el informe SR de un oficio de presentación -------------------------------------------


async def semanas_resumen(sesion: AsyncSession) -> list[dict]:
    salida = []
    for s in (await sesion.execute(select(SemanaSR).order_by(SemanaSR.numero.desc()))).scalars().all():
        exp = s.expediente or {}
        periodo = exp.get("periodo") or {}
        salida.append({
            "id": s.id, "numero": s.numero, "codigo": s.codigo, "carpeta": s.carpeta, "estado": s.estado,
            "tema": str(exp.get("tema") or s.carpeta.split("_", 2)[-1].replace("-", " ")),
            "inicio": str(periodo.get("inicio") or ""), "fin": str(periodo.get("fin") or ""),
            "documento_id": s.documento_id,
        })
    return salida


def pdf_del_informe(semana: SemanaSR, isr: Documento | None) -> Path | None:
    """El PDF del informe de la semana: el del ISR registrado en la gestión documental; si
    aún no se registró, el aprobado más reciente de `salida/` (dos columnas)."""
    from qillqasqa.config import raiz_informes_sr
    from qillqasqa.servicios import informes_sr
    from qillqasqa.servicios import pdf as svc_pdf

    if isr is not None:
        ruta = svc_pdf.principal(isr)
        if ruta is not None and ruta.is_file():
            return ruta
    carpeta = raiz_informes_sr() / semana.carpeta
    ficha = informes_sr.semana(carpeta) or {}
    for p in ficha.get("pdfs") or []:
        ruta = carpeta / "salida" / p["nombre"]
        if p.get("estado") == "aprobado" and ruta.is_file():
            return ruta
    return None


async def ya_presentado(sesion: AsyncSession, doc_id: int) -> list[Relacion]:
    return list((await sesion.execute(
        select(Relacion).where(Relacion.origen == f"doc:{doc_id}", Relacion.tipo == "presenta_informe")
    )).scalars().all())


async def candidatos_de_documento(sesion: AsyncSession, doc: Documento, vivos: dict | None = None) -> dict:
    """¿Este documento presenta un informe SR? Y si sí, cuáles podrían ser, con su PDF.
    {aplica, confiable, asociados:[…], candidatos:[{semana_id, codigo, periodo, tema,
    puntaje, motivos, tiene_pdf, isr}]}"""
    asociados = await ya_presentado(sesion, doc.id)
    # `vivos`: lo que el editor tiene en pantalla sin guardar (asunto, referencia, sumilla),
    # para proponer el informe mientras se escribe y no recién al guardar.
    campos = {**(doc.campos or {}), **{k: v for k, v in (vivos or {}).items() if v is not None}}
    cuerpo = ref.texto_plano(doc.cuerpo or {})
    aplica = doc.tipo in ("oficio", "oficio_multiple", "memorando", "carta") and ref.parece_presentacion_informe(campos, cuerpo)
    semanas = await semanas_resumen(sesion)
    por_id = {s["id"]: s for s in semanas}
    lista = ref.candidatos_informe(campos, cuerpo, semanas) if aplica else []
    salida = []
    isr_ids = {s["documento_id"] for s in semanas if s["documento_id"]}
    isrs = {d.id: d for d in (await sesion.execute(select(Documento).where(Documento.id.in_(isr_ids)))).scalars()} if isr_ids else {}
    for c in lista[:6]:
        s = por_id[c.id]
        semana = await sesion.get(SemanaSR, c.id)
        isr = isrs.get(s["documento_id"]) if s["documento_id"] else None
        salida.append({
            "semana_id": s["id"], "codigo": s["codigo"], "tema": s["tema"],
            "periodo": ref.periodo_texto(s["inicio"], s["fin"]), "puntaje": c.puntaje, "motivos": c.motivos,
            "tiene_pdf": pdf_del_informe(semana, isr) is not None,
            "isr": numero_mostrado(isr) if isr is not None and isr.numero is not None else None,
        })
    return {
        "aplica": aplica,
        "confiable": ref.es_confiable(lista),
        "asociados": [{"semana_id": int(r.destino.split(":")[1]), "adjunto_id": (r.datos or {}).get("adjunto_id"),
                       "texto": r.texto} for r in asociados if r.destino.startswith("sr:")],
        "candidatos": salida,
    }


class _Subida:
    """Lo mínimo de un UploadFile para reutilizar `api/adjuntos.subir` con un archivo que ya
    está en disco (el PDF del informe)."""

    def __init__(self, ruta: Path, nombre: str):
        self._datos = ruta.read_bytes()
        self.filename = nombre
        self.size = len(self._datos)
        self.content_type = "application/pdf"
        self.file = io.BytesIO(self._datos)

    async def read(self, *_):
        return self._datos


async def adjuntar_informe(
    sesion: AsyncSession, doc: Documento, semana_id: int, usuario: Usuario, confirmar: bool | None
) -> dict:
    """Asocia el informe de la semana al oficio: relación `presenta_informe` (con la semana
    y con el ISR registrado) y el PDF del informe como ADJUNTO, por la puerta de siempre
    (`api/adjuntos.subir`: bitácora, vigencia de la firma, línea «Adj.»). Si ya estaba
    asociado, no repite nada."""
    from fastapi import HTTPException

    from qillqasqa.api.adjuntos import subir

    semana = await sesion.get(SemanaSR, semana_id)
    if semana is None:
        raise HTTPException(404, "La semana no existe.")
    previas = [r for r in await ya_presentado(sesion, doc.id) if r.destino == f"sr:{semana_id}"]
    if previas:
        return {"ok": True, "ya_estaba": True, "adjunto_id": (previas[0].datos or {}).get("adjunto_id")}
    isr = await sesion.get(Documento, semana.documento_id) if semana.documento_id else None
    exp = semana.expediente or {}
    periodo = exp.get("periodo") or {}
    cuando = ref.periodo_texto(str(periodo.get("inicio") or ""), str(periodo.get("fin") or ""))
    etiqueta = (f"Informe de Semana de Representación N° {semana.numero:02d}" + (f" ({cuando})" if cuando else ""))[:160]
    relacion = await registrar(
        sesion, origen=f"doc:{doc.id}", destino=f"sr:{semana.id}", tipo="presenta_informe", fuente="auto",
        texto=etiqueta, usuario_id=usuario.id,
    )
    if isr is not None:
        await registrar(sesion, origen=f"doc:{doc.id}", destino=f"doc:{isr.id}", tipo="presenta_informe",
                        fuente="auto", texto=etiqueta, usuario_id=usuario.id)
    ruta = pdf_del_informe(semana, isr)
    adjunto = None
    if ruta is not None:
        adjunto = await subir(
            doc.id, _Subida(ruta, ruta.name), categoria="", etiqueta=etiqueta,
            confirmar_anulacion=None if confirmar is None else ("true" if confirmar else "false"),
            usuario=usuario, sesion=sesion,
        )
        relacion.datos = {**(relacion.datos or {}), "adjunto_id": adjunto.get("id")}
    await sesion.commit()
    return {"ok": True, "ya_estaba": False, "adjunto_id": adjunto.get("id") if adjunto else None,
            "sin_pdf": ruta is None, "etiqueta": etiqueta, **({k: v for k, v in adjunto.items() if k in ("firmado_invalidado", "anulacion")} if adjunto else {})}


async def quitar_informe(sesion: AsyncSession, doc_id: int, semana_id: int) -> int:
    """Deshace la asociación automática (la relación con la semana y con su ISR; el adjunto
    lo quita su propia puerta, DELETE de adjuntos, que aplica la vigencia)."""
    semana = await sesion.get(SemanaSR, semana_id)
    destinos = [f"sr:{semana_id}"] + ([f"doc:{semana.documento_id}"] if semana is not None and semana.documento_id else [])
    r = await sesion.execute(
        delete(Relacion).where(Relacion.origen == f"doc:{doc_id}", Relacion.tipo == "presenta_informe",
                               Relacion.fuente == "auto", Relacion.destino.in_(destinos))
    )
    return r.rowcount or 0
