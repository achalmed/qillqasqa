"""qillqasqa/servicios/unidas.py — el Directorio unió fichas repetidas («directorio.unidas», 2026-11-12; qillqa
backend/app/servicios/unidas.py): lo de Gestión documental que guarda el número de una persona pasa a la que quedó.

Guardan el número de una persona del Directorio las reglas de copia (`reglas_copia.persona_id`) y los envíos de un
documento (`envios_documento.persona_id`); el nombre y el cargo escritos se quedan como estaban (son la foto de lo que se
mandó). De instituciones no guarda números. Idempotente: una segunda entrega no cambia nada.
"""
from __future__ import annotations

from sqlalchemy import update


def leer(datos) -> dict | None:
    """{clase, viejos, nuevo} de «directorio.unidas», o None si no trae qué hacer."""
    d = datos or {}
    try:
        nuevo = int(d.get("nuevo") or 0)
        viejos = [int(v) for v in d.get("viejos") or () if v and int(v) != nuevo]
    except (TypeError, ValueError):
        return None
    if d.get("clase") not in ("persona", "institucion") or not nuevo or not viejos:
        return None
    return {"clase": d["clase"], "viejos": viejos, "nuevo": nuevo}


def sentencias(d: dict) -> list:
    """Lo que se escribe para una unión ya leída (vacío si no es de personas)."""
    from qillqasqa.modelos import EnvioDocumento, ReglaCopia

    if d["clase"] != "persona":
        return []
    return [update(m).where(m.persona_id.in_(d["viejos"])).values(persona_id=d["nuevo"]) for m in (ReglaCopia, EnvioDocumento)]


async def al_unidas(evento) -> None:
    d = leer(evento.datos)
    if d is None:
        return
    lista = sentencias(d)
    if not lista:
        return
    from qillqasqa.db import SesionQillqasqa

    async with SesionQillqasqa() as sesion:
        for s in lista:
            await sesion.execute(s)
        await sesion.commit()
