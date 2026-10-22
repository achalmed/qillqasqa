"""backend/app/servicios/relaciones_contrato.py — «relaciones.v1»: el grafo de relaciones, para los módulos aislados (proyecto Punku P1b; fase 10.2b, 2026-10-20).

La tabla `relaciones` (origen → destino, con su tipo, su contexto y su fuente) es de Gestión documental desde
Qillqasqa Q4c (2026-10-21): casi todo lo que la escribe es suyo (lo que cita un texto, el informe que presenta un
oficio, lo que responde un documento) y ella la ofrece; el Mapa la lee por «documentos.v1».mapa. La Mesa de Partes la
usaba directamente; ahora la pide por aquí, cada función con su propia sesión y su commit (quien llama ya guardó lo
suyo):

- `registrar(origen, destino, tipo, contexto, fuente, texto, usuario_id)`: crea la relación si no existe (idempotente);
  → si era nueva;
- `de(entidad)`: las relaciones donde `entidad` («entrada:12») es origen o destino, como fichas
  {id, origen, destino, tipo, contexto, fuente};
- `quitar(origen, destino, tipo, contexto, fuente)`: borra esas relaciones (solo las de ese contexto y esa fuente, si se
  dicen); → cuántas.

`registrar(sesion, …)` y `existe_en(sesion, …)` son las primitivas en la sesión de quien llama (las usan Gestión
documental, que cita en sus textos, y el registro de arriba; antes en servicios/relaciones.py).
"""
from __future__ import annotations

from sqlalchemy import delete, or_, select

from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi import Superficie


def _ficha(r) -> dict:
    return {"id": r.id, "origen": r.origen, "destino": r.destino, "tipo": r.tipo, "contexto": r.contexto or "",
            "fuente": r.fuente or ""}


async def existe_en(sesion, origen: str, destino: str, tipo: str, contexto: str, fuente: str) -> bool:
    from qillqasqa.modelos import Relacion

    return (await sesion.execute(select(Relacion.id).where(
        Relacion.origen == origen, Relacion.destino == destino, Relacion.tipo == tipo, Relacion.contexto == contexto,
        Relacion.fuente == fuente).limit(1))).first() is not None


async def registrar(
    sesion: AsyncSession, *, origen: str, destino: str, tipo: str, contexto: str = "", fuente: str = "auto",
    texto: str = "", datos: dict | None = None, usuario_id: int | None = None,
) -> object:
    """Crea la relación si no existe (misma clave única); si existe, la devuelve (y suma sus `datos`). Sin commit."""
    from qillqasqa.modelos import Relacion

    fila = (
        await sesion.execute(
            select(Relacion).where(Relacion.origen == origen, Relacion.destino == destino, Relacion.tipo == tipo,
                                   Relacion.contexto == contexto, Relacion.fuente == fuente)
        )
    ).scalar_one_or_none()
    if fila is not None:
        if datos:
            fila.datos = {**(fila.datos or {}), **datos}
        return fila
    fila = Relacion(origen=origen, destino=destino, tipo=tipo, contexto=contexto, fuente=fuente,
                    automatica=fuente != "manual", texto=texto[:500], datos=datos or {}, creado_por=usuario_id)
    sesion.add(fila)
    await sesion.flush()
    return fila


async def _registrar(origen: str, destino: str, tipo: str, contexto: str = "", fuente: str = "auto", texto: str = "",
                     usuario_id: int | None = None) -> bool:
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        nueva = not await existe_en(sesion, origen, destino, tipo, contexto, fuente)
        await registrar(sesion, origen=origen, destino=destino, tipo=tipo, contexto=contexto, fuente=fuente,
                                   texto=texto, usuario_id=usuario_id)
        await sesion.commit()
    return nueva


async def _de(entidad: str) -> list[dict]:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Relacion

    async with SesionQillqasqa() as sesion:
        filas = (await sesion.execute(select(Relacion).where(or_(Relacion.destino == entidad, Relacion.origen == entidad))
                                      .order_by(Relacion.id))).scalars().all()
        return [_ficha(r) for r in filas]


async def _quitar(origen: str, destino: str, tipo: str, contexto: str | None = None, fuente: str | None = None) -> int:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Relacion

    cond = [Relacion.origen == origen, Relacion.destino == destino, Relacion.tipo == tipo]
    if contexto is not None:
        cond.append(Relacion.contexto == contexto)
    if fuente is not None:
        cond.append(Relacion.fuente == fuente)
    async with SesionQillqasqa() as sesion:
        n = (await sesion.execute(delete(Relacion).where(*cond))).rowcount or 0
        await sesion.commit()
    return n


RELACIONES_V1 = Superficie("relaciones.v1", {"registrar": lambda: _registrar, "de": lambda: _de, "quitar": lambda: _quitar},
                           donde="servicios/relaciones_contrato.py")
