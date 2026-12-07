"""tests/test_asunto_formato.py — alineación y mayúsculas del asunto y de la referencia del oficio.

Edison 2026-11-08: el ⚙ del asunto y el de la referencia eligen la alineación del texto
(izquierda, justificado, derecha) sin mover el bloque, y si va TODO EN MAYÚSCULAS o como se
escribió. Pruebas puras (sin base). Uso: .venv/bin/python -m pytest -q tests/test_asunto_formato.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.latex import generador as g  # noqa: E402

BASE = {"asunto": "Solicitud de inclusión de artículos", "referencia": "Oficio n.º 12-2026"}


def _oficio(**fmt) -> str:
    return g._maestro_oficio({**BASE, **fmt}, {"type": "doc", "content": []})


def test_de_fabrica_no_emite_nada_y_respeta_lo_escrito():
    tex = _oficio()
    assert "\\setalineacion" not in tex
    assert "Solicitud de inclusión de artículos" in tex
    assert "\\referencia{Oficio n.º 12-2026}" in tex


def test_alineacion_valida_se_emite_por_parte():
    tex = _oficio(fmt_asunto_alineacion="justificado", fmt_referencia_alineacion="derecha")
    assert "\\setalineacionasunto{justificado}" in tex
    assert "\\setalineacionreferencia{derecha}" in tex
    # Antes del documento: el preámbulo, tras cargar la clase.
    assert tex.index("\\setalineacionasunto") < tex.index("\\begin{document}")


def test_alineacion_desconocida_se_ignora():
    tex = _oficio(fmt_asunto_alineacion="}\\input{x}", fmt_referencia_alineacion="izquierda")
    assert "\\setalineacion" not in tex


def test_mayusculas_por_parte_con_tildes():
    tex = _oficio(fmt_asunto_mayusculas="si")
    assert "SOLICITUD DE INCLUSIÓN DE ARTÍCULOS" in tex
    assert "\\referencia{Oficio n.º 12-2026}" in tex      # la referencia, como se escribió
    tex = _oficio(fmt_referencia_mayusculas="si")
    assert "\\referencia{OFICIO N.º 12-2026}" in tex
    assert "Solicitud de inclusión de artículos" in tex


def test_mayusculas_en_varias_referencias_conservan_las_letras():
    tex = g.referencia_latex({"referencia": "a) Carta 1\nInforme técnico", "fmt_referencia_mayusculas": "si"})
    assert "\\itemreferencia{a}{CARTA 1}" in tex
    assert "\\itemreferencia{b}{INFORME TÉCNICO}" in tex


def test_estilo_b_de_fabrica_y_a_elegible():
    """Edison 2026-11-16: el asunto y la referencia salen en el estilo B (desde el margen, «Asunto :» en una columna)
    salvo que el documento elija A; la orden va protegida porque solo la estructura del oficio la define."""
    assert "\\ifdefined\\setestiloasunto\\setestiloasunto{B}\\fi" in _oficio()
    assert "setestiloasunto" not in _oficio(fmt_asunto_estilo="A")
    assert _oficio().index("\\setestiloasunto") < _oficio().index("\\begin{document}")


def test_estilo_b_en_word():
    import io

    from docx import Document

    from qillqasqa.servicios.exportar_docx import documento_a_docx

    def asunto(campos):
        doc = Document(io.BytesIO(documento_a_docx(campos, {"type": "doc", "content": []})))
        return next(p for p in doc.paragraphs if "inclusión" in p.text)

    b = asunto(dict(BASE))
    assert b.text.startswith("Asunto\t:\t") and round(b.paragraph_format.left_indent.cm, 1) == 3.6
    a = asunto({**BASE, "fmt_asunto_estilo": "A"})
    assert a.text.startswith("ASUNTO: ")
