"""Las tablas del editor como hoja de cálculo, del lado del PDF y del Word (2026-11-12).

Espejo de ``src/hoja/hoja.ts`` de Tiqsi web (``@qillqa/tiqsi/hoja``): las mismas reglas para leer y escribir números, decidir qué columnas se
suman (no los códigos como CUI, SNIP, RUC, DNI ni los años), numerar las filas y calcular subtotales y totales. El
editor ya escribe en las celdas lo calculado; aquí se recalcula para que una tabla que llegó por la API (o de una
pestaña vieja) salga igual de bien. Los dos lados pasan los mismos casos (``web/pruebas/casos-hoja.json`` de Tiqsi).

El formato de la tabla (atributos opcionales; sin ellos, la tabla es la de siempre):
  tabla.attrs.numerar  -> la primera columna es «N.°» y se numera sola.
  tabla.attrs.lineas   -> '' | 'filas' | 'cuadricula'.
  fila.attrs.tipo      -> '' | 'subtotal' | 'total'.
  celda.attrs.formato  -> en la primera fila, rige su columna: '' | 'texto' | 'numero' | 'moneda' | 'porcentaje' | 'fecha'.
  celda.attrs.sumar    -> en la primera fila: '' (automático) | 'si' | 'no'.
  celda.attrs.colwidth -> ancho de la columna (px sobre ANCHO_REFERENCIA = todo el ancho).
"""
from __future__ import annotations

import copy
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable

from qillqasqa.latex import formulas as fm

FORMATOS = ("", "texto", "numero", "moneda", "porcentaje", "fecha")
ANCHO_REFERENCIA = 700

_ESPACIOS = re.compile(r"[\s   ]+")
_MONEDA = re.compile(r"^(?:S/\.?|s/\.?)\s*")


@dataclass
class Numero:
    valor: float
    decimales: int
    moneda: bool
    porcentaje: bool
    miles: bool
    entero: bool


def leer_numero(texto: str | None) -> Numero | None:
    """«S/ 1,250,000.50», «1 250 000,50», «12.5 %», «(300)» -> Numero; None si no es un número."""
    s = _ESPACIOS.sub(" ", texto or "").strip()
    if not s:
        return None
    negativo = False
    if s.startswith("(") and s.endswith(")"):
        negativo, s = True, s[1:-1].strip()
    moneda = False
    m = _MONEDA.match(s)
    if m:
        moneda, s = True, s[m.end():]
    if s[:1] in ("-", "−"):
        negativo, s = not negativo, s[1:].strip()
    if not moneda:
        m = _MONEDA.match(s)
        if m:
            moneda, s = True, s[m.end():]
    porcentaje = False
    if s.endswith("%"):
        porcentaje, s = True, s[:-1].strip()
    if not s or not re.fullmatch(r"[\d.,' ]+", s) or not re.search(r"\d", s):
        return None
    miles = False
    if re.search(r"[ ']", s):
        if not re.fullmatch(r"\d{1,3}([ ']\d{3})+([.,]\d+)?", s):
            return None
        s = re.sub(r"[ ']", "", s)
        miles = True
    comas, puntos = s.count(","), s.count(".")
    entera, fraccion = s, ""
    if comas and puntos:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        mil = "." if dec == "," else ","
        partes = s.split(dec)
        if len(partes) != 2 or not re.fullmatch(rf"\d{{1,3}}(\{mil}\d{{3}})*", partes[0]):
            return None
        entera, fraccion = partes[0].replace(mil, ""), partes[1]
        miles = True
    elif comas or puntos:
        sep = "," if comas else "."
        n = comas or puntos
        grupos = re.fullmatch(rf"\d{{1,3}}(\{sep}\d{{3}})+", s)
        if sep == "," and grupos:
            entera, miles = s.replace(",", ""), True
        elif sep == "." and n > 1 and grupos:
            entera, miles = s.replace(".", ""), True
        elif n == 1:
            entera, fraccion = s.split(sep)
        else:
            return None
    if not re.fullmatch(r"\d*", entera) or not re.fullmatch(r"\d*", fraccion) or (not entera and not fraccion):
        return None
    valor = float(f"{entera or '0'}.{fraccion or '0'}") * (-1 if negativo else 1)
    return Numero(valor, len(fraccion), moneda, porcentaje, miles, not fraccion and not miles and not moneda and not porcentaje)


def sin_dato(texto: str | None) -> bool:
    """Un guion o una raya sola es «sin dato», no texto."""
    return re.fullmatch(r"[\s\-–—.]*", texto or "") is not None


def _js_fijo(valor: float, decimales: int) -> str:
    """Como Number.prototype.toFixed de JavaScript (redondeo del valor binario exacto, mitad hacia arriba)."""
    from decimal import ROUND_HALF_UP, Decimal

    q = Decimal(1).scaleb(-decimales)
    return str(Decimal(valor).quantize(q, rounding=ROUND_HALF_UP))


def escribir_numero(valor: float, decimales: int, miles: bool = True) -> str:
    decimales = max(0, min(6, decimales))
    fijo = _js_fijo(abs(valor), decimales)
    e, _, f = fijo.partition(".")
    if miles:
        e = re.sub(r"\B(?=(\d{3})+(?!\d))", ",", e)
    cuerpo = e + (f".{f}" if f else "")
    return ("-" if valor < 0 and float(fijo) != 0 else "") + cuerpo


def formatear(valor: float, formato: str, decimales: int, miles: bool = True) -> str:
    if formato == "moneda":
        return f"S/ {escribir_numero(valor, 2)}"
    if formato == "porcentaje":
        return f"{escribir_numero(valor, min(decimales, 2), miles)} %"
    return escribir_numero(valor, decimales, miles)


def leer_fecha(texto: str | None) -> str | None:
    s = (texto or "").strip()
    r = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if r:
        a, m, d = int(r[1]), int(r[2]), int(r[3])
    else:
        r = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", s)
        if not r:
            return None
        d, m = int(r[1]), int(r[2])
        a = 2000 + int(r[3]) if len(r[3]) == 2 else int(r[3])
    try:
        date(a, m, d)
    except ValueError:
        return None
    return f"{d:02d}/{m:02d}/{a}"


def normalizar(texto: str, formato: str) -> str | None:
    if not formato or formato == "texto" or sin_dato(texto):
        return None
    if formato == "fecha":
        return leer_fecha(texto)
    n = leer_numero(texto)
    if not n:
        return None
    decimales = 2 if formato == "moneda" else n.decimales
    return formatear(n.valor, formato, decimales, True if formato == "numero" else (n.miles or formato == "porcentaje"))


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()


_CODIGO = re.compile(
    r"\b(cui|snip|ruc|dni|ce|codigo|cod|ubigeo|ano|anos|anio|periodo|telefono|celular|expediente|item|partida|"
    r"resolucion|oficio|registro|placa|carnet|cuenta|cci|meta|siaf|sec|func)\b"
)
_NUMERO_DE_ORDEN = re.compile(r"^\s*(n|nro|no|num|numero|#)\s*[.°º]*\s*$")


_NO_SE_SUMA = re.compile(r"\b(unitario|unitaria|precio|tasa|tarifa|promedio|indice|ratio|tipo de cambio)\b")


def no_se_suma(encabezado: str) -> bool:
    """Encabezados de valores que no se suman aunque sean cifras: precios unitarios, tasas, promedios, índices."""
    return bool(_NO_SE_SUMA.search(_sin_tildes(encabezado or "")))


def es_encabezado_de_codigo(encabezado: str) -> bool:
    e = re.sub(r"[()\[\]:]", " ", re.sub(r"(?<=[a-z])\.(?=[a-z])", "", _sin_tildes(encabezado or "")))
    return bool(_NUMERO_DE_ORDEN.match(e) or _CODIGO.search(e))


# --- La tabla en plano (mismas claves que TablaPlano de hoja.ts) -------------------------------------------------------

def columnas_de(filas: list[dict]) -> list[list[int]]:
    tapadas: dict[int, int] = {}
    salida = []
    for f in filas:
        en_esta = {k for k, v in tapadas.items() if v > 0}
        cols: list[int] = []
        j = 0
        for c in f["celdas"]:
            while j in en_esta:
                j += 1
            cols.append(j)
            if c["rowspan"] > 1:
                for k in range(j, j + c["colspan"]):
                    tapadas[k] = c["rowspan"] - 1
            j += c["colspan"]
        for k in en_esta:
            tapadas[k] = tapadas.get(k, 1) - 1
        salida.append(cols)
    return salida


def _filas_de_datos(t: dict) -> list[tuple[dict, int]]:
    return [(f, i) for i, f in enumerate(t["filas"]) if not (i == 0 and f["encabezado"]) and not f["tipo"]]


def _celda_en(cols: list[int], fila: dict, col: int) -> int:
    try:
        k = cols.index(col)
    except ValueError:
        return -1
    return k if fila["celdas"][k]["colspan"] == 1 else -1


def _columna(t: dict, col: int) -> dict:
    cs = t.get("columnas") or []
    return cs[col] if col < len(cs) else {"formato": "", "sumar": ""}


def suma_de_columna(t: dict, col: int, cols: list[list[int]] | None = None) -> dict:
    cols = cols if cols is not None else columnas_de(t["filas"])
    columna = _columna(t, col)
    formato = columna.get("formato") or ""
    sumar = columna.get("sumar") or ""
    no = {"sumar": False, "formato": formato, "decimales": 0, "miles": True}
    if t["numerar"] and col == 0:
        return no
    if sumar == "no" or formato in ("texto", "fecha"):
        return no
    encabezado = ""
    if t["filas"] and t["filas"][0]["encabezado"]:
        k = cols[0].index(col) if col in cols[0] else -1
        encabezado = t["filas"][0]["celdas"][k]["texto"] if k >= 0 else ""
    valores: list[Numero] = []
    texto = False
    for f, i in _filas_de_datos(t):
        k = _celda_en(cols[i], f, col)
        if k < 0:
            continue
        s = f["celdas"][k]["texto"]
        if sin_dato(s):
            continue
        n = leer_numero(s)
        if n:
            valores.append(n)
        else:
            texto = True
    decimales = 2 if formato == "moneda" else min(2, max([0, *(v.decimales for v in valores)]))
    forma = formato or ("moneda" if any(v.moneda for v in valores) else "porcentaje" if any(v.porcentaje for v in valores) else "")
    miles = formato in ("numero", "moneda") or any(v.miles or v.moneda for v in valores)
    si = {"sumar": True, "formato": forma, "decimales": decimales, "miles": miles}
    if sumar == "si":
        return si
    if texto or not valores or es_encabezado_de_codigo(encabezado) or no_se_suma(encabezado):
        return no
    if not formato and all(v.entero for v in valores):
        if all(1900 <= v.valor <= 2100 for v in valores):
            return no
        crudos = []
        for f, i in _filas_de_datos(t):
            k = _celda_en(cols[i], f, col)
            s = f["celdas"][k]["texto"].strip() if k >= 0 else ""
            if s and not sin_dato(s):
                crudos.append(s)
        if any(len(s) >= 6 or re.match(r"0\d", s) for s in crudos):
            return no
    return si


def _redondear(x: float) -> float:
    return round(x * 1e8) / 1e8


def escribir_valor(v, formato: str) -> str:
    """El resultado de una fórmula como texto de la celda (como escribirValor de hoja.ts)."""
    if isinstance(v, bool):
        return "VERDADERO" if v else "FALSO"
    if isinstance(v, str):
        return v
    x = _redondear(float(v))
    entero = float(round(x * 100) / 100).is_integer()
    if formato in ("moneda", "numero", "porcentaje"):
        d = 2 if formato == "moneda" else (0 if entero else 2)
        return formatear(x, formato, d, True)
    return escribir_numero(x, 0 if entero else 2, True)


def plan_de_hoja(t: dict, fuera: Callable[[int, int], bool] = lambda f, c: True) -> list[dict]:
    """Lo que la hoja escribiría: [{fila, celda, texto, motivo[, formula, calculado]}], como planDeHoja de hoja.ts."""
    filas = t["filas"]
    cols = columnas_de(filas)
    ncols = max([0, *(cols[i][k] + c["colspan"] for i, f in enumerate(filas) for k, c in enumerate(f["celdas"]))])
    w = {**t, "filas": [{**f, "celdas": [dict(c) for c in f["celdas"]]} for f in filas]}
    motivo: dict[tuple[int, int], str] = {}

    def poner(i: int, k: int, texto: str, m: str) -> None:
        if m == "formato" and not filas[i]["celdas"][k]["simple"]:
            return
        if w["filas"][i]["celdas"][k]["texto"] == texto:
            return
        w["filas"][i]["celdas"][k]["texto"] = texto
        motivo[(i, k)] = m

    con_encabezado = bool(filas and filas[0]["encabezado"])
    formulas: dict[tuple[int, int], str] = {}
    formula_nueva: dict[tuple[int, int], str] = {}
    for i, f in enumerate(filas):
        for k, c in enumerate(f["celdas"]):
            libre = fuera(i, k)
            if c.get("formula"):
                tocada = libre and c.get("calculado") is not None and c["texto"] != c.get("calculado")
                if tocada and fm.es_formula(c["texto"]):
                    formulas[(i, k)] = formula_nueva[(i, k)] = c["texto"].strip()
                elif tocada:
                    formula_nueva[(i, k)] = ""
                else:
                    formulas[(i, k)] = c["formula"]
            elif libre and c["simple"] and fm.es_formula(c["texto"]):
                formulas[(i, k)] = formula_nueva[(i, k)] = c["texto"].strip()
    if t["numerar"]:
        if con_encabezado:
            k = _celda_en(cols[0], filas[0], 0)
            if k >= 0 and not filas[0]["celdas"][k]["texto"].strip():
                poner(0, k, "N.°", "encabezado")
        n = 0
        for i, f in enumerate(filas):
            if (i == 0 and con_encabezado) or f["tipo"]:
                continue
            n += 1
            k = _celda_en(cols[i], f, 0)
            if k >= 0 and (i, k) not in formulas:
                poner(i, k, str(n), "numero")
    for col in range(ncols):
        formato = _columna(t, col).get("formato") or ""
        if not formato or formato == "texto" or (t["numerar"] and col == 0):
            continue
        for f, i in _filas_de_datos(t):
            k = _celda_en(cols[i], f, col)
            if k < 0 or not fuera(i, k) or (i, k) in formulas:
                continue
            nuevo = normalizar(f["celdas"][k]["texto"], formato)
            if nuevo is not None:
                poner(i, k, nuevo, "formato")
    datos = [i for _, i in _filas_de_datos(t)]

    def calcular_formulas() -> None:
        memo: dict[tuple[int, int], object] = {}
        pila: set[tuple[int, int]] = set()

        def valor_de(f: int, c: int):
            if f < 0 or f >= len(w["filas"]) or c not in cols[f]:
                return None
            k = cols[f].index(c)
            if (f, k) in formulas:
                if (f, k) in memo:
                    return memo[(f, k)]
                if (f, k) in pila:
                    return "#CICLO!"
                pila.add((f, k))
                r = fm.evaluar(formulas[(f, k)], fm.Contexto(valor_de, [x for x in datos if x != f], len(w["filas"]), ncols))
                pila.discard((f, k))
                memo[(f, k)] = r
                return r
            s = w["filas"][f]["celdas"][k]["texto"]
            if sin_dato(s):
                return None
            n = leer_numero(s)
            return n.valor if n else s.strip()

        for (i, k) in formulas:
            r = valor_de(i, cols[i][k])
            if fuera(i, k):
                poner(i, k, escribir_valor(r, _columna(t, cols[i][k]).get("formato") or ""), "formula")

    def sumar() -> None:
        if not any(f["tipo"] for f in filas):
            return
        for col in range(ncols):
            suma = suma_de_columna(w, col, cols)
            if not suma["sumar"]:
                continue
            grupo = total = 0.0
            for i, f in enumerate(w["filas"]):
                if i == 0 and con_encabezado:
                    continue
                k = _celda_en(cols[i], f, col)
                if not f["tipo"]:
                    n = leer_numero(f["celdas"][k]["texto"]) if k >= 0 else None
                    if n:
                        grupo += n.valor
                        total += n.valor
                    continue
                valor = _redondear(total if f["tipo"] == "total" else grupo)
                if f["tipo"] == "subtotal":
                    grupo = 0.0
                if k >= 0 and (i, k) not in formulas:
                    poner(i, k, formatear(valor, suma["formato"], suma["decimales"], suma["miles"]), "suma")

    if formulas:
        calcular_formulas()
    sumar()
    if formulas:
        calcular_formulas()
    cambios: list[dict] = []
    for i, f in enumerate(filas):
        for k, c in enumerate(f["celdas"]):
            texto = w["filas"][i]["celdas"][k]["texto"]
            nueva = formula_nueva.get((i, k))
            con_formula = (i, k) in formulas and nueva != ""
            if texto == c["texto"] and nueva is None and not (con_formula and c.get("calculado") != texto):
                continue
            cambio = {"fila": i, "celda": k, "texto": texto, "motivo": motivo.get((i, k), "formula")}
            if nueva is not None:
                cambio["formula"] = nueva
            if con_formula:
                cambio["calculado"] = texto
            if nueva == "":
                cambio["calculado"] = ""
            cambios.append(cambio)
    return cambios


# --- Del JSON del editor a la hoja y de vuelta ------------------------------------------------------------------------

def _texto(nodo: dict) -> str:
    if nodo.get("type") == "text":
        return nodo.get("text") or ""
    if nodo.get("type") == "hardBreak":
        return " "
    return "".join(_texto(h) for h in nodo.get("content") or [])


def _simple(celda: dict) -> bool:
    hijos = celda.get("content") or []
    return len(hijos) <= 1 and all(
        h.get("type") == "paragraph" and all(x.get("type") == "text" for x in h.get("content") or []) for h in hijos
    )


_TIPOS_FILA = {"", "subtotal", "total"}


def tipo_de_fila(fila: dict) -> str:
    tipo = str((fila.get("attrs") or {}).get("tipo") or "")
    return tipo if tipo in _TIPOS_FILA else ""


def plano_de_tabla(nodo: dict) -> dict:
    filas_json = [f for f in nodo.get("content") or [] if f.get("type") == "tableRow"]
    filas = []
    for i, f in enumerate(filas_json):
        celdas = f.get("content") or []
        filas.append({
            "tipo": tipo_de_fila(f) if i or not all(c.get("type") == "tableHeader" for c in celdas) else "",
            "encabezado": i == 0 and bool(celdas) and all(c.get("type") == "tableHeader" for c in celdas),
            "celdas": [{
                "texto": _texto(c),
                "colspan": max(1, int((c.get("attrs") or {}).get("colspan") or 1)),
                "rowspan": max(1, int((c.get("attrs") or {}).get("rowspan") or 1)),
                "simple": _simple(c),
                **({"formula": str((c.get("attrs") or {}).get("formula"))} if (c.get("attrs") or {}).get("formula") else {}),
                **({"calculado": str((c.get("attrs") or {}).get("calculado"))}
                   if (c.get("attrs") or {}).get("calculado") is not None and (c.get("attrs") or {}).get("formula") else {}),
            } for c in celdas],
        })
    columnas: list[dict] = []
    if filas_json:
        for c in filas_json[0].get("content") or []:
            a = c.get("attrs") or {}
            formato = str(a.get("formato") or "")
            sumar = str(a.get("sumar") or "")
            col = {"formato": formato if formato in FORMATOS else "", "sumar": sumar if sumar in ("si", "no") else ""}
            span = max(1, int(a.get("colspan") or 1))
            columnas.append(col)
            columnas.extend({"formato": "", "sumar": ""} for _ in range(span - 1))
    return {"numerar": bool((nodo.get("attrs") or {}).get("numerar")), "filas": filas, "columnas": columnas}


def _con_texto(celda: dict, texto: str) -> dict:
    """La celda con un solo párrafo con `texto`, con las marcas (negrita…) y los atributos de su primer párrafo."""
    hijos = celda.get("content") or []
    parrafo = next((h for h in hijos if h.get("type") == "paragraph"), None)
    marcas = None
    if parrafo:
        primero = next((x for x in parrafo.get("content") or [] if x.get("type") == "text"), None)
        marcas = primero.get("marks") if primero else None
    nuevo_parrafo: dict[str, Any] = {"type": "paragraph"}
    if parrafo and parrafo.get("attrs"):
        nuevo_parrafo["attrs"] = parrafo["attrs"]
    if texto:
        t: dict[str, Any] = {"type": "text", "text": texto}
        if marcas:
            t["marks"] = marcas
        nuevo_parrafo["content"] = [t]
    return {**celda, "content": [nuevo_parrafo]}


def es_hoja(nodo: dict) -> bool:
    """¿La tabla usa algo de la hoja? Sin nada, se deja tal cual (las tablas de siempre)."""
    if (nodo.get("attrs") or {}).get("numerar"):
        return True
    filas = [f for f in nodo.get("content") or [] if f.get("type") == "tableRow"]
    if any(tipo_de_fila(f) for f in filas[1:]):
        return True
    if any((c.get("attrs") or {}).get("formula") or fm.es_formula(_texto(c)) for f in filas for c in f.get("content") or []):
        return True
    return bool(filas) and any((c.get("attrs") or {}).get("formato") in FORMATOS[1:] for c in filas[0].get("content") or [])


def completar_tabla(nodo: dict) -> dict:
    """La tabla con lo que la hoja calcula ya escrito (copia; el original no se toca)."""
    if not es_hoja(nodo):
        return nodo
    cambios = plan_de_hoja(plano_de_tabla(nodo))
    if not cambios:
        return nodo
    nuevo = copy.deepcopy(nodo)
    filas = [f for f in nuevo.get("content") or [] if f.get("type") == "tableRow"]
    for c in cambios:
        celdas = filas[c["fila"]]["content"]
        celdas[c["celda"]] = _con_texto(celdas[c["celda"]], c["texto"])
    return nuevo


def completar_documento(doc: dict | None) -> dict | None:
    """Todas las tablas del documento completadas (para el Word y el Markdown)."""
    if not isinstance(doc, dict):
        return doc

    def recorrer(n: dict) -> dict:
        if n.get("type") == "table":
            return completar_tabla(n)
        if n.get("content"):
            return {**n, "content": [recorrer(h) if isinstance(h, dict) else h for h in n["content"]]}
        return n

    return recorrer(doc)


def formato_de_columnas(nodo: dict) -> list[str]:
    """El formato de cada columna (de la primera fila), para alinear a la derecha las de cifras en el PDF."""
    return [c["formato"] for c in plano_de_tabla(nodo)["columnas"]]


def sumables(nodo: dict) -> list[bool]:
    """Qué columnas se suman (para alinear sus cifras a la derecha)."""
    t = plano_de_tabla(nodo)
    cols = columnas_de(t["filas"])
    ncols = len(t["columnas"]) or max([0, *(len(f["celdas"]) for f in t["filas"])])
    return [suma_de_columna(t, j, cols)["sumar"] for j in range(ncols)]


def anchos_explicitos(nodo: dict, ncols: int) -> list[float | None]:
    """El ancho pedido de cada columna (fracción del total, de colwidth de la primera fila), o None si no se pidió."""
    filas = [f for f in nodo.get("content") or [] if f.get("type") == "tableRow"]
    salida: list[float | None] = [None] * ncols
    if not filas:
        return salida
    crudos: list[float | None] = [None] * ncols
    j = 0
    for c in filas[0].get("content") or []:
        a = c.get("attrs") or {}
        span = max(1, int(a.get("colspan") or 1))
        anchos = a.get("colwidth") or []
        for k in range(span):
            if j + k < ncols and k < len(anchos):
                try:
                    v = float(anchos[k])
                except (TypeError, ValueError):
                    v = 0
                if v > 0:
                    crudos[j + k] = v
        j += span
    # Todas las columnas con ancho (se arrastraron los bordes en el editor): la proporción entre ellas. Solo algunas
    # (el diálogo de la columna): px sobre ANCHO_REFERENCIA = todo el ancho.
    if ncols and all(v is not None for v in crudos):
        total = sum(v for v in crudos if v)
        return [v / total for v in crudos if v is not None]
    for k, v in enumerate(crudos):
        if v is not None:
            salida[k] = min(0.9, max(0.03, v / ANCHO_REFERENCIA))
    return salida
