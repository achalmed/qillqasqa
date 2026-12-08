"""Los formatos de una hoja y su papel (2026-12-07; servicios/hojas_formatos.py, latex/serializador.py).

Lo que se probó con el texto sustitutorio del diputado: el nombre completo de quien suscribe, la firma con aire para
firmar a mano (tres líneas en blanco que el PDF respeta) y el papel de la Cámara por omisión.
"""
from datetime import date

from qillqasqa.latex.serializador import cuerpo_a_latex
from qillqasqa.servicios import hojas_formatos as f

PERFIL = {"autor": "Nombre Segundo Apellido Otro", "cargo": "Diputado de la República", "lugar": "Lima"}
HOY = date(2026, 12, 7)


def _textos(nodo: dict) -> str:
    if nodo.get("type") == "text":
        return nodo.get("text", "")
    return "".join(_textos(h) for h in nodo.get("content") or [])


def _lineas(cuerpo: dict) -> list[str]:
    return [_textos(b) for b in cuerpo["content"]]


def test_texto_sustitutorio_lleva_el_nombre_de_quien_suscribe():
    titulo, cuerpo = f.armar("texto_sustitutorio", PERFIL, HOY)
    texto = " ".join(_lineas(cuerpo))
    assert titulo == "Texto sustitutorio"
    assert "el diputado que suscribe, Nombre Segundo Apellido Otro, al amparo del artículo 141" in texto
    assert "Lima, 7 de diciembre de 2026." in _lineas(cuerpo)


def test_la_firma_deja_tres_lineas_en_blanco_y_el_nombre_en_mayusculas():
    lineas = _lineas(f.armar("texto_sustitutorio", PERFIL, HOY)[1])
    i = lineas.index(f.LINEA_FIRMA)
    assert lineas[i - 3:i] == ["", "", ""]
    assert lineas[i + 1:i + 3] == ["NOMBRE SEGUNDO APELLIDO OTRO", "Diputado de la República"]


def test_quien_suscribe_concuerda_con_el_cargo():
    assert f.firmante({"autor": "A", "cargo": "Diputada de la República"})["quien_suscribe"] == "la diputada que suscribe"
    assert f.firmante({"autor": "A", "cargo": "Diputado de la República"})["quien_suscribe"] == "el diputado que suscribe"


def test_sin_perfil_usa_los_datos_neutros_del_marco():
    nombre = f.firmante({})
    assert (nombre["nombre"], nombre["cargo"], nombre["lugar"]) == ("Nombre Apellido", "Diputado de la República", "Lima")


def test_formato_desconocido_da_la_hoja_en_blanco():
    titulo, cuerpo = f.armar("no-existe", PERFIL, HOY)
    assert titulo == "" and _lineas(cuerpo) == [""]


def test_todos_los_formatos_arman_un_documento_que_compone():
    for clave in f.CLAVES_FORMATO:
        _, cuerpo = f.armar(clave, PERFIL, HOY)
        assert cuerpo["type"] == "doc" and cuerpo["content"]
        cuerpo_a_latex(cuerpo, "hoja")  # no revienta


def test_papel_valido_cae_en_la_camara():
    assert f.papel_valido("congreso") == "congreso"
    assert f.papel_valido("blanco") == "blanco"
    assert f.papel_valido("otro") == f.papel_valido(None) == "camara"


def test_la_linea_en_blanco_cuenta_solo_en_la_hoja():
    cuerpo = {"type": "doc", "content": [f._p("Antes."), f._vacio(), f._vacio(), f._p("Después.")]}
    assert cuerpo_a_latex(cuerpo, "hoja").count("\\vspace*{\\baselineskip}") == 2
    assert "\\vspace" not in cuerpo_a_latex(cuerpo, "oficio")
    assert "\\vspace" not in cuerpo_a_latex(cuerpo, "proyecto-de-ley")


# --- «Llevar a Hojas» (2026-12-07) ------------------------------------------------------------------------------------

TABLA = {"columnas": ["Departamento", "Pobreza (%)", "Anemia (%)"], "filas": [["Puno", 40, 67.2], ["Lima", 25, None]]}


def test_la_tabla_sugiere_su_grafico():
    g = f.grafico_desde_tabla(TABLA["columnas"], TABLA["filas"])
    assert g["tipo"] == "columnas" and g["series"] == ["Pobreza (%)", "Anemia (%)"]
    assert g["filas"][1] == {"etiqueta": "Lima", "valores": [25.0, None]}
    anual = f.grafico_desde_tabla(["Año", "PBI"], [["2023", 1], ["2024", 2]])
    assert anual["tipo"] == "columnas" and anual["eje"] == "PBI"          # pocos periodos: columnas, en su orden
    meses = f.grafico_desde_tabla(["Mes", "Oficios"], [[f"2026-{m:02d}", m] for m in range(1, 13)])
    assert meses["tipo"] == "lineas"
    assert f.grafico_desde_tabla(["Mes", "n"], [["set 2026", 1], ["oct 2026", 2]])["tipo"] == "columnas"
    assert f.grafico_desde_tabla(["A", "B"], [["x", "texto"]]) is None


def test_llevar_arma_la_figura_y_el_cuadro_con_su_fuente():
    titulo, cuerpo = f.llevada({"titulo": "Pobreza y anemia", "fuente": "INEI (2025).", "tabla": TABLA})
    figura, cuadro = cuerpo["content"][0], cuerpo["content"][1]
    assert titulo == "Pobreza y anemia"
    assert figura["type"] == "grafico" and figura["attrs"]["fuente"] == "INEI (2025)."
    assert cuadro["type"] == "table" and cuadro["attrs"] == {"titulo": "Pobreza y anemia", "fuente": "INEI (2025).", "estilo": "datos"}
    assert _textos(cuadro["content"][1]) == "Puno4067,2"
    tex = cuerpo_a_latex(cuerpo, "hoja")
    assert "FIGURA~" in tex and "CUADRO~" in tex and "INEI (2025)." in tex and "\\begin{tcolorbox}" in tex


def test_llevar_respeta_la_clase_del_grafico_y_lo_que_se_pide():
    grafico = {"tipo": "barras_apiladas", "series": ["A", "B"], "filas": [{"etiqueta": "2024", "valores": [1, 2]}], "eje2": "", "referencias": [{"valor": 3, "etiqueta": "Meta"}]}
    _, cuerpo = f.llevada({"titulo": "T", "fuente": "F", "grafico": grafico, "tabla": TABLA, "con_tabla": False})
    assert [n["type"] for n in cuerpo["content"]] == ["grafico", "paragraph"]
    assert cuerpo["content"][0]["attrs"]["tipo"] == "columnas_apiladas"
    assert '"referencias"' in cuerpo["content"][0]["attrs"]["datos"]


def test_llevar_un_grafico_de_consolidados_con_su_segundo_eje():
    espec = {"tipo": "combinado", "titulo": "PIM y avance", "categorias": ["Ene", "Feb"], "unidad": "S/", "unidad2": "%",
             "series": [{"nombre": "PIM", "valores": [100, 105], "eje": 1}, {"nombre": "Avance", "valores": [5, 12], "eje": 2}],
             "referencias": [{"valor": 50, "etiqueta": "Meta"}]}
    _, cuerpo = f.llevada({"titulo": "PIM y avance", "fuente": "MEF (2026).", "grafico": espec})
    figura, cuadro = cuerpo["content"][0], cuerpo["content"][1]
    import json
    datos = json.loads(figura["attrs"]["datos"])
    assert figura["attrs"]["tipo"] == "combinado" and datos["eje2"] == "%" and datos["series"] == ["PIM", "Avance"]
    assert datos["filas"][1] == {"etiqueta": "Feb", "valores": [105.0, 12.0]}
    assert _textos(cuadro["content"][0]) == "CategoríaPIMAvance"


def test_la_tabla_larga_del_observatorio_se_pivota():
    columnas = ["Territorio", "Periodo", "Valor", "Unidad"]
    filas = [["Perú", "2024", 35.33, "% de niños"], ["Perú", "2025", 34.9, "% de niños"],
             ["Puno", "2024", 70.1, "% de niños"], ["Puno", "2025", 68.0, "% de niños"]]
    g = f.grafico_desde_tabla(columnas, filas)
    assert g["tipo"] == "columnas" and g["series"] == ["Perú", "Puno"] and g["eje"] == "% de niños"
    assert g["filas"] == [{"etiqueta": "2024", "valores": [35.33, 70.1]}, {"etiqueta": "2025", "valores": [34.9, 68.0]}]
    solo = f.grafico_desde_tabla(columnas, filas[:2])
    assert solo["series"] == [] and [x["valores"] for x in solo["filas"]] == [[35.33], [34.9]]


def test_el_cuadro_llevado_tiene_el_diseno_de_la_tabla_de_consolidados():
    """Cabecera gris, hairlines y cifras a la derecha (informe_pdf.py::_tabla); nada de las rayas negras de booktabs."""
    _, cuerpo = f.llevada({"titulo": "T", "fuente": "F", "tabla": TABLA, "con_grafico": False})
    cuadro = cuerpo["content"][0]
    alinear = [[c["attrs"].get("align", "left") for c in fila["content"]] for fila in cuadro["content"]]
    assert alinear[0] == alinear[1] == ["left", "right", "right"]
    tex = cuerpo_a_latex(cuerpo, "hoja")
    assert "\\rowcolor{qgcabecera}" in tex and "qgrejilla" in tex and "\\fuentegrafico" in tex
    assert "\\toprule" not in tex and "\\bottomrule" not in tex


# --- La ayuda memoria y los rótulos de la hoja (2026-12-07) -------------------------------------------------------------


def test_la_ayuda_memoria_nace_en_su_papel_con_la_estructura_de_la_norma():
    """La estructura, la del prompt 22 y su contrato de pegado; del modelo, solo el formato (y sin el vino)."""
    titulo, cuerpo = f.armar("ayuda_memoria", PERFIL, HOY)
    assert titulo == "Ayuda memoria" and f.papel_de("ayuda_memoria") == "memoria" and f.papel_de("oralizacion") == "camara"
    niveles = [n["attrs"]["level"] for n in cuerpo["content"][:4]]
    assert niveles == [4, 1, 3, 5]
    assert "Periodo 2026-2027" in _textos(cuerpo["content"][0]) and "7 de diciembre de 2026" in _textos(cuerpo["content"][3])
    secciones = [_textos(n) for n in cuerpo["content"] if n["type"] == "heading" and n["attrs"]["level"] == 2]
    assert secciones == ["En pocas líneas", "Afirmaciones", "Recomendaciones", "Observaciones"]
    clases = [_textos(n)[:3] for n in cuerpo["content"] if n["type"] == "paragraph" and _textos(n).startswith("[") and "] [" in _textos(n)]
    assert clases == ["[H]", "[D]", "[I]", "[P]"]
    tex = cuerpo_a_latex(cuerpo, "hoja")
    assert "\\hojaencabezado{1}{Ayuda memoria}" in tex and "itemize" in tex and "vino" not in tex


def test_el_pie_y_el_periodo():
    assert f.pie_despacho(PERFIL) == "Despacho del diputado Nombre Segundo Apellido Otro"
    assert f.pie_despacho({"autor": "Ana Paz", "cargo": "Diputada de la República"}) == "Despacho de la diputada Ana Paz"
    assert f.periodo_anual(date(2026, 7, 26)) == "2025-2026" and f.periodo_anual(date(2026, 7, 27)) == "2026-2027"
    assert "memoria" in f.CLAVES_PAPEL


def test_los_titulos_de_la_hoja_por_nivel_y_los_demas_documentos_sin_cambio():
    doc = {"type": "doc", "content": [{"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "A"}]}]}
    assert cuerpo_a_latex(doc, "hoja") == "\\hojaencabezado{2}{A}"
    assert cuerpo_a_latex(doc, "oficio") == "\\textbf{A}"


def test_el_rotulo_elegante_solo_en_la_hoja():
    _, cuerpo = f.llevada({"titulo": "T", "fuente": "F", "tabla": TABLA})
    oficio = cuerpo_a_latex(cuerpo, "oficio")
    assert "FIGURA — N°" in oficio and "CUADRO — N°" in oficio and "tcolorbox" not in oficio


def test_la_vineta_que_empieza_con_corchete_no_pierde_su_marca():
    tex = cuerpo_a_latex({"type": "doc", "content": [f._vinetas("[Inserta aquí: algo.]", "Otro.")]}, "hoja")
    assert "\\item {}[Inserta aquí: algo.]" in tex and "\\item Otro." in tex
