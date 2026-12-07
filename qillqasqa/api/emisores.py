"""EMISORES (2026-10-29): quién emite los documentos con las plantillas de la entidad. Ver servicios/emisores.py.

Cualquier cuenta los lista (para elegir «Emite» al redactar); solo el administrador los crea, los edita, los desactiva,
sube sus piezas gráficas (logo, escudo, sello, marca de agua) y pide la vista previa. La fila principal es el despacho:
se edita igual, pero no se desactiva ni cambia de código.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.config import config
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.latex.compilador import compilar_en_carpeta
from qillqasqa.modelos import Documento, Emisor
from qillqasqa.servicios import emisores as svc
from qillqasqa.servicios import numeracion
from qillqasqa.servicios.catalogos_legislativos import perfil
from qillqasqa.tipos import TIPOS, tipo_config
from tiqsi.puertos import Usuario, solo_administrador, usuario_actual
from tiqsi.web import enviar_archivo

router = APIRouter(prefix="/api/emisores", tags=["emisores"])

# Lo más grande que se acepta de una imagen subida, y el lado mayor con que se guarda.
_MAX_BYTES = 8 * 1024 * 1024
_LADO = 1600


class DatosEmisor(BaseModel):
    codigo: str = Field(default="", max_length=4)
    nombre: str = Field(default="", max_length=300)
    activo: bool = True
    datos: dict = Field(default_factory=dict)


def _tipos_admitidos() -> list[dict]:
    return [{"codigo": c, "nombre": t["nombre"]} for c, t in TIPOS.items() if svc.admite_emisor(t)]


@router.get("")
async def listar(_: Usuario = Depends(usuario_actual)) -> dict:
    """Los emisores (el despacho primero) y los tipos que admiten otro emisor."""
    return {"emisores": svc.lista(), "tipos": _tipos_admitidos()}


async def _congelar_numeros(sesion: AsyncSession) -> int:
    """Antes de cambiar cómo se imprime un número: los documentos ya numerados que aún lo componen al vuelo guardan
    el suyo (documentos.numero_impreso), con la identidad vigente. Así el cambio rige solo para lo que se numere
    después. Devuelve cuántos se congelaron."""
    docs = (await sesion.execute(select(Documento).where(
        Documento.numero.is_not(None), Documento.numero_impreso.is_(None), Documento.origen != "framework",
    ))).scalars().all()
    for doc in docs:
        doc.numero_impreso = numeracion.numero_mostrado(doc)
    return len(docs)


async def _guardar(sesion: AsyncSession, e: Emisor, datos: DatosEmisor) -> dict:
    codigo = "" if e.principal else datos.codigo.strip().upper()
    try:
        limpio = svc.validar(codigo, datos.nombre, datos.datos, bool(e.principal))
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    # Las piezas gráficas se cambian por su propia ruta (subir/quitar): aquí se conservan.
    for clave in svc.ARCHIVOS:
        limpio.pop(clave, None)
        if (e.datos or {}).get(clave):
            limpio[clave] = e.datos[clave]
    if not e.principal:
        repetido = (await sesion.execute(select(Emisor.id).where(
            Emisor.codigo == codigo, Emisor.id != (e.id or 0)))).first()
        if repetido:
            raise HTTPException(409, f"Ya hay un emisor con el código {codigo}.")
        if e.id and e.codigo != codigo:
            numerados = (await sesion.execute(select(func.count()).select_from(Documento).where(
                Documento.emisor_id == e.id))).scalar()
            if numerados:
                raise HTTPException(409, "El código no cambia cuando el emisor ya tiene documentos: su serie es la de "
                                         "esos documentos. Cree otro emisor si necesita otra serie.")
    # Cambia la forma del número: lo ya numerado se congela antes, con la caché aún vieja (la del principal rige
    # también para los emisores que la heredan, por eso se congelan todos).
    if e.id and svc.cambia_numero(e.datos or {}, limpio):
        await _congelar_numeros(sesion)
    e.codigo = codigo
    e.nombre = datos.nombre.strip()
    e.activo = True if e.principal else datos.activo
    e.datos = limpio
    sesion.add(e)
    await sesion.commit()
    await svc.recargar(sesion)
    return next(v for v in svc.lista() if v["id"] == e.id)


@router.post("", status_code=201)
async def crear(datos: DatosEmisor, _: Usuario = Depends(solo_administrador),
                sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    return await _guardar(sesion, Emisor(principal=False), datos)


async def _emisor(sesion: AsyncSession, emisor_id: int) -> Emisor:
    e = await sesion.get(Emisor, emisor_id)
    if e is None:
        raise HTTPException(404, "El emisor no existe.")
    return e


@router.put("/{emisor_id}")
async def actualizar(emisor_id: int, datos: DatosEmisor, _: Usuario = Depends(solo_administrador),
                     sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    return await _guardar(sesion, await _emisor(sesion, emisor_id), datos)


@router.delete("/{emisor_id}")
async def eliminar(emisor_id: int, _: Usuario = Depends(solo_administrador),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Solo un emisor sin documentos; con documentos, se desactiva (sus documentos siguen siendo suyos)."""
    e = await _emisor(sesion, emisor_id)
    if e.principal:
        raise HTTPException(409, "El despacho no se elimina.")
    usados = (await sesion.execute(select(func.count()).select_from(Documento).where(
        Documento.emisor_id == e.id))).scalar()
    if usados:
        raise HTTPException(409, f"Tiene {usados} documento(s): desactívelo en lugar de eliminarlo.")
    await sesion.delete(e)
    await sesion.commit()
    await svc.recargar(sesion)
    return {"ok": True}


def _preparar_imagen(contenido: bytes, clave: str, opacidad: float) -> bytes:
    """La imagen subida, validada y normalizada a PNG con transparencia. La marca de agua lleva la opacidad HORNEADA
    en el PNG, como las del marco (el PDF no usa transparencias; marco_documental/CLAUDE.md)."""
    from PIL import Image, UnidentifiedImageError

    try:
        imagen = Image.open(io.BytesIO(contenido))
        imagen.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(422, "El archivo no es una imagen (PNG o JPG).") from None
    imagen = imagen.convert("RGBA")
    imagen.thumbnail((_LADO, _LADO))
    if clave == "marca":
        alfa = imagen.getchannel("A").point(lambda a: round(a * opacidad))
        imagen.putalpha(alfa)
    salida = io.BytesIO()
    imagen.save(salida, "PNG", optimize=True)
    return salida.getvalue()


@router.post("/{emisor_id}/archivo/{clave}")
async def subir_archivo(emisor_id: int, clave: str, archivo: UploadFile, opacidad: float = Form(0.10),
                        _: Usuario = Depends(solo_administrador),
                        sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Sube el logo, el escudo, el sello o la marca de agua del emisor (fuera del repo: servicios/emisores.py)."""
    if clave not in svc.ARCHIVOS:
        raise HTTPException(404, "Pieza desconocida: logo, escudo, sello o marca.")
    e = await _emisor(sesion, emisor_id)
    contenido = await archivo.read(_MAX_BYTES + 1)
    if len(contenido) > _MAX_BYTES:
        raise HTTPException(413, "La imagen pasa de 8 MB.")
    png = _preparar_imagen(contenido, clave, max(0.02, min(1.0, opacidad)))
    carpeta = svc.carpeta_archivos(None if e.principal else e.id)
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / f"{clave}.png").write_bytes(png)
    e.datos = {**(e.datos or {}), clave: f"{clave}.png"}
    await sesion.commit()
    await svc.recargar(sesion)
    return next(v for v in svc.lista() if v["id"] == e.id)


@router.delete("/{emisor_id}/archivo/{clave}")
async def quitar_archivo(emisor_id: int, clave: str, _: Usuario = Depends(solo_administrador),
                         sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Quita una pieza: el emisor vuelve a la de la entidad (o, el despacho, a la del perfil). El archivo no se borra
    del disco: queda para recuperarlo."""
    if clave not in svc.ARCHIVOS:
        raise HTTPException(404, "Pieza desconocida: logo, escudo, sello o marca.")
    e = await _emisor(sesion, emisor_id)
    e.datos = {k: v for k, v in (e.datos or {}).items() if k != clave}
    await sesion.commit()
    await svc.recargar(sesion)
    return next(v for v in svc.lista() if v["id"] == e.id)


@router.get("/{emisor_id}/archivo/{clave}")
async def ver_archivo(emisor_id: int, clave: str, peticion: Request, _: Usuario = Depends(usuario_actual),
                      sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)):
    e = await _emisor(sesion, emisor_id)
    nombre = (e.datos or {}).get(clave) if clave in svc.ARCHIVOS else None
    ruta = svc.carpeta_archivos(None if e.principal else e.id) / (nombre or "")
    if not nombre or not ruta.is_file():
        raise HTTPException(404, "Sin esa pieza.")
    return enviar_archivo(ruta, f"{clave}.png", "image/png", peticion)


# Un documento de muestra para la vista previa: el texto dice qué es, para que nadie lo tome por uno real.
_CUERPO_MUESTRA = {"type": "doc", "content": [
    {"type": "paragraph", "content": [{"type": "text", "text": (
        "Esta es una vista previa del formato: así salen el membrete, el número, la firma, el sello y el pie de los "
        "documentos de este emisor. El texto y el destinatario son de muestra.")}]},
    {"type": "paragraph", "content": [{"type": "text", "text": (
        "Todo lo demás (márgenes, letra, espacios y ajustes de formato) es el formato de la entidad para este tipo de "
        "documento: una mejora de la entidad se ve aquí sin tocar nada.")}]},
]}


def _carpeta_vista(emisor_id: int, tipo: str) -> Path:
    base = Path(config.xdg_cache_home) if config.xdg_cache_home else Path.home() / ".cache"
    return base / "qillqa" / "emisores-vista" / f"{emisor_id}-{tipo}"


@router.get("/{emisor_id}/vista-previa")
async def vista_previa(emisor_id: int, peticion: Request, tipo: str = "oficio",
                       _: Usuario = Depends(solo_administrador),
                       sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)):
    """Un documento de muestra del tipo pedido con lo GUARDADO del emisor, compilado aparte (fuera del archivo
    documental, en el caché) con las plantillas y el formato predeterminado de la entidad."""
    from qillqasqa.api.ajustes import formato_defecto

    e = await _emisor(sesion, emisor_id)
    cfg = tipo_config(tipo)
    if cfg["codigo"] != tipo or not svc.admite_emisor(cfg):
        raise HTTPException(422, "Ese tipo no admite otro emisor.")
    eid = None if e.principal else e.id
    campos = {"lugar": config.lugar, "fecha": date.today().isoformat(),
              **await formato_defecto(sesion, tipo),
              "destinatario_tratamiento": "Señor:", "destinatario_nombre": "Nombre Apellido",
              "destinatario_cargo": "Cargo del destinatario", "para": "Nombre Apellido", "de": "Nombre Apellido",
              "asunto": "Vista previa del formato", "sumilla_solicito": "SOLICITO: vista previa del formato",
              "destinatario_institucion": "Institución", "organo": "Órgano", "clase_sesion": "Ordinaria",
              "presidente_nombre": "Nombre Apellido", "secretario_nombre": "Nombre Apellido"}
    tcfg = dict(svc.cfg_documento(cfg, eid), metadata_emisor=svc.metadata(eid, perfil()))
    carpeta = _carpeta_vista(emisor_id, tipo)
    carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.glob("*.pdf"):
        viejo.unlink()
    svc.copiar_archivos(eid, carpeta)
    resultado = await compilar_en_carpeta(carpeta, cfg["clase"], cfg["tipodoc"], campos, _CUERPO_MUESTRA, 1, [],
                                          None, tipo_cfg=tcfg)
    if not resultado.exito or resultado.ruta_pdf is None:
        raise HTTPException(500, f"La vista previa no compiló: {resultado.mensaje}")
    return enviar_archivo(resultado.ruta_pdf, f"vista-previa-{tipo}.pdf", "application/pdf", peticion)
