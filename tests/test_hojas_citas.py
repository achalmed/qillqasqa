"""Las citas a documentos de una hoja siguen al documento (servicios/hojas_citas.py, 2026-12-11)."""
from qillqasqa.latex.generador import generar_maestro
from qillqasqa.servicios import hojas_citas as citas

TENUE = [{"type": "colorTexto", "attrs": {"color": "6E655D"}}]


def _cita(doc_id, texto, marcas=None):
    nodo = {"type": "referencia", "attrs": {"tipo": "documento", "id": str(doc_id), "texto": texto, "nota": ""}}
    return {**nodo, "marks": marcas} if marcas else nodo


def _hoja(*nodos):
    celda = {"type": "tableCell", "content": [{"type": "paragraph", "content": list(nodos)}]}
    return {"type": "doc", "content": [{"type": "table", "content": [{"type": "tableRow", "content": [celda]}]}]}


BORRADOR = citas.Cita(corta="#586", larga="", numerado=False)
OFICIAL = citas.Cita(corta="OF-0284", larga="Oficio N°0284-2026-2027-AB/CR", numerado=True)


def test_la_forma_corta():
    assert citas.corta(586, "OF", None) == "#586"
    assert citas.corta(586, "OF", 284) == "OF-0284"
    assert citas.corta(624, "OM", 19) == "OM-0019"


def test_los_citados_son_solo_los_documentos():
    cuerpo = _hoja(_cita(586, "#586"), {"type": "text", "text": " y #601 "},
                   {"type": "referencia", "attrs": {"tipo": "norma", "id": "ley-27795", "texto": "Ley N° 27795"}},
                   {"type": "referencia", "attrs": {"tipo": "documento", "id": 600, "texto": "OF-0281"}})
    assert citas.citados(cuerpo) == {586, 600}
    assert citas.citados(None) == set()


def test_el_borrador_que_recibe_numero_cambia_en_su_forma():
    assert citas.texto_al_dia("#586", OFICIAL) == "OF-0284"
    assert citas.texto_al_dia("Oficio (borrador)", OFICIAL) == "Oficio N°0284-2026-2027-AB/CR"
    assert citas.texto_al_dia("Borrador #586", OFICIAL) == "OF-0284"
    assert citas.texto_al_dia("Borrador #586", BORRADOR) == "Borrador #586"
    # Lo que la persona escribió a su manera no se toca, y un borrador sigue diciendo lo mismo.
    assert citas.texto_al_dia("el oficio a la municipalidad", OFICIAL) == "el oficio a la municipalidad"
    assert citas.texto_al_dia("#586", BORRADOR) == "#586"
    assert citas.texto_al_dia("Oficio (borrador)", BORRADOR) == "Oficio (borrador)"
    # Si el número se retiró (se eliminó el último de la serie), la cita corta vuelve al borrador.
    assert citas.texto_al_dia("OF-0284", BORRADOR) == "#586"


def test_al_dia_no_toca_el_cuerpo_guardado():
    cuerpo = _hoja(_cita(586, "#586", TENUE), _cita(601, "#601"))
    nuevo, cambio = citas.al_dia(cuerpo, {586: OFICIAL})
    assert cambio and citas.firma(nuevo) == "586=OF-0284|601=#601"
    assert citas.firma(cuerpo) == "586=#586|601=#601"
    igual, cambio = citas.al_dia(nuevo, {586: OFICIAL})
    assert not cambio and igual is nuevo


def test_una_hoja_sin_citas_tiene_firma_vacia():
    assert citas.firma(_hoja({"type": "text", "text": "#586"})) == ""


def test_la_cita_se_imprime_con_sus_marcas():
    tex = generar_maestro("hoja", {}, _hoja(_cita(586, "OF-0284", TENUE), _cita(601, "#601")))
    assert "\\textcolor[HTML]{6E655D}{OF-0284}" in tex and "\\#601" in tex


# --- el visto de los enviados (2026-12-13) ------------------------------------------------------------------------
ENVIADO = citas.Cita(corta="OF-0284", larga="Oficio N°0284-2026-2027-AB/CR", numerado=True, enviado=True)
OTRO_BORRADOR = citas.Cita(corta="#601", larga="", numerado=False)


def test_que_cuenta_como_enviado():
    assert citas.salio("ENVIADO") and citas.salio("OBSERVADO_ENVIADO")
    # Firmado todavía no salió; un archivado puede ser un número que nunca salió.
    assert not citas.salio("FIRMADO") and not citas.salio("ARCHIVADO") and not citas.salio(None)


def test_la_cita_de_un_enviado_lleva_su_visto_y_cambia_la_firma():
    cuerpo = _hoja(_cita(586, "OF-0284", TENUE), _cita(601, "#601"))
    nuevo, cambio = citas.al_dia(cuerpo, {586: ENVIADO, 601: OTRO_BORRADOR})
    assert cambio and citas.firma(nuevo) == "586=OF-0284✓|601=#601"
    # El guardado no se toca, y una segunda pasada no cambia nada.
    assert citas.firma(cuerpo) == "586=OF-0284|601=#601"
    igual, cambio = citas.al_dia(nuevo, {586: ENVIADO, 601: OTRO_BORRADOR})
    assert not cambio and igual is nuevo


def test_el_visto_se_quita_si_el_documento_vuelve_atras():
    guardada = citas.al_dia(_hoja(_cita(586, "OF-0284")), {586: ENVIADO})[0]
    nuevo, cambio = citas.al_dia(guardada, {586: OFICIAL})
    assert cambio and citas.firma(nuevo) == "586=OF-0284"
    assert "enviado" not in nuevo["content"][0]["content"][0]["content"][0]["content"][0]["content"][0]["attrs"]


def test_el_pdf_pinta_el_enviado_en_verde_con_su_visto():
    from qillqasqa.latex.serializador import con_paquetes, cuerpo_a_latex

    cuerpo = citas.al_dia(_hoja(_cita(586, "OF-0284", TENUE), _cita(601, "#601", TENUE)), {586: ENVIADO, 601: OTRO_BORRADOR})[0]
    tex = cuerpo_a_latex(cuerpo, "hoja")
    # El enviado, sin el tenue que traía (le ganaría al verde); el borrador, como estaba.
    assert r"\citaenviada{OF-0284}" in tex
    assert r"\textcolor[HTML]{6E655D}{\#601}" in tex
    completo = con_paquetes("\\documentclass{hoja}\n\\begin{document}\n" + tex + "\n\\end{document}")
    assert r"\usepackage{pict2e}" in completo and r"\newcommand{\citaenviada}" in completo
    # Sin enviados, el documento no carga nada de más.
    assert "pict2e" not in con_paquetes("\\documentclass{hoja}\n\\begin{document}\nHola\n\\end{document}")
