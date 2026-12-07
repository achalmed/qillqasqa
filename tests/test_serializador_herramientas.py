"""backend/tests/test_serializador_herramientas.py — herramientas de redacción tipo Word (2026-10-05):
tachado, superíndice y subíndice, celdas combinadas en vertical, cuadro con título y fuente, y los
paquetes que el .tex generado carga solo cuando se usan. Pruebas puras del serializador.
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.latex import serializador as s  # noqa: E402


def _t(texto, *marcas):
    nodo = {"type": "text", "text": texto}
    if marcas:
        nodo["marks"] = [{"type": m} for m in marcas]
    return nodo


def _celda(texto, **attrs):
    return {"type": "tableCell", "attrs": attrs, "content": [{"type": "paragraph", "content": [_t(texto)]}]}


def test_marcas_nuevas():
    p = s._parrafo({"type": "paragraph", "content": [_t("se deroga", "strike"), _t(" m"), _t("2", "superscript"), _t(" CO"), _t("2", "subscript")]})
    assert r"\strikeThrough{se deroga}" in p and r"\textsuperscript{2}" in p and r"\textsubscript{2}" in p


def test_rowspan_deja_celda_vacia_en_la_fila_siguiente():
    tabla = {"type": "table", "content": [
        {"type": "tableRow", "content": [_celda("A", rowspan=2), _celda("b1"), _celda("c1")]},
        {"type": "tableRow", "content": [_celda("b2"), _celda("c2")]},
        {"type": "tableRow", "content": [_celda("a3"), _celda("b3"), _celda("c3")]},
    ]}
    filas = [linea for linea in s._tabla(tabla).splitlines() if linea.endswith(r"\\")]
    assert filas[0].startswith(r"\multirow{2}{=}{A} & b1 & c1")
    assert filas[1].startswith(" & b2 & c2")
    assert filas[2].startswith("a3 & b3 & c3")


def test_cuadro_con_titulo_y_fuente():
    tabla = {"type": "table", "attrs": {"titulo": "Pérdidas  por distrito", "fuente": "INEI, 2026"},
             "content": [{"type": "tableRow", "content": [_celda("x")]}]}
    tex = s._tabla(tabla)
    assert r"\refstepcounter{cuadroqillqa}" in tex and "Pérdidas por distrito" in tex and "Fuente: INEI, 2026" in tex
    # Sin título ni fuente, la tabla es la de siempre.
    assert "cuadroqillqa" not in s._tabla({"type": "table", "content": [{"type": "tableRow", "content": [_celda("x")]}]})


def test_fuente_apa_entera_y_escapada_en_cuadro_y_foto():
    """2026-11-16 (toda fuente en APA 7): la referencia larga sale entera bajo el cuadro y en la nota de la foto, con
    sus caracteres especiales escapados y la URL partible; la forma del marco no cambia."""
    fuente = ("Elaboración propia con datos de Instituto Nacional de Estadística e Informática. (2025). Encuesta "
              "Nacional de Hogares (ENAHO) 2024_v2 [Conjunto de datos]. INEI & MEF, 100% de la muestra. "
              "https://proyectos.inei.gob.pe/microdatos/")
    tabla = {"type": "table", "attrs": {"titulo": "Hogares", "fuente": fuente},
             "content": [{"type": "tableRow", "content": [_celda("x")]}]}
    tex = s._tabla(tabla)
    esperado = (r"Fuente: Elaboración propia con datos de Instituto Nacional de Estadística e Informática. (2025). "
                r"Encuesta Nacional de Hogares (ENAHO) 2024\_v2 [Conjunto de datos]. INEI \& MEF, 100\% de la muestra. "
                r"\url{https://proyectos.inei.gob.pe/microdatos/}")
    assert esperado in tex
    foto = {"type": "fotografia", "attrs": {"archivo": "0123456789abcdef0123456789abcdef.jpg", "titulo": "Vía", "fuente": fuente}}
    assert esperado.removeprefix("Fuente: ") + "}" in s.fotografia(foto)


def test_con_paquetes_solo_lo_que_se_usa_y_una_vez():
    base = "\\documentclass{oficio}\n\\begin{document}\nHola\n\\end{document}"
    assert s.con_paquetes(base) == base
    con = base.replace("Hola", r"\strikeThrough{x} \multirow{2}{=}{y} \refstepcounter{cuadroqillqa}")
    salida = s.con_paquetes(con)
    for paquete in (r"\usepackage{lua-ul}", r"\usepackage{multirow}", r"\newcounter{cuadroqillqa}"):
        assert salida.count(paquete) == 1
    assert salida.index(r"\usepackage{multirow}") < salida.index(r"\begin{document}")
    assert s.con_paquetes(salida) == salida


def test_enlace_no_web_conserva_el_texto_sin_abortar():
    """2026-10-12: el ancla «#_ftn1» de una nota pegada de Word (y cualquier enlace que no sea
    web ni correo) dejaba el borrador sin vista previa; ahora se conserva el texto sin enlace."""
    from qillqasqa.latex.serializador import cuerpo_a_latex

    doc = {"type": "doc", "content": [{"type": "paragraph", "content": [
        {"type": "text", "text": "Ver nota", "marks": [{"type": "link", "attrs": {"href": "#_ftn1"}}]},
        {"type": "text", "text": " y "},
        {"type": "text", "text": "otro", "marks": [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}, {"type": "bold"}]},
        {"type": "text", "text": " y web", "marks": [{"type": "link", "attrs": {"href": "https://ejemplo.pe/a"}}]},
    ]}]}
    latex = cuerpo_a_latex(doc, "oficio")
    assert "Ver nota" in latex and "\\href" in latex and "ejemplo.pe" in latex
    assert "_ftn1" not in latex and "javascript" not in latex
    assert "\\textbf{otro}" in latex


def test_color_de_texto_solo_hex_valido():
    # Color de texto (2026-10-19): la paleta del editor sale con \textcolor; un valor raro se ignora.
    nodo = {"type": "text", "text": "urgente", "marks": [{"type": "colorTexto", "attrs": {"color": "a6122e"}}]}
    assert s._texto(nodo) == r"\textcolor[HTML]{A6122E}{urgente}"
    raro = {"type": "text", "text": "x", "marks": [{"type": "colorTexto", "attrs": {"color": "red}\\input{a"}}]}
    assert s._texto(raro) == "x"


def test_formato_sugerido_y_parrafo_sugerido_no_se_imprimen():
    # Control de cambios, segunda parte (2026-10-19): la marca `cambioFormato` (negrita pedida y aún no
    # aceptada) y los atributos de párrafo `cambio` (división o unión sugerida) no cambian el PDF: el
    # documento sale como estaba; solo la inserción y la supresión de texto se ven.
    nodo = {"type": "text", "text": "pendiente", "marks": [{"type": "cambioFormato", "attrs": {"autor": "Ana", "en": "", "antes": '{"bold":false}', "despues": '{"bold":true,"textAlign":"center"}'}}]}
    assert s._texto(nodo) == "pendiente"
    p = s._parrafo({"type": "paragraph", "attrs": {"textAlign": "justify", "cambio": "supresion", "cambioAutor": "Ana", "cambioEn": "2026-10-19T10:00:00Z"}, "content": [nodo, _t(" y ", "insercion")]})
    assert p.strip() == r"pendiente\underLine{ y }"


def test_tabla_con_anchos_por_contenido_en_un_oficio():
    """`anchos: "contenido"` (2026-11-09, el cuadro de proyectos de un oficio con varios CUI): las columnas se reparten por
    su texto también en un oficio; sin el atributo, iguales como siempre."""
    filas = [{"type": "tableRow", "content": [_celda("1"), _celda("Mejoramiento del servicio educativo de la I. E. N.° 38582 " * 3), _celda("2502788")]}]
    con = s._bloque({"type": "table", "attrs": {"anchos": "contenido"}, "content": filas}, "oficio")
    sin = s._bloque({"type": "table", "content": filas}, "oficio")
    assert r"\dimexpr 0." in con and r"\linewidth/3" not in con
    assert r"\linewidth/3" in sin


def test_el_cuadro_por_contenido_centrado_de_arriba_abajo():
    """2026-11-10, Edison: «los encabezados y el contenido deben estar centrados de arriba y abajo». El cuadro por contenido
    usa columnas m{} (y el paquete array entra solo si se usa); las demás tablas siguen con p{} (arriba)."""
    filas = [{"type": "tableRow", "content": [_celda("1"), _celda("Mejoramiento del servicio educativo " * 3), _celda("2502788")]}]
    con = s._bloque({"type": "table", "attrs": {"anchos": "contenido"}, "content": filas}, "oficio")
    sin = s._bloque({"type": "table", "content": filas}, "oficio")
    pl = s._bloque({"type": "table", "content": filas}, "proyecto-de-ley")
    assert "{longtable}{@{} m{" in con and " p{" not in con
    assert "{longtable}{@{} p{" in sin and "{longtable}{@{} p{" in pl
    tex = "\\documentclass{x}\n\\begin{document}\n" + con + "\n\\end{document}"
    assert "\\usepackage{array}" in s.con_paquetes(tex)
    assert "\\usepackage{array}" not in s.con_paquetes("\\documentclass{x}\n\\begin{document}\n" + sin + "\n\\end{document}")



def test_el_cuadro_por_contenido_justifica_lo_largo_y_separa_las_filas():
    """2026-11-10, Edison: el proyecto de inversión justificado; entre fila y fila, una línea sutil."""
    largo = "Mejoramiento del servicio educativo de los niveles inicial, primaria y secundaria"
    filas = [{"type": "tableRow", "content": [_celda("1"), _celda("Saurama"), _celda(largo)]},
             {"type": "tableRow", "content": [_celda("2"), _celda("Huanta"), _celda(largo)]}]
    con = s._bloque({"type": "table", "attrs": {"anchos": "contenido"}, "content": filas}, "oficio")
    assert "\\righthyphenmin=3 " + largo + "\\par}" in con
    assert "\\raggedright\\hyphenpenalty=50 Saurama" in con             # lo corto, en bandera
    assert con.count("\\specialrule{0.3pt}") == 1 and "\\arrayrulecolor{black!20}" in con
    tex = "\\documentclass{x}\n\\begin{document}\n" + con + "\n\\end{document}"
    assert "\\usepackage{colortbl}" in s.con_paquetes(tex)


_TITULO_LARGO = ("DISPOSICIÓN COMPLEMENTARIA FINAL – INCORPORACIÓN DE SERVIDORES CAS DE LA ONPE Y EL JNE "
                 "AL RÉGIMEN DEL DECRETO LEGISLATIVO N° 728")


def test_subrayado_y_tachado_parten_renglones():
    """2026-11-16 (OF-0219): un título subrayado, en negrita y cursiva, se salía por el margen derecho porque
    \\underline es una caja que no parte renglones (y \\uline de ulem tampoco parte si envuelve \\textbf).
    Ninguna marca del editor puede emitir una caja irrompible."""
    for marcas in (("bold", "italic", "underline"), ("underline", "bold"), ("italic", "insercion"), ("bold", "strike")):
        latex = s._texto(_t(_TITULO_LARGO, *marcas))
        assert r"\underline{" not in latex and r"\uline{" not in latex and r"\sout{" not in latex
        assert r"\underLine{" in latex or r"\strikeThrough{" in latex


def test_titulo_subrayado_no_se_sale_del_margen(tmp_path):
    """Lo mismo, compilado: LuaLaTeX no informa ninguna caja desbordada (Overfull \\hbox)."""
    import shutil
    import subprocess

    import pytest

    if not shutil.which("lualatex"):
        pytest.skip("sin lualatex")
    cuerpo = s._parrafo({"type": "paragraph", "content": [_t("A. "), _t(_TITULO_LARGO, "bold", "italic", "underline"),
                                                         _t(" " + _TITULO_LARGO, "bold", "strike")]})
    tex = ("\\documentclass{article}\n\\usepackage[a4paper,margin=3cm]{geometry}\n\\begin{document}\n"
           "{\\setlength{\\leftskip}{1.5cm}\\noindent " + cuerpo + "\\par}\n\\end{document}\n")
    (tmp_path / "p.tex").write_text(s.con_paquetes(tex), encoding="utf-8")
    r = subprocess.run(["lualatex", "-interaction=nonstopmode", "-halt-on-error", "p.tex"], cwd=tmp_path,
                       capture_output=True, text=True, timeout=120)
    log = (tmp_path / "p.log").read_text(encoding="utf-8", errors="replace")
    assert r.returncode == 0, log[-2000:]
    assert "Overfull \\hbox" not in log


def test_sangria_a_ambos_lados_entra_por_los_dos_margenes(tmp_path):
    """2026-11-16: el texto que se reproduce literal (el anexo de OF-0219) entra lo mismo por la izquierda y por la
    derecha. Compilado, el renglón es más corto por los dos lados y nada se desborda."""
    import shutil
    import subprocess

    import pytest

    cita = ("Se autoriza, excepcionalmente, durante el Año Fiscal 2027, a la Oficina Nacional de Procesos Electorales y al "
            "Jurado Nacional de Elecciones a incorporar, a partir del mes de julio de 2027 y mediante concurso interno, a los "
            "servidores que cuenten con contrato a plazo indeterminado bajo el régimen laboral del Decreto Legislativo N° 1057.")
    nodo = {"type": "paragraph", "attrs": {"sangria": 2, "sangriaTipo": "ambos"}, "content": [_t(cita, "italic")]}
    latex = s._con_sangria(nodo, s._parrafo(nodo))
    assert r"\addtolength{\leftskip}{1.50cm}" in latex and r"\addtolength{\rightskip}{1.50cm}" in latex
    # Con otra alineación, la sangría se suma a la suya (no la anula).
    alineado = s._alineado({"attrs": {"textAlign": "left"}}, latex)
    assert alineado.index(r"\raggedright") < alineado.index(r"\addtolength{\rightskip}")
    if not shutil.which("lualatex"):
        pytest.skip("sin lualatex")
    tex = "\\documentclass{article}\n\\usepackage[a4paper,margin=3cm]{geometry}\n\\begin{document}\n" + latex + "\n\\end{document}\n"
    (tmp_path / "p.tex").write_text(tex, encoding="utf-8")
    r = subprocess.run(["lualatex", "-interaction=nonstopmode", "-halt-on-error", "p.tex"], cwd=tmp_path,
                       capture_output=True, text=True, timeout=120)
    log = (tmp_path / "p.log").read_text(encoding="utf-8", errors="replace")
    assert r.returncode == 0, log[-2000:]
    assert "Overfull \\hbox" not in log


# --- anchos de columna y orientación de la página (2026-12-02) -------------------------------------------------------
#
# El cuadro de costos y beneficios del PL-2026-010: nueve columnas, la última («Sustento») con párrafos de 300 a 600
# caracteres y las tres de cifras con una o dos. Es el caso que destapó las tres fallas.


def _fila(*textos):
    return {"type": "tableRow", "content": [_celda(t) for t in textos]}


def _cuadro_costo_beneficio():
    enc = ["Alternativa", "Concepto", "Naturaleza", "Tipo", "Quién", "Monto anual (S/)", "Desde el año", "Años", "Sustento"]
    fila = [
        "A6. Ley nueva: estatuto del estudiante, con la defensa asignada a un órgano existente",
        "Adecuación del reglamento interno al estatuto del estudiante",
        "Monetario", "Costo",
        "Institutos y escuelas de educación superior, con su presupuesto institucional vigente",
        "508 980", "1", "1",
        "Escenario «Costo de la ley del estatuto de derechos de los estudiantes de educación superior no universitaria»; "
        "998 instituciones × S/ 510 soles por institución (24 horas de personal existente × S/ 21,25); cantidad: "
        "supuesto sin fuente; costo unitario: supuesto sin fuente.",
    ]
    return {"type": "table", "content": [_fila(*enc), _fila(*fila), _fila(*fila)]}


def test_ninguna_columna_sale_negativa_ni_bajo_su_piso():
    """El reparto quitaba el exceso a las columnas con holgura SIN suelo: con nueve columnas la única que tenía holgura
    («Sustento») bajaba a -0,179 y LaTeX componía su texto en una caja de ancho negativo, a una palabra por línea."""
    cuadro = _cuadro_costo_beneficio()
    filas = cuadro["content"]
    for apaisado in (False, True):
        fr = s._anchos_proporcionales(filas, 9, apaisado=apaisado)
        assert all(x > 0 for x in fr), fr
        assert abs(sum(fr) - 1) < 1e-6, sum(fr)
    # En apaisado los pisos caben (1,40 / 1,4 ≈ 1,00) y ninguna columna baja del suyo.
    piso = s._pisos(s._medidas(filas, 9)[1], s._ANCHO_APAISADO)
    fr = s._anchos_proporcionales(filas, 9, apaisado=True)
    assert all(x >= m - 0.01 for x, m in zip(fr, piso)), (fr, piso)
    # Y la columna de los textos largos es la más ancha de las que no son de cifras.
    assert fr[8] == max(fr[5], fr[6], fr[7], fr[8])


def test_la_columna_de_frases_largas_no_queda_la_mas_angosta():
    """El cuadro de objetivos e indicadores: «Objetivo» lleva frases de 140 caracteres y «Plazo» tres palabras, y salía
    en 0,128 (la más angosta del cuadro), partida en una palabra por línea."""
    cuadro = {"type": "table", "content": [
        _fila("Objetivo", "Indicador", "Línea de base", "Meta", "Plazo", "Fuente"),
        _fila("Que el estudiante de la educación superior no universitaria tenga un estatuto de derechos exigible, como "
              "el que la Ley 30220 da al universitario",
              "Estudiantes amparados por un estatuto legal de derechos en el régimen no universitario",
              "0 de 603 964", "603 964", "con la vigencia de la ley",
              "ESCALE, Censo Escolar 2025, medida matricula_total de datafw; anual"),
    ]}
    fr = s._anchos_proporcionales(cuadro["content"], 6, apaisado=True)
    assert fr[0] > fr[3] and fr[0] > fr[4], fr       # «Objetivo» más ancha que «Meta» y «Plazo»
    assert fr[0] == max(fr) or fr[1] == max(fr), fr  # la más ancha es una de las dos de frases largas


def test_el_apaisado_sale_solo_cuando_el_contenido_no_cabe_de_pie():
    cuadro = _cuadro_costo_beneficio()
    assert s._pide_apaisado(cuadro["content"], 9) is True
    assert sum(s._pisos(s._medidas(cuadro["content"], 9)[1])) > 1
    # Un cuadro angosto no se gira aunque traiga una palabra larguísima: el piso está topado en 0,3 del ancho.
    estrecho = {"type": "table", "content": [_fila("Norma", "Resultado"), _fila("Ley 30220", "https://" + "a" * 90)]}
    assert s._pide_apaisado(estrecho["content"], 2) is False
    # El cuadro de instituciones por departamento del mismo proyecto (seis columnas de palabras cortas) sigue de pie.
    corto = {"type": "table", "content": [
        _fila("Departamento", "Instituciones", "Tecnológica", "Pedagógica", "Artística", "Total"),
        _fila("Ayacucho", "41", "35", "4", "2", "41"),
    ]}
    assert s._pide_apaisado(corto["content"], 6) is False


def test_la_orientacion_del_editor_manda_sobre_la_automatica():
    """Tres estados en el nodo de la tabla: '' (automático), 'horizontal' y 'vertical'."""
    cuadro = _cuadro_costo_beneficio()
    auto = s._tabla(cuadro, proporcional=True)
    assert r"\begin{landscape}" in auto
    de_pie = s._tabla({**cuadro, "attrs": {"orientacion": "vertical"}}, proporcional=True)
    assert r"\begin{landscape}" not in de_pie
    girado = s._tabla({**cuadro, "attrs": {"orientacion": "horizontal"}}, proporcional=True)
    assert r"\begin{landscape}" in girado
    # Un cuadro que de suyo iría de pie, girado a mano.
    corto = {"type": "table", "attrs": {"orientacion": "horizontal"}, "content": [_fila("A", "B"), _fila("1", "2")]}
    assert r"\begin{landscape}" in s._tabla(corto, proporcional=True)
    # El interruptor de antes (2026-11-10) sigue valiendo en los documentos ya guardados.
    legado = {"type": "table", "attrs": {"horizontal": True}, "content": [_fila("A", "B"), _fila("1", "2")]}
    assert r"\begin{landscape}" in s._tabla(legado, proporcional=True)
    # Y «vertical» gana al interruptor viejo si alguien lo pide de pie.
    assert r"\begin{landscape}" not in s._tabla({**legado, "attrs": {"horizontal": True, "orientacion": "vertical"}}, proporcional=True)


def test_el_apaisado_carga_su_paquete():
    cuadro = _cuadro_costo_beneficio()
    tex = s._tabla(cuadro, proporcional=True)
    documento = "\\documentclass{proyecto-de-ley}\n\\begin{document}\n" + tex + "\n\\end{document}\n"
    assert r"\usepackage{pdflscape}" in s.con_paquetes(documento)


# --- la misma medida en el editor y en el PDF (2026-12-02) ----------------------------------------------------------


def test_la_orientacion_automatica_es_la_que_anuncia_el_editor():
    """Los casos de `orientaciones` de casos-hoja.json los pasa también orientacionTabla.ts (Tiqsi web): el menú de la
    tabla anuncia la orientación que va a salir impresa. Si la fórmula cambia, cambia en los dos y se regeneran."""
    import json
    from pathlib import Path

    import pytest

    raiz = Path(__file__).resolve().parents[1]
    casos = next((c for c in [raiz / "node_modules" / "@qillqa" / "tiqsi" / "pruebas" / "casos-hoja.json",
                              raiz.parent / "tiqsi" / "web" / "pruebas" / "casos-hoja.json"] if c.exists()), None)
    if casos is None:
        # Igual que test_hoja.py: fuera del espacio de trabajo no hay con qué comparar (2026-12-07).
        pytest.skip("casos-hoja.json de Tiqsi web: ni en node_modules/@qillqa/tiqsi ni en ../tiqsi/web")
    for caso in json.loads(casos.read_text(encoding="utf-8"))["orientaciones"]:
        filas = [_fila(*f) for f in caso["filas"]]
        ncols = len(caso["filas"][0])
        pide = sum(s._pisos(s._medidas(filas, ncols)[1]))
        assert abs(pide - caso["ancho_que_pide"]) < 0.001, (caso["nombre"], pide)
        assert s._pide_apaisado(filas, ncols) is caso["apaisado"], caso["nombre"]


def test_la_cifra_no_se_separa_de_su_signo_de_porcentaje():
    """«0,0023 %» no puede partirse en dos renglones (2026-12-03, PL-2026-010, página 27). `limpiar` convierte
    todo espacio duro en uno normal, así que el amarre se hace al escapar."""
    assert s.escapar("0,0023 % del presupuesto") == r"0,0023~\% del presupuesto"
    assert s.escapar("descuento de 8 %; horizonte") == r"descuento de 8~\%; horizonte"
    assert s.escapar("998 (100 %)") == r"998 (100~\%)"
    # Un porcentaje que no sigue a una cifra, y uno pegado, se escapan como siempre.
    assert s.escapar("el % de avance") == r"el \% de avance"
    assert s.escapar("5%") == r"5\%"
