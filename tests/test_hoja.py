"""La hoja de cálculo de las tablas del lado del PDF (qillqasqa/latex/hoja.py): los mismos casos que el editor."""
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from qillqasqa.latex import hoja

# Los casos viven con la hoja del editor, en Tiqsi web (2026-11-12): instalado (node_modules/@qillqa/tiqsi) o al lado.
_RAIZ = Path(__file__).resolve().parents[1]
_CANDIDATOS = [_RAIZ / "node_modules" / "@qillqa" / "tiqsi" / "pruebas" / "casos-hoja.json",
               _RAIZ.parent / "tiqsi" / "web" / "pruebas" / "casos-hoja.json"]
_CASOS = next((c for c in _CANDIDATOS if c.exists()), None)
if _CASOS is None:
    # Fuera del espacio de trabajo (el árbol de la demo pública, un clon suelto) no hay con qué comparar: se omite en
    # vez de romper la colecta. Dentro, falta de verdad y la razón lo dice (2026-12-07).
    pytest.skip("casos-hoja.json de Tiqsi web: ni en node_modules/@qillqa/tiqsi ni en ../tiqsi/web",
                allow_module_level=True)
CASOS = json.loads(_CASOS.read_text(encoding="utf-8"))


def _num(n):
    if n is None:
        return None
    d = asdict(n)
    if float(d["valor"]).is_integer():
        d["valor"] = int(d["valor"])
    return d


@pytest.mark.parametrize("caso", CASOS["numeros"], ids=lambda c: c["texto"] or "vacío")
def test_lee_los_numeros_como_el_editor(caso):
    assert _num(hoja.leer_numero(caso["texto"])) == caso["numero"]


@pytest.mark.parametrize("caso", CASOS["formatos"], ids=lambda c: f'{c["texto"]}-{c["formato"]}')
def test_da_formato_como_el_editor(caso):
    assert hoja.normalizar(caso["texto"], caso["formato"]) == caso["resultado"]


@pytest.mark.parametrize("caso", CASOS["tablas"], ids=lambda c: c["nombre"])
def test_numera_y_suma_como_el_editor(caso):
    assert hoja.plan_de_hoja(caso["tabla"]) == caso["cambios"]


from qillqasqa.latex import formulas as fm  # noqa: E402

_VACIO = fm.Contexto(lambda f, c: None, [], 1, 1)


@pytest.mark.parametrize("caso", CASOS["evaluaciones"], ids=lambda c: c["formula"])
def test_formulas_como_el_editor(caso):
    r = fm.evaluar(caso["formula"], _VACIO)
    esperado = caso["resultado"]
    if isinstance(esperado, bool) or isinstance(r, bool):
        assert r is esperado
    elif isinstance(esperado, (int, float)):
        assert r == pytest.approx(esperado)
    else:
        assert r == esperado


@pytest.mark.parametrize("caso", CASOS["desplazamientos"], ids=lambda c: f'{c["formula"]}-{c["eje"]}{c["desde"]}{c["delta"]:+d}')
def test_formulas_se_corren_al_insertar_o_eliminar(caso):
    assert fm.desplazar(caso["formula"], caso["eje"], caso["desde"], caso["delta"]) == caso["resultado"]


@pytest.mark.parametrize("caso", CASOS["traslados"], ids=lambda c: f'{c["formula"]}{c["df"]:+d}{c["dc"]:+d}')
def test_formulas_al_rellenar(caso):
    assert fm.trasladar(caso["formula"], caso["df"], caso["dc"]) == caso["resultado"]


def _c(texto, tipo="tableCell", **attrs):
    celda = {"type": tipo, "content": [{"type": "paragraph", "content": [{"type": "text", "text": texto}] if texto else []}]}
    if attrs:
        celda["attrs"] = attrs
    return celda


def _tabla(numerar=False, **attrs):
    return {"type": "table", "attrs": {"numerar": numerar, **attrs}, "content": [
        {"type": "tableRow", "content": [_c("N.°", "tableHeader"), _c("Proyecto", "tableHeader"), _c("CUI", "tableHeader"),
                                         _c("Monto", "tableHeader", formato="moneda")]},
        {"type": "tableRow", "content": [_c(""), _c("Mejoramiento"), _c("2502788"), _c("1500000")]},
        {"type": "tableRow", "content": [_c(""), _c("Creación"), _c("2611223"), _c("250.5")]},
        {"type": "tableRow", "attrs": {"tipo": "total"}, "content": [_c(""), _c("Total"), _c(""), _c("")]},
    ]}


def test_completar_escribe_numeros_y_total_sin_tocar_el_original():
    t = _tabla(numerar=True)
    lleno = hoja.completar_tabla(t)
    textos = [[hoja._texto(c) for c in f["content"]] for f in lleno["content"]]
    assert textos[1] == ["1", "Mejoramiento", "2502788", "S/ 1,500,000.00"]
    assert textos[3] == ["", "Total", "", "S/ 1,500,250.50"]
    assert hoja._texto(t["content"][1]["content"][0]) == ""


def test_una_tabla_de_siempre_sale_igual():
    t = _tabla()
    t["content"][0]["content"][3].pop("attrs")
    t["content"][3].pop("attrs")
    t["attrs"] = {}
    assert hoja.completar_tabla(t) is t


def test_completar_conserva_negrita_de_la_celda():
    t = _tabla(numerar=True)
    t["content"][3]["content"][3]["content"][0]["content"] = [{"type": "text", "text": "0", "marks": [{"type": "bold"}]}]
    total = hoja.completar_tabla(t)["content"][3]["content"][3]
    assert total["content"][0]["content"][0] == {"type": "text", "text": "S/ 1,500,250.50", "marks": [{"type": "bold"}]}


def test_anchos_explicitos_de_la_primera_fila():
    t = _tabla()
    t["content"][0]["content"][1]["attrs"] = {"colwidth": [350]}
    assert hoja.anchos_explicitos(t, 4) == [None, 0.5, None, None]


# --- El PDF -------------------------------------------------------------------------------------------------------------
from qillqasqa.latex import serializador as s  # noqa: E402


def _filas_tex(tex: str) -> list[str]:
    return [linea for linea in tex.splitlines() if linea.endswith(r"\\")]


def test_pdf_numera_suma_y_alinea_las_cifras():
    tex = s._tabla(_tabla(numerar=True))
    filas = _filas_tex(tex)
    assert filas[1].startswith(r"{\centering 1\par} & Mejoramiento & 2502788 & {\raggedleft S/~1,500,000.00\par}")
    assert r"{\fuentedatossemi Total}" in filas[3] and "S/~1,500,250.50" in filas[3]
    # El total, tras una línea como la del encabezado; la columna N.°, angosta.
    assert tex.splitlines()[tex.splitlines().index(filas[3]) - 1] == r"\midrule"
    assert r"p{\dimexpr 0.057\linewidth" in tex


def test_pdf_cuadricula_y_lineas_entre_filas():
    cuadricula = s._tabla(_tabla(lineas="cuadricula"))
    assert r"\begin{longtable}{|p{" in cuadricula and r"\toprule" not in cuadricula and cuadricula.count(r"\hline") >= 4
    filas = s._tabla(_tabla(lineas="filas"))
    assert r"\specialrule{0.3pt}{2pt}{2pt}" in filas and r"\toprule" in filas


def test_pdf_ancho_pedido_en_el_editor():
    t = _tabla()
    t["content"][0]["content"][1]["attrs"] = {"colwidth": [350]}
    assert r"p{\dimexpr 0.500\linewidth" in s._tabla(t)


def test_pdf_tabla_de_siempre_sin_cambios():
    t = _tabla()
    t["attrs"] = {}
    t["content"][0]["content"][3].pop("attrs")
    t["content"][3].pop("attrs")
    tex = s._tabla(t)
    assert r"\raggedleft" not in tex and r"\centering" not in tex and "1500000" in tex


def test_pdf_el_total_que_no_cabe_se_reduce_sin_partirse():
    """El oficio de los 33 CUI (2026-11-12): «S/ 2,682,451,522.85» en seminegrita se partía y salía del margen."""
    filas = _filas_tex(s._tabla(_tabla(numerar=True)))
    assert r"\sbox0{\fuentedatossemi S/~1,500,250.50}\ifdim\wd0>\linewidth\resizebox{\linewidth}{!}{\usebox0}" in filas[3]
    # El encabezado de la columna de cifras no se encierra en una caja (debe poder partirse).
    assert r"\sbox0" not in filas[0]


def test_pdf_calcula_las_formulas_guardadas():
    t = _tabla()
    t["content"][1]["content"][3]["content"][0]["content"] = [{"type": "text", "text": "viejo"}]
    t["content"][1]["content"][3]["attrs"] = {"formula": "=1000000+C2*0+500000", "calculado": "viejo"}
    lleno = hoja.completar_tabla(t)
    assert hoja._texto(lleno["content"][1]["content"][3]) == "S/ 1,500,000.00"


def test_pdf_estilos_fondos_vertical_y_horizontal():
    t = _tabla(estilo="completo", vertical="centro", horizontal=True)
    t["content"][1]["content"][1]["attrs"] = {"fondo": "amarillo"}
    t["content"][2]["content"][1]["attrs"] = {"fondo": "<inyección>"}
    tex = s._tabla(t)
    filas = _filas_tex(tex)
    assert filas[0].startswith(r"\rowcolor{black!8}")
    assert r"\cellcolor{yellow!25}" in filas[1] and "inyección" not in tex
    assert filas[2].startswith(r"\rowcolor{black!4}") and not filas[1].startswith(r"\rowcolor")
    assert tex.startswith(r"\begin{landscape}") and tex.endswith(r"\end{landscape}") and " m{" in tex
    paquetes = s.con_paquetes("x\\begin{document}" + tex)
    assert paquetes.count(r"\usepackage{colortbl}") == 1 and r"\usepackage{pdflscape}" in paquetes


def test_pdf_anchos_arrastrados_en_proporcion():
    t = _tabla()
    for c, w in zip(t["content"][0]["content"], (40, 300, 100, 160)):
        c.setdefault("attrs", {})["colwidth"] = [w]
    tex = s._tabla(t)
    assert r"p{\dimexpr 0.067\linewidth" in tex and r"p{\dimexpr 0.500\linewidth" in tex


def test_pdf_el_total_no_lleva_negrita_sobre_la_seminegrita():
    t = _tabla(numerar=True)
    t["content"][3]["content"][3]["content"][0]["content"] = [{"type": "text", "text": "0", "marks": [{"type": "bold"}]}]
    total = _filas_tex(s._tabla(t))[3]
    assert r"\textbf{" not in total and r"\fuentedatossemi S/~1,500,250.50" in total
