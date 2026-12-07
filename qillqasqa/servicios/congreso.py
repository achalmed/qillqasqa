"""qillqasqa/servicios/congreso.py — el proyecto de ley de la entidad y el mismo en el Congreso (auditoría de
integraciones, pendiente 3; 2026-11-12; qillqa docs/decisiones.md §Integraciones entre módulos).

Cuando el proyecto ya tiene número oficial («Proyecto de Ley N.º 12345/2024-CR»), Inteligencia Legislativa lo conoce
por el que publica el Congreso («12345/2024-CR», a veces con ceros). Se piden por «normas.v1».proyecto, que lo busca
con y sin ceros; los dos se reconocen por la forma canónica de Tiqsi (`tiqsi.consolidados.numero_pl`). Sin Inteligencia
Legislativa (Qillqasqa sola) o sin número con año, no hay nada que enlazar.
"""
from __future__ import annotations

import logging

try:
    from tiqsi.consolidados import numero_pl
except ImportError:   # un Tiqsi anterior al 2026-11-12: sin forma canónica, no se enlaza (todo lo demás sigue igual)
    def numero_pl(valor) -> str:
        return ""

log = logging.getLogger(__name__)


async def en_el_congreso(numero_oficial: str | None) -> dict | None:
    """{numero, titulo, estado, fecha, ruta} del proyecto del Congreso con ese número, o None."""
    if not numero_pl(numero_oficial):
        return None
    from qillqasqa.servicios.personal import opcional

    normas = opcional("normas.v1")
    buscar = getattr(normas, "proyecto", None) if normas is not None else None
    if buscar is None:
        return None
    try:
        hallado = await buscar(str(numero_oficial))
    except Exception:  # noqa: BLE001: Inteligencia Legislativa caída no deja sin ficha al proyecto
        log.warning("No se pudo consultar el proyecto %s en Yachay.", numero_oficial, exc_info=True)
        return None
    if not hallado or numero_pl(hallado.get("numero")) != numero_pl(numero_oficial):
        return None
    return {k: hallado.get(k) or "" for k in ("numero", "titulo", "estado", "fecha", "ruta")}
