"""Gráficos estadísticos del texto (qillqasqa/latex/grafico.py, 2026-11-18): lo que la figura hace cumplir."""

import json

from qillqasqa.latex import grafico as g
from qillqasqa.latex import proyecto_ley as pl
from qillqasqa.latex.serializador import _bloque, con_paquetes


def nodo(tipo="barras", filas=None, **kw):
    return {"tipo": tipo, "titulo": kw.pop("titulo", "Fallecidos por departamento"), "fuente": kw.pop("fuente", "Defensoría del Pueblo (2023)."),
            "datos": json.dumps({"series": kw.pop("series", []), "filas": filas or []}), **kw}


def test_cifras_en_espanol():
    assert g.cifra(81.7) == "81,7"
    assert g.cifra(4000) == "4000"            # cuatro cifras, sin separar (RAE)
    assert g.cifra(10000) == "10\u2009000"     # desde cinco, espacio fino
    assert g.cifra(22.1, unidad="%") == "22,1\u00a0%"
    assert g.cifra(100, unidad="S/") == "S/ 100"
    assert g.cifra(None) == "s. d."
    assert g.rango(10, 20, unidad="días") == "de 10 a 20 días"


def test_lee_cifras_escritas_a_mano():
    d = g.leer(nodo(filas=[{"etiqueta": "A", "valores": ["1.250,5"]}, {"etiqueta": "B", "valor": "3 533"}, {"etiqueta": "C", "valores": ["n.d."]}]))
    assert [f["valores"][0] for f in d["filas"]] == [3533.0, 1250.5, None]


def test_barras_ordenadas_de_mayor_a_menor_y_desde_cero():
    d = g.leer(nodo(filas=[{"etiqueta": "Lima", "valores": [1]}, {"etiqueta": "Puno", "valores": [21]}, {"etiqueta": "Ayacucho", "valores": [10]}]))
    assert [f["etiqueta"] for f in d["filas"]] == ["Puno", "Ayacucho", "Lima"]
    assert g.escala(0, 21)[0] == 0 and g.escala(0, 21)[-1] >= 21


def test_el_orden_se_respeta_si_se_pide():
    d = g.leer(nodo(ordenar="no", filas=[{"etiqueta": "Lima", "valores": [1]}, {"etiqueta": "Puno", "valores": [21]}]))
    assert [f["etiqueta"] for f in d["filas"]] == ["Lima", "Puno"]


def test_escala_redonda():
    assert g.escala(0, 21) == [0, 5, 10, 15, 20, 25]
    assert g.escala(0, 954) == [0, 200, 400, 600, 800, 1000]
    assert g.escala(200, 600)[0] == 200


def test_figura_con_rotulo_titulo_y_fuente():
    tex = _bloque({"type": "grafico", "attrs": nodo(filas=[{"etiqueta": "Puno", "valores": [21]}])}, "proyecto-de-ley")
    assert "FIGURA — N° \\thefiguraqillqa" in tex and "Fallecidos por departamento" in tex and "Fuente:" in tex
    assert "\\begin{tikzpicture}" in tex and "\\begin{minipage}" in tex
    completo = con_paquetes("\\documentclass{x}\n\\begin{document}\n" + tex + "\n\\end{document}")
    assert "\\usepackage{tikz}" in completo and "\\newcounter{figuraqillqa}" in completo


def test_no_pasa_latex_del_usuario():
    tex = g.a_latex(nodo(titulo="\\input{/etc/passwd}", filas=[{"etiqueta": "x}\\def\\a{", "valores": [1]}]))
    assert "\\input{/etc" not in tex and "\\def\\a" not in tex
    assert "\\textbackslash{}input" in tex


def test_rango_estimado_y_destacado():
    tex = g.dibujo(nodo(ordenar="no", unidad="días", filas=[
        {"etiqueta": "Hacienda", "valores": [10], "hasta": 20},
        {"etiqueta": "No oficial", "valores": [100], "rotulo": "más de 100", "estimado": True},
        {"etiqueta": "Pueblo", "valores": [7], "destacado": True},
    ]))
    assert "puka200" in tex and "de 10 a 20 días" in tex      # el rango: claro y oscuro
    assert "pattern=north east lines" in tex and "más de 100" in tex   # lo estimado, rayado
    assert "neutral500" in tex                                  # lo no destacado pasa a gris


def test_cronologia_y_lineas():
    c = g.dibujo(nodo("cronologia", [{"etiqueta": "22 jun", "texto": "Marcha en Huanta.", "destacado": True}, {"etiqueta": "24 jun", "texto": "Decreto Ley 17717."}]))
    assert "22 jun" in c and "Marcha en Huanta." in c and "(p0) -- (p1)" in c
    lin = g.dibujo(nodo("lineas", [{"etiqueta": "2019", "valores": [1, 2]}, {"etiqueta": "2020", "valores": [None, 3]}, {"etiqueta": "2021", "valores": [2, 4]}],
                        series=["PIM", "Devengado"]))
    assert "PIM" in lin and "Devengado" in lin


def test_signos_que_la_letra_no_trae():
    assert g.escapar("≈ 7 días") == "\\ensuremath{\\approx} 7 días"


def test_avisos_de_una_figura_sin_fuente():
    secciones = [{"clave": "evidencia", "contenido": {"type": "doc", "content": [{"type": "grafico", "attrs": nodo(fuente="", filas=[{"etiqueta": "A", "valores": [1]}])}]}}]
    assert any("no tiene fuente" in a for a in pl.avisos_de_figuras(secciones))


def test_datos_planos_para_word_y_markdown():
    cab, filas = g.datos_planos(nodo(eje="Personas", filas=[{"etiqueta": "Puno", "valores": [21]}, {"etiqueta": "Hacienda", "valores": [10], "hasta": 20}]))
    assert cab == ["Categoría", "Personas"] and ["Puno", "21"] in filas and ["Hacienda", "de 10 a 20"] in filas


def test_presentacion_por_grupo():
    t = pl.texto_presentacion({"grupo": "Grupo Parlamentario X", "presentacion": "grupo"}, "Nombre Apellido", "el artículo 107")
    assert t.startswith("\\noindent Los diputados que suscriben") and "a iniciativa del diputado" in t and "presentan" in t
    assert "El Diputado de la Rep" in pl.texto_presentacion({"grupo": "G"}, "N", "b")


def test_la_nota_preliminar_va_sin_numero():
    par = lambda t: {"type": "paragraph", "content": [{"type": "text", "text": t}]}  # noqa: E731
    sec = lambda c, t, x: {"clave": c, "titulo": t, "grupo": "exposicion", "contenido": {"type": "doc", "content": [par(x)]}}  # noqa: E731
    tex, _ = pl.maestro({"titulo": "Ley X", "datos": {}}, [
        {"clave": "sustantiva", "titulo": "S", "grupo": "formula", "contenido": {"type": "doc", "content": [par("a")]}},
        sec("preambulo", "Nota preliminar", "Siglas usadas."), sec("problema", "Planteamiento del problema público", "El problema."),
    ])
    assert tex.index("Siglas usadas.") < tex.index("seccionlegislativa[I]")
    assert "Nota preliminar" not in tex


def test_inciso_entre_parentesis():
    par = {"type": "paragraph", "content": [{"type": "text", "text": "(ii) Identificar a las personas beneficiarias."}]}
    assert pl._parrafo_o_inciso(par).startswith("\\itemlegislativo{(ii)}")
