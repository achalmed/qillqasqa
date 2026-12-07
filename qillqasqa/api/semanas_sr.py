"""SEMANA DE REPRESENTACIÓN como lugar de trabajo (2026-10-02).

Edison: «que el usuario pueda realizar todo el trabajo de la Semana de Representación
desde el sistema: registrar actividades, pedidos, participantes, entidades, evidencias
[…] y generar el informe directamente desde esos datos». Antes el módulo solo leía los
PDF de `salida/` (api/informes_sr.py, que sigue sirviendo los PDF) y el informe se
hacía editando YAML a mano; el ISR figuraba en «Nuevo documento» de la gestión
documental aunque nunca pudo redactarse allí (es un tipo externo).

Reparto (nada se duplica):
  - registro de la semana → aquí (tablas semanas_sr, actividades_sr, pedidos_sr, fotos_sr);
  - informe → el generador del marco, sin cambios (servicios/generador_sr.py), con los
    YAML que este módulo exporta al expediente (servicios/semanas_sr.py);
  - número, firma, cargo y STD del ISR → la gestión documental (tipo `informe_sr`), al
    que la semana lo incorpora con `servicios/incorporacion.py`;
  - derivar un pedido → un oficio borrador de la gestión documental, enlazado al pedido.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import subprocess
import uuid
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi.web import enviar_archivo
from qillqasqa.config import config, raiz_informes_sr
from qillqasqa.db import SesionQillqasqa, obtener_sesion_qillqasqa
from qillqasqa.modelos import ActividadSR, Documento, FotoSR, PedidoSR, SemanaSR
from tiqsi.puertos import Usuario, solo_administrador, usuario_actual
from qillqasqa.servicios import bitacora, generador_sr, informes_sr
from qillqasqa import eventos as qillqasqa_eventos
from qillqasqa.servicios import comentarios as svc_com
from qillqasqa.servicios import incorporacion, pedidos_md
from qillqasqa.servicios import semanas_sr as sr
from qillqasqa.servicios import semana_agenda
from qillqasqa.servicios.carpetas import carpeta as carpeta_documento
from qillqasqa.tipos import TIPOS
from qillqasqa.servicios import visibilidad as svc_vis
from tiqsi.modulo import Perezosa, hay

# La Mediateca por el contrato (fase 10.2b): «medios.v2» (2026-10-21, sin sus modelos: pide operaciones y la Mediateca
# abre su sesión), pedida al anfitrión al usarla; nada se importa de ella.
fototeca = Perezosa("medios.v2")

router = APIRouter(prefix="/api/semanas", tags=["semana de representación"])
# Rutas fijas que deben resolverse ANTES que `POST /{semana_id}/{lista}` (main.py las incluye primero).
router_pegar = APIRouter(prefix="/api/semanas", tags=["semana de representación"])
log = logging.getLogger("qillqa.semanas")

MODELOS = {"actividades": ActividadSR, "pedidos": PedidoSR, "fotos": FotoSR}
# Quién aprueba el informe (lo firma el diputado; el administrador lo opera).
APRUEBAN = ("administrador", "diputado")
EXTENSIONES_FOTO = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
MAX_FOTO = 40 * 1024 * 1024
MINIATURA = "miniaturas"

# Generación en curso o terminada, por semana (en memoria: la API es un solo proceso).
TRABAJOS: dict[int, dict] = {}


# --- Lectura y escritura de una semana ---------------------------------------------------


async def _semana(sesion: AsyncSession, semana_id: int, bloquear: bool = False) -> SemanaSR:
    consulta = select(SemanaSR).where(SemanaSR.id == semana_id)
    if bloquear:
        consulta = consulta.with_for_update()
    semana = (await sesion.execute(consulta)).scalar_one_or_none()
    if semana is None:
        raise HTTPException(404, "Semana no encontrada.")
    return semana


async def _filas(sesion: AsyncSession, semana_id: int, lista: str) -> list:
    modelo = MODELOS[lista]
    return list(
        (await sesion.execute(
            select(modelo).where(modelo.semana_id == semana_id).order_by(modelo.orden, modelo.id)
        )).scalars()
    )


def _codigo_doc(doc: Documento | None) -> str | None:
    """El código con que los YAML citan un documento: OF-0073-2026-2027, ISR-02-2026-2027
    (con las cifras de su serie: el ISR lleva dos)."""
    if doc is None or doc.numero is None:
        return None
    cifras = int((TIPOS.get(doc.tipo) or {}).get("numero_digitos") or 4)
    return f"{doc.serie}-{doc.numero:0{cifras}d}-{doc.periodo}"


async def _documentos(sesion: AsyncSession, ids: set[int]) -> dict[int, Documento]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    filas = (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars()
    return {d.id: d for d in filas}


def _ficha_doc(doc: Documento | None) -> dict | None:
    if doc is None:
        return None
    return {"id": doc.id, "codigo": _codigo_doc(doc), "estado": doc.estado, "serie": doc.serie,
            "numero": doc.numero}


async def estructura(sesion: AsyncSession, semana: SemanaSR) -> dict:
    """La semana como la entiende servicios/semanas_sr.py (para exportarla). El expediente
    se completa con lo que el sistema SABE: estado, resumen de pedidos contado, oficios
    de salida por su número real y el ISR registrado."""
    filas = {lista: await _filas(sesion, semana.id, lista) for lista in MODELOS}
    docs = await _documentos(
        sesion, {p.documento_id for p in filas["pedidos"]} | {semana.documento_id or 0}
    )
    pedidos = []
    for p in filas["pedidos"]:
        datos = dict(p.datos)
        codigo = _codigo_doc(docs.get(p.documento_id))
        if codigo:
            datos["documento_salida"] = codigo
        pedidos.append(datos)
    expediente = dict(semana.expediente or {})
    expediente.update({"id": semana.codigo, "estado": semana.estado,
                       "pedidos": sr.resumen_pedidos(pedidos)})
    isr = docs.get(semana.documento_id)
    if isr is not None:
        entrega = dict(expediente.get("entrega") or {})
        entrega.pop("numero_sgdp", None)   # su nombre hasta el 2026-10-22 (un expediente importado antes puede traerlo)
        entrega["numero_qillqa"] = _codigo_doc(isr)
        expediente["entrega"] = entrega
    informe = dict(semana.informe or {})
    # Créditos al día (2026-10-10, Edison: «si cambio el cargo en Administración debe cambiar en
    # la semana; todo conectado»): a cada persona del equipo que tiene cuenta se le pone su
    # cargo vigente; lo escrito a mano para quien no tiene cuenta se respeta.
    informe["equipo"] = await equipo_vigente(sesion, informe.get("equipo") or [])
    if not informe.get("foto_portada"):
        # Sin portada elegida, la primera foto horizontal marcada para el informe (antes salía
        # la franja gris con el texto de reserva aunque hubiera fotos).
        marcadas = [f.datos for f in filas["fotos"] if f.datos.get("estado") == "publica" and f.datos.get("seleccion")]
        # (si todas son verticales, la primera: el generador la recorta a 3:2)
        elegida = next((f for f in marcadas if f.get("orientacion") != "vertical"), marcadas[0] if marcadas else None)
        if elegida:
            informe["foto_portada"] = elegida.get("id")
    return {
        "carpeta": semana.carpeta,
        "expediente": expediente,
        "informe": informe,
        "resto": dict(semana.resto or {}),
        # Lo compartido con la Agenda, vigente; lo excluido no va al informe (2026-11-09, servicios/semana_agenda.py).
        "actividades": [semana_agenda.para_informe(d) for d in await semana_agenda.vigentes(filas["actividades"])],
        "pedidos": pedidos,
        "fotos": [dict(f.datos) for f in filas["fotos"]],
    }


async def _guardar_estructura(sesion: AsyncSession, semana: SemanaSR, e: dict) -> None:
    """Escribe en las tablas una estructura leída de disco (importar, crear)."""
    semana.expediente = e["expediente"]
    semana.informe = e["informe"]
    semana.resto = e["resto"]
    for lista, modelo in MODELOS.items():
        for orden, datos in enumerate(e[lista], start=1):
            sesion.add(modelo(semana_id=semana.id, codigo=str(datos.get("id") or ""),
                              orden=orden, datos=datos))


def _plantilla_informe() -> dict:
    # La de la entidad manda; sin ella, la neutra del generador (la misma que copia `main.py --nuevo`).
    ruta = raiz_informes_sr() / sr.PLANTILLA / sr.DATOS / sr.INFORME
    if not ruta.is_file():
        ruta = Path(config.mdd_ruta) / sr.PLANTILLA_NEUTRA / sr.DATOS / sr.INFORME
    try:
        return sr.a_json(sr._leer_yaml(ruta))
    except sr.ErrorSemana:
        return {}


def _carpeta_semana(semana: SemanaSR) -> Path:
    return raiz_informes_sr() / semana.carpeta


# --- Lista, vocabularios, alta e importación ----------------------------------------------


@router.get("/vocabularios")
async def vocabularios(_: Usuario = Depends(usuario_actual)) -> dict:
    try:
        return sr.vocabularios(config.mdd_ruta)
    except sr.ErrorSemana as error:
        raise HTTPException(503, str(error))


@router.get("/portadas/{estilo}/miniatura")
async def miniatura_portada(estilo: str, peticion: Request, _: Usuario = Depends(usuario_actual)) -> Response:
    """La miniatura de una portada elegible (generadores/informe-sr/portadas/<estilo>.png, la escribe
    miniaturas_portada.py): para VER cada estilo antes de elegirlo en la pestaña «Informe»."""
    ruta = Path(config.mdd_ruta) / "generadores" / "informe-sr" / "portadas" / f"{estilo}.png"
    if not re.fullmatch(r"[a-z][a-z0-9-]*", estilo) or not ruta.is_file():
        raise HTTPException(404, "Esa portada no tiene miniatura.")
    return enviar_archivo(ruta, f"portada-{estilo}.png", media_type="image/png", peticion=peticion)


@router.get("")
async def listar(
    _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)
) -> dict:
    """Las semanas registradas en el sistema (con su PDF vigente, leído de `salida/`) y las
    carpetas del expediente que aún no se importaron. Lo de cada semana sale de la base, no de su
    `expediente.yaml`, que solo se reescribe al generar (auditoría SR-08, 2026-11-14): provincias y
    distritos del ámbito, y los pedidos contados por su estado (`pedidos_estado`)."""
    raiz = raiz_informes_sr()
    semanas = list((await sesion.execute(select(SemanaSR).order_by(SemanaSR.carpeta.desc()))).scalars())
    conteo = dict((await sesion.execute(
        select(PedidoSR.semana_id, func.count()).group_by(PedidoSR.semana_id))).all())
    por_estado: dict[int, dict[str, int]] = {}
    # Agrupado por la etiqueta: con la expresión repetida, el SELECT y el GROUP BY llevarían parámetros distintos.
    estado_pedido = PedidoSR.datos["estado"].astext.label("estado")
    for semana_id, estado, n in (await sesion.execute(
            select(PedidoSR.semana_id, estado_pedido, func.count()).group_by(PedidoSR.semana_id, estado_pedido))).all():
        por_estado.setdefault(semana_id, {})[estado or ""] = n
    actividades = dict((await sesion.execute(
        select(ActividadSR.semana_id, func.count()).group_by(ActividadSR.semana_id))).all())
    registradas = {s.carpeta for s in semanas}
    salida = []
    for s in semanas:
        ficha = informes_sr.semana(raiz / s.carpeta) or {}
        exp = s.expediente or {}
        periodo = exp.get("periodo") or {}
        salida.append({
            "id": s.id, "codigo": s.codigo, "carpeta": s.carpeta, "estado": s.estado,
            "informe": f"ISR-{s.numero:02d}", "tema": exp.get("tema") or s.carpeta.split("_", 2)[-1],
            "inicio": periodo.get("inicio") or "", "fin": periodo.get("fin") or "",
            "provincias": list((exp.get("ambito") or {}).get("provincias") or []),
            "distritos": list((exp.get("ambito") or {}).get("distritos") or []),
            "actividades": actividades.get(s.id, 0), "pedidos": conteo.get(s.id, 0),
            "pedidos_estado": sr.etapas_pedidos(por_estado.get(s.id, {})),
            "version": str((s.informe or {}).get("version") or ""),
            "estado_informe": str((s.informe or {}).get("estado") or ""),
            "documento_id": s.documento_id,
            "pdfs": ficha.get("pdfs") or [],
            "borrador": ficha.get("borrador") or [],
        })
    sin_importar = [f["carpeta"] for f in informes_sr.listar(raiz) if f["carpeta"] not in registradas]
    return {"semanas": salida, "sin_importar": sin_importar}


class NuevaSemana(BaseModel):
    tema: str = Field(min_length=3, max_length=200)
    slug: str = Field(min_length=2, max_length=60)
    inicio: date
    fin: date
    provincias: list[str] = Field(default_factory=list)


@router.post("")
async def crear(
    datos: NuevaSemana,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Una semana nueva: el generador copia `_plantilla/` (como `generar.sh --nuevo`) y la
    semana entra al sistema SIN las filas de ejemplo; la prosa de la plantilla queda como
    guía de lo que hay que escribir."""
    if datos.fin < datos.inicio:
        raise HTTPException(422, "La fecha de fin es anterior a la de inicio.")
    numero = ((await sesion.execute(select(func.max(SemanaSR.numero)))).scalar() or 0) + 1
    raiz = raiz_informes_sr()
    registradas = set((await sesion.execute(select(SemanaSR.carpeta))).scalars())
    try:
        carpeta = sr.carpeta_de(datos.inicio.year, datos.inicio.month, numero, datos.slug)
        # Las carpetas en disco que aún no se importaron también cuentan, salvo la que quedó
        # de un intento fallido de ESTA misma semana (mismo nombre), que se reutiliza.
        en_disco = {c.name for c in raiz.glob("*_SR-*") if c.name not in registradas}
        while carpeta not in en_disco and any(f"_SR-{numero:02d}_" in c for c in en_disco):
            numero += 1
            carpeta = sr.carpeta_de(datos.inicio.year, datos.inicio.month, numero, datos.slug)
    except sr.ErrorSemana as error:
        raise HTTPException(422, str(error))
    try:
        # Una carpeta que quedó de un intento fallido (existe en disco y no en la base) se
        # reutiliza: volver a pulsar «Crear» no debe chocar con «Ya existe».
        if not (raiz / carpeta).is_dir():
            await generador_sr.nuevo(raiz, datos.inicio.year, datos.inicio.month, numero,
                                     carpeta.split("_", 2)[2])
        e = sr.vaciar(sr.leer(raiz / carpeta))
    except (generador_sr.ErrorGenerador, sr.ErrorSemana) as error:
        raise HTTPException(500, f"No se pudo crear la carpeta de la semana: {error}")
    codigo = f"SR-{numero:02d}"
    e["expediente"].update({
        "id": codigo, "tema": datos.tema.strip(), "estado": "activo",
        "periodo": {"inicio": datos.inicio.isoformat(), "fin": datos.fin.isoformat()},
        "ambito": {"provincias": datos.provincias, "distritos": []},
        "responsables": [], "oficios": [], "notas": [],
    })
    meta = (e["resto"].setdefault("fotos", {})).setdefault("_meta", {})
    # El banco de toda semana es la Mediateca (2026-10-19, Mediateca central): sus fotos se citan por
    # su archivo allí («2026/20261018_182530.jpg»), sin copias por semana.
    raiz_mediateca = _raiz_mediateca()
    if raiz_mediateca is not None:  # sin la Mediateca, la semana nace sin banco (sus fotos responden 409)
        meta["banco"] = str(raiz_mediateca)
    inicio, fin = datos.inicio.isoformat(), datos.fin.isoformat()
    # Lo que la semana ya sabe no se vuelve a escribir: días del recorrido, título, periodo
    # y ámbito del informe salen de los datos; el equipo de créditos y la contraportada, de
    # la semana anterior (cambian poco de un mes a otro).
    e["resto"].setdefault("actividades", {})["dias"] = sr.dias_de(inicio, fin, [])
    anterior = (await sesion.execute(select(SemanaSR).order_by(SemanaSR.numero.desc()).limit(1))).scalar_one_or_none()
    previo = (anterior.informe if anterior else None) or {}
    inf = e["informe"]
    region = sr.region_de(str(inf.get("ambito_texto") or ""), str(previo.get("ambito_texto") or ""))
    auto = sr.textos_automaticos(numero, inicio, datos.provincias, fin, region)
    mes_anio = f"{sr.MESES[datos.inicio.month]} de {datos.inicio.year}"
    inf.update(auto)
    inf.update({"fecha_inicio": inicio, "fecha_fin": fin, "fecha_documento": fin,
                "pendientes": [],
                "fuentes": [str(f).replace("«mes» de «AAAA»", mes_anio) for f in inf.get("fuentes") or []]})
    for clave in ("equipo", "retrato_pie", "nota_contraportada"):
        if previo.get(clave):
            inf[clave] = previo[clave]
    # Sin semana anterior, los créditos salen del equipo de la entidad (cuentas con cargo).
    if not inf.get("equipo"):
        inf["equipo"] = await equipo_del_despacho(sesion)
    # El equipo que sale a territorio suele repetirse: se propone el de la semana anterior.
    if anterior and (anterior.expediente or {}).get("responsables"):
        e["expediente"]["responsables"] = anterior.expediente["responsables"]
    inf["equipo"] = [m for m in inf.get("equipo") or [] if not sr.tiene_marcador(m)]
    e["resto"]["_auto"] = auto
    semana = SemanaSR(codigo=codigo, numero=numero, carpeta=carpeta, estado="activo",
                      creado_por=usuario.id)
    sesion.add(semana)
    await sesion.flush()
    await _guardar_estructura(sesion, semana, e)
    await sesion.commit()
    return {"id": semana.id, "carpeta": carpeta}


class Importar(BaseModel):
    carpeta: str


@router.post("/importar")
async def importar(
    datos: Importar,
    usuario: Usuario = Depends(solo_administrador),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Trae al sistema una semana hecha antes con los YAML (SR-01, SR-02). No borra ni
    cambia nada en disco: los YAML se reescriben recién al generar desde la web."""
    m = sr.RE_CARPETA.match(datos.carpeta)
    if not m or "/" in datos.carpeta:
        raise HTTPException(422, "Carpeta de semana no válida.")
    existe = (await sesion.execute(select(SemanaSR).where(SemanaSR.carpeta == datos.carpeta))).scalar_one_or_none()
    if existe:
        raise HTTPException(409, "Esa semana ya está en el sistema.")
    try:
        e = sr.leer(raiz_informes_sr() / datos.carpeta)
    except sr.ErrorSemana as error:
        raise HTTPException(422, str(error))
    numero = int(m.group(3))
    exp = e["expediente"]
    # Lo que el sistema escribiría con sus datos: si el informe dice eso mismo, desde ahora
    # se mantiene solo (título, periodo, ámbito); si se escribió distinto, se respeta.
    periodo = exp.get("periodo") or {}
    e["resto"]["_auto"] = sr.textos_automaticos(
        numero, str(periodo.get("inicio") or ""), list((exp.get("ambito") or {}).get("provincias") or []),
        str(periodo.get("fin") or ""), sr.region_de(str(e["informe"].get("ambito_texto") or "")))
    semana = SemanaSR(codigo=f"SR-{numero:02d}", numero=numero, carpeta=datos.carpeta,
                      estado=str(exp.get("estado") or "activo"), creado_por=usuario.id)
    sesion.add(semana)
    try:
        await sesion.flush()
    except Exception:
        await sesion.rollback()
        raise HTTPException(409, f"Ya hay una semana SR-{numero:02d} en el sistema.")
    await _guardar_estructura(sesion, semana, e)
    # Los oficios ya citados en los pedidos (documento_salida: OF-0100-2026-2027) se
    # enlazan si existen en la gestión documental.
    await sesion.flush()
    for p in await _filas(sesion, semana.id, "pedidos"):
        doc = await _doc_por_codigo(sesion, p.datos.get("documento_salida"))
        if doc is not None:
            p.documento_id = doc.id
    await sesion.commit()
    return {"id": semana.id, "actividades": len(e["actividades"]), "pedidos": len(e["pedidos"]),
            "fotos": len(e["fotos"])}


async def _doc_por_codigo(sesion: AsyncSession, codigo) -> Documento | None:
    m = re.match(r"^([A-Z]+)-(\d{1,4})(?:-(\d{4}-\d{4}))?$", str(codigo or "").strip())
    if not m:
        return None
    consulta = select(Documento).where(Documento.serie == m.group(1), Documento.numero == int(m.group(2)))
    if m.group(3):
        consulta = consulta.where(Documento.periodo == m.group(3))
    return (await sesion.execute(consulta.limit(1))).scalar_one_or_none()


@router.get("/{semana_id}/convocatorias")
async def convocatorias(
    semana_id: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Los oficios que parecen convocar a esta semana (2026-10-22, Edison: «oficios de convocatoria se debe
    autoidentificar»), del más probable al menos, sin los ya anotados: `seguro` si el puntaje lo da por cierto
    (`sr.puntaje_convocatoria`). La web añade los seguros y propone los demás; nada se guarda aquí."""
    semana = await _semana(sesion, semana_id)
    exp = semana.expediente or {}
    periodo = exp.get("periodo") or {}
    inicio, fin = str(periodo.get("inicio") or ""), str(periodo.get("fin") or periodo.get("inicio") or "")
    ya = {str(c).strip().upper() for c in exp.get("oficios") or []}
    docs = (await sesion.execute(select(Documento).where(Documento.numero.is_not(None)))).scalars().all()
    salida = []
    for d in docs:
        if not svc_vis.visible_para(d, usuario):
            continue
        campos = d.campos or {}
        puntos = sr.puntaje_convocatoria(str(campos.get("asunto") or ""), str(campos.get("fecha") or ""),
                                         inicio, fin, semana.codigo, str(exp.get("tema") or ""))
        if puntos < sr.CONVOCATORIA_PROPONER:
            continue
        codigo = f"{d.serie}-{d.numero:04d}-{d.periodo}"
        if codigo.upper() in ya or f"{d.serie}-{d.numero:04d}".upper() in ya:
            continue
        salida.append({"codigo": codigo, "documento_id": d.id, "asunto": str(campos.get("asunto") or "")[:160],
                       "fecha": str(campos.get("fecha") or "")[:10], "puntaje": puntos,
                       "seguro": puntos >= sr.CONVOCATORIA_SEGURA})
    return sorted(salida, key=lambda x: (-x["puntaje"], x["fecha"]))[:15]


@router.get("/origen/{documento_id}")
async def origen(
    documento_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict | None:
    """Trazabilidad desde la gestión documental: si el documento es el ISR de una semana o el
    oficio que deriva uno de sus pedidos, de qué semana (y pedido) viene."""
    semana = (await sesion.execute(select(SemanaSR).where(SemanaSR.documento_id == documento_id))).scalar_one_or_none()
    pedido = None
    if semana is None:
        pedido = (await sesion.execute(select(PedidoSR).where(PedidoSR.documento_id == documento_id).limit(1))).scalar_one_or_none()
        if pedido is None:
            return None
        semana = await _semana(sesion, pedido.semana_id)
    exp = semana.expediente or {}
    return {"semana_id": semana.id, "codigo": semana.codigo,
            "tema": str(exp.get("tema") or semana.carpeta.split("_", 2)[-1].replace("-", " ")),
            "pedido": pedido.codigo if pedido else None, "es_isr": pedido is None}


# --- Una semana ------------------------------------------------------------------------


async def _datos_pedidos(sesion: AsyncSession, semana: SemanaSR) -> tuple[dict, list[dict], list[dict]]:
    """Lo que pedidos_md necesita de una semana: cabecera, actividades y pedidos con su oficio."""
    actividades = await _filas(sesion, semana.id, "actividades")
    pedidos = await _filas(sesion, semana.id, "pedidos")
    docs = await _documentos(sesion, {p.documento_id for p in pedidos})
    inf = semana.informe or {}
    cabecera = {
        "codigo": semana.codigo,
        "tema": (semana.expediente or {}).get("tema") or semana.carpeta.split("_", 2)[-1],
        "fecha_inicio": str(inf.get("fecha_inicio") or ""),
        "fecha_fin": str(inf.get("fecha_fin") or ""),
    }
    return (
        cabecera,
        [{"codigo": a.codigo, "datos": a.datos or {}} for a in actividades],
        [{"codigo": p.codigo, "datos": p.datos or {},
          "oficio": _codigo_doc(docs[p.documento_id]) if p.documento_id in docs else ""} for p in pedidos],
    )


def _markdown(texto: str, nombre: str) -> Response:
    """Un .md generado al vuelo (no es un archivo de la entidad en disco: no pasa por
    enviar_archivo); sin caché, para que siempre salga lo vigente."""
    return Response(
        texto.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"', "Cache-Control": "no-store"},
    )


def _opciones_md(
    detalles: str | None = Query(None, description="fecha,lugar,entidades,prioridad,responsable,plazo,estado,oficio,actuacion,observaciones"),
    agrupar: str | None = Query(None, description="actividad | entidad | estado | fecha | ninguno"),
    resumen: bool | None = None,
    desde: str | None = None,
    hasta: str | None = None,
    entidad: str | None = None,
    estados: str | None = None,
    prioridades: str | None = None,
) -> pedidos_md.Opciones:
    """Qué entra al .md (2026-10-08): campos, agrupación y filtros por fecha, entidad, estado."""
    return pedidos_md.Opciones.desde_consulta(detalles, agrupar, resumen, desde, hasta, entidad, estados, prioridades)


async def equipo_del_despacho(sesion: AsyncSession) -> list[dict]:
    """[{nombre, rol}] con las cuentas activas de la entidad y su cargo vigente (por «identidad.v1»; Q4c)."""
    from qillqasqa import puertos

    filas = sorted(await puertos.cuentas(solo_activas=True), key=lambda u: u.nombre_completo or "")
    return [{"nombre": u.nombre_completo, "rol": getattr(u, "cargo_vigente", None) or u.cargo or ""}
            for u in filas if u.rol != "invitado" and u.nombre_completo]


def casar_nombre(nombre: str | None, nombres: list[str]) -> str | None:
    """El único de `nombres` que es `nombre` con el criterio común de la plataforma (`tiqsi.nombres_de_persona.casar`,
    2026-11-12: el orden y alguna palabra de menos no importan); None si ninguno, varios o un Tiqsi anterior. Pura."""
    try:
        from tiqsi.nombres_de_persona import casar
    except ImportError:
        return None
    return casar(nombre, nombres, lambda x: x)


async def equipo_vigente(sesion: AsyncSession, equipo: list) -> list:
    """Los créditos con el cargo vigente de quien tiene cuenta (por nombre, sin tildes)."""
    import unicodedata

    def plano(t: str) -> str:
        t = unicodedata.normalize("NFD", (t or "").lower())
        return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())

    del_despacho = await equipo_del_despacho(sesion)
    vigentes = {plano(m["nombre"]): m["rol"] for m in del_despacho}
    por_nombre = {m["nombre"]: m["rol"] for m in del_despacho}
    salida = []
    for m in equipo:
        if isinstance(m, dict):
            cargo = vigentes.get(plano(str(m.get("nombre") or "")))
            if cargo is None:
                # El nombre escrito en otro orden o con alguna palabra de menos (2026-11-12): si casa con UNA cuenta.
                otra = casar_nombre(str(m.get("nombre") or ""), list(por_nombre))
                cargo = por_nombre.get(otra) if otra else None
            salida.append({**m, "rol": cargo} if cargo else m)
        else:
            salida.append(m)
    return salida


@router.get("/pedidos.md")
async def pedidos_de_todas_md(
    semanas_ids: str | None = Query(None, alias="semanas", description="Ids separados por coma; vacío = todas"),
    op: pedidos_md.Opciones = Depends(_opciones_md),
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    """Los pedidos de TODAS las semanas (o de las elegidas) en un .md, la más reciente primero."""
    consulta = select(SemanaSR).order_by(SemanaSR.numero.desc())
    ids = [int(x) for x in (semanas_ids or "").split(",") if x.strip().isdigit()]
    if ids:
        consulta = consulta.where(SemanaSR.id.in_(ids))
    semanas = (await sesion.execute(consulta)).scalars().all()
    datos = [await _datos_pedidos(sesion, s) for s in semanas]
    hoy = date.today().isoformat()
    return _markdown(pedidos_md.varias_md(datos, hoy, op), f"Pedidos_Semanas_de_Representacion_{hoy}.md")


@router.get("/{semana_id}/pedidos.md")
async def pedidos_md_semana(
    semana_id: int,
    op: pedidos_md.Opciones = Depends(_opciones_md),
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    """Los pedidos de una semana en Markdown, para compartirlos (2026-10-05)."""
    semana = await _semana(sesion, semana_id)
    cabecera, actividades, pedidos = await _datos_pedidos(sesion, semana)
    return _markdown(pedidos_md.semana_md(cabecera, actividades, pedidos, op=op), f"Pedidos_{semana.codigo}.md")


@router.get("/{semana_id}")
async def ver(
    semana_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    semana = await _semana(sesion, semana_id)
    # La agenda alimenta la semana (2026-11-09): lo que entra solo se crea al abrirla, lo que dejó de cumplir se marca.
    agenda = await semana_agenda.sincronizar(sesion, semana, date.today().isoformat())
    if agenda is not None:
        await sesion.commit()
        await semana_agenda.renombrar_albumes(agenda["albumes"])
        semana = await _semana(sesion, semana_id)
    filas = {lista: await _filas(sesion, semana.id, lista) for lista in MODELOS}
    docs = await _documentos(sesion, {p.documento_id for p in filas["pedidos"]} | {semana.documento_id or 0})
    ficha = informes_sr.semana(_carpeta_semana(semana)) or {}
    vigentes = await semana_agenda.vigentes(filas["actividades"], con_excluidas=True)
    plantilla = _plantilla_informe()
    return {
        "id": semana.id, "codigo": semana.codigo, "numero": semana.numero, "carpeta": semana.carpeta,
        "estado": semana.estado, "version": semana.version_contenido,
        # Los créditos con el cargo vigente, como los imprime `estructura` (2026-11-12, «Todo vinculado, lo que falta»): antes
        # el editor mostraba el rol copiado al crear la semana y el PDF otro.
        "expediente": semana.expediente, "resto": semana.resto,
        "informe": {**(semana.informe or {}), "equipo": await equipo_vigente(sesion, (semana.informe or {}).get("equipo") or [])}
        if (semana.informe or {}).get("equipo") else semana.informe,
        "actividades": [{"id": a.id, "codigo": a.codigo, "datos": d} for a, d in zip(filas["actividades"], vigentes)],
        "agenda": agenda,
        "pedidos": [{"id": p.id, "codigo": p.codigo, "datos": p.datos,
                     "documento": _ficha_doc(docs.get(p.documento_id))} for p in filas["pedidos"]],
        "fotos": [{"id": f.id, "codigo": f.codigo, "datos": f.datos} for f in filas["fotos"]],
        "isr": _ficha_doc(docs.get(semana.documento_id)),
        # Sobre el informe tal como se exportaría (con la portada automática), no el guardado.
        "pendientes": sr.pendientes((await estructura(sesion, semana))["informe"], plantilla),
        "textos_total": sr.textos_a_escribir(semana.informe or {}, plantilla),
        # El borrador posterior a la aprobada primero: es lo que se está revisando.
        "pdfs": (ficha.get("borrador") or []) + (ficha.get("pdfs") or []),
        "generacion": _estado_trabajo(semana.id),
        # Quién guardó los textos del informe por última vez y cuándo (2026-11-11: «Última edición», como en Documentos).
        "editado": (semana.resto or {}).get("_editado"),
    }


def editado_por(usuario) -> dict:
    """La marca de la última edición de los textos: nombre de la cuenta (si el anfitrión lo da) y la hora."""
    return {"por": getattr(usuario, "nombre_completo", None) or getattr(usuario, "usuario", None) or "",
            "en": datetime.now().astimezone().isoformat(timespec="seconds")}


class CambioSemana(BaseModel):
    expediente: dict | None = None
    informe: dict | None = None
    resto: dict | None = None
    estado: str | None = None
    version_base: int | None = None


@router.put("/{semana_id}")
async def guardar(
    semana_id: int,
    datos: CambioSemana,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Guarda los datos generales y los textos. Cada bloque REEMPLAZA solo las claves que
    trae (lo demás queda como estaba), y con `version_base` vieja responde 409 como el
    editor de documentos: nunca se pisa en silencio lo que otro guardó."""
    semana = await _semana(sesion, semana_id, bloquear=True)
    if datos.version_base is not None and datos.version_base != semana.version_contenido:
        raise HTTPException(409, {"codigo": "semana_modificada", "mensaje": (
            "Otra persona guardó esta semana después de que usted la abrió. Recargue para ver "
            "sus cambios; los suyos de esta pestaña no se guardaron.")})
    if datos.expediente:
        semana.expediente = {**(semana.expediente or {}), **datos.expediente}
    if datos.informe:
        semana.informe = {**(semana.informe or {}), **datos.informe}
    if datos.resto:
        resto = dict(semana.resto or {})
        for archivo, valor in datos.resto.items():
            if archivo in sr.LISTAS and isinstance(valor, dict):
                resto[archivo] = {**(resto.get(archivo) or {}), **valor}
        semana.resto = resto
    if datos.estado:
        if datos.estado not in sr.ESTADOS_SEMANA:
            raise HTTPException(422, f"Estado no válido: {datos.estado}")
        semana.estado = datos.estado
    # El periodo y las provincias se escriben una vez: el expediente manda y el informe lo
    # sigue (fechas, y título/periodo/ámbito mientras nadie los haya cambiado a mano).
    exp = semana.expediente or {}
    periodo = exp.get("periodo") or {}
    if periodo.get("inicio"):
        informe = dict(semana.informe or {})
        informe["fecha_inicio"], informe["fecha_fin"] = periodo.get("inicio"), periodo.get("fin")
        resto = dict(semana.resto or {})
        previos = resto.get("_auto") or {}
        auto = sr.textos_automaticos(
            semana.numero, str(periodo.get("inicio")), list((exp.get("ambito") or {}).get("provincias") or []),
            str(periodo.get("fin") or ""), sr.region_de(str(informe.get("ambito_texto") or ""), str(previos.get("ambito_texto") or "")))
        tocados = set((datos.informe or {}).keys())
        for clave, valor in auto.items():
            if clave not in tocados and valor and sr.es_automatico(informe.get(clave), [previos.get(clave)]):
                informe[clave] = valor
        resto["_auto"] = auto
        semana.resto = resto
        semana.informe = informe
    # La versión cuenta los cambios de los TEXTOS del informe (lo que dos personas pueden
    # estar escribiendo a la vez); guardar los datos generales no deja vieja una pestaña
    # que redacta la crónica.
    if datos.informe:
        semana.version_contenido += 1
        semana.resto = {**(semana.resto or {}), "_editado": editado_por(usuario)}
        # Una cita insertada en los textos (autocompletado «@», 2026-10-06) que ya no aparece
        # en ellos deja de ser relación de la semana.
        from qillqasqa.servicios import relaciones

        filas = [f.datos for lista in ("actividades", "pedidos") for f in await _filas(sesion, semana.id, lista)]
        await relaciones.depurar_textos(sesion, f"sr:{semana.id}", relaciones.texto_de_valores([semana.informe, filas]))
    await sesion.commit()
    return {"ok": True, "version": semana.version_contenido}


# --- Actividades, pedidos y fotos ---------------------------------------------------------


class Fila(BaseModel):
    datos: dict


def _lista(lista: str) -> str:
    if lista not in MODELOS:
        raise HTTPException(404, "Lista desconocida.")
    return lista


async def _fila(sesion: AsyncSession, semana_id: int, lista: str, codigo: str):
    modelo = MODELOS[lista]
    fila = (await sesion.execute(
        select(modelo).where(modelo.semana_id == semana_id, modelo.codigo == codigo)
    )).scalar_one_or_none()
    if fila is None:
        raise HTTPException(404, f"{codigo} no existe en esta semana.")
    return fila


async def _ordenar_dia(sesion: AsyncSession, semana_id: int, fecha) -> None:
    """`orden_dia` sale de la hora de inicio (las sin hora, al final, por código): nadie
    tiene que numerar las actividades a mano."""
    del_dia = [a for a in await _filas(sesion, semana_id, "actividades") if a.datos.get("fecha") == fecha]
    del_dia.sort(key=lambda a: (str(a.datos.get("hora_inicio") or "99:99"), a.codigo))
    for i, a in enumerate(del_dia, start=1):
        if a.datos.get("orden_dia") != i:
            a.datos = {**a.datos, "orden_dia": i}


async def _tocar(sesion: AsyncSession, semana_id: int) -> None:
    semana = await _semana(sesion, semana_id)
    semana.actualizado_en = datetime.now().astimezone()


async def agregar(
    semana_id: int,
    lista: str,
    fila: Fila,
    u: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    lista = _lista(lista)
    await _semana(sesion, semana_id, bloquear=True)
    existentes = await _filas(sesion, semana_id, lista)
    codigo = sr.siguiente_codigo(lista, [f.codigo for f in existentes])
    datos = {"id": codigo, **{k: v for k, v in fila.datos.items() if k not in ("id", *semana_agenda.INTERNAS)}}
    if lista == "actividades":
        # Una actividad registrada aquí también se agenda: el evento es su lugar de verdad (2026-11-09).
        try:
            datos = await semana_agenda.agendar(semana_id, datos, u.id)
        except ValueError as er:
            raise HTTPException(422, str(er)) from er
    nueva = MODELOS[lista](semana_id=semana_id, codigo=codigo,
                           orden=max((f.orden for f in existentes), default=0) + 1, datos=datos)
    sesion.add(nueva)
    if lista == "pedidos":
        await _enlazar_pedido(sesion, semana_id, datos.get("actividad"), codigo)
    if lista == "actividades":
        await sesion.flush()
        await _ordenar_dia(sesion, semana_id, datos.get("fecha"))
        # La actividad registrada se cuenta (2026-11-12, auditoría de integraciones, pendiente 7).
        _, entidad, hecho, clave = semana_agenda.hecho_actividad(await _semana(sesion, semana_id), codigo, datos, "a mano")
        await qillqasqa_eventos.emitir(sesion, "sr.actividad_registrada", entidad, hecho, clave=clave, usuario=u)
    if lista == "fotos" and not datos.get("pie") and datos.get("actividad"):
        datos["pie"] = await _pie_de(sesion, semana_id, datos.get("actividad"))
        nueva.datos = datos
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"codigo": codigo, "datos": datos}


async def _enlazar_pedido(sesion, semana_id, actividad: str | None, pedido: str, quitar: str | None = None):
    """La actividad lista sus pedidos (`actividades.yaml → pedidos`): se mantiene sola."""
    for a in await _filas(sesion, semana_id, "actividades"):
        pedidos = [p for p in (a.datos.get("pedidos") or []) if p != (quitar or pedido)]
        if a.codigo == actividad:
            pedidos.append(pedido)
        if pedidos != (a.datos.get("pedidos") or []):
            a.datos = {**a.datos, "pedidos": sorted(set(pedidos))}


async def cambiar(
    semana_id: int,
    lista: str,
    codigo: str,
    fila: Fila,
    u: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    lista = _lista(lista)
    actual = await _fila(sesion, semana_id, lista, codigo)
    datos = {**fila.datos, "id": codigo}
    if lista == "actividades":
        datos = await cambiar_actividad_datos(actual.datos, datos, u.id)
    if lista == "pedidos" and datos.get("actividad") != actual.datos.get("actividad"):
        await _enlazar_pedido(sesion, semana_id, datos.get("actividad"), codigo, quitar=codigo)
    if lista == "fotos":
        _invalidar_foto(await _semana(sesion, semana_id), actual.datos, datos)
    fecha_antes = actual.datos.get("fecha")
    actual.datos = datos
    if lista == "actividades":
        await sesion.flush()
        for fecha in {fecha_antes, datos.get("fecha")}:
            await _ordenar_dia(sesion, semana_id, fecha)
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"codigo": codigo, "datos": datos}


async def quitar(
    semana_id: int,
    lista: str,
    codigo: str,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    lista = _lista(lista)
    fila = await _fila(sesion, semana_id, lista, codigo)
    if lista == "pedidos" and fila.documento_id:
        raise HTTPException(409, "El pedido ya se derivó con un oficio: no se quita, se cierra.")
    if lista == "actividades":
        con_pedidos = [p.codigo for p in await _filas(sesion, semana_id, "pedidos")
                       if p.datos.get("actividad") == codigo]
        if con_pedidos:
            raise HTTPException(409, f"La actividad tiene pedidos ({', '.join(con_pedidos)}): "
                                     "muévalos a otra actividad o quítelos primero.")
    if lista == "pedidos":
        await _enlazar_pedido(sesion, semana_id, None, codigo, quitar=codigo)
    if lista == "actividades" and semana_agenda.evento_de(fila.datos):
        # Quitarla de la semana no borra el evento de la agenda: se excluye, para que no vuelva a entrar sola.
        semana = await _semana(sesion, semana_id)
        await _ajustar_agenda(semana, excluir=semana_agenda.evento_de(fila.datos))
    # Una foto quitada del registro conserva su original en el banco.
    await sesion.delete(fila)
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"ok": True}


async def cambiar_actividad_datos(antes: dict, datos: dict, usuario_id: int | None) -> dict:
    """Los datos de una actividad que se guardan al cambiarla: las claves internas, las de antes (la web no las cambia); lo
    compartido con la Agenda, escrito en el evento (2026-11-09). 422 si la Agenda lo rechaza."""
    datos = {**{k: v for k, v in datos.items() if k not in semana_agenda.INTERNAS},
             **{k: antes[k] for k in ("evento", "origen", "excluida") if k in antes}}
    try:
        return await semana_agenda.escribir_compartidos(antes, datos, usuario_id)
    except ValueError as er:
        raise HTTPException(422, str(er)) from er


async def _ajustar_agenda(semana: SemanaSR, automatica: bool | None = None, incluir: int | None = None,
                          excluir: int | None = None, automatico: int | None = None) -> dict:
    """Escribe los ajustes de la agenda de la semana (`resto["agenda"]`; sin commit)."""
    a = semana_agenda.ajustes_de(semana.resto)
    if automatica is not None:
        a["automatica"] = automatica
    for eid, poner, sacar in ((incluir, "incluir", "excluir"), (excluir, "excluir", "incluir"), (automatico, None, None)):
        if eid is None:
            continue
        a["incluir"] = [i for i in a["incluir"] if i != eid]
        a["excluir"] = [i for i in a["excluir"] if i != eid]
        if poner:
            a[poner].append(eid)
    semana.resto = {**(semana.resto or {}), "agenda": a}
    return a


class AjusteAgenda(BaseModel):
    automatica: bool | None = None
    evento_id: int | None = None
    # incluir | excluir | automatico (vuelve a la regla) | realizado | no_realizado (lo cambia en la Agenda)
    accion: str | None = None


@router.post("/{semana_id}/agenda")
async def ajustar_agenda(
    semana_id: int,
    datos: AjusteAgenda,
    u: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lo automático de la agenda se ve y se apaga (2026-11-09): encender o apagar que la agenda alimente la semana, incluir
    o excluir un evento a mano o volverlo a la regla, y decir si un confirmado que ya pasó se realizó o no (eso lo cambia en
    la Agenda: es su dato). Devuelve el resumen de la agenda de la semana."""
    semana = await _semana(sesion, semana_id, bloquear=True)
    if datos.automatica is not None:
        await _ajustar_agenda(semana, automatica=datos.automatica)
    if datos.accion:
        if datos.evento_id is None:
            raise HTTPException(422, "Falta el evento.")
        if datos.accion in ("incluir", "excluir", "automatico"):
            await _ajustar_agenda(semana, **{datos.accion: datos.evento_id})
        elif datos.accion in ("realizado", "no_realizado"):
            agenda = semana_agenda._agenda()
            if agenda is None:
                raise HTTPException(409, "La Agenda no está disponible.")
            try:
                await agenda.cambiar_actividad(datos.evento_id, {"estado": "realizado" if datos.accion == "realizado" else "cancelado"}, u.id)
            except ValueError as er:
                raise HTTPException(422, str(er)) from er
        else:
            raise HTTPException(422, f"Acción desconocida: {datos.accion}.")
    resumen = await semana_agenda.sincronizar(sesion, semana, date.today().isoformat())
    await _tocar(sesion, semana_id)
    await sesion.commit()
    if resumen:
        await semana_agenda.renombrar_albumes(resumen["albumes"])
    return {"agenda": resumen}


# --- Derivar un pedido ------------------------------------------------------------------


class Vincular(BaseModel):
    documento_id: int | None = None
    # O el código con que se conoce: OF-0100, OF-0100-2026-2027.
    codigo: str | None = None


@router.post("/{semana_id}/pedidos/{codigo}/derivar")
async def derivar(
    semana_id: int,
    codigo: str,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Crea el oficio BORRADOR que deriva el pedido (redactado en la gestión documental,
    con su número cuando se genere) y lo deja enlazado: el pedido pasa a «derivado»."""
    from qillqasqa.api.documentos import NuevoDocumento, crear as crear_documento

    semana = await _semana(sesion, semana_id)
    pedido = await _fila(sesion, semana_id, "pedidos", codigo)
    # Un pedido unido a otro se deriva con su grupo, desde el principal (2026-10-22).
    if pedido.datos.get("grupo") and pedido.datos["grupo"] != codigo:
        raise HTTPException(409, f"{codigo} está unido a {pedido.datos['grupo']}: genere el oficio desde ese pedido.")
    if pedido.documento_id:
        raise HTTPException(409, "El pedido ya tiene su oficio.")
    unidos = [f for f in await _filas(sesion, semana_id, "pedidos") if f.datos.get("grupo") == codigo and f.codigo != codigo]
    nuevo = await crear_documento(NuevoDocumento(tipo="oficio"), usuario=usuario, sesion=sesion)
    doc = (await sesion.execute(select(Documento).where(Documento.id == nuevo["id"]))).scalar_one()
    d = pedido.datos
    texto = str(d.get("pedido") or "").strip().rstrip(".")
    actividad = next((a.datos for a in await _filas(sesion, semana_id, "actividades")
                      if a.codigo == d.get("actividad")), {})
    periodo = (semana.expediente or {}).get("periodo") or {}
    cuando = sr.texto_periodo(str(periodo.get("inicio") or ""), str(periodo.get("fin") or ""))
    titulo = str(actividad.get("titulo") or "").strip()
    distrito = str(actividad.get("distrito") or "").strip()
    # El borrador ya sale redactado como oficio de la entidad (fórmulas de la casa,
    # docs/redaccion-administrativa.md §11), sin los códigos internos P-NNN/SR-NN, que a la
    # entidad no le dicen nada; se revisa y se completa en el editor antes de numerar.
    donde = (f", en el marco de la actividad «{titulo}»" + (f" (distrito de {distrito})" if distrito else "")) if titulo else ""
    texto_asunto = texto
    if unidos:
        # El mismo pedido recogido en varias visitas: un solo oficio que dice dónde se planteó cada vez.
        actividades = {a.codigo: a.datos for a in await _filas(sesion, semana_id, "actividades")}
        lugares = []
        for f in [pedido, *unidos]:
            act = actividades.get(f.datos.get("actividad") or "", {})
            t, dist = str(act.get("titulo") or "").strip(), str(act.get("distrito") or "").strip()
            if t:
                lugares.append(f"«{t}»" + (f" (distrito de {dist})" if dist else ""))
        donde = (", en las actividades " + ", ".join(dict.fromkeys(lugares[:-1])) + f" y {lugares[-1]}") if len(set(lugares)) > 1 else donde
        texto = f"{texto}. La misma necesidad se me planteó en {len(unidos) + 1} ocasiones durante el recorrido"
    parrafos = [
        "Es grato dirigirme a usted para saludarlo cordialmente y, en ejercicio de la función de "
        f"representación, hacer de su conocimiento que durante la Semana de Representación del {cuando}"
        f"{donde}, se me planteó el siguiente pedido: {texto}.",
        "En ese sentido, solicito a su despacho disponer la atención del referido pedido e informarme "
        "sobre las acciones adoptadas.",
        "Sin otro particular, hago propicia la oportunidad para expresarle las muestras de mi "
        "especial consideración.",
    ]
    # La actuación propuesta es una nota INTERNA de la entidad («pedir a la UGEL…»): no va en
    # el oficio, va como nota del documento para quien lo termine de redactar.
    accion = str(d.get("actuacion") or "").strip()
    if accion:
        svc_com.crear(sesion, doc.id, usuario, f"Actuación propuesta para el pedido {codigo} de la "
                      f"{semana.codigo}: {accion}", tipo="nota")
    campos = {
        **doc.campos,
        "asunto": f"Solicito atención al pedido recogido en la Semana de Representación: {texto_asunto[:150]}",
        "sumilla": f"Pedido {codigo} {semana.codigo}",
    }
    # El destinatario: la primera entidad competente, si está en el directorio.
    for entidad in d.get("entidades") or []:
        from qillqasqa import puertos

        inst = await puertos.institucion_por_texto(str(entidad))   # el directorio, por «directorio.v1» (Q4c)
        if inst is not None:
            campos["destinatario_institucion"] = inst.nombre
            break
    doc.campos = campos
    doc.cuerpo = {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": p}]} for p in parrafos
    ]}
    await qillqasqa_eventos.emitir(sesion, "sr.pedido_derivado", f"sr:{semana_id}",
                                        {"semana": semana_id, "codigo": codigo, "pedido": str(pedido.datos.get("pedido") or "")[:200], "numero": f"doc:{doc.id}"},
                                        clave=f"sr:{semana_id}:pedido:{codigo}:derivado:{doc.id}", usuario=usuario)
    bitacora.registrar(sesion, doc.id, usuario, "derivado_de_pedido",
                       f"Creado para derivar el pedido {codigo} de la {semana.codigo}")
    for f in [pedido, *unidos]:
        f.documento_id = doc.id
        f.datos = {**f.datos, "estado": "derivado"}
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"documento_id": doc.id, "pedidos": [pedido.codigo, *[f.codigo for f in unidos]]}


@router.post("/{semana_id}/pedidos/{codigo}/vincular")
async def vincular(
    semana_id: int,
    codigo: str,
    datos: Vincular,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Enlaza un oficio que YA existe (emitido antes de que el pedido estuviera aquí)."""
    pedido = await _fila(sesion, semana_id, "pedidos", codigo)
    if datos.documento_id:
        doc = (await sesion.execute(select(Documento).where(Documento.id == datos.documento_id))).scalar_one_or_none()
    else:
        doc = await _doc_por_codigo(sesion, (datos.codigo or "").strip().upper())
    if doc is None:
        raise HTTPException(404, "No hay un documento con ese código (p. ej. OF-0100).")
    grupo = pedido.datos.get("grupo") or codigo
    for f in [x for x in await _filas(sesion, semana_id, "pedidos") if x.codigo == codigo or (x.datos.get("grupo") or x.codigo) == grupo]:
        f.documento_id = doc.id
        estado = f.datos.get("estado")
        f.datos = {**f.datos, "estado": "derivado" if estado == "registrado" else estado}
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"ok": True, "documento": _ficha_doc(doc)}


@router.get("/{semana_id}/pedidos-parecidos")
async def pedidos_parecidos(
    semana_id: int, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Los pedidos que parecen el mismo, recogido en varias visitas (2026-10-22): código → códigos. Solo los que aún no
    tienen oficio (los ya derivados no se reúnen)."""
    filas = [(f.codigo, f.datos) for f in await _filas(sesion, semana_id, "pedidos") if not f.documento_id]
    return sr.pedidos_parecidos(filas)


class Unir(BaseModel):
    con: list[str] = Field(min_length=1, max_length=50)


@router.post("/{semana_id}/pedidos/{codigo}/unir")
async def unir(
    semana_id: int, codigo: str, datos: Unir, usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Une pedidos parecidos bajo `codigo` (el principal): se derivan con UN oficio (2026-10-22, Edison: «enlazar pedidos
    similares para hacer un solo documento»). Cada pedido conserva su texto, su actividad y sus fotos."""
    semana = await _semana(sesion, semana_id, bloquear=True)
    filas = {f.codigo: f for f in await _filas(sesion, semana_id, "pedidos")}
    principal = filas.get(codigo)
    if principal is None:
        raise HTTPException(404, f"{codigo} no existe en esta semana.")
    if principal.datos.get("grupo") and principal.datos["grupo"] != codigo:
        principal = filas[principal.datos["grupo"]]
    unidos = []
    for c in dict.fromkeys(datos.con):
        f = filas.get(c)
        if f is None or f.codigo == principal.codigo:
            continue
        if f.documento_id and f.documento_id != principal.documento_id:
            raise HTTPException(409, f"{c} ya tiene su oficio: no se une.")
        for miembro in [x for x in filas.values() if x.datos.get("grupo") == c]:   # lo que ya estaba unido a él
            miembro.datos = {**miembro.datos, "grupo": principal.codigo}
            unidos.append(miembro.codigo)
        f.datos = {**f.datos, "grupo": principal.codigo}
        if principal.documento_id:
            f.documento_id = principal.documento_id
        unidos.append(c)
    if not unidos:
        raise HTTPException(422, "No hay pedidos que unir.")
    principal.datos = {**principal.datos, "grupo": principal.codigo}
    bitacora_texto = f"Pedidos unidos a {principal.codigo}: {', '.join(unidos)}"
    log.info("%s · %s", semana.codigo, bitacora_texto)
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"principal": principal.codigo, "unidos": unidos}


@router.post("/{semana_id}/pedidos/{codigo}/separar")
async def separar(
    semana_id: int, codigo: str, _: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Saca un pedido de su grupo (el principal, el grupo entero). Su oficio, si lo tenía, se conserva."""
    await _semana(sesion, semana_id, bloquear=True)
    filas = await _filas(sesion, semana_id, "pedidos")
    pedido = next((f for f in filas if f.codigo == codigo), None)
    if pedido is None:
        raise HTTPException(404, f"{codigo} no existe en esta semana.")
    grupo = pedido.datos.get("grupo")
    afectados = [f for f in filas if grupo and f.datos.get("grupo") == grupo] if grupo == codigo else [pedido]
    for f in afectados:
        f.datos = {k: v for k, v in f.datos.items() if k != "grupo"}
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"separados": [f.codigo for f in afectados]}


@router.delete("/{semana_id}/pedidos/{codigo}/vincular")
async def desvincular(
    semana_id: int,
    codigo: str,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    pedido = await _fila(sesion, semana_id, "pedidos", codigo)
    pedido.documento_id = None
    pedido.datos = {**pedido.datos, "documento_salida": None,
                    "estado": "registrado" if pedido.datos.get("estado") == "derivado" else pedido.datos.get("estado")}
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"ok": True}


# --- Fotos -------------------------------------------------------------------------------


def _origen(banco: Path, ruta: Path) -> str:
    """`origen` de fotos.yaml: relativo al banco si el archivo está dentro (el caso de toda semana desde la
    Mediateca central, cuyo banco es la raíz de la Mediateca); si no, absoluto: `banco / origen` con un
    origen absoluto da el absoluto, aquí y en el generador del informe."""
    try:
        return str(ruta.resolve().relative_to(banco.resolve()))
    except ValueError:
        return str(ruta.resolve())


def _raiz_mediateca() -> Path | None:
    """La carpeta de la Mediateca, por «medios.v2» (Qillqasqa Q2, 2026-10-21); None si no está encendida."""
    return fototeca.raiz() if hay("medios.v2") else None


def _banco(semana: SemanaSR) -> Path:
    banco = ((semana.resto or {}).get("fotos") or {}).get("_meta", {}).get("banco")
    if not banco:
        raise HTTPException(409, "La semana no tiene banco de fotos definido.")
    return Path(str(banco)).expanduser()


async def _pie_de(sesion: AsyncSession, semana_id: int, actividad: str | None) -> str:
    """Pie propuesto para una foto: el título y el lugar de su actividad («Visita de trabajo al
    Hospital …, Huanta»). Se corrige en la foto si hace falta; no nombra a personas."""
    filas = [a for a in await _filas(sesion, semana_id, "actividades") if a.codigo == actividad]
    # El título vigente (el de la agenda, si la actividad viene de ella): 2026-11-09.
    return semana_agenda.pie((await semana_agenda.vigentes(filas, con_excluidas=True) or [{}])[0])


def _medidas(ruta: Path) -> tuple[int, int] | None:
    """Ancho y alto ya girados según EXIF (ImageMagick: %w %h tras -auto-orient)."""
    try:
        r = subprocess.run(["magick", str(ruta) + "[0]", "-auto-orient", "-format", "%w %h", "info:"],
                           capture_output=True, text=True, timeout=30)
        ancho, alto = (int(x) for x in r.stdout.split())
        return ancho, alto
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def derivados_de_foto(nombres: list[str], antes: dict) -> list[str]:
    """Los derivados del informe (`fotos/seleccion/`) que son de una foto: los de nombre por fecha
    («<nombre del original>[_g|_h].jpg», desde 2026-10-20: docs/plataforma/mediateca-central.md §6.3)
    y los de antes («<ACTIVIDAD>_<ID>[_g|_h].jpg»)."""
    codigo = str(antes.get("id") or "")
    stem = Path(str(antes.get("origen") or "")).stem
    patrones = []
    if codigo:
        patrones.append(rf"^[A-Za-z0-9-]+_{re.escape(codigo)}(_[gh])?\.jpg$")
    if stem:
        patrones.append(rf"^{re.escape(stem)}(_[gh])?\.jpg$")
    return [n for n in nombres if any(re.match(x, n) for x in patrones)]


def _invalidar_foto(semana: SemanaSR, antes: dict, despues: dict) -> None:
    """El generador rehace una foto preparada (`fotos/seleccion/`) solo si falta: si cambia
    el recorte, la actividad o el original, la de antes se borra para que el PDF muestre lo
    elegido en la web y no el recorte viejo."""
    if all(antes.get(k) == despues.get(k) for k in ("recorte", "recorte_x", "actividad", "origen")):
        return
    sel = _carpeta_semana(semana) / "fotos" / "seleccion"
    codigo = str(antes.get("id") or "")
    if not sel.is_dir() or not (codigo or antes.get("origen")):
        return
    for nombre in derivados_de_foto([f.name for f in sel.glob("*.jpg")], antes):
        (sel / nombre).unlink(missing_ok=True)
    marca = sel / ".portada_id"
    if marca.is_file() and marca.read_text().strip() == codigo:
        marca.unlink(missing_ok=True)


@router.post("/{semana_id}/fotos-subir")
async def subir_fotos(
    semana_id: int,
    archivos: list[UploadFile] = File(...),
    actividad: str = Form(""),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Las fotos entran a la MEDIATECA (2026-10-19: la única biblioteca; el original nunca entra a la
    base ni al expediente), vinculadas a la semana, y el registro de la semana las cita por su archivo
    allí, en su actividad y «por revisar». Una foto que ya estaba en la Mediateca no se duplica."""
    semana = await _semana(sesion, semana_id, bloquear=True)
    banco = _banco(semana)
    existentes = await _filas(sesion, semana_id, "fotos")
    codigos = [f.codigo for f in existentes]
    pie = await _pie_de(sesion, semana_id, actividad) if actividad else ""
    orden = max((f.orden for f in existentes), default=0)
    tmp_dir = fototeca.carpeta_temporal()
    nuevas = []
    for archivo in archivos:
        nombre = Path(archivo.filename or "foto.jpg").name
        if Path(nombre).suffix.lower() not in EXTENSIONES_FOTO:
            continue
        contenido = await archivo.read()
        if len(contenido) > MAX_FOTO:
            raise HTTPException(413, f"{nombre} pesa más de {MAX_FOTO // 1024 // 1024} MB.")
        tmp = tmp_dir / f"{uuid.uuid4().hex}{Path(nombre).suffix.lower()}"
        tmp.write_bytes(contenido)
        codigo = sr.siguiente_codigo("fotos", codigos)
        try:
            foto, _ = await fototeca.registrar_archivo(
                tmp, nombre, usuario.id, mover=True,
                vinculo={"tipo": "semana", "id": semana.id, "codigo": codigo, "etiqueta": semana.codigo},
                datos={"descripcion": pie, "etiquetas": ["Semana de representación"]},
            )
        except fototeca.ErrorFototeca as e:
            tmp.unlink(missing_ok=True)
            raise HTTPException(422, f"{nombre}: {e}")
        ruta = fototeca.ruta_original(foto["archivo"])
        medidas = _medidas(ruta)
        codigos.append(codigo)
        orden += 1
        datos = {"id": codigo, "origen": _origen(banco, ruta), "actividad": actividad or None,
                 "estado": "revisar", "tipo": "actividad", "seleccion": False, "pie": pie,
                 "observaciones": None, "fototeca_id": foto["id"], "tomada_en": foto.get("tomada_en")}
        if medidas:
            datos.update({"ancho": medidas[0], "alto": medidas[1],
                          "orientacion": "horizontal" if medidas[0] >= medidas[1] else "vertical"})
        sesion.add(FotoSR(semana_id=semana_id, codigo=codigo, orden=orden, datos=datos))
        nuevas.append(codigo)
    if not nuevas:
        raise HTTPException(422, "No llegó ninguna foto (JPG, PNG, WEBP o HEIC).")
    # La Mediateca primero (cada foto ya quedó guardada allí): una foto guardada sin su fila se vuelve a agregar; al
    # revés, la fila citaría un archivo que no existe.
    # Como cualquier cambio de la semana: el informe generado deja de estar al día.
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"fotos": nuevas}


class DesdeFototeca(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)
    actividad: str = ""


@router.post("/{semana_id}/fotos-desde-fototeca")
async def fotos_desde_fototeca(
    semana_id: int,
    pedido: DesdeFototeca,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Agrega al registro de la semana fotos que ya están en la Mediateca: la semana cita su archivo allí
    (o su versión editada, si tiene ajustes: el informe imprime lo que se ve), con el pie y el estado de
    la Mediateca, y la foto queda vinculada a la semana. Nada se copia (2026-10-19)."""

    semana = await _semana(sesion, semana_id, bloquear=True)
    banco = _banco(semana)
    existentes = await _filas(sesion, semana_id, "fotos")
    codigos = [f.codigo for f in existentes]
    ya = {(f.datos or {}).get("fototeca_id") for f in existentes}
    pie_actividad = await _pie_de(sesion, semana_id, pedido.actividad) if pedido.actividad else ""
    orden = max((f.orden for f in existentes), default=0)
    nuevas, repetidas = [], []
    # Solo fotos: un video no entra al informe (el generador ISR lo abre con Pillow; MD-02).
    for foto in await fototeca.fotos_vigentes(pedido.ids, "foto"):
        if foto["id"] in ya:
            repetidas.append(foto["id"])
            continue
        codigo = sr.siguiente_codigo("fotos", codigos)
        # La semana cita el original o, si tiene ajustes, su versión editada (una versión del original en la
        # Mediateca, como el historial de digiKam), y la foto queda vinculada a la semana.
        try:
            llevada = await fototeca.llevar_a(foto["id"], {"tipo": "semana", "id": semana.id, "codigo": codigo,
                                                           "etiqueta": semana.codigo}, usuario.id)
        except fototeca.ErrorFototeca as e:
            raise HTTPException(422, f"Foto {foto['id']}: {e}")
        ruta = llevada["ruta"] if llevada else None
        if ruta is None or not ruta.is_file():
            raise HTTPException(404, f"Foto {foto['id']}: el original no está en la Mediateca.")
        medidas = _medidas(ruta)
        codigos.append(codigo)
        orden += 1
        datos = {"id": codigo, "origen": _origen(banco, ruta), "actividad": pedido.actividad or None,
                 "estado": fototeca.estado_hacia_semana(foto["estado"]), "tipo": "actividad", "seleccion": False,
                 "pie": foto["descripcion"] or pie_actividad, "observaciones": None, "fototeca_id": foto["id"],
                 "tomada_en": foto.get("tomada_en")}
        if medidas:
            datos.update({"ancho": medidas[0], "alto": medidas[1],
                          "orientacion": "horizontal" if medidas[0] >= medidas[1] else "vertical"})
        sesion.add(FotoSR(semana_id=semana_id, codigo=codigo, orden=orden, datos=datos))
        nuevas.append(codigo)
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"fotos": nuevas, "repetidas": repetidas}


# --- Fotos en lote (2026-10-06) ------------------------------------------------------------
# Una semana trae 180–230 fotos (SR-01, SR-02): revisarlas una por una era el cuello de
# botella. El lote cambia varias a la vez en UNA transacción, sin pisar las claves que no
# viajan, y el orden fija qué foto abre cada actividad en el informe (el generador las toma
# en el orden de fotos.yaml: la primera de cada actividad va en su ficha).

# Claves que el lote puede cambiar; `pedidos` e `instituciones` relacionan la foto con lo que
# muestra (las exporta fotos.yaml; el generador no las lee).
CLAVES_LOTE = {"actividad", "estado", "seleccion", "pie", "tipo", "recorte", "recorte_x", "observaciones",
               "pedidos", "instituciones"}


def aplicar_lote(datos: dict, cambios: dict, pie_actividad: str | None = None, sumar: dict | None = None) -> dict:
    """Los datos de una foto tras un cambio en lote (pura: la prueban los tests).

    `sumar` agrega a las listas `pedidos` / `instituciones` sin quitar lo que cada foto ya tenía.

    - Elegir para el informe una foto «por revisar» la hace pública (como la estrella).
    - Una foto reservada no puede ir al informe: marcarla reservada la saca de él.
    - `pie_actividad` (el pie propuesto por su actividad) solo llena pies vacíos."""
    nuevos = {**datos, **{k: v for k, v in cambios.items() if k in CLAVES_LOTE}}
    if cambios.get("seleccion") is True and nuevos.get("estado") == "revisar":
        nuevos["estado"] = "publica"
    if nuevos.get("estado") == "reservada":
        nuevos["seleccion"] = False
    for clave in ("pedidos", "instituciones"):
        if clave in cambios:
            nuevos[clave] = sorted({str(x).strip() for x in (cambios[clave] or []) if str(x).strip()})
        if (sumar or {}).get(clave):
            previas = nuevos.get(clave) or []
            nuevos[clave] = sorted({str(x).strip() for x in [*previas, *sumar[clave]] if str(x).strip()})
    if pie_actividad and not str(nuevos.get("pie") or "").strip():
        nuevos["pie"] = pie_actividad
    return nuevos


def nuevo_orden(actuales: list[str], primero: list[str]) -> list[str]:
    """`primero` (en ese orden) delante y el resto en el orden que tenía (pura)."""
    vistos = [c for c in dict.fromkeys(primero) if c in set(actuales)]
    return vistos + [c for c in actuales if c not in set(vistos)]


class LoteFotos(BaseModel):
    codigos: list[str] = Field(min_length=1, max_length=1000)
    cambios: dict = Field(default_factory=dict)
    # Listas que se SUMAN a las de cada foto (relacionar varias sin borrar lo que tenían).
    sumar: dict = Field(default_factory=dict)
    # Llenar los pies vacíos con el de su actividad.
    pie_de_actividad: bool = False
    # Pasar las fotos a la Fototeca (o sumarles el vínculo con la semana si ya estaban).
    fototeca: bool = False


@router.post("/{semana_id}/fotos-lote")
async def fotos_lote(
    semana_id: int,
    lote: LoteFotos,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    semana = await _semana(sesion, semana_id, bloquear=True)
    cambios = {k: v for k, v in lote.cambios.items() if k in CLAVES_LOTE}
    if "estado" in cambios and cambios["estado"] not in sr.ESTADOS_FOTO:
        raise HTTPException(422, f"Estado de foto no válido: {cambios['estado']}.")
    if "tipo" in cambios and cambios["tipo"] not in sr.TIPOS_FOTO:
        raise HTTPException(422, f"Tipo de foto no válido: {cambios['tipo']}.")
    actividades = {a.codigo: a for a in await _filas(sesion, semana_id, "actividades")}
    if cambios.get("actividad") and cambios["actividad"] not in actividades:
        raise HTTPException(422, f"La actividad {cambios['actividad']} no existe en esta semana.")
    pies: dict[str, str] = {}
    fotos = {f.codigo: f for f in await _filas(sesion, semana_id, "fotos")}
    faltan = [c for c in lote.codigos if c not in fotos]
    if faltan:
        raise HTTPException(404, f"No existen en esta semana: {', '.join(faltan[:10])}.")
    resumen = {"cambiadas": 0, "fototeca": {"nuevas": 0, "ya_estaban": 0, "sin_original": 0}}
    banco = _banco(semana) if lote.fototeca else None
    for codigo in dict.fromkeys(lote.codigos):
        fila = fotos[codigo]
        pie = None
        if lote.pie_de_actividad:
            act = str((cambios.get("actividad") or fila.datos.get("actividad")) or "")
            if act and act not in pies:
                pies[act] = await _pie_de(sesion, semana_id, act)
            pie = pies.get(act)
        datos = aplicar_lote(dict(fila.datos), cambios, pie, lote.sumar)
        if banco is not None:
            datos = await _vincular_fototeca(semana, banco, datos, usuario.id, resumen["fototeca"])
        if datos != fila.datos:
            _invalidar_foto(semana, fila.datos, datos)
            fila.datos = datos
            resumen["cambiadas"] += 1
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return resumen


class ReemplazoFoto(BaseModel):
    antes: str = Field(min_length=1, max_length=20)
    despues: str = Field(min_length=1, max_length=20)


@router.post("/{semana_id}/fotos-reemplazar")
async def fotos_reemplazar(
    semana_id: int,
    r: ReemplazoFoto,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Una foto del informe por otra, en un paso (2026-10-22): la nueva entra en el mismo lugar (orden, actividad y,
    si no tenía, el pie) y en las mismas menciones del informe (portada, evidencia, crónicas); la vieja sale del
    informe sin borrarse. Una reservada no puede entrar."""
    semana = await _semana(sesion, semana_id, bloquear=True)
    fotos = {f.codigo: f for f in await _filas(sesion, semana_id, "fotos")}
    vieja, nueva = fotos.get(r.antes), fotos.get(r.despues)
    if vieja is None or nueva is None or r.antes == r.despues:
        raise HTTPException(404, "Una de las dos fotos no está en esta semana.")
    if nueva.datos.get("estado") == "reservada":
        raise HTTPException(422, f"{r.despues} es reservada: no puede ir en el informe.")
    sale, entra = sr.datos_del_reemplazo(dict(vieja.datos), dict(nueva.datos))
    _invalidar_foto(semana, nueva.datos, entra)
    vieja.datos, nueva.datos = sale, entra
    vieja.orden, nueva.orden = nueva.orden, vieja.orden
    semana.informe = sr.citar_otra_foto(dict(semana.informe or {}), r.antes, r.despues)
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"ok": True}


async def _vincular_fototeca(semana: SemanaSR, banco: Path, datos: dict, usuario_id: int, cuenta: dict) -> dict:
    """La foto queda en la Mediateca con el vínculo a la semana (idempotente: por la huella; «medios.v2», con su sesión)
    y la fila guarda `fototeca_id`. Lo corregido en la Mediateca no se pisa."""

    vinculo = {"tipo": "semana", "id": semana.id, "codigo": datos.get("id"), "etiqueta": semana.codigo,
               "seleccion": bool(datos.get("seleccion")) or None}
    if datos.get("fototeca_id") and await fototeca.vincular(int(datos["fototeca_id"]), vinculo) is not None:
        cuenta["ya_estaban"] += 1
        return datos
    ruta = (banco / str(datos.get("origen") or "")).resolve()
    if not datos.get("origen") or not ruta.is_file():
        cuenta["sin_original"] += 1
        return datos
    try:
        foto, nueva = await fototeca.registrar_archivo(
            ruta, ruta.name, usuario_id, vinculo=vinculo,
            datos={"descripcion": str(datos.get("pie") or ""), "estado": fototeca.estado_desde_semana(datos.get("estado")),
                   "etiquetas": ["Semana de representación"]},
        )
    except Exception as e:  # noqa: BLE001 — la Fototeca es un añadido; el registro de la semana manda
        log.warning("La foto %s de %s no pasó a la Fototeca: %s", datos.get("id"), semana.codigo, e)
        cuenta["sin_original"] += 1
        return datos
    cuenta["nuevas" if nueva else "ya_estaban"] += 1
    return {**datos, "fototeca_id": foto["id"]}


class OrdenFotos(BaseModel):
    codigos: list[str] = Field(min_length=1, max_length=1000)


@router.post("/{semana_id}/fotos-ordenar")
async def fotos_ordenar(
    semana_id: int,
    orden: OrdenFotos,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Pone `codigos` delante, en ese orden (el orden del informe), y el resto detrás."""
    await _semana(sesion, semana_id, bloquear=True)
    fotos = await _filas(sesion, semana_id, "fotos")
    por_codigo = {f.codigo: f for f in fotos}
    for i, codigo in enumerate(nuevo_orden([f.codigo for f in fotos], orden.codigos), start=1):
        if por_codigo[codigo].orden != i:
            por_codigo[codigo].orden = i
    await _tocar(sesion, semana_id)
    await sesion.commit()
    return {"ok": True}


# La miniatura y la vista de la semana, de la caché de la Mediateca (2026-10-20): el original está
# en la Mediateca, así que su derivado por SHA-256 sirve a la semana, al visor y a Prensa a la vez,
# sin una carpeta `fotos/miniaturas` (con nombres por código) en cada expediente.
DERIVADO_MEDIATECA = {MINIATURA: "miniatura", "vistas": "vista"}


async def _reducida(sesion: AsyncSession, semana_id: int, codigo: str, carpeta: str, lado: int,
                    calidad: int, de_la_mediateca: bool = False) -> Path:
    """Una copia reducida del original (girada según EXIF): la de la caché de la Mediateca si el
    original es suyo; si no, en `fotos/<carpeta>/` del expediente (fuera de git). No se manda al
    celular el original de 5 MB."""
    semana = await _semana(sesion, semana_id)
    foto = await _fila(sesion, semana_id, "fotos", codigo)
    banco = _banco(semana).resolve()
    original = (banco / str(foto.datos.get("origen") or "")).resolve()
    mediateca = (_raiz_mediateca() or banco).resolve()
    permitidas = (banco, mediateca)
    if not any(b in original.parents for b in permitidas) or not original.is_file():
        raise HTTPException(404, "El original no está en el banco.")
    if de_la_mediateca and mediateca in original.parents and carpeta in DERIVADO_MEDIATECA:

        rel = original.relative_to(mediateca).as_posix()
        registro = await fototeca.huella_de_archivo(rel)
        if registro:
            return await asyncio.to_thread(fototeca.derivado, rel, registro, {}, DERIVADO_MEDIATECA[carpeta])
    cache = _carpeta_semana(semana) / "fotos" / carpeta / f"{codigo}.jpg"
    if not cache.is_file() or cache.stat().st_mtime < original.stat().st_mtime:
        cache.parent.mkdir(parents=True, exist_ok=True)
        r = await asyncio.to_thread(subprocess.run, [
            "magick", str(original) + "[0]", "-auto-orient", "-thumbnail", f"{lado}x{lado}>",
            "-quality", str(calidad), str(cache)], capture_output=True, timeout=60)
        if r.returncode != 0 or not cache.is_file():
            raise HTTPException(500, "No se pudo preparar la imagen.")
    return cache


@router.get("/{semana_id}/fotos/{codigo}/miniatura")
async def miniatura(
    semana_id: int,
    codigo: str,
    peticion: Request,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    """Miniatura para la cuadrícula (la de la Mediateca; 480 px si el original no es suyo)."""
    cache = await _reducida(sesion, semana_id, codigo, MINIATURA, 480, 78, de_la_mediateca=True)
    return enviar_archivo(cache, f"{codigo}.jpg", media_type="image/jpeg", peticion=peticion)


@router.get("/{semana_id}/fotos/{codigo}/vista")
async def vista(
    semana_id: int,
    codigo: str,
    peticion: Request,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    """Vista de 1600 px para el visor de la semana (2026-10-06)."""
    cache = await _reducida(sesion, semana_id, codigo, "vistas", 1600, 82, de_la_mediateca=True)
    return enviar_archivo(cache, f"{codigo}.jpg", media_type="image/jpeg", peticion=peticion)


# --- Generar el informe y registrarlo --------------------------------------------------


class Generar(BaseModel):
    edicion: str = "publica"
    # Las variantes de la edición pública: revista (2) y lectura en el celular (1). Por omisión solo la de dos columnas
    # (2026-11-12, Edison: la del celular, apagada; se pide cuando se activa en el editor).
    columnas: list[int] = Field(default_factory=lambda: [2])
    # Aprobar: fija la versión, el estado «aprobado» e incorpora el PDF al ISR.
    aprobar: bool = False
    version: str | None = None
    # Borrador en una versión NUEVA (0.2 → 0.3): los borradores anteriores quedan en salida/.
    nueva_version: bool = False


def _siguiente_menor(version: str) -> str:
    try:
        mayor, menor = (int(x) for x in str(version).split("."))
    except ValueError:
        return "0.1"
    return f"{mayor}.{menor + 1}"


def _estado_trabajo(semana_id: int) -> dict | None:
    t = TRABAJOS.get(semana_id)
    if not t:
        return None
    return {k: v for k, v in t.items() if k != "tarea"}


@router.get("/{semana_id}/automaticos")
async def automaticos(
    semana_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lo que el generador escribió solo en el último borrador (editables/automaticos.json, lib/control.py del
    generador): títulos y textos por defecto, cifras, la ruta, el párrafo del balance, los pedidos urgentes y, por día,
    el titular y la galería automáticos. El editor lo muestra junto a cada parte; vacío hasta la primera generación."""
    semana = await _semana(sesion, semana_id)
    ruta = _carpeta_semana(semana) / "editables" / "automaticos.json"
    try:
        return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else {}
    except (OSError, ValueError):
        return {}


@router.get("/{semana_id}/generacion")
async def generacion(semana_id: int, _: Usuario = Depends(usuario_actual)) -> dict:
    return _estado_trabajo(semana_id) or {"estado": "sin_generar"}


@router.post("/{semana_id}/generar")
async def generar(
    semana_id: int,
    datos: Generar,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Valida, exporta los YAML al expediente y lanza el generador EN SEGUNDO PLANO (tarda
    minutos); la web consulta `/generacion` hasta que termina."""
    if datos.edicion not in ("publica", "interna") or not set(datos.columnas) <= {1, 2} or not datos.columnas:
        raise HTTPException(422, "Edición o columnas no válidas.")
    if datos.aprobar and usuario.rol not in APRUEBAN:
        raise HTTPException(403, "Aprobar el informe corresponde al diputado o al administrador.")
    if datos.aprobar and datos.edicion != "publica":
        raise HTTPException(422, "Se aprueba la edición pública: es la que se entrega.")
    semana = await _semana(sesion, semana_id, bloquear=True)
    if TRABAJOS.get(semana_id, {}).get("estado") == "en_curso":
        raise HTTPException(409, "Ya se está generando el informe de esta semana.")
    try:
        cfg = sr.config_generador(config.mdd_ruta)
    except sr.ErrorSemana as error:
        raise HTTPException(503, str(error))
    if datos.aprobar and not semana.documento_id:
        # El ISR toma el número de su semana y la serie no admite huecos: se comprueba
        # ANTES de generar (minutos) y no al registrar, cuando ya no hay vuelta atrás.
        await _exigir_correlativo(sesion, semana.numero)
    if datos.aprobar:
        version = (datos.version or "").strip()
        if not re.match(r"^\d+\.\d+$", version) or int(version.split(".")[0]) < 1:
            raise HTTPException(422, "La versión aprobada es 1.0 o mayor (p. ej. 1.0, 1.1).")
        semana.informe = {**(semana.informe or {}), "version": version, "estado": "aprobado",
                          "fecha_documento": date.today().isoformat()}
        semana.expediente = {**(semana.expediente or {}), "informe_aprobado": {
            "version": version, "fecha": date.today().isoformat(),
            "archivo": f"salida/ISR-{semana.numero:02d}_{semana.carpeta[:7]}_v{version}.pdf"}}
        semana.estado = "hecho"
    else:
        # Un borrador nunca se escribe con el nombre de una versión aprobada: tras aprobar,
        # «Generar borrador» abre la siguiente (1.0 → 1.1-borrador) y el PDF aprobado de
        # salida/ queda intacto, igual que el registrado en la gestión documental.
        inf = dict(semana.informe or {})
        version = str(inf.get("version") or "0.1")
        if datos.nueva_version or inf.get("estado") in ("aprobado", "hecho", "publicado"):
            version = _siguiente_menor(version)
        semana.informe = {**inf, "version": version, "estado": "borrador" if datos.edicion == "publica" else inf.get("estado", "borrador")}
        if datos.edicion == "interna" and inf.get("estado") in ("aprobado", "hecho", "publicado"):
            semana.informe = {**inf, "version": inf.get("version"), "estado": inf.get("estado")}
    e = await estructura(sesion, semana)
    errores = sr.validar(e, cfg)
    if errores:
        await sesion.rollback()
        raise HTTPException(422, {"codigo": "datos_incompletos", "errores": errores})
    if datos.aprobar:
        faltan = sr.pendientes(e["informe"], _plantilla_informe())
        if faltan:
            await sesion.rollback()
            raise HTTPException(422, {"codigo": "textos_pendientes", "errores": [
                f"Falta escribir «{c}» (sigue el texto de la plantilla)." for c in faltan]})
    sr.escribir(_carpeta_semana(semana), e)
    semana.version_contenido += 1
    await sesion.commit()
    TRABAJOS[semana_id] = {"estado": "en_curso", "inicio": datetime.now().isoformat(timespec="seconds"),
                           "edicion": datos.edicion, "columnas": datos.columnas, "aprobar": datos.aprobar,
                           "pdfs": [], "avisos": [], "registro": "", "error": None, "isr": None}
    TRABAJOS[semana_id]["tarea"] = asyncio.create_task(
        _trabajo(semana_id, semana.carpeta, datos, usuario.id))
    # La versión de los textos subió (se fijaron versión y estado): la pestaña que guardó la toma y no choca consigo.
    return {"estado": "en_curso", "version": semana.version_contenido}


async def _exigir_correlativo(sesion: AsyncSession, numero: int) -> None:
    ultimo = (await sesion.execute(
        text("SELECT ultimo FROM contadores WHERE despacho_id = 1 AND serie = :serie AND periodo = :periodo"),
        {"serie": TIPOS["informe_sr"]["serie"], "periodo": config.periodo},
    )).scalar_one_or_none() or 0
    if numero != ultimo + 1:
        falta = f"ISR-{ultimo + 1:02d}" if numero > ultimo + 1 else f"ISR-{numero:02d} ya está registrado"
        raise HTTPException(409, (
            f"El ISR-{numero:02d} no puede registrarse todavía: la serie va en el {ultimo:02d}. "
            f"Registre antes el {falta} desde su semana (o, si ya está, abra su documento)."
            if numero > ultimo + 1 else
            f"El {falta} en la gestión documental, pero esta semana no lo tiene enlazado."))


async def _trabajo(semana_id: int, carpeta: str, datos: Generar, usuario_id: int) -> None:
    """Genera las variantes pedidas. Un BORRADOR queda «listo» en cuanto sale el de dos columnas (el que se revisa,
    2026-11-12: Guardar genera el borrador y no se espera al del celular); el del celular sigue después y se informa en
    `celular`. Al aprobar se esperan las dos: el ISR se registra con el PDF final."""
    t = TRABAJOS[semana_id]
    variantes = sorted(datos.columnas, reverse=True)
    try:
        async with generador_sr.candado(carpeta):
            for i, columnas in enumerate(variantes):
                if i and not datos.aprobar:
                    t["celular"] = "en_curso"
                try:
                    r = await generador_sr.generar(raiz_informes_sr(), carpeta, datos.edicion, columnas)
                except Exception as error:
                    if i and not datos.aprobar:  # el borrador de dos columnas ya está: solo falló el del celular
                        t["celular"] = "error"
                        t["error_celular"] = str(getattr(error, "detail", None) or error)
                        break
                    raise
                t["pdfs"].append(r["pdf"])
                # Las dos variantes avisan lo mismo (fotos): una vez basta.
                t["avisos"] = list(dict.fromkeys(t["avisos"] + r["avisos"]))
                t["registro"] = r["registro"]
                if i and not datos.aprobar:
                    t["celular"] = "listo"
                if not datos.aprobar and i == 0:
                    t["estado"] = "listo"
                    t["fin"] = datetime.now().isoformat(timespec="seconds")
        if datos.aprobar:
            t["isr"] = await _registrar_isr(semana_id, usuario_id, t["pdfs"][0])
        t["estado"] = "listo"
    except Exception as error:  # el error se muestra en la web tal cual
        t["estado"] = "error"
        t["error"] = str(getattr(error, "detail", None) or error)
    finally:
        t["fin"] = datetime.now().isoformat(timespec="seconds")
        if datos.aprobar:
            await _avisar_aprobado(semana_id, usuario_id, t)


# El informe APROBADO se cuenta en el tema «Semana de representación» con su PDF, para revisarlo y corregirlo
# (2026-11-10, Edison: «solo cuando lo ponga en aprobado en Qillqa, no cuando esté como borrador»). Se emite al terminar
# la generación que aprobó (antes no hay PDF): con el PDF si salió; sin él, el aviso dice que no se pudo generar. Un aviso
# por aprobación: la clave lleva la versión y el inicio de esa generación. Un borrador o la edición interna no emiten.


def datos_informe_aprobado(semana: SemanaSR, trabajo: dict, usuario_id: int | None) -> tuple[dict, str]:
    """(datos, clave) del evento «sr.informe_aprobado» (puro). `trabajo` es el de TRABAJOS al terminar."""
    exp = semana.expediente or {}
    inf = semana.informe or {}
    periodo = exp.get("periodo") or {}
    texto_periodo = str(inf.get("periodo_texto") or "").strip() or " al ".join(
        x for x in (str(periodo.get("inicio") or ""), str(periodo.get("fin") or "")) if x)
    version = str(inf.get("version") or (exp.get("informe_aprobado") or {}).get("version") or "")
    pdfs = list(trabajo.get("pdfs") or [])
    isr = trabajo.get("isr") or {}
    datos = {
        "semana": semana.id, "codigo": semana.codigo, "tema": str(exp.get("tema") or ""),
        "isr": str(isr.get("codigo") or f"ISR-{semana.numero:02d}"), "periodo": texto_periodo, "version": version,
        "pdf": pdfs[0] if pdfs else "", "aprobo_id": usuario_id,
        "error": "" if pdfs else str(trabajo.get("error") or "El PDF no se generó.")[:300],
    }
    return datos, f"sr:{semana.id}:informe:aprobado:v{version}:{trabajo.get('inicio') or ''}"


async def _avisar_aprobado(semana_id: int, usuario_id: int | None, trabajo: dict) -> None:
    """Emite «sr.informe_aprobado» en su propia sesión. Nunca falla: la aprobación ya está hecha."""
    try:
        async with SesionQillqasqa() as sesion:
            semana = await sesion.get(SemanaSR, semana_id)
            if semana is None:
                return
            datos, clave = datos_informe_aprobado(semana, trabajo, usuario_id)
            await qillqasqa_eventos.emitir(sesion, "sr.informe_aprobado", f"sr:{semana_id}", datos, clave=clave,
                                           usuario_id=usuario_id)
            await sesion.commit()
    except Exception:  # noqa: BLE001
        log.warning("No se pudo contar en el chat el informe aprobado de la semana %s.", semana_id, exc_info=True)


async def _registrar_isr(semana_id: int, usuario_id: int, pdf: str) -> dict:
    """El PDF aprobado entra a la gestión documental como el ISR de la semana (serie ISR,
    número = número de la semana), por la misma puerta que un documento elaborado fuera:
    `incorporacion.incorporar`. Si ya estaba, se reemplaza su PDF (una nueva versión
    aprobada); la firma, el cargo y el STD siguen allí."""
    async with SesionQillqasqa() as sesion:
        semana = await _semana(sesion, semana_id, bloquear=True)
        from qillqasqa import puertos

        usuario = await puertos.cuenta(usuario_id)
        ruta = _carpeta_semana(semana) / "salida" / pdf
        contenido = ruta.read_bytes()
        exp = semana.expediente or {}
        periodo = exp.get("periodo") or {}
        inf = semana.informe or {}
        campos = {
            "asunto": str(inf.get("titulo_documento") or f"Informe de Semana de Representación N.º {semana.numero:02d}"),
            "expediente_sr": semana.codigo,
            "periodo_sr": str(inf.get("periodo_texto") or f"{periodo.get('inicio', '')} al {periodo.get('fin', '')}"),
            "ambito": str(inf.get("ambito_texto") or ", ".join((exp.get("ambito") or {}).get("provincias") or [])),
            "fecha": date.today().isoformat(),
            "sumilla": f"ISR-{semana.numero:02d} {exp.get('tema') or ''}".strip(),
        }
        if semana.documento_id:
            doc = (await sesion.execute(select(Documento).where(Documento.id == semana.documento_id))).scalar_one()
            await incorporacion.reemplazar_pdf(sesion, doc, usuario, contenido, pdf)
        else:
            doc = await incorporacion.incorporar(sesion, usuario, "informe_sr", semana.numero, campos,
                                                 contenido, nombre_origen=pdf)
            semana = await _semana(sesion, semana_id, bloquear=True)
            semana.documento_id = doc.id
            await sesion.commit()
        # El expediente se vuelve a exportar: ahora lleva el número del ISR (entrega.numero_qillqa).
        semana = await _semana(sesion, semana_id)
        sr.escribir(_carpeta_semana(semana), await estructura(sesion, semana))
        return {"id": doc.id, "codigo": _codigo_doc(doc)}



class RegistrarIsr(BaseModel):
    pdf: str


@router.post("/{semana_id}/registrar-isr")
async def registrar_isr(
    semana_id: int,
    datos: RegistrarIsr,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Registra en la gestión documental un PDF APROBADO que ya está en `salida/`, sin
    regenerarlo. Es el caso del ISR-01: su PDF aprobado es una edición a mano de los
    editables que el generador no reproduce idéntica (expediente.yaml → notas)."""
    if usuario.rol not in APRUEBAN:
        raise HTTPException(403, "Registrar el informe aprobado corresponde al diputado o al administrador.")
    semana = await _semana(sesion, semana_id)
    p = informes_sr.RE_PDF.match(datos.pdf)
    if not p or p.group(8) or (p.group(6) or "") not in ("",):
        raise HTTPException(422, "Elija la versión aprobada (sin «borrador» ni «revision») de la edición pública.")
    if not (_carpeta_semana(semana) / "salida" / datos.pdf).is_file():
        raise HTTPException(404, "Ese PDF no está en la carpeta de salida de la semana.")
    if not semana.documento_id:
        await _exigir_correlativo(sesion, semana.numero)
    await sesion.commit()
    return await _registrar_isr(semana_id, usuario.id, datos.pdf)


# --- Vista previa (mientras se escriben los textos) -------------------------------------


class VistaPrevia(BaseModel):
    # Los textos del informe AÚN SIN GUARDAR (los de la pestaña «Textos del informe»).
    informe: dict | None = None
    columnas: int = 2


def _carpeta_vista(semana: SemanaSR, usuario: Usuario) -> Path:
    """Como la vista previa de los proyectos de ley: una por persona, dentro de `editables/`
    del expediente (fuera de git, regenerable). Nunca toca `salida/`: los PDF de la semana y
    sus nombres siguen siendo solo los que se generan a propósito."""
    return _carpeta_semana(semana) / "editables" / "vista-previa" / f"u{usuario.id}" / semana.carpeta


def _prestar_fotos(origen: Path, destino: Path) -> None:
    """Las fotos ya preparadas de la semana (`fotos/seleccion/`) se enlazan, no se rehacen:
    la vista previa tarda lo que tarda LuaLaTeX. La portada se copia, porque el generador la
    reescribe en su sitio y un enlace la cambiaría también en el expediente."""
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    if not origen.is_dir():
        return
    for f in origen.iterdir():
        if not f.is_file():
            continue
        if f.name in ("portada.jpg", ".portada_id"):
            shutil.copy2(f, destino / f.name)
            continue
        try:
            (destino / f.name).hardlink_to(f)
        except OSError:
            shutil.copy2(f, destino / f.name)


@router.post("/{semana_id}/vista-previa")
async def vista_previa(
    semana_id: int,
    datos: VistaPrevia,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Compone el informe TAL COMO VA, con los textos sin guardar si vienen. No es una
    versión: no cambia la semana, no escribe sus YAML ni `salida/`, no numera."""
    semana = await _semana(sesion, semana_id)
    try:
        cfg = sr.config_generador(config.mdd_ruta)
    except sr.ErrorSemana as error:
        raise HTTPException(503, str(error))
    e = await estructura(sesion, semana)
    if datos.informe:
        e["informe"] = {**e["informe"], **{k: v for k, v in datos.informe.items() if k not in ("version", "estado")}}
    errores = sr.validar(e, cfg)
    if errores:
        raise HTTPException(422, {"codigo": "datos_incompletos", "errores": errores})
    destino = _carpeta_vista(semana, usuario)
    seleccion = _carpeta_semana(semana) / "fotos" / "seleccion"
    # Nada que guardar: se suelta la sesión mientras compila (ojo: tras esto `semana` está
    # caducada; todo lo que hace falta de ella se calculó arriba).
    await sesion.rollback()
    async with generador_sr.candado(str(destino)):
        destino.mkdir(parents=True, exist_ok=True)
        sr.escribir(destino, e)
        _prestar_fotos(seleccion, destino / "fotos" / "seleccion")
        try:
            r = await generador_sr.generar(raiz_informes_sr(), str(destino), "publica",
                                           2 if datos.columnas != 1 else 1)
        except generador_sr.ErrorGenerador as error:
            raise HTTPException(422, {"codigo": "generador", "mensaje": "No se pudo armar la vista previa.",
                                      "errores": [str(error)]})
        pdf = destino.parent / "vista-previa.pdf"
        shutil.move(str(destino / "salida" / r["pdf"]), pdf)
    from qillqasqa.servicios.pdf import contar_paginas

    return {"paginas": contar_paginas(pdf), "avisos": r["avisos"], "marca": int(pdf.stat().st_mtime * 1000)}


@router.get("/{semana_id}/vista-previa")
async def ver_vista_previa(
    semana_id: int,
    peticion: Request,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    semana = await _semana(sesion, semana_id)
    ruta = _carpeta_vista(semana, usuario).parent / "vista-previa.pdf"
    if not ruta.is_file():
        raise HTTPException(404, "Aún no hay vista previa.")
    return enviar_archivo(ruta, f"ISR-{semana.numero:02d}_vista-previa.pdf", peticion=peticion)

# Las rutas genéricas de las listas van AL FINAL: registradas antes, `/{semana_id}/{lista}`
# capturaría `/generar` y `/fotos-subir` (Starlette prueba las rutas en orden).
router.add_api_route("/{semana_id}/{lista}", agregar, methods=["POST"])
router.add_api_route("/{semana_id}/{lista}/{codigo}", cambiar, methods=["PUT"])
router.add_api_route("/{semana_id}/{lista}/{codigo}", quitar, methods=["DELETE"])


# --- pegar el registro de una jornada (2026-10-12; servicios/pegado, bloque `registro-representacion`) ---


class PegarSemana(BaseModel):
    texto: str = Field(min_length=1, max_length=60000)


def _casar_vocabulario(valor: str | None, opciones: list[dict]) -> tuple[str | None, bool]:
    """→ (valor del vocabulario, casó). Por clave o por etiqueta, sin tildes ni mayúsculas."""
    from qillqasqa.servicios.lectura_documental import normalizar

    n = normalizar(str(valor or "")).strip()
    if not n:
        return None, True
    for o in opciones:
        if normalizar(o["valor"]) == n or normalizar(o["etiqueta"]) == n:
            return o["valor"], True
    parciales = [o["valor"] for o in opciones if len(n) >= 4 and (n in normalizar(o["etiqueta"]) or normalizar(o["etiqueta"]) in n)]
    if len(parciales) == 1:  # «visita» casa con varias clases de visita: que elija la persona
        return parciales[0], True
    return str(valor), False


@router_pegar.post("/{semana_id}/pegar")
async def pegar(
    semana_id: int,
    datos: PegarSemana,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El resultado del prompt de la Semana de representación pegado (bloque
    `registro-representacion`) → vista previa: cada actividad y cada pedido listos para
    `POST /{id}/actividades` y `/pedidos`, con lo que ya está registrado marcado como
    existente (misma fecha y título parecido; mismo pedido), los vocabularios casados
    (tipo, sector, prioridad), el responsable casado con el equipo y las fechas fuera del
    recorrido avisadas. No escribe nada."""
    from qillqasqa.servicios.lectura_documental import normalizar, similitud
    from qillqasqa.puertos import pegado as svc_pegado   # el pegado es de la plataforma (Q4c)

    if usuario.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")
    semana = await _semana(sesion, semana_id)
    le = svc_pegado.interpretar(datos.texto, ("registro-representacion",))
    if not le.valido:
        raise HTTPException(422, {"codigo": "pegado_invalido", "errores": le.errores, "avisos": le.avisos,
                                  "formatos": [f for f in svc_pegado.formatos() if f["tipo"] == "registro-representacion"]})
    try:
        voc = sr.vocabularios(config.mdd_ruta)
    except sr.ErrorSemana:
        voc = {"sectores": [], "tipos_actividad": [], "prioridades": []}
    dias = {str(d.get("fecha")) for d in ((semana.resto or {}).get("actividades") or {}).get("dias") or []}
    actividades_db = await _filas(sesion, semana.id, "actividades")
    pedidos_db = await _filas(sesion, semana.id, "pedidos")
    from qillqasqa import puertos

    equipo = await puertos.cuentas(solo_activas=True)
    nombres_equipo = {normalizar(u.nombre_completo or ""): u.nombre_completo for u in equipo}
    nombres_equipo.update({normalizar(u.nombre_usuario or ""): u.nombre_completo for u in equipo if u.nombre_usuario})

    def responsable_de(nombre: str | None) -> tuple[str, bool]:
        n = normalizar(nombre or "")
        if not n:
            return "", True
        if n in nombres_equipo:
            return nombres_equipo[n], True
        parciales = [v for k, v in nombres_equipo.items() if len(n) >= 6 and (n in k or k in n)]
        if len(parciales) == 1:
            return parciales[0], True
        # Sin nadie por lo escrito, el criterio común (otro orden, alguna palabra de menos; 2026-11-12), si es UNO.
        comun = None if parciales else casar_nombre(nombre, sorted(set(nombres_equipo.values())))
        return (comun, True) if comun else (str(nombre), False)

    actividades = []
    for i, a in enumerate(le.valores.get("actividades") or [], 1):
        tipo, ok_tipo = _casar_vocabulario(a.get("tipo"), voc["tipos_actividad"])
        sector, ok_sector = _casar_vocabulario(a.get("sector"), voc["sectores"])
        avisos = []
        if dias and a.get("fecha") not in dias:
            avisos.append(f"La fecha {a.get('fecha')} no es un día del recorrido ({', '.join(sorted(dias))}).")
        if not ok_tipo:
            avisos.append(f"Tipo «{a.get('tipo')}» no está en el vocabulario; elija uno al editar.")
        if not ok_sector:
            avisos.append(f"Sector «{a.get('sector')}» no está en el vocabulario; elija uno al editar.")
        existente = next((x for x in actividades_db if str(x.datos.get("fecha")) == a.get("fecha")
                          and similitud(str(x.datos.get("titulo") or ""), a.get("titulo") or "") >= 0.6), None)
        fila = {
            "titulo": a.get("titulo"), "fecha": a.get("fecha"), "tipo": tipo if ok_tipo else None, "sector": sector if ok_sector else None,
            "hora_inicio": a.get("hora_inicio"), "hora_fin": a.get("hora_fin"), "lugar": a.get("lugar"), "localidad": a.get("localidad"),
            "distrito": a.get("distrito"), "provincia": a.get("provincia"), "participantes": a.get("participantes") or [],
            "contexto": a.get("contexto"), "hallazgos": a.get("hallazgos") or [], "documentos": a.get("documentos") or [],
            "observaciones": a.get("observaciones"), "pedidos": [], "fotos": [],
        }
        actividades.append({"n": i, "ref": a.get("codigo") or f"A-{i:02d}", "datos": fila, "avisos": avisos,
                            "existente": {"codigo": existente.codigo, "titulo": existente.datos.get("titulo")} if existente else None,
                            "estado": "existente" if existente else "nuevo"})
    refs = {x["ref"]: x for x in actividades}
    pedidos = []
    for i, p in enumerate(le.valores.get("pedidos") or [], 1):
        avisos = []
        prioridad, ok_pri = _casar_vocabulario(p.get("prioridad_propuesta"), [{"valor": x, "etiqueta": x} for x in voc["prioridades"]])
        if not ok_pri:
            avisos.append(f"Prioridad «{p.get('prioridad_propuesta')}» no está entre {', '.join(voc['prioridades'])}.")
        responsable, ok_resp = responsable_de(p.get("responsable"))
        if not ok_resp:
            avisos.append(f"Responsable «{p.get('responsable')}» no es nadie del equipo; se deja como texto.")
        ref = p.get("actividad") or ""
        # La referencia apunta primero a una actividad DEL BLOQUE (A-01 del pegado); solo si el bloque
        # no la define se busca entre las ya registradas por su código.
        act = refs.get(ref)
        act_existente = None if act else next((x.codigo for x in actividades_db if x.codigo == ref), None)
        if not act and not act_existente:
            avisos.append(f"La actividad «{ref}» no está en el bloque ni en la semana: el pedido queda sin actividad.")
        existente = next((x for x in pedidos_db if similitud(str(x.datos.get("pedido") or ""), p.get("pedido") or "") >= 0.6), None)
        fila = {
            "actividad": act_existente or (act["existente"]["codigo"] if act and act["existente"] else None),
            "pedido": p.get("pedido"), "entidades": p.get("entidades") or [], "entidades_texto": p.get("entidades_texto"),
            "actuacion": p.get("actuacion"), "prioridad_propuesta": prioridad if ok_pri else None, "responsable": responsable or None,
            "plazo": p.get("plazo"), "estado": "registrado",
            "observaciones": "\n".join(x for x in [p.get("observaciones") or "", *(f"Quién lo pidió: {p['quien']}" for _ in [0] if p.get("quien")),
                                                  *(["Afirmaciones a verificar: " + "; ".join(p["afirmaciones_a_verificar"])] if p.get("afirmaciones_a_verificar") else [])] if x) or None,
        }
        pedidos.append({"n": i, "ref": p.get("codigo") or f"P-{i:03d}", "actividad_ref": ref, "datos": fila, "avisos": avisos,
                        "existente": {"codigo": existente.codigo} if existente else None, "estado": "existente" if existente else "nuevo"})
    return {"lectura": le.como_dict(), "actividades": actividades, "pedidos": pedidos, "resto": le.resto}
