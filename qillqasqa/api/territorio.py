"""TERRITORIO (2026-10-06): distritos con su norma y fecha de creación, y los
aniversarios que se acercan (para el saludo de la entidad y la planificación
de la semana de representación). El dato está en servicios/territorio.py y
app/catalogos/; lo que escribe es la moción de saludo a pedido
(`POST /mocion-saludo`, servicios/saludos_aniversario.py, 2026-10-27) y la
fecha de celebración acordada de un distrito (`PUT`/`DELETE /distritos/{id}/fecha`,
2026-11-25: el catálogo es solo lectura, la corrección vive en la BD)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.db import obtener_sesion_qillqasqa

from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.servicios import territorio

router = APIRouter(prefix="/api/territorio", tags=["territorio"])


@router.get("/distritos")
async def listar(
    provincia: str = "",
    q: str = "",
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Los distritos (de una provincia, o los que contienen `q`), con los días que
    faltan para su aniversario por ley de creación o por la fecha acordada."""
    hoy = date.today()
    salida = []
    for d in await territorio.con_celebraciones(sesion):
        if provincia and d["provincia"].lower() != provincia.lower():
            continue
        if q and q.lower() not in f"{d['distrito']} {d['provincia']} {d['norma']}".lower():
            continue
        faltan = None
        if d["mes"] and d["dia"]:
            faltan = (territorio.proximo_aniversario(d["mes"], d["dia"], hoy) - hoy).days
        salida.append({**d, "faltan": faltan})
    return salida


@router.get("/aniversarios")
async def aniversarios(
    dias: int = Query(30, ge=0, le=366),
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Los distritos que cumplen años de creación en los próximos `dias` días."""
    return territorio.aniversarios(await territorio.con_celebraciones(sesion), date.today(), dias)


class PedidoSaludo(BaseModel):
    distritos: list[int]


@router.post("/mocion-saludo")
async def mocion_saludo(
    datos: PedidoSaludo,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El borrador de la moción de saludo por el aniversario de uno o varios distritos (una sola moción para todos
    los pedidos), a nombre de quien la pide (2026-10-27). Devuelve el id para abrirlo."""
    from qillqasqa.servicios import saludos_aniversario as saludos

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su cuenta no crea documentos.")
    if not datos.distritos or len(datos.distritos) > 30:
        raise HTTPException(422, "Elija entre uno y treinta distritos.")
    try:
        doc_id = await saludos.crear(sesion, usuario, datos.distritos)
    except ValueError as e:
        raise HTTPException(422, str(e))
    await sesion.commit()
    return {"id": doc_id}


class FechaAcordada(BaseModel):
    """La fecha en que el distrito celebra su aniversario, cuando no es la de su ley."""

    dia: int = Field(ge=1, le=31)
    mes: int = Field(ge=1, le=12)
    anio: int | None = None
    motivo: str = Field(min_length=4, max_length=300)


def _distrito(id_: int) -> dict:
    for d in territorio.distritos():
        if d["id"] == id_:
            return d
    raise HTTPException(404, "Ese distrito no está en el catálogo.")


@router.put("/distritos/{id_}/fecha")
async def poner_fecha(
    id_: int,
    datos: FechaAcordada,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Pone o corrige la FECHA DE CELEBRACIÓN de un distrito (2026-11-25).

    El catálogo del INEI no se toca: la fecha acordada se guarda aparte, con su
    motivo y quién la puso, y manda sobre la jurídica para los avisos del Inicio
    y para la moción de saludo."""
    from qillqasqa.servicios import bitacora

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su cuenta no cambia las fechas del directorio.")
    d = _distrito(id_)
    try:
        await territorio.guardar_celebracion(sesion, d, {
            **datos.model_dump(),
            "quien": getattr(usuario, "nombre_completo", "") or usuario.usuario,
            "cuando": date.today().isoformat(),
        })
    except ValueError as e:
        raise HTTPException(422, str(e))
    bitacora.registrar(sesion, None, usuario, "ajustes",
                       f"Fecha de celebración de {d['distrito']} ({d['provincia']}): "
                       f"{datos.dia}/{datos.mes} — {datos.motivo}")
    await sesion.commit()
    return {"ok": True, "celebracion": (await territorio.celebraciones(sesion)).get(territorio.clave_distrito(d))}


@router.delete("/distritos/{id_}/fecha")
async def quitar_fecha(
    id_: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Quita la fecha acordada: el distrito vuelve a la del catálogo (o a «sin fecha jurídica»)."""
    from qillqasqa.servicios import bitacora

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su cuenta no cambia las fechas del directorio.")
    d = _distrito(id_)
    await territorio.guardar_celebracion(sesion, d, None)
    bitacora.registrar(sesion, None, usuario, "ajustes",
                       f"Fecha de celebración de {d['distrito']} ({d['provincia']}): vuelve al catálogo")
    await sesion.commit()
    return {"ok": True, "celebracion": None}
