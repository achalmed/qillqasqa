"""tests/test_unidas.py — el Directorio unió fichas repetidas («directorio.unidas», 2026-11-12): las reglas de copia y los
envíos pasan a la ficha que quedó. Sin base: el SQL compilado y una sesión que anota lo que se ejecuta."""
import asyncio
from types import SimpleNamespace

from sqlalchemy.dialects import postgresql

from qillqasqa import manifiesto
from qillqasqa.servicios import unidas


def _sql(s) -> str:
    return str(s.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_leer_limpia_y_descarta_lo_que_no_sirve():
    assert unidas.leer({"clase": "persona", "viejos": [5, "7", 3, None], "nuevo": 3}) == {"clase": "persona", "viejos": [5, 7], "nuevo": 3}
    for malo in (None, {}, {"clase": "persona", "viejos": [3], "nuevo": 3}, {"clase": "otra", "viejos": [1], "nuevo": 2},
                 {"clase": "persona", "viejos": ["x"], "nuevo": 2}, {"clase": "persona", "viejos": [1], "nuevo": 0}):
        assert unidas.leer(malo) is None


def test_las_personas_pasan_a_la_que_queda_en_reglas_y_envios():
    sql = [_sql(s) for s in unidas.sentencias({"clase": "persona", "viejos": [5, 7], "nuevo": 3})]
    assert len(sql) == 2
    assert sql[0].startswith("UPDATE reglas_copia SET persona_id=3") and sql[0].endswith("WHERE reglas_copia.persona_id IN (5, 7)")
    assert sql[1].startswith("UPDATE envios_documento SET persona_id=3") and sql[1].endswith("WHERE envios_documento.persona_id IN (5, 7)")
    assert unidas.sentencias({"clase": "institucion", "viejos": [5], "nuevo": 3}) == []


class _Sesion:
    def __init__(self, anotado):
        self.anotado = anotado

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def execute(self, s):
        self.anotado.append(_sql(s))

    async def commit(self):
        self.anotado.append("COMMIT")


def test_el_manejador_escribe_y_confirma(monkeypatch):
    import qillqasqa.db as db

    anotado: list[str] = []
    monkeypatch.setattr(db, "SesionQillqasqa", lambda: _Sesion(anotado))
    asyncio.run(unidas.al_unidas(SimpleNamespace(datos={"clase": "persona", "viejos": [9], "nuevo": 4})))
    assert len(anotado) == 3 and anotado[-1] == "COMMIT" and "persona_id IN (9)" in anotado[0]
    anotado.clear()
    asyncio.run(unidas.al_unidas(SimpleNamespace(datos={"clase": "institucion", "viejos": [9], "nuevo": 4})))
    assert anotado == []   # sin nada que escribir, ni abre la base


def test_el_manifiesto_lo_oye():
    assert unidas.al_unidas in manifiesto.DOCUMENTOS.eventos["directorio.unidas"]
