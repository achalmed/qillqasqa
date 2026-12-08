"""Las hojas (2026-11-19): escribir libre con el papel de la entidad, sin trámite (servicios/hojas.py, api/hojas.py)."""
from datetime import datetime, timezone
from types import SimpleNamespace

from qillqasqa.latex.generador import generar_maestro
from qillqasqa.modelos import Hoja
from qillqasqa.servicios import hojas
from qillqasqa.tipos import TIPOS

CUERPO = {"type": "doc", "content": [
    {"type": "paragraph"},
    {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Demandas en el Sector Educación"}]},
    {"type": "paragraph", "content": [{"type": "text", "text": "El pueblo está cansado del abandono del Estado."}]},
    {"type": "bulletList", "content": [{"type": "listItem", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "Luis Carranza: CUI 2705271"}]}]}]},
]}

EDISON = SimpleNamespace(id=1, rol="administrador")
ASESOR = SimpleNamespace(id=2, rol="asesor")
INVITADO = SimpleNamespace(id=3, rol="invitado")


def _hoja(**k):
    base = {"id": 7, "titulo": "", "cuerpo": CUERPO, "dueno_id": 1, "compartida": False, "imprimir_titulo": False,
            "version": 1, "eliminada_en": None, "actualizada_en": datetime(2026, 11, 19, tzinfo=timezone.utc)}
    return Hoja(**{**base, **k})


def test_no_es_un_tipo_del_tramite():
    assert "hoja" not in TIPOS and "documento_libre" not in TIPOS


def test_la_hoja_es_de_quien_la_crea():
    h = _hoja()
    assert hojas.puede_editar(h, EDISON)
    assert not hojas.puede_ver(h, ASESOR) and not hojas.puede_editar(h, ASESOR)


def test_compartida_la_edita_el_equipo_y_el_invitado_solo_la_lee():
    h = _hoja(compartida=True)
    assert hojas.puede_editar(h, ASESOR)
    assert hojas.puede_ver(h, INVITADO) and not hojas.puede_editar(h, INVITADO)


def test_quitada_no_la_ve_nadie():
    assert not hojas.puede_ver(_hoja(eliminada_en=datetime.now(timezone.utc)), EDISON)


def test_sin_nombre_toma_la_primera_linea():
    assert hojas.nombre_visible(_hoja()) == "Demandas en el Sector Educación"
    assert hojas.nombre_visible(_hoja(titulo="  Oralización   del lunes ")) == "Oralización del lunes"
    assert hojas.nombre_visible(_hoja(cuerpo={"type": "doc", "content": []})) == hojas.SIN_TITULO


def test_la_ficha_no_trae_el_cuerpo_y_cuenta_palabras():
    f = hojas.ficha(_hoja(), EDISON, {1: "Edison"})
    assert "cuerpo" not in f and f["mia"] and f["dueno"] == "Edison" and f["palabras"] == 17


def test_el_titulo_solo_se_imprime_si_se_pide():
    assert hojas.campos_pdf(_hoja(titulo="ORALIZACIÓN"))["titulo"] == ""
    assert hojas.campos_pdf(_hoja(titulo="ORALIZACIÓN", imprimir_titulo=True))["titulo"] == "ORALIZACIÓN"
    assert hojas.campos_pdf(_hoja(cuerpo={"type": "doc", "content": []}, imprimir_titulo=True))["titulo"] == ""


def test_el_maestro_es_el_papel_y_el_texto():
    tex = generar_maestro("hoja", {"titulo": "ORALIZACIÓN"}, CUERPO)
    assert "{hoja}" in tex and "\\titulohoja{ORALIZACIÓN}" in tex
    assert "\\hojaencabezado{2}{Demandas en el Sector Educación}" in tex and "\\begin{itemize}" in tex
    for ausente in ("\\bloquefirma", "\\selloalfondo", "\\lugaryfecha", "\\destinatario", "\\numerodocumento", "\\atentamente"):
        assert ausente not in tex


def test_una_hoja_vacia_compila():
    assert "\\mbox{}" in generar_maestro("hoja", {}, {"type": "doc", "content": []})


def test_el_nombre_del_pdf():
    assert hojas.nombre_pdf(_hoja(titulo="Oralización: Pleno / lunes")) == "Oralización Pleno  lunes.pdf"
