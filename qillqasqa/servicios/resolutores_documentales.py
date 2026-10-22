"""Cómo se nombra un documento o un proyecto de ley cuando OTRO módulo lo cita por referencia
(«documentos:documento:<id>», «proyectos:proyecto:<id>»; fase 10.2b, 2026-10-20). Lo usan, por ahora, los
vínculos de la Mediateca: «OF-0100», «OF (borrador 12)», «PL-0003»."""
from __future__ import annotations


async def resolver_documento(ident: str) -> dict | None:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Documento

    if not ident.isdigit():
        return None
    async with SesionQillqasqa() as sesion:
        d = await sesion.get(Documento, int(ident))
    if d is None:
        return None
    titulo = f"{d.serie}-{d.numero:04d}" if d.numero is not None else f"{d.serie} (borrador {d.id})"
    return {"titulo": titulo, "estado": d.estado}


async def resolver_proyecto(ident: str) -> dict | None:
    from qillqasqa.db import SesionQillqasqa
    from qillqasqa.modelos import Proyecto

    if not ident.isdigit():
        return None
    async with SesionQillqasqa() as sesion:
        p = await sesion.get(Proyecto, int(ident))
    return {"titulo": p.codigo, "estado": p.estado} if p else None

