"""Un documento propio y los recibidos que responde, del lado de Qillqa (proyecto Punku; fase 10.2b, P2, 2026-10-20).

Al guardar o cambiar de estado un oficio, Gestión documental anota «recibidos.conciliar» en su bandeja de salida (en SU
transacción; la de Qillqasqa desde Q4a, 2026-10-21): tras el commit, el repartidor lo entrega a la Mesa de Partes, que pone al día sus recibidos (el estado
de cada entrada, su evento y su aviso) y el grafo de Qillqa por «relaciones.v1» (punku_contrato.al_conciliar), a lo
sumo 2 s después. Qillqa no importa nada de Punku; sin la Mesa de Partes el evento no tiene quien lo escuche.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa import eventos as qillqasqa_eventos


def ficha(doc) -> dict:
    return {"id": doc.id, "estado": doc.estado, "referencia": str((doc.campos or {}).get("referencia") or "")}


async def conciliar_seguro(sesion: AsyncSession, doc, usuario_id: int | None = None) -> None:
    """Pide a la Mesa de Partes que concilie los recibidos de `doc` después del commit. No hace commit."""
    await qillqasqa_eventos.conciliar(sesion, ficha(doc), usuario_id)
