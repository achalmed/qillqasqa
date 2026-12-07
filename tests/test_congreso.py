"""tests/test_congreso.py — el proyecto de la entidad y el mismo en el Congreso (pendiente 3 de la auditoría de
integraciones, 2026-11-12). Sin base: «normas.v1» de mentira."""
import asyncio
from types import SimpleNamespace

import pytest
import tiqsi.consolidados

from qillqasqa.servicios import congreso

if not hasattr(tiqsi.consolidados, "numero_pl"):
    pytest.skip("Tiqsi sin numero_pl (rama wip/2026-11-12-pl-congreso sin fusionar)", allow_module_level=True)


def _con(normas, monkeypatch):
    import tiqsi.modulo

    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda nombre: normas if nombre == "normas.v1" else None)


def test_lo_pide_a_inteligencia_y_lo_reconoce_por_su_forma_canonica(monkeypatch):
    pedido = []

    async def proyecto(numero):
        pedido.append(numero)
        return {"numero": "01234/2025-CR", "titulo": "Ley de prueba", "estado": "En comisión", "fecha": "2025-05-02",
                "ruta": "/inteligencia/congreso/01234~2025-CR", "proponente": "X"}

    _con(SimpleNamespace(proyecto=proyecto), monkeypatch)
    r = asyncio.run(congreso.en_el_congreso("Proyecto de Ley N.º 1234/2025-CR"))
    assert pedido == ["Proyecto de Ley N.º 1234/2025-CR"]
    assert r == {"numero": "01234/2025-CR", "titulo": "Ley de prueba", "estado": "En comisión", "fecha": "2025-05-02",
                 "ruta": "/inteligencia/congreso/01234~2025-CR"}


def test_sin_numero_con_anio_sin_inteligencia_o_si_falla_no_hay_enlace(monkeypatch):
    async def otro(numero):
        return {"numero": "999/2025-CR", "ruta": "/x"}

    async def roto(numero):
        raise RuntimeError("caída")

    _con(SimpleNamespace(proyecto=otro), monkeypatch)
    assert asyncio.run(congreso.en_el_congreso("")) is None
    assert asyncio.run(congreso.en_el_congreso("1234")) is None             # sin año
    assert asyncio.run(congreso.en_el_congreso("1234/2025-CR")) is None     # devolvió otro número
    _con(SimpleNamespace(proyecto=roto), monkeypatch)
    assert asyncio.run(congreso.en_el_congreso("1234/2025-CR")) is None
    _con(None, monkeypatch)
    assert asyncio.run(congreso.en_el_congreso("1234/2025-CR")) is None
