#!/usr/bin/env python3
"""scripts/juntar_comentarios_repetidos.py — quita las observaciones repetidas que ya están en la base.

Pegar dos veces la misma respuesta de la IA creaba una copia de cada observación (Edison, 2026-11-28: «no
quiero ver ninguna duplicidad»). Desde `servicios/comentarios.py::cuales_faltan` ya no se crean nuevas, pero
las que quedaron de antes siguen ahí: este script las junta.

Qué hace: agrupa los comentarios de cada documento por TEXTO y PARTE (como la comprobación que los evita) y
de cada grupo deja UNO solo. Se queda con el más antiguo de los que están pendientes —para no perder el que
alguien está atendiendo— y, si todos están atendidos, con el más antiguo. Borra las demás copias.

No toca nada más: no mueve estados, no avisa a nadie y no escribe en la bitácora, porque una copia repetida
no es una observación que alguien dejó, es el mismo texto contado dos veces.

Uso (desde la raíz de qillqasqa, con QILLQASQA_DATABASE_URL apuntando a la base que toca):
    ../qillqa/backend/.venv/bin/python scripts/juntar_comentarios_repetidos.py              # simula
    ../qillqa/backend/.venv/bin/python scripts/juntar_comentarios_repetidos.py --aplicar    # borra
    … --documento 167      solo ese documento
Respaldar antes de aplicar en producción (`./respaldar.sh` de qillqa).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select  # noqa: E402

from qillqasqa.db import SesionQillqasqa  # noqa: E402
from qillqasqa.modelos import Comentario  # noqa: E402
from qillqasqa.servicios.comentarios import sobran_repetidos  # noqa: E402


async def principal(aplicar: bool, documento: int | None) -> int:
    async with SesionQillqasqa() as sesion:
        consulta = select(
            Comentario.id, Comentario.documento_id, Comentario.texto,
            Comentario.seccion, Comentario.resuelto,
        ).order_by(Comentario.documento_id, Comentario.id)
        if documento:
            consulta = consulta.where(Comentario.documento_id == documento)
        filas = [tuple(f) for f in (await sesion.execute(consulta)).all()]
        sobran = sobran_repetidos(filas)
        if not sobran:
            print("No hay observaciones repetidas.")
            return 0
        por_documento: dict[int, list[int]] = {}
        for id_, doc_id, texto, _seccion, _resuelto in filas:
            if id_ in sobran:
                por_documento.setdefault(doc_id, []).append(id_)
                print(f"  documento {doc_id}  #{id_}  {texto[:70]}")
        print(f"\n{len(sobran)} copias de sobra en {len(por_documento)} documento(s).")
        if not aplicar:
            print("Simulación: nada se tocó. Añada --aplicar para borrarlas.")
            return 0
        await sesion.execute(delete(Comentario).where(Comentario.id.in_(sobran)))
        await sesion.commit()
        print("Borradas.")
        return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--aplicar", action="store_true", help="borra de verdad (por omisión solo simula)")
    p.add_argument("--documento", type=int, default=None, help="limitar a un documento")
    args = p.parse_args()
    if not os.environ.get("QILLQASQA_DATABASE_URL") and not os.environ.get("DATABASE_URL"):
        raise SystemExit("Falta QILLQASQA_DATABASE_URL (o DATABASE_URL): a qué base apuntar.")
    raise SystemExit(asyncio.run(principal(args.aplicar, args.documento)))
