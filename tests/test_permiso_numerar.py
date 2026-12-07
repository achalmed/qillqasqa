"""Quién genera el oficial y escribe un documento (Edison 2026-11-14): todo el equipo, sea cual sea su rol; el
invitado solo lee. Antes `/generar` y el guardado no miraban el rol: el invitado pasaba, y la web escondía el botón a
quien abría los borradores en Formato Word o era el diputado (docs/decisiones.md de Qillqa, 2026-11-14)."""
import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from qillqasqa import flujo
from qillqasqa.api import documentos

EQUIPO = ("administrador", "diputado", "asesor", "secretaria", "prensa")


class _PasoElFiltro(Exception):
    """El filtro de rol dejó pasar: la petición llegó a cargar el documento."""


@pytest.fixture
def sin_base(monkeypatch):
    async def _cargar(*_a, **_k):
        raise _PasoElFiltro
    monkeypatch.setattr(documentos, "_cargar", _cargar)


def _cuenta(rol: str) -> SimpleNamespace:
    return SimpleNamespace(id=7, rol=rol, nombre_completo="Prueba")


@pytest.mark.parametrize("rol", EQUIPO)
def test_todo_el_equipo_puede_numerar(rol):
    assert flujo.puede_numerar(rol) is True
    assert flujo.puede_numerar(_cuenta(rol)) is True


def test_el_invitado_y_una_cuenta_sin_rol_no_numeran():
    assert flujo.puede_numerar("invitado") is False
    assert flujo.puede_numerar(_cuenta("invitado")) is False
    assert flujo.puede_numerar("") is False


@pytest.mark.parametrize("rol", EQUIPO)
def test_generar_deja_pasar_a_todo_el_equipo(rol, sin_base):
    with pytest.raises(_PasoElFiltro):
        asyncio.run(documentos.generar_oficial(1, documentos.DatosDocumento(), _cuenta(rol), None))


@pytest.mark.parametrize("rol", EQUIPO)
def test_guardar_deja_pasar_a_todo_el_equipo(rol, sin_base):
    with pytest.raises(_PasoElFiltro):
        asyncio.run(documentos.guardar(1, documentos.DatosDocumento(), _cuenta(rol), None))


@pytest.mark.parametrize("endpoint", ("generar_oficial", "guardar"))
def test_el_invitado_recibe_403_sin_tocar_el_documento(endpoint, sin_base):
    with pytest.raises(HTTPException) as e:
        asyncio.run(getattr(documentos, endpoint)(1, documentos.DatosDocumento(), _cuenta("invitado"), None))
    assert e.value.status_code == 403


def test_numerar_no_es_una_transicion_de_la_matriz():
    """El paso a APROBADO no está en la matriz: lo hace /generar con el contador transaccional, no un cambio de estado."""
    assert all("APROBADO" not in destinos for origen, destinos in flujo.TRANSICIONES.items() if origen != "ARCHIVADO")
