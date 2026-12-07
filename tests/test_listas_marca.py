"""tests/test_listas_marca.py — la MARCA de una lista numerada en el .tex (2026-11-28).

El editor guarda el delimitador que se escribió («1.», «1)», «(1)») y, en la numeración compuesta,
el prefijo del padre («1.1.»). El motor debe escribir ESA etiqueta, no la que suponía antes, y una
lista anidada debe arrancar donde empieza el texto de su elemento padre (labelindent=0pt): si no,
enumitem le suma otra sangría de párrafo y el segundo nivel se va muy a la derecha o queda al ras
del primero (los dos defectos que Edison marcó en los oficios 205 y 245). Pruebas puras.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.latex import serializador as s  # noqa: E402


def _item(texto, *bloques):
    return {"type": "listItem", "content": [{"type": "paragraph", "content": [{"type": "text", "text": texto}]}, *bloques]}


def _ol(attrs, *items):
    return {"type": "orderedList", "attrs": attrs, "content": list(items)}


def test_delimitador_tal_como_se_escribio():
    assert "label={\\arabic*.}" in s._bloque(_ol({"delim": "."}, _item("Uno")), "oficio")
    assert "label={\\arabic*)}" in s._bloque(_ol({"delim": ")"}, _item("Uno")), "oficio")
    assert "label={(\\arabic*)}" in s._bloque(_ol({"delim": "()"}, _item("Uno")), "oficio")
    assert "label={\\Roman*.}" in s._bloque(_ol({"type": "I", "delim": "."}, _item("Uno")), "oficio")
    assert "label={\\Alph*.}" in s._bloque(_ol({"type": "A", "delim": "."}, _item("Uno")), "oficio")


def test_sin_delimitador_manda_el_de_siempre():
    """Un documento guardado antes del atributo sale igual que siempre: «1.» y «a)»."""
    assert "label={\\arabic*.}" in s._bloque(_ol({}, _item("Uno")), "oficio")
    assert "label={\\alph*)}" in s._bloque(_ol({"type": "a"}, _item("Uno")), "oficio")


def test_numeracion_compuesta():
    anidada = _ol({"type": "I", "delim": "."}, _item("SOBRE LOS KITS", _ol({"delim": ".", "conPadre": True, "prefijo": "1."}, _item("Informe detallado."))))
    tex = s._bloque(anidada, "oficio")
    assert "label*={\\arabic*.}" in tex, "la etiqueta se arma con la del padre"
    # Suelta (sin su «1.» encima): el prefijo va escrito.
    suelta = s._bloque(_ol({"delim": ".", "prefijo": "1."}, _item("Autorízase.")), "oficio")
    assert "label={1.\\arabic*.}" in suelta


def test_prefijo_solo_admite_digitos_y_puntos():
    tex = s._bloque(_ol({"delim": ".", "prefijo": "1.\\danger{x}"}, _item("Uno")), "oficio")
    assert "\\danger" not in tex
    assert "label={1.\\arabic*.}" in tex


def test_lista_anidada_arranca_al_ras_del_texto_del_padre():
    doc = _ol({"delim": "."}, _item("Padre", {"type": "bulletList", "content": [_item("Hija")]}))
    tex = s._bloque(doc, "oficio")
    assert tex.count("labelindent=0pt") == 1, "solo la de adentro"
    assert tex.index("itemize") > tex.index("labelindent=0pt") or "itemize}[labelindent=0pt]" in tex


def test_el_nivel_no_se_queda_pegado_entre_listas_hermanas():
    """Dos listas seguidas en la raíz: ninguna es anidada."""
    doc = {"type": "doc", "content": [_ol({"delim": "."}, _item("Uno")), _ol({"delim": "."}, _item("Dos"))]}
    assert "labelindent=0pt" not in s.cuerpo_a_latex(doc)


def test_label_estrella_solo_dentro_de_una_lista_numerada():
    """`label*` antepone la etiqueta del padre: dentro de un `itemize` antepondría la viñeta."""
    dentro_de_vinetas = {"type": "bulletList", "content": [
        {"type": "listItem", "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "Padre"}]},
            _ol({"delim": ".", "conPadre": True, "prefijo": "1."}, _item("Hija")),
        ]},
    ]}
    tex = s._bloque(dentro_de_vinetas, "oficio")
    assert "label*" not in tex
    assert "label={1.\\arabic*.}" in tex, "se cae al prefijo escrito"


def test_la_cadena_de_marcas_por_nivel():
    """Una lista sin marca propia (la del botón o la de un Tab) toma la de su nivel: 1. · a) · i)."""
    hondo = _ol({}, _item("Uno", _ol({}, _item("Dos", _ol({}, _item("Tres"))))))
    tex = s._bloque(hondo, "oficio")
    assert "label={\\arabic*.}" in tex
    assert "label={\\alph*)}" in tex
    assert "label={\\roman*)}" in tex


def test_ordinales_escritos():
    tex = s._bloque(_ol({"type": "ordinal", "delim": ":"}, _item("Uno"), _item("Dos")), "oficio")
    assert "label={\\ordinalqillqa*:}" in tex
    assert "widest*=2" in tex, "el ancho se mide con la etiqueta del último elemento"
    fem = s._bloque(_ol({"type": "ordinala", "delim": ".-"}, _item("Una")), "oficio")
    assert "label={\\ordinalaqillqa*.-}" in fem


def test_delimitadores_nuevos():
    assert "label={\\arabic*.-}" in s._bloque(_ol({"delim": ".-"}, _item("Uno")), "oficio")
    assert "label={\\arabic*\\textdegree{}}" in s._bloque(_ol({"delim": "°"}, _item("Uno")), "oficio")
    assert "label={\\arabic*:}" in s._bloque(_ol({"delim": ":"}, _item("Uno")), "oficio")


def _ul(attrs, *items):
    return {"type": "bulletList", "attrs": attrs, "content": list(items)}


def test_vineta_elegida_en_la_barra():
    """La viñeta que se elige en la barra sale en el PDF; sin elegir, manda la del nivel."""
    assert "label={\\textbullet}" in s._bloque(_ul({"vineta": "•"}, _item("Uno")), "oficio")
    assert "$\\circ$" in s._bloque(_ul({"vineta": "◦"}, _item("Uno")), "oficio")
    assert "\\textendash" in s._bloque(_ul({"vineta": "–"}, _item("Uno")), "oficio")
    assert "rule[0.06em]" in s._bloque(_ul({"vineta": "▪"}, _item("Uno")), "oficio")
    # Sin viñeta propia no se escribe ninguna opción: la pone core/config/listas.tex por nivel.
    suelta = s._bloque(_ul({}, _item("Uno")), "oficio")
    assert "label=" not in suelta
    assert "\\begin{itemize}" in suelta
