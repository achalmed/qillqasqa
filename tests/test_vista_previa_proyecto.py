"""tests/test_vista_previa_proyecto.py — la vista previa de un proyecto de ley
se compila cuando cambia el contenido, y no por abrir, mirar o cambiar de parte
(2026-12-03). Sin LaTeX: se cuenta cuántas veces se habría llamado al build.

Uso: cd ~/Documents/qillqasqa && ~/Documents/qillqa/backend/.venv/bin/python -m pytest -q tests/test_vista_previa_proyecto.py
"""

import asyncio
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.latex import compilador  # noqa: E402
from qillqasqa.servicios import vista_previa as cache  # noqa: E402

PARRAFO = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Artículo 1."}]}]}


# ============================================================================
# La huella: qué la cambia y qué no
# ============================================================================


def _carpeta(tmp_path, texto="\\documentclass{proyecto-de-ley}\n"):
    (tmp_path / "metadata.tex").write_text("\\meta{titulo}{Ley X}\n", encoding="utf-8")
    maestro = tmp_path / "proyecto-de-ley.tex"
    maestro.write_text(texto, encoding="utf-8")
    return maestro


def _marco(tmp_path):
    marco = tmp_path / "marco"
    (marco / "classes").mkdir(parents=True)
    (marco / "classes" / "proyecto-de-ley.cls").write_text("% clase\n", encoding="utf-8")
    return marco


def test_la_misma_entrada_da_la_misma_huella(tmp_path):
    maestro = _carpeta(tmp_path)
    assert cache.huella(maestro) == cache.huella(maestro)


def test_una_coma_en_el_maestro_cambia_la_huella(tmp_path):
    maestro = _carpeta(tmp_path)
    antes = cache.huella(maestro)
    maestro.write_text(maestro.read_text(encoding="utf-8") + ",", encoding="utf-8")
    assert cache.huella(maestro) != antes


def test_la_ficha_del_proyecto_cambia_la_huella(tmp_path):
    """metadata.tex lleva autor, lugar y fecha: cambiarlos cambia el PDF."""
    maestro = _carpeta(tmp_path)
    antes = cache.huella(maestro)
    (tmp_path / "metadata.tex").write_text("\\meta{titulo}{Ley Y}\n", encoding="utf-8")
    assert cache.huella(maestro) != antes


def test_una_fotografia_nueva_cambia_la_huella(tmp_path):
    maestro = _carpeta(tmp_path)
    antes = cache.huella(maestro)
    (tmp_path / "imagenes").mkdir()
    (tmp_path / "imagenes" / "abc.jpg").write_bytes(b"\xff\xd8\xff foto")
    assert cache.huella(maestro) != antes


def test_un_cambio_del_marco_cambia_la_huella(tmp_path):
    """El .tex no cambia, pero el PDF sí: un despliegue del marco recompila."""
    maestro = _carpeta(tmp_path)
    marco = _marco(tmp_path)
    antes = cache.huella(maestro, marco)
    (marco / "classes" / "proyecto-de-ley.cls").write_text("% clase corregida\n", encoding="utf-8")
    assert cache.huella(maestro, marco) != antes


def test_un_cambio_del_perfil_cambia_la_huella(tmp_path):
    """El titular y su cargo salen del perfil de la entidad, no del .tex."""
    maestro = _carpeta(tmp_path)
    perfil = tmp_path / "perfil"
    perfil.mkdir()
    (perfil / "perfil-despacho.tex").write_text("% titular\n", encoding="utf-8")
    antes = cache.huella(maestro, None, perfil)
    (perfil / "perfil-despacho.tex").write_text("% otro titular\n", encoding="utf-8")
    assert cache.huella(maestro, None, perfil) != antes


def test_sin_marco_ni_perfil_no_revienta(tmp_path):
    maestro = _carpeta(tmp_path)
    assert cache.huella(maestro, tmp_path / "no-existe", tmp_path / "tampoco")


# ============================================================================
# La decisión: ¿hay que compilar?
# ============================================================================


def test_sin_pdf_siempre_se_compila(tmp_path):
    maestro = _carpeta(tmp_path)
    h = cache.huella(maestro)
    cache.anotar(tmp_path, h, 23)
    assert cache.al_dia(tmp_path, tmp_path / "vista-previa.pdf", h) is None


def test_con_el_pdf_y_la_misma_huella_no_se_compila(tmp_path):
    maestro = _carpeta(tmp_path)
    pdf = tmp_path / "vista-previa.pdf"
    pdf.write_bytes(b"%PDF")
    h = cache.huella(maestro)
    cache.anotar(tmp_path, h, 23)
    marca = cache.al_dia(tmp_path, pdf, h)
    assert marca is not None and marca["paginas"] == 23 and marca["en"]


def test_si_el_contenido_cambio_se_compila(tmp_path):
    maestro = _carpeta(tmp_path)
    pdf = tmp_path / "vista-previa.pdf"
    pdf.write_bytes(b"%PDF")
    cache.anotar(tmp_path, cache.huella(maestro), 23)
    maestro.write_text("\\documentclass{proyecto-de-ley}\n% una coma más,\n", encoding="utf-8")
    assert cache.al_dia(tmp_path, pdf, cache.huella(maestro)) is None


def test_una_marca_rota_no_tumba_la_vista_previa(tmp_path):
    maestro = _carpeta(tmp_path)
    pdf = tmp_path / "vista-previa.pdf"
    pdf.write_bytes(b"%PDF")
    (tmp_path / cache.MARCA).write_text("{esto no es json", encoding="utf-8")
    assert cache.al_dia(tmp_path, pdf, cache.huella(maestro)) is None


# ============================================================================
# El endpoint: cuántas compilaciones por gesto
# ============================================================================


@pytest.fixture()
def banco(tmp_path, monkeypatch):
    """Un proyecto con dos partes y el endpoint listo para llamarse, con el
    build contado y sin LaTeX. Devuelve (llamar, veces)."""
    documentos = tmp_path / "documentos"
    documentos.mkdir()
    monkeypatch.setenv("MDD_DOCUMENTOS", str(documentos))
    from qillqasqa.config import config

    monkeypatch.setattr(config, "mdd_documentos", str(documentos))
    monkeypatch.setattr(config, "mdd_ruta", str(_marco(tmp_path)))
    monkeypatch.setattr(config, "mdd_perfil", "")

    from qillqasqa.api import proyectos as api

    p = SimpleNamespace(id=1, codigo="PL-2026-010", titulo="Ley de prueba", numero_oficial=None,
                        fecha_presentacion=None, datos={}, colaboracion=True)
    secs = [
        SimpleNamespace(id=1, clave="titulo", titulo="Título de la ley", grupo="", orden=1,
                        contenido=PARRAFO, borrador=None, obligatoria=True, apagada=False),
        SimpleNamespace(id=2, clave="formula", titulo="Parte sustantiva", grupo="", orden=2,
                        contenido=PARRAFO, borrador=None, obligatoria=True, apagada=False),
    ]
    usuario = SimpleNamespace(id=2)

    veces = []

    async def build_falso(maestro):
        veces.append(maestro)
        pdf = maestro.parent / "compilado.pdf"
        pdf.write_bytes(b"%PDF compilado")
        return compilador.ResultadoCompilacion(True, pdf, "PDF generado.")

    monkeypatch.setattr(api, "ejecutar_build", build_falso)
    monkeypatch.setattr(api, "_proyecto", lambda sesion, pid: _devolver(p))

    class Sesion:
        async def execute(self, *a, **k):
            return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: secs))

    def llamar(contenido=None, clave="", forzar=False):
        datos = api.DatosVistaPrevia(clave=clave, contenido=contenido, forzar=forzar)
        return asyncio.run(api.vista_previa(1, datos, usuario, Sesion()))

    return llamar, veces, secs


async def _devolver(x):
    return x


def test_abrir_y_mirar_no_compila_dos_veces(banco):
    """Abrir «El documento», abrir una herramienta y volver a mirar: una sola
    compilación, la primera, cuando aún no había PDF."""
    llamar, veces, _ = banco
    primera = llamar()
    assert primera["compilado"] is True and len(veces) == 1
    for _ in range(4):
        r = llamar()
        assert r["compilado"] is False
        assert r["generado_en"] == primera["generado_en"]
    assert len(veces) == 1


def test_cambiar_de_parte_sin_escribir_no_compila(banco):
    """Pasar de una parte a otra manda su texto tal como está: el .tex sale
    idéntico y no hay nada que compilar."""
    llamar, veces, secs = banco
    llamar()
    assert len(veces) == 1
    llamar(contenido=PARRAFO, clave="titulo")
    llamar(contenido=PARRAFO, clave="formula")
    assert len(veces) == 1


def test_escribir_si_compila(banco):
    """Y cuando sí se escribe, la vista previa se rehace: esa parte funciona."""
    llamar, veces, _ = banco
    llamar()
    nuevo = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Artículo 1-A."}]}]}
    r = llamar(contenido=nuevo, clave="formula")
    assert r["compilado"] is True and len(veces) == 2


def test_recompilar_ahora_compila_aunque_nada_cambie(banco):
    """El botón de recargar del panel: lo automático se puede forzar a mano."""
    llamar, veces, _ = banco
    llamar()
    assert llamar(forzar=True)["compilado"] is True
    assert len(veces) == 2


def test_un_fallo_conserva_el_ultimo_pdf_bueno(banco, monkeypatch):
    """Y no deja la marca puesta: el siguiente intento vuelve a compilar."""
    llamar, veces, _ = banco
    from qillqasqa.api import proyectos as api
    from fastapi import HTTPException

    llamar()
    pdf = next(iter(veces)).parent / "vista-previa.pdf"
    bueno = pdf.read_bytes()

    async def build_roto(maestro):
        veces.append(maestro)
        return compilador.ResultadoCompilacion(False, None, "falta un paquete")

    monkeypatch.setattr(api, "ejecutar_build", build_roto)
    nuevo = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Otro texto."}]}]}
    with pytest.raises(HTTPException) as fallo:
        llamar(contenido=nuevo, clave="formula")
    assert fallo.value.status_code == 422
    assert pdf.is_file() and pdf.read_bytes() == bueno
    with pytest.raises(HTTPException):
        llamar(contenido=nuevo, clave="formula")
    assert len(veces) == 3
