"""tests/test_casar_nombre_semana.py — la Semana casa los nombres escritos con las cuentas del equipo con el criterio común
de la plataforma (`tiqsi.nombres_de_persona`, 2026-11-12, auditoría de integraciones de Qillqa, pendiente 10). Datos
inventados."""
import pytest

pytest.importorskip("tiqsi.nombres_de_persona")

from qillqasqa.api.semanas_sr import casar_nombre  # noqa: E402

EQUIPO = ["Ana María Quispe Rojas", "Luis Pérez Huamán", "Luis Pérez Soto"]


def test_otro_orden_o_una_palabra_de_menos_casa_si_es_uno():
    assert casar_nombre("Quispe Rojas Ana María", EQUIPO) == "Ana María Quispe Rojas"
    assert casar_nombre("Ana Quispe", EQUIPO) == "Ana María Quispe Rojas"
    assert casar_nombre("Luis Pérez", EQUIPO) is None and casar_nombre("Pedro Ramos", EQUIPO) is None and casar_nombre("", EQUIPO) is None


def test_el_editor_ve_los_creditos_con_el_cargo_vigente(monkeypatch):
    """`ver` devuelve el equipo del informe con el cargo de hoy de quien tiene cuenta, como lo imprime `estructura`
    (2026-11-12, «Todo vinculado, lo que falta»); lo escrito para quien no tiene cuenta queda. Datos inventados."""
    import ast
    import asyncio
    import inspect

    from qillqasqa.api import semanas_sr

    async def del_despacho(_sesion):
        return [{"nombre": "Ana María Quispe Rojas", "rol": "Coordinadora"}]

    monkeypatch.setattr(semanas_sr, "equipo_del_despacho", del_despacho)
    copiado = [{"nombre": "Ana Maria Quispe Rojas", "rol": "Asesora"}, {"nombre": "Rosa Díaz", "rol": "Fotografía"}]
    assert asyncio.run(semanas_sr.equipo_vigente(None, copiado)) == [
        {"nombre": "Ana Maria Quispe Rojas", "rol": "Coordinadora"}, {"nombre": "Rosa Díaz", "rol": "Fotografía"}]
    llamadas = {n.func.id for n in ast.walk(ast.parse(inspect.getsource(semanas_sr.ver).lstrip()))
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "equipo_vigente" in llamadas
