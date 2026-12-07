"""tests/test_nota_en_cuadro.py — una nota al pie DENTRO de un cuadro se compone bajo el cuadro, no al pie
de la página (2026-12-03).

El porqué está en `serializador._NOTAS_CUADRO`: `\\footnote` dentro de `longtable` se imprime encima del
texto (comprobado compilando el PL-2026-010 con el motor del marco) y, en APA 7, la nota de una tabla va
debajo de la tabla con una letra voladita.
"""
from qillqasqa.latex.serializador import cuerpo_a_latex, letra_nota_cuadro


def _nota(texto):
    return {"type": "footnote", "attrs": {"texto": texto}}


def _celda(*hijos):
    return {"type": "tableCell", "content": [{"type": "paragraph", "content": list(hijos)}]}


def _cuadro(*filas, **attrs):
    return {"type": "table", "attrs": attrs, "content": [{"type": "tableRow", "content": list(f)} for f in filas]}


def test_letra_de_la_nota():
    assert [letra_nota_cuadro(n) for n in (1, 2, 26, 27, 28)] == ["a", "b", "z", "aa", "ab"]


def test_la_nota_de_una_celda_no_es_footnote_y_sale_bajo_el_cuadro():
    doc = {"type": "doc", "content": [
        _cuadro(
            [_celda({"type": "text", "text": "603 964"}, _nota("ESCALE, Censo Escolar 2025."))],
            [_celda({"type": "text", "text": "998"}, _nota("Padrón de servicios activos"))],
            titulo="Magnitudes", fuente="Minedu.",
        ),
    ]}
    tex = cuerpo_a_latex(doc)
    assert "\\footnote{" not in tex              # ninguna nota al pie dentro del cuadro
    assert "\\textsuperscript{a}" in tex          # la llamada, en la celda
    assert "\\textsuperscript{b}" in tex
    assert "Nota: " in tex and "ESCALE, Censo Escolar 2025." in tex
    # Las notas van DESPUÉS del cuadro y después de su fuente.
    assert tex.index("\\end{longtable}") < tex.index("Fuente: Minedu.") < tex.index("Nota: ")
    # A una nota sin punto final se le pone (son oraciones, como en APA).
    assert "Padrón de servicios activos." in tex


def test_fuera_del_cuadro_la_nota_sigue_siendo_footnote_y_su_numeracion_no_la_gastan_las_del_cuadro():
    doc = {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "Antes"}, _nota("Primera")]},
        _cuadro([_celda({"type": "text", "text": "x"}, _nota("De la celda"))], titulo="C"),
        {"type": "paragraph", "content": [{"type": "text", "text": "Después"}, _nota("2 Segunda")]},
    ]}
    tex = cuerpo_a_latex(doc)
    assert "\\footnote{Primera}" in tex
    # La del cuadro no gasta número: la siguiente sigue siendo la 2 y se le quita el «2» pegado de Word.
    assert "\\footnote{Segunda}" in tex
    assert "\\footnote{De la celda}" not in tex


def test_el_cuadro_con_notas_pide_sitio_para_ellas_y_no_las_deja_solas():
    """Un cuadro corto que termina al pie de la página se llevaba su línea «Nota:» a la siguiente, con las letras de
    las celdas en una hoja y su explicación en otra. Pide el sitio desde el principio; sin notas, nada cambia."""
    con = cuerpo_a_latex({"type": "doc", "content": [
        _cuadro([_celda({"type": "text", "text": "x"}, _nota("Una")), ], titulo="T", fuente="F."),
    ]})
    sin = cuerpo_a_latex({"type": "doc", "content": [
        _cuadro([_celda({"type": "text", "text": "x"})], titulo="T", fuente="F."),
    ]})
    assert r"\needspace{9\baselineskip}" in con      # 7 de siempre + 2 por la nota
    assert r"\needspace{7\baselineskip}" in sin      # un cuadro sin notas sale exactamente como antes
    assert r"\nopagebreak{\footnotesize\noindent Nota:" in con
