"""Proyectos de ley sin vacíos ni corchetes (auditoría PL-03 y PL-06, 2026-11-14): una parte sin texto guardado no va a
revisión ni se aprueba, y el PDF que se firma no sale con textos «[entre corchetes]» sin que alguien lo confirme.
Pruebas puras: la base es de mentira."""
import asyncio
from types import SimpleNamespace as N

import pytest
from fastapi import HTTPException

from qillqasqa.api import proyectos as api
from qillqasqa.latex import proyecto_ley
from qillqasqa.servicios import proyectos as reglas


def _doc(texto: str) -> dict:
    return {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": texto}]}]} if texto else {"type": "doc"}


def test_sin_texto_no_va_a_revision_ni_se_aprueba():
    for estado in ("en_revision", "aprobada"):
        assert reglas.sin_texto_para(estado, "") == "Una parte sin texto no se revisa ni se aprueba."
        assert reglas.sin_texto_para(estado, "  Artículo 1. Objeto  ") == ""
    # Lo escrito en compartido sin guardar como versión no se aprueba: se dice qué hacer.
    assert reglas.sin_texto_para("aprobada", "", "texto sin guardar").startswith("Guarde primero una versión")
    # Observar una parte vacía («falta escribirla») y volverla a borrador, sí.
    assert reglas.sin_texto_para("observada", "") == "" and reglas.sin_texto_para("borrador", "") == ""


def test_la_api_rechaza_aprobar_una_parte_vacia(monkeypatch):
    s = N(clave="dct", titulo="Disposiciones", estado="borrador", contenido=_doc(""), borrador=None, version=0,
          responsable_id=None)

    async def proyecto(*_):
        return N(id=12, codigo="PL-12", titulo="x")

    async def seccion(*_):
        return s

    monkeypatch.setattr(api, "_proyecto", proyecto)
    monkeypatch.setattr(api, "_seccion", seccion)
    with pytest.raises(HTTPException) as e:
        asyncio.run(api.cambiar_seccion(12, "dct", api.CambioSeccion(estado="aprobada"), N(id=1, rol="administrador"), None))
    assert e.value.status_code == 422 and e.value.detail["codigo"] == "parte_vacia"
    assert s.estado == "borrador"


def test_las_partes_por_completar_son_las_que_conservan_corchetes():
    partes = [{"titulo": "Fórmula legal", "contenido": _doc("Artículo 1. [Pegue aquí el texto vigente]")},
              {"titulo": "Exposición", "contenido": _doc("Fundamentos del proyecto.")},
              {"titulo": "Vacía", "contenido": None}]
    assert proyecto_ley.por_completar(partes) == ["Fórmula legal"]
    # El aviso de la vista previa sale de la misma lista.
    _, avisos = proyecto_ley.maestro({"codigo": "PL-1", "titulo": "Ley de prueba", "datos": {}},
                                     [{"clave": "formula", **partes[0]}])
    assert any("Fórmula legal" in a and "corchetes" in a for a in avisos)


class _Resultado:
    def __init__(self, filas):
        self._filas = filas

    def scalars(self):
        return self

    def all(self):
        return self._filas


class _Sesion:
    def __init__(self, filas):
        self.filas = filas

    async def execute(self, _consulta):
        return _Resultado(self.filas)


def test_generar_con_corchetes_pide_confirmarlo_antes_de_compilar(monkeypatch):
    secs = [N(clave="formula", titulo="Fórmula legal", contenido=_doc("Artículo 1. [Pegue aquí el texto vigente]"))]

    async def proyecto(*_):
        return N(id=12, codigo="PL-12", titulo="x")

    def no_compone(*_a, **_k):   # sin confirmar no se compone ni se compila nada
        raise AssertionError("no debía componer")

    monkeypatch.setattr(api, "_proyecto", proyecto)
    monkeypatch.setattr(api, "_componer", no_compone)
    with pytest.raises(HTTPException) as e:
        asyncio.run(api.generar_pdf(12, None, N(id=1, rol="asesor"), _Sesion(secs)))
    assert e.value.status_code == 409
    assert e.value.detail["codigo"] == "texto_incompleto" and e.value.detail["partes"] == ["Fórmula legal"]
    # Con `forzar` sigue a componer (aquí, la prueba lo corta ahí).
    with pytest.raises(AssertionError, match="no debía componer"):
        asyncio.run(api.generar_pdf(12, api.GenerarProyecto(forzar=True), N(id=1, rol="asesor"), _Sesion(secs)))
