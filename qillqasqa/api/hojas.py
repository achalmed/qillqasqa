"""La API de las HOJAS (2026-11-19, `/api/hojas`; ver servicios/hojas.py): escribir libre con el papel de la entidad.

- `GET /api/hojas`: las suyas y las compartidas (sin el cuerpo), las más recientes primero.
- `POST /api/hojas` {titulo?, cuerpo?}: una hoja nueva, suya.
- `GET /api/hojas/{id}`: con su cuerpo.
- `PUT /api/hojas/{id}` {titulo?, cuerpo?, imprimir_titulo?, compartida?, version_base}: guarda; 409 `hoja_modificada`
  si otro guardó antes. Compartir o dejar de compartir, solo su dueño.
- `POST /api/hojas/{id}/duplicar`: una copia suya.
- `DELETE /api/hojas/{id}`: la aparta (solo su dueño).
- `POST /api/hojas/{id}/pdf`: compone el PDF con el papel de la entidad; `GET /api/hojas/{id}/pdf` lo entrega.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario, usuario_actual
from tiqsi.web import enviar_archivo

from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import Hoja
from qillqasqa.puertos import nombres_de
from qillqasqa.servicios import hojas

router = APIRouter(prefix="/api/hojas", tags=["hojas"])


class HojaNueva(BaseModel):
    titulo: str = Field(default="", max_length=200)
    cuerpo: dict | None = None


class CambioHoja(BaseModel):
    titulo: str | None = Field(default=None, max_length=200)
    cuerpo: dict | None = None
    imprimir_titulo: bool | None = None
    compartida: bool | None = None
    version_base: int


async def _hoja(sesion: AsyncSession, hid: int, usuario: Usuario) -> Hoja:
    h = await sesion.get(Hoja, hid)
    if h is None or not hojas.puede_ver(h, usuario):
        raise HTTPException(404, "Esa hoja no existe.")
    return h


async def _nombres(*ids: int) -> dict[int, str]:
    try:
        return await nombres_de(set(ids))
    except Exception:  # noqa: BLE001 — sin la identidad del anfitrión, la lista sigue sin los nombres
        return {}


def _cuerpo_valido(cuerpo: dict | None) -> dict:
    if cuerpo is None:
        return dict(hojas.CUERPO_VACIO)
    if not isinstance(cuerpo, dict) or cuerpo.get("type") != "doc":
        raise HTTPException(422, "El texto de la hoja no es válido.")
    return cuerpo


@router.get("")
async def listar(usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> list[dict]:
    filas = (await sesion.execute(
        select(Hoja).where(Hoja.eliminada_en.is_(None), or_(Hoja.dueno_id == usuario.id, Hoja.compartida.is_(True)))
        .order_by(Hoja.actualizada_en.desc(), Hoja.id.desc())
    )).scalars().all()
    nombres = await _nombres(*{h.dueno_id for h in filas})
    return [hojas.ficha(h, usuario, nombres) for h in filas]


@router.post("")
async def crear(datos: HojaNueva, usuario: Usuario = Depends(usuario_actual),
                sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    if usuario.rol == "invitado":
        raise HTTPException(403, "El rol invitado solo puede leer.")
    h = Hoja(titulo=" ".join(datos.titulo.split()), cuerpo=_cuerpo_valido(datos.cuerpo), dueno_id=usuario.id,
             actualizada_por=usuario.id, version=1)
    sesion.add(h)
    await sesion.commit()
    await sesion.refresh(h)
    return hojas.completa(h, usuario, await _nombres(usuario.id))


@router.get("/{hid}")
async def ver(hid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    h = await _hoja(sesion, hid, usuario)
    return hojas.completa(h, usuario, await _nombres(h.dueno_id))


@router.put("/{hid}")
async def guardar(hid: int, datos: CambioHoja, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    h = await _hoja(sesion, hid, usuario)
    if not hojas.puede_editar(h, usuario):
        raise HTTPException(403, "Esta hoja solo se puede leer.")
    if datos.version_base != h.version:
        raise HTTPException(409, {"codigo": "hoja_modificada", "mensaje": "Otra persona guardó esta hoja antes.", "version": h.version})
    if datos.compartida is not None and datos.compartida != h.compartida and not hojas.es_dueno(h, usuario):
        raise HTTPException(403, "Solo quien creó la hoja la comparte o deja de compartirla.")
    if datos.titulo is not None:
        h.titulo = " ".join(datos.titulo.split())
    if datos.cuerpo is not None:
        h.cuerpo = _cuerpo_valido(datos.cuerpo)
    if datos.imprimir_titulo is not None:
        h.imprimir_titulo = datos.imprimir_titulo
    if datos.compartida is not None:
        h.compartida = datos.compartida
    h.version += 1
    h.actualizada_por = usuario.id
    h.actualizada_en = datetime.now(timezone.utc)
    await sesion.commit()
    return hojas.ficha(h, usuario, await _nombres(h.dueno_id))


@router.post("/{hid}/duplicar")
async def duplicar(hid: int, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    if usuario.rol == "invitado":
        raise HTTPException(403, "El rol invitado solo puede leer.")
    h = await _hoja(sesion, hid, usuario)
    copia = Hoja(titulo=f"Copia de {hojas.nombre_visible(h)}"[:200], cuerpo=h.cuerpo, imprimir_titulo=h.imprimir_titulo,
                 dueno_id=usuario.id, actualizada_por=usuario.id, version=1)
    sesion.add(copia)
    await sesion.commit()
    await sesion.refresh(copia)
    return hojas.completa(copia, usuario, await _nombres(usuario.id))


@router.delete("/{hid}")
async def quitar(hid: int, usuario: Usuario = Depends(usuario_actual),
                 sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    h = await _hoja(sesion, hid, usuario)
    if not hojas.es_dueno(h, usuario):
        raise HTTPException(403, "Solo quien creó la hoja puede quitarla.")
    h.eliminada_en = datetime.now(timezone.utc)
    await sesion.commit()
    return {"ok": True}


@router.post("/{hid}/pdf")
async def componer(hid: int, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    h = await _hoja(sesion, hid, usuario)
    ok, mensaje = await hojas.componer_pdf(h)
    if not ok:
        raise HTTPException(422, f"No se pudo armar el PDF: {mensaje}")
    ruta = hojas.pdf_de(h)
    return {"ok": True, "marca": int(ruta.stat().st_mtime) if ruta else 0}


@router.get("/{hid}/pdf")
async def entregar(hid: int, peticion: Request, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> Response:
    h = await _hoja(sesion, hid, usuario)
    ruta = hojas.pdf_de(h)
    if ruta is None:
        raise HTTPException(404, "Aún no hay PDF de esta hoja.")
    return enviar_archivo(ruta, hojas.nombre_pdf(h), peticion=peticion)
