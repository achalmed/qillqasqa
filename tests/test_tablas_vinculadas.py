"""Las tablas vinculadas a un consolidado (servicios/tablas_vinculadas.py, 2026-11-12): se reemplaza solo la del mismo
consolidado, el título escrito en el documento se conserva y un nodo igual no cuenta como cambio."""
from qillqasqa.servicios import tablas_vinculadas as tv


def _tabla(cid: str, version: str, texto: str, titulo: str = "") -> dict:
    return {"type": "table", "attrs": {"titulo": titulo, "fuente": "", "anchos": "contenido", "consolidado": cid, "consolidado_version": version},
            "content": [{"type": "tableRow", "content": [{"type": "tableCell", "content": [{"type": "paragraph", "content": [{"type": "text", "text": texto}]}]}]}]}


def _cuerpo(*nodos) -> dict:
    return {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Es grato…"}]}, *nodos]}


def test_tablas_de_lista_solo_las_vinculadas():
    suelta = {"type": "table", "attrs": {}, "content": []}
    cuerpo = _cuerpo(_tabla("7", "2", "a"), suelta, _tabla("9", "1", "b"))
    assert tv.tablas_de(cuerpo) == [{"consolidado": "7", "version": "2"}, {"consolidado": "9", "version": "1"}]
    assert tv.tablas_de(None) == []


def test_reemplaza_solo_la_del_mismo_consolidado():
    cuerpo = _cuerpo(_tabla("7", "2", "viejo"), _tabla("9", "1", "otro"))
    nuevo, n, cambio = tv.reemplazar(cuerpo, _tabla("7", "3", "nuevo"))
    assert (n, cambio) == (1, True)
    assert nuevo["content"][1]["attrs"]["consolidado_version"] == "3"
    assert nuevo["content"][1]["content"][0]["content"][0]["content"][0]["content"][0]["text"] == "nuevo"
    assert nuevo["content"][2] == cuerpo["content"][2]
    # El original no se toca.
    assert cuerpo["content"][1]["attrs"]["consolidado_version"] == "2"


def test_el_titulo_escrito_en_el_documento_se_conserva():
    cuerpo = _cuerpo(_tabla("7", "2", "x", titulo="Proyectos priorizados"))
    nuevo, _, _ = tv.reemplazar(cuerpo, _tabla("7", "3", "y"))
    assert nuevo["content"][1]["attrs"]["titulo"] == "Proyectos priorizados"


def test_un_nodo_igual_no_es_cambio_y_sin_tabla_no_cuenta():
    cuerpo = _cuerpo(_tabla("7", "2", "x"))
    assert tv.reemplazar(cuerpo, _tabla("7", "2", "x"))[1:] == (1, False)
    assert tv.reemplazar(cuerpo, _tabla("8", "1", "x"))[1:] == (0, False)
    assert tv.reemplazar(cuerpo, {"type": "table", "attrs": {}})[1:] == (0, False)


def test_firmado_queda_congelado():
    assert {"FIRMADO", "ENVIADO", "ARCHIVADO"} <= tv.CONGELADOS
    assert "BORRADOR" not in tv.CONGELADOS and "APROBADO" not in tv.CONGELADOS


def test_adoptar_toma_la_primera_tabla_suelta_una_sola_vez():
    suelta = {"type": "table", "attrs": {"titulo": "", "fuente": "", "anchos": "contenido"}, "content": []}
    cuerpo = _cuerpo(suelta, dict(suelta))
    nuevo, n, cambio = tv.reemplazar(cuerpo, _tabla("7", "1", "x"), adoptar=True)
    assert (n, cambio) == (1, True)
    assert nuevo["content"][1]["attrs"]["consolidado"] == "7" and not nuevo["content"][2]["attrs"].get("consolidado")
    # Ya adoptada, la siguiente vez se reemplaza la vinculada y la suelta queda como está.
    otra, n2, _ = tv.reemplazar(nuevo, _tabla("7", "2", "y"), adoptar=True)
    assert n2 == 1 and not otra["content"][2]["attrs"].get("consolidado")
    # Sin adoptar, una suelta no se toca.
    assert tv.reemplazar(cuerpo, _tabla("7", "1", "x"))[1] == 0


def test_al_ponerse_al_dia_conserva_la_presentacion_elegida_en_el_documento():
    """2026-11-12: el oficio de los 33 CUI bajó de 15 a 5 páginas con anchos, formato y líneas; el consolidado no lo pisa."""
    def celda(t, tipo="tableCell", **a):
        return {"type": tipo, "attrs": {"colspan": 1, **a}, "content": [{"type": "paragraph", "content": [{"type": "text", "text": t}]}]}
    viejo = {"type": "table", "attrs": {"consolidado": "1", "lineas": "filas", "estilo": "cebra"}, "content": [
        {"type": "tableRow", "content": [celda("Proyecto", "tableHeader", colwidth=[287]), celda("Monto (S/)", "tableHeader", colwidth=[91], formato="numero")]},
        {"type": "tableRow", "content": [celda("A", colwidth=[287]), celda("1", colwidth=[91])]},
    ]}
    nuevo = {"type": "table", "attrs": {"consolidado": "1", "consolidado_version": "3"}, "content": [
        {"type": "tableRow", "content": [celda("Monto (S/)", "tableHeader", formato="moneda"), celda("Proyecto", "tableHeader"), celda("CUI", "tableHeader")]},
        {"type": "tableRow", "content": [celda("2"), celda("B"), celda("2413414")]},
    ]}
    cuerpo, n, cambio = tv.reemplazar({"type": "doc", "content": [viejo]}, nuevo)
    t = cuerpo["content"][0]
    assert n == 1 and cambio and t["attrs"]["lineas"] == "filas" and t["attrs"]["estilo"] == "cebra"
    cab = t["content"][0]["content"]
    assert cab[0]["attrs"]["formato"] == "numero" and cab[0]["attrs"]["colwidth"] == [91]
    assert cab[1]["attrs"]["colwidth"] == [287] and "colwidth" not in cab[2]["attrs"]
    assert t["content"][1]["content"][1]["attrs"]["colwidth"] == [287]


def test_al_ponerse_al_dia_conserva_las_correcciones_de_mayusculas_y_tildes():
    """2026-11-12: los nombres de lugares corregidos en el oficio volvieron en minúscula al vincularlo al consolidado."""
    def celda(t, tipo="tableCell"):
        return {"type": tipo, "content": [{"type": "paragraph", "content": [{"type": "text", "text": t}]}]}
    def fila(*t, tipo="tableCell"):
        return {"type": "tableRow", "content": [celda(x, tipo) for x in t]}
    viejo = {"type": "table", "attrs": {"consolidado": "1"}, "content": [
        fila("Proyecto", "CUI", tipo="tableHeader"),
        fila("Camino vecinal Alcamenca - Huambo, distrito de Alcamenca", "2413414"),
        fila("Agua potable de Saurama", "2510711"),
    ]}
    nuevo = {"type": "table", "attrs": {"consolidado": "1", "consolidado_version": "4"}, "content": [
        fila("Entidad", "Proyecto", "CUI", tipo="tableHeader"),
        fila("UEI", "camino vecinal alcamenca- huambo, distrito de Alcamenca", "2413414"),
        fila("UEI", "Agua potable de Saurama y Vilcas", "2510711"),
    ]}
    cuerpo, _n, cambio = tv.reemplazar({"type": "doc", "content": [viejo]}, nuevo)
    filas = cuerpo["content"][0]["content"]
    texto = lambda c: c["content"][0]["content"][0]["text"]  # noqa: E731
    assert cambio and texto(filas[1]["content"][1]) == "Camino vecinal Alcamenca - Huambo, distrito de Alcamenca"
    # Lo que cambió de verdad (no solo mayúsculas) llega del consolidado.
    assert texto(filas[2]["content"][1]) == "Agua potable de Saurama y Vilcas"


def test_al_ponerse_al_dia_conserva_lo_escrito_donde_el_consolidado_no_tiene_dato():
    """2026-11-12: los distritos de tres CUI del oficio de los 33, que la ficha no trae, volvían a «—» en cada puesta al día.
    La fila se reconoce por su registro (o, en una tabla de antes, por su CUI); si el consolidado sí trae dato, manda él."""
    def celda(t, tipo="tableCell"):
        return {"type": tipo, "content": [{"type": "paragraph", "content": [{"type": "text", "text": t}]}]}
    def fila(*t, registro="", tipo="tableCell"):
        return {"type": "tableRow", "attrs": {"registro": registro}, "content": [celda(x, tipo) for x in t]}
    viejo = {"type": "table", "attrs": {"consolidado": "1"}, "content": [
        fila("Distrito", "Proyecto", "Código único de inversión", tipo="tableHeader"),
        fila("Lurigancho y Chaclacayo", "Protección en quebradas", "2559071", registro="4"),
        fila("Chuschi y Los Morochucos", "Camino vecinal", "2412651"),  # tabla de antes: sin registro
        fila("Alcamenca", "Agua para riego", "2485657", registro="38"),
    ]}
    nuevo = {"type": "table", "attrs": {"consolidado": "1", "consolidado_version": "6"}, "content": [
        fila("Distrito", "Proyecto", "Código único de inversión", tipo="tableHeader"),
        fila("Alcamenca", "Agua para riego", "2485657", registro="38"),  # otro orden
        fila("—", "Camino vecinal", "2412651", registro="52"),
        fila("—", "Protección en quebradas", "2559071", registro="4"),
        fila("—", "Nuevo proyecto", "2999999", registro="90"),
    ]}
    cuerpo, _n, _c = tv.reemplazar({"type": "doc", "content": [viejo]}, nuevo)
    texto = lambda c: c["content"][0]["content"][0]["text"]  # noqa: E731
    distritos = [texto(f["content"][0]) for f in cuerpo["content"][0]["content"][1:]]
    assert distritos == ["Alcamenca", "Chuschi y Los Morochucos", "Lurigancho y Chaclacayo", "—"]
    # Un dato del consolidado no se pisa con lo del documento.
    nuevo["content"][1] = fila("Huambo", "Agua para riego", "2485657", registro="38")
    cuerpo, _n, _c = tv.reemplazar({"type": "doc", "content": [viejo]}, nuevo)
    assert texto(cuerpo["content"][0]["content"][1]["content"][0]) == "Huambo"
