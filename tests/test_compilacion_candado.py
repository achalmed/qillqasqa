"""El interbloqueo del 2026-10-24: compilar suelta la fila (commit) ANTES de esperar el candado del documento."""
import asyncio
from types import SimpleNamespace

from qillqasqa.servicios import compilacion


class SesionFalsa:
    def __init__(self):
        self.commits = 0

    async def commit(self):
        self.commits += 1


def test_compilar_suelta_la_fila_antes_de_esperar_el_candado(monkeypatch):
    llamadas = []

    async def falso(sesion, doc, rapido, permitir_perdida):
        llamadas.append(doc.id)

    monkeypatch.setattr(compilacion, "_compilar", falso)

    async def escenario():
        doc = SimpleNamespace(id=987654)
        candado = compilacion._candado(doc.id)
        await candado.acquire()          # otra compilación del mismo documento
        sesion = SesionFalsa()
        tarea = asyncio.create_task(compilacion.compilar(sesion, doc))
        await asyncio.sleep(0.05)
        assert sesion.commits == 1       # ya soltó la fila mientras espera
        assert llamadas == []            # y sigue esperando el candado
        candado.release()
        await asyncio.wait_for(tarea, 2)
        assert llamadas == [doc.id]

    asyncio.run(escenario())
