"""Guardar genera el borrador (2026-11-12): el trabajo de generación queda «listo» en cuanto sale el PDF de dos
columnas, y el del celular sigue después en `celular` (api/semanas_sr.py `_trabajo`). Sin base de datos."""
import asyncio
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.api import semanas_sr as api  # noqa: E402


def _correr(monkeypatch, aprobar=False, falla_celular=False):
    vistos: list[tuple[int, str, str | None]] = []

    async def generar(raiz, carpeta, edicion, columnas):
        t = api.TRABAJOS[9]
        vistos.append((columnas, t["estado"], t.get("celular")))
        if columnas == 1 and falla_celular:
            raise RuntimeError("LuaLaTeX falló en el celular")
        return {"pdf": f"ISR-09{'-1col' if columnas == 1 else ''}.pdf", "avisos": [], "registro": ""}

    async def nada(*_a, **_k):
        return {"id": 1, "codigo": "ISR-09"}

    monkeypatch.setattr(api.generador_sr, "generar", generar)
    monkeypatch.setattr(api, "_registrar_isr", nada)
    monkeypatch.setattr(api, "_avisar_aprobado", nada)
    monkeypatch.setattr(api, "raiz_informes_sr", lambda: "/no/existe")
    api.TRABAJOS[9] = {"estado": "en_curso", "inicio": "x", "pdfs": [], "avisos": [], "registro": "", "error": None, "isr": None}
    datos = api.Generar(edicion="publica", columnas=[2, 1], aprobar=aprobar, version="1.0" if aprobar else None)
    asyncio.run(api._trabajo(9, "2026-11_SR-09_x", datos, 3))
    return vistos, api.TRABAJOS[9]


def test_el_borrador_esta_listo_antes_del_celular(monkeypatch):
    vistos, t = _correr(monkeypatch)
    assert vistos == [(2, "en_curso", None), (1, "listo", "en_curso")]
    assert t["estado"] == "listo" and t["celular"] == "listo" and t["pdfs"] == ["ISR-09.pdf", "ISR-09-1col.pdf"]


def test_si_falla_el_celular_el_borrador_sigue_listo(monkeypatch):
    _, t = _correr(monkeypatch, falla_celular=True)
    assert t["estado"] == "listo" and t["celular"] == "error" and "celular" in t["error_celular"]
    assert t["pdfs"] == ["ISR-09.pdf"]


def test_al_aprobar_se_esperan_las_dos(monkeypatch):
    vistos, t = _correr(monkeypatch, aprobar=True)
    assert vistos == [(2, "en_curso", None), (1, "en_curso", None)]
    assert t["estado"] == "listo" and "celular" not in t
