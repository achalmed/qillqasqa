"""ETIQUETAS de los documentos (2026-10-29): el catálogo. Ver servicios/etiquetado.py.

Cualquier cuenta del equipo las lista y crea (el invitado solo las ve); cambiar su nombre, grupo o color y retirarlas,
también el equipo: son de trabajo, no de archivo. Retirar no las quita de los documentos: dejan de mostrarse.
Las de un documento se ponen con `PUT /api/documentos/{id}/etiquetas`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import EtiquetaDocumento
from qillqasqa.servicios import etiquetado
from tiqsi.puertos import Usuario, usuario_actual

router = APIRouter(prefix="/api/etiquetas", tags=["etiquetas"])


class DatosEtiqueta(BaseModel):
    nombre: str = Field(default="", max_length=60)
    grupo: str = Field(default="", max_length=60)
    color: str = Field(default="", max_length=9)
    activa: bool = True


def _equipo(usuario: Usuario) -> None:
    if usuario.rol == "invitado":
        raise HTTPException(403, "El rol invitado solo puede leer.")


@router.get("")
async def listar(_: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> list[dict]:
    return [etiquetado.ficha(e) for e in await etiquetado.catalogo(sesion)]


@router.post("")
async def crear(datos: DatosEtiqueta, usuario: Usuario = Depends(usuario_actual),
                sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    _equipo(usuario)
    nombre = " ".join(datos.nombre.split())
    if not nombre:
        raise HTTPException(422, "Escriba el nombre de la etiqueta.")
    ya = (await sesion.execute(select(EtiquetaDocumento).where(func.lower(EtiquetaDocumento.nombre) == nombre.lower()))).scalar()
    if ya is not None:
        if not ya.activa:  # la misma de antes, de vuelta
            ya.activa = True
            await sesion.commit()
        return etiquetado.ficha(ya)
    orden = (await sesion.execute(select(func.coalesce(func.max(EtiquetaDocumento.orden), 0)))).scalar() + 10
    e = EtiquetaDocumento(nombre=nombre, grupo=" ".join(datos.grupo.split()), color=etiquetado.color_valido(datos.color), orden=orden)
    sesion.add(e)
    await sesion.commit()
    return etiquetado.ficha(e)


@router.put("/{etiqueta_id}")
async def cambiar(etiqueta_id: int, datos: DatosEtiqueta, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    _equipo(usuario)
    e = await sesion.get(EtiquetaDocumento, etiqueta_id)
    if e is None:
        raise HTTPException(404, "La etiqueta no existe.")
    nombre = " ".join(datos.nombre.split())
    if nombre and nombre.lower() != e.nombre.lower():
        if (await sesion.execute(select(EtiquetaDocumento.id).where(func.lower(EtiquetaDocumento.nombre) == nombre.lower()))).first():
            raise HTTPException(409, "Ya hay una etiqueta con ese nombre.")
        e.nombre = nombre
    elif nombre:
        e.nombre = nombre
    e.grupo = " ".join(datos.grupo.split())
    if datos.color:
        e.color = etiquetado.color_valido(datos.color)
    e.activa = datos.activa
    await sesion.commit()
    return etiquetado.ficha(e)


@router.delete("/{etiqueta_id}")
async def retirar(etiqueta_id: int, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    _equipo(usuario)
    e = await sesion.get(EtiquetaDocumento, etiqueta_id)
    if e is None:
        raise HTTPException(404, "La etiqueta no existe.")
    e.activa = False
    await sesion.commit()
    return {"ok": True}
