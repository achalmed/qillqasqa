"""GRÁFICOS ESTADÍSTICOS dentro del texto (2026-11-18, Edison: «que el módulo de Proyectos de ley tenga la capacidad de
generar ese tipo de proyecto… sus viñetas, sus gráficos, sus tablas… ampliar sus capacidades de acuerdo a la ciencia»).

El asesor dibujaba fuera (en otro programa) las barras de los fallecidos por departamento, el peso de una mensualidad en
días de jornal, la cronología de una lucha y las cifras de víctimas según la fuente, y las pegaba como imágenes. Aquí el
gráfico es un NODO del editor (`grafico`) que guarda sus DATOS, no una imagen: se corrige una cifra y el PDF se rehace;
se dibuja en vectores con TikZ (nítido a cualquier tamaño, con la letra del documento) y sale numerado como figura.

Tipos (`tipo`):
  · «barras»: barras horizontales, una por categoría (etiquetas largas, comparación entre categorías);
  · «columnas»: columnas verticales, una o varias series (comparar pocos grupos, o periodos);
  · «lineas»: una o varias series en el tiempo (tendencia);
  · «cronologia»: una línea de tiempo de hitos (fecha y texto).

Lo que la ciencia de la visualización pide y este módulo HACE CUMPLIR, no el usuario:
  · barras y columnas parten de CERO (la longitud es el dato; Cleveland y McGill, 1984): nunca se corta el eje;
  · las líneas no necesitan el cero (muestran la variación), pero su escala usa marcas «redondas» (1, 2, 2,5 o 5);
  · el valor va ESCRITO junto a cada barra (rotulado directo: menos ida y vuelta al eje; Few, 2012) y la categoría al
    lado, nunca en una leyenda aparte cuando hay una sola serie;
  · las barras se ordenan de mayor a menor si no se pide otro orden (Cleveland, 1985), salvo periodos y cronologías;
  · un solo color para la serie y el ACENTO solo en lo que se destaca: el resto pasa a gris (Knaflic, 2015);
  · un RANGO («de 10 a 20 días») se ve como una barra clara hasta el mínimo y oscura hasta el máximo; una ESTIMACIÓN
    no oficial, rayada: la incertidumbre se distingue del dato (Tufte, 2001);
  · rótulo «FIGURA — N° n» y el título ENCIMA, la fuente y la nota DEBAJO (APA 7, figuras: 7.22 a 7.28), con el mismo
    estilo que el cuadro y la fotografía; una figura sin fuente se avisa.

Los datos viajan en el atributo `datos` (JSON en texto): {"series": [...], "filas": [{"etiqueta", "valores", "hasta",
"rotulo", "destacado", "estimado", "texto"}]}. Todo texto pasa por `escapar` (lista blanca, como el resto del
serializador) y toda cifra por `float`: nada del usuario llega crudo al .tex. Puro: tests/test_grafico.py.
"""

from __future__ import annotations

import json
import math
import re

TIPOS = ("barras", "columnas", "lineas", "cronologia")
ORDENES = ("desc", "asc", "no")

# La paleta del marco (core/config/colores.tex). \providecolor: si la clase ya los define, rigen los suyos.
COLORES = {
    "puka700": "8A0F27",   # vino: la serie
    "puka200": "EFB0B9",   # vino claro: el tramo «desde» de un rango
    "puka100": "F6D8DC",   # fondo de lo estimado
    "qillu600": "A67B10",  # dorado: segunda serie
    "neutral500": "A99E92",  # gris: lo que no se destaca
    "neutral700": "6E655D",  # ejes y rótulos
}
SERIES = ("puka700", "qillu600", "neutral700", "puka200")

_ESCAPES = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{",
            "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


# Signos que la letra del documento no trae: van en modo matemático (lista blanca).
_SIGNOS = {"≈": r"\ensuremath{\approx}", "≤": r"\ensuremath{\leq}", "≥": r"\ensuremath{\geq}", "±": r"\ensuremath{\pm}",
           "×": r"\ensuremath{\times}", "→": r"\ensuremath{\rightarrow}", "−": r"\ensuremath{-}"}


def escapar(texto: str) -> str:
    """Escapa el texto para LaTeX (lista blanca: solo caracteres; ningún comando del usuario pasa)."""
    limpio = " ".join(str(texto or "").replace("\u00a0", " ").split())
    return "".join(_ESCAPES.get(c) or _SIGNOS.get(c) or c for c in limpio)


# --- los datos -----------------------------------------------------------------------------------------------------------


def _numero(v) -> float | None:
    """Una cifra del usuario: número, o texto con coma o punto decimal («81,7», «3 533», «1.250,5»). Lo demás, None."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    t = str(v).strip().replace("\u00a0", "").replace(" ", "").replace("\u202f", "")
    if not t:
        return None
    if "," in t and "." in t:
        # El último separador es el decimal («1.250,5» o «1,250.5»).
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    elif t.count(".") > 1:
        t = t.replace(".", "")
    try:
        x = float(t)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def leer(attrs: dict) -> dict:
    """Los datos normalizados del nodo: tipo, series y filas con sus cifras ya convertidas (pura)."""
    attrs = attrs or {}
    crudo = attrs.get("datos") or {}
    if isinstance(crudo, str):
        try:
            crudo = json.loads(crudo) if crudo.strip() else {}
        except ValueError:
            crudo = {}
    if not isinstance(crudo, dict):
        crudo = {}
    tipo = attrs.get("tipo") if attrs.get("tipo") in TIPOS else "barras"
    series = [str(s) for s in (crudo.get("series") or []) if str(s).strip()][:4]
    filas = []
    for f in (crudo.get("filas") or [])[:60]:
        if not isinstance(f, dict):
            continue
        valores = f.get("valores")
        if valores is None and "valor" in f:
            valores = [f.get("valor")]
        valores = [_numero(v) for v in (valores if isinstance(valores, list) else [valores])][:4]
        filas.append({
            "etiqueta": str(f.get("etiqueta") or "").strip(),
            "valores": valores or [None],
            "hasta": _numero(f.get("hasta")),
            "rotulo": str(f.get("rotulo") or "").strip(),
            "texto": str(f.get("texto") or "").strip(),
            "destacado": bool(f.get("destacado")),
            "estimado": bool(f.get("estimado")),
        })
    n_series = max([len(series)] + [len(f["valores"]) for f in filas] + [1])
    if tipo in ("barras", "cronologia"):
        n_series = 1
    for f in filas:
        f["valores"] = (f["valores"] + [None] * n_series)[:n_series]
    if len(series) < n_series:
        series += [f"Serie {i + 1}" for i in range(len(series), n_series)]
    orden = attrs.get("ordenar") if attrs.get("ordenar") in ORDENES else ("desc" if tipo == "barras" else "no")
    if tipo == "barras" and orden != "no":
        clave = lambda f: (f["hasta"] if f["hasta"] is not None else (f["valores"][0] or 0))  # noqa: E731
        filas.sort(key=clave, reverse=(orden == "desc"))
    try:
        decimales = max(0, min(3, int(attrs.get("decimales") if attrs.get("decimales") not in (None, "") else -1)))
    except (TypeError, ValueError):
        decimales = -1
    return {
        "tipo": tipo, "series": series[:n_series], "filas": filas, "decimales": decimales,
        "titulo": str(attrs.get("titulo") or "").strip(), "fuente": str(attrs.get("fuente") or "").strip(),
        "nota": str(attrs.get("nota") or "").strip(), "eje": str(attrs.get("eje") or "").strip(),
        "unidad": str(attrs.get("unidad") or "").strip(),
    }


def cifra(v: float | None, decimales: int = -1, unidad: str = "") -> str:
    """La cifra como se escribe en español (RAE, Ortografía 2010, 8.2.1.1): coma decimal y espacio fino entre millares
    desde las cinco cifras (4000, 10 000, 81,7). `decimales` = -1: los que la cifra trae (hasta dos). La unidad, tras un
    espacio («22,1 %»), salvo la moneda, que va delante («S/ 100»)."""
    if v is None:
        return "s. d."
    if decimales < 0:
        decimales = 0 if float(v).is_integer() else (1 if abs(v * 10 - round(v * 10)) < 1e-9 else 2)
    texto = f"{abs(v):,.{decimales}f}"
    entero, _, dec = texto.partition(".")
    grupos = entero.split(",")
    entero = "".join(grupos) if len(grupos) == 2 and len(grupos[0]) == 1 else "\u2009".join(grupos)
    texto = ("-" if v < 0 else "") + entero + ("," + dec if dec else "")
    u = unidad.strip()
    if not u:
        return texto
    if u in ("S/", "S/.", "US$", "$", "€"):
        return f"{u} {texto}"
    return f"{texto} {u}" if u != "%" else f"{texto}\u00a0%"


def rango(a: float, b: float, decimales: int = -1, unidad: str = "") -> str:
    """«de 10 a 20 días»: la unidad una sola vez, al final (o delante, si es moneda: «de S/ 5 a S/ 10»)."""
    if unidad.strip() in ("S/", "S/.", "US$", "$", "€"):
        return f"de {cifra(a, decimales, unidad)} a {cifra(b, decimales, unidad)}"
    return f"de {cifra(a, decimales)} a {cifra(b, decimales, unidad)}"


def escala(minimo: float, maximo: float, marcas: int = 5) -> list[float]:
    """Las marcas del eje: de un piso a un tope «redondos» (paso de 1, 2, 2,5 o 5 por potencia de diez) que cubren el
    rango. Es la misma regla que el PDF de los consolidados (app/servicios/informe_pdf.py::escala), con negativos."""
    if maximo < minimo:
        minimo, maximo = maximo, minimo
    if maximo == minimo:
        maximo = minimo + (abs(minimo) or 1)
    paso = (maximo - minimo) / marcas
    base = 10 ** math.floor(math.log10(paso))
    paso = next(m * base for m in (1, 2, 2.5, 5, 10) if m * base >= paso - 1e-12)
    piso = math.floor(minimo / paso + 1e-9) * paso
    tope = math.ceil(maximo / paso - 1e-9) * paso
    n = int(round((tope - piso) / paso))
    return [round(piso + paso * i, 10) for i in range(n + 1)]


def avisos(attrs: dict) -> list[str]:
    """Lo que le falta a una figura para ser citable y legible (no impide compilar)."""
    d = leer(attrs)
    nombre = f"La figura «{d['titulo']}»" if d["titulo"] else "Una figura"
    salida = []
    if not d["titulo"]:
        salida.append("Una figura no tiene título: APA 7 pide un título breve y descriptivo encima.")
    if not d["fuente"]:
        salida.append(f"{nombre} no tiene fuente: toda figura lleva su fuente debajo (APA 7).")
    if not d["filas"]:
        salida.append(f"{nombre} no tiene datos.")
    elif d["tipo"] != "cronologia" and all(v is None for f in d["filas"] for v in f["valores"]):
        salida.append(f"{nombre} no tiene cifras: escriba los valores en la tabla del gráfico.")
    return salida


# --- el dibujo -----------------------------------------------------------------------------------------------------------


def _n(x: float) -> str:
    """Una coordenada para TikZ, corta y sin notación científica."""
    return f"{x:.4f}".rstrip("0").rstrip(".") or "0"


def _colores() -> str:
    return "".join(f"\\providecolor{{{k}}}{{HTML}}{{{v}}}" for k, v in COLORES.items())


def _relleno(f: dict, color: str, hay_destacados: bool) -> str:
    return color if (f["destacado"] or not hay_destacados) else "neutral500"


# Caracteres por renglón de la etiqueta de una barra (0,3 del ancho del texto en letra pequeña): de ahí sale el alto de cada
# fila, para que una etiqueta de dos o tres renglones no se monte sobre la de al lado.
LETRAS_POR_RENGLON = 26


def renglones(texto: str, ancho: int = LETRAS_POR_RENGLON) -> int:
    """Cuántos renglones ocupa una etiqueta partida por palabras (pura)."""
    n, largo = 1, 0
    for palabra in str(texto or "").split():
        if largo and largo + 1 + len(palabra) > ancho:
            n, largo = n + 1, len(palabra)
        else:
            largo += (1 if largo else 0) + len(palabra)
    return n


def _barras(d: dict) -> str:
    """Barras horizontales: la etiqueta a la izquierda (alineada a la derecha, en varias líneas si es larga), la barra
    desde cero y su cifra al final; el eje de valores abajo con su título. Cada fila mide lo que su etiqueta pide."""
    filas = d["filas"]
    vals = [x for f in filas for x in (f["valores"][0], f["hasta"]) if x is not None] or [0.0]
    marcas = escala(min(0.0, min(vals)), max(0.0, max(vals)))
    piso, tope = marcas[0], marcas[-1]
    u = lambda v: (v - piso) / (tope - piso)  # noqa: E731
    cero = u(0.0)
    destacados = any(f["destacado"] for f in filas)
    t = [r"\begin{tikzpicture}[x=0.56\linewidth, y=-1cm, font=\small]"]
    y = 0.0
    for f in filas:
        alto = max(0.8, 0.42 * renglones(f["etiqueta"]) + 0.3)
        yc = y + alto / 2
        a0, a1 = yc - 0.25, yc + 0.25  # la barra, del mismo grosor en todas las filas
        t.append(f"\\node[anchor=east, align=right, text width=0.3\\linewidth, inner sep=1pt] at ({_n(-0.025)},{_n(yc)}) "
                 f"{{{escapar(f['etiqueta'])}}};")
        v, h = f["valores"][0], f["hasta"]
        color = _relleno(f, "puka700", destacados)
        fin = cero
        if v is not None and h is not None:
            # Un rango: claro hasta el mínimo, oscuro del mínimo al máximo.
            a, b = sorted((v, h))
            t.append(f"\\fill[puka200] ({_n(cero)},{_n(a0)}) rectangle ({_n(u(a))},{_n(a1)});")
            t.append(f"\\fill[{color}] ({_n(u(a))},{_n(a0)}) rectangle ({_n(u(b))},{_n(a1)});")
            fin = u(b)
            rotulo = f["rotulo"] or rango(a, b, d["decimales"], d["unidad"])
        elif v is not None:
            caja = f"({_n(cero)},{_n(a0)}) rectangle ({_n(u(v))},{_n(a1)})"
            if f["estimado"]:
                t.append(f"\\fill[puka100] {caja};")
                t.append(f"\\fill[pattern=north east lines, pattern color=puka700!60] {caja};")
                t.append(f"\\draw[puka700!60, line width=0.4pt] {caja};")
            else:
                t.append(f"\\fill[{color}] {caja};")
            fin = u(v)
            rotulo = f["rotulo"] or cifra(v, d["decimales"], d["unidad"])
        else:
            rotulo = f["rotulo"] or "s. d."
        lado, ancla = (fin + 0.015, "west") if (v or 0) >= 0 else (fin - 0.015, "east")
        t.append(f"\\node[anchor={ancla}, inner sep=1pt, font=\\small\\bfseries] at ({_n(lado)},{_n(yc)}) {{{escapar(rotulo)}}};")
        y += alto
    # Eje de la categoría (en el cero) y eje de valores abajo, finos y en gris.
    t.append(f"\\draw[neutral700, line width=0.5pt] ({_n(cero)},0) -- ({_n(cero)},{_n(y)});")
    t.append(f"\\draw[neutral700, line width=0.4pt] (0,{_n(y)}) -- (1,{_n(y)});")
    for m in marcas:
        t.append(f"\\draw[neutral700, line width=0.4pt] ({_n(u(m))},{_n(y)}) -- ++(0,0.12) "
                 f"node[anchor=north, font=\\footnotesize, text=neutral700, inner sep=2pt] {{{escapar(cifra(m))}}};")
    if d["eje"]:
        t.append(f"\\node[anchor=north, font=\\footnotesize, text=neutral700] at (0.5,{_n(y + 0.6)}) {{{escapar(d['eje'])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _leyenda(d: dict, x0: float, y: float, salto: float) -> list[str]:
    """La leyenda de varias series, en una fila encima del gráfico (solo si hay más de una)."""
    if len(d["series"]) < 2:
        return []
    t = []
    x = x0
    for k, nombre in enumerate(d["series"]):
        t.append(f"\\fill[{SERIES[k]}] ({_n(x)},{_n(y)}) rectangle ++(0.018,0.25);")
        t.append(f"\\node[anchor=west, font=\\footnotesize, inner sep=2pt] at ({_n(x + 0.02)},{_n(y + 0.125)}) {{{escapar(nombre)}}};")
        x += salto
    return t


def _columnas(d: dict) -> str:
    """Columnas verticales (una o varias series por categoría), desde cero, con su cifra encima; las categorías debajo,
    giradas si son muchas o largas."""
    filas, k = d["filas"], len(d["series"])
    vals = [v for f in filas for v in f["valores"] if v is not None] or [0.0]
    marcas = escala(min(0.0, min(vals)), max(0.0, max(vals)))
    piso, tope = marcas[0], marcas[-1]
    alto = 5.5
    y = lambda v: alto * (v - piso) / (tope - piso)  # noqa: E731
    n = max(len(filas), 1)
    destacados = any(f["destacado"] for f in filas)
    girar = n > 8 or max((len(f["etiqueta"]) for f in filas), default=0) > max(6, int(60 / n))
    t = [r"\begin{tikzpicture}[x=0.86\linewidth, y=1cm, font=\small]"]
    t += _leyenda(d, 0.0, alto + 0.55, 0.22)
    hueco = 0.2 / n
    ancho = (1 / n - 2 * hueco) / k
    for i, f in enumerate(filas):
        for s, v in enumerate(f["valores"]):
            if v is None:
                continue
            x0 = i / n + hueco + s * ancho
            color = SERIES[s] if k > 1 else _relleno(f, "puka700", destacados)
            caja = f"({_n(x0)},{_n(y(0))}) rectangle ({_n(x0 + ancho * 0.92)},{_n(y(v))})"
            if f["estimado"]:
                t.append(f"\\fill[puka100] {caja};\\fill[pattern=north east lines, pattern color=puka700!60] {caja};")
            else:
                t.append(f"\\fill[{color}] {caja};")
            rotulo = f["rotulo"] if (f["rotulo"] and k == 1) else cifra(v, d["decimales"], d["unidad"] if k == 1 else "")
            ancla = "south" if v >= 0 else "north"
            t.append(f"\\node[anchor={ancla}, font=\\footnotesize{'' if k > 1 else chr(92) + 'bfseries'}, inner sep=1.5pt] "
                     f"at ({_n(x0 + ancho * 0.46)},{_n(y(v))}) {{{escapar(rotulo)}}};")
        xc = (i + 0.5) / n
        if girar:
            t.append(f"\\node[anchor=north east, rotate=40, font=\\footnotesize, inner sep=1pt] at ({_n(xc)},{_n(y(min(0.0, piso)) - 0.12)}) "
                     f"{{{escapar(f['etiqueta'])}}};")
        else:
            t.append(f"\\node[anchor=north, align=center, text width={_n(0.86 / n * 0.95)}\\linewidth, font=\\footnotesize, inner sep=1pt] "
                     f"at ({_n(xc)},{_n(y(min(0.0, piso)) - 0.12)}) {{{escapar(f['etiqueta'])}}};")
    t.append(f"\\draw[neutral700, line width=0.5pt] (0,{_n(y(0))}) -- (1,{_n(y(0))});")
    if d["eje"]:
        t.append(f"\\node[anchor=south west, font=\\footnotesize, text=neutral700, inner sep=0pt] at (0,{_n(alto + 0.2 + (0.7 if k > 1 else 0))}) "
                 f"{{{escapar(d['eje'])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _lineas(d: dict) -> str:
    """Series en el tiempo: la escala ajustada al rango (sin forzar el cero), rejilla horizontal tenue, un punto por dato,
    la cifra del último punto escrita y, con varias series, su nombre al final de la línea."""
    filas, k = d["filas"], len(d["series"])
    vals = [v for f in filas for v in f["valores"] if v is not None] or [0.0]
    marcas = escala(min(vals), max(vals))
    piso, tope = marcas[0], marcas[-1]
    alto = 5.5
    y = lambda v: alto * (v - piso) / (tope - piso)  # noqa: E731
    n = max(len(filas), 1)
    x = lambda i: 0.1 + 0.76 * (i / (n - 1) if n > 1 else 0.5)  # noqa: E731
    t = [r"\begin{tikzpicture}[x=0.9\linewidth, y=1cm, font=\small]"]
    t += _leyenda(d, 0.06, alto + 0.55, 0.22)
    for m in marcas:
        t.append(f"\\draw[black!12, line width=0.4pt] (0.08,{_n(y(m))}) -- (0.88,{_n(y(m))});")
        t.append(f"\\node[anchor=east, font=\\footnotesize, text=neutral700, inner sep=2pt] at (0.075,{_n(y(m))}) {{{escapar(cifra(m))}}};")
    paso = max(1, math.ceil(n / 12))
    for i, f in enumerate(filas):
        if i % paso == 0 or i == n - 1:
            t.append(f"\\node[anchor=north, font=\\footnotesize, inner sep=2pt] at ({_n(x(i))},{_n(y(piso) - 0.08)}) {{{escapar(f['etiqueta'])}}};")
    for s in range(k):
        puntos = [(x(i), y(f["valores"][s])) for i, f in enumerate(filas) if f["valores"][s] is not None]
        if not puntos:
            continue
        color = SERIES[s]
        # Un dato que falta corta la línea: no se inventa la unión.
        tramos, actual = [], []
        for i, f in enumerate(filas):
            if f["valores"][s] is None:
                if actual:
                    tramos.append(actual)
                actual = []
            else:
                actual.append(f"({_n(x(i))},{_n(y(f['valores'][s]))})")
        if actual:
            tramos.append(actual)
        for tr in tramos:
            if len(tr) > 1:
                t.append(f"\\draw[{color}, line width=1.2pt, line join=round] " + " -- ".join(tr) + ";")
        for px, py in puntos:
            t.append(f"\\fill[{color}] ({_n(px)},{_n(py)}) circle[radius=1.4pt];")
        ultimo = next(f for f in reversed(filas) if f["valores"][s] is not None)
        etiqueta = cifra(ultimo["valores"][s], d["decimales"], d["unidad"])
        if k > 1:
            etiqueta = f"{d['series'][s]}: {etiqueta}"
        t.append(f"\\node[anchor=west, font=\\footnotesize\\bfseries, text={color}, inner sep=2pt] at ({_n(puntos[-1][0] + 0.008)},{_n(puntos[-1][1])}) "
                 f"{{{escapar(etiqueta)}}};")
    if d["eje"]:
        t.append(f"\\node[anchor=south west, font=\\footnotesize, text=neutral700, inner sep=0pt] at (0,{_n(alto + 0.2 + (0.7 if k > 1 else 0))}) "
                 f"{{{escapar(d['eje'])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _cronologia(d: dict) -> str:
    """La línea de tiempo: la fecha a la izquierda (en negrita), un punto sobre la línea y el hecho a la derecha; los
    hitos destacados, en vino; cada texto ocupa lo que necesita y el siguiente va debajo."""
    t = [r"\begin{tikzpicture}[font=\small]"]
    previo = ""
    for i, f in enumerate(d["filas"]):
        color = "puka700" if f["destacado"] else "neutral700"
        donde = f"([yshift=-3.2mm]{previo}.south west)" if previo else "(0.18\\linewidth,0)"
        t.append(f"\\node[anchor=north west, text width=0.76\\linewidth, align=left, inner sep=0pt] (h{i}) at {donde} "
                 f"{{{escapar(f['texto'] or f['etiqueta'])}}};")
        t.append(f"\\coordinate (p{i}) at ([xshift=-0.035\\linewidth, yshift=-1.4mm]h{i}.north west);")
        t.append(f"\\node[anchor=east, font=\\small\\bfseries, text={color}, inner sep=0pt] at ([xshift=-0.07\\linewidth, yshift=-1.4mm]h{i}.north west) "
                 f"{{{escapar(f['etiqueta'])}}};")
        previo = f"h{i}"
    n = len(d["filas"])
    if n:
        # La línea se traza al final (ya se conocen los puntos) y los puntos encima.
        if n > 1:
            t.append(f"\\draw[neutral700, line width=1pt] (p0) -- (p{n - 1});")
        for i in range(n):
            color = "puka700" if d["filas"][i]["destacado"] else "neutral700"
            t.append(f"\\fill[{color}] (p{i}) circle[radius=1.6mm];")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


DIBUJOS = {"barras": _barras, "columnas": _columnas, "lineas": _lineas, "cronologia": _cronologia}


def dibujo(attrs: dict) -> str:
    """Solo el tikzpicture (para la vista previa y las pruebas)."""
    d = leer(attrs)
    if not d["filas"]:
        return ""
    return DIBUJOS[d["tipo"]](d)


def a_latex(attrs: dict, texto_fuente=escapar) -> str:
    """El nodo `grafico` → la figura completa: rótulo «FIGURA — N° n» y título encima (como el cuadro), el dibujo y,
    debajo, la fuente y la nota. Todo en un `minipage`: la figura no se parte entre páginas. `texto_fuente` compone la
    fuente (el serializador pasa la suya, que enlaza las direcciones web)."""
    d = leer(attrs)
    cuerpo = dibujo(attrs)
    if not cuerpo:
        return ""
    partes = [
        r"\par\medskip\noindent\begin{minipage}{\linewidth}" + _colores(),
        r"\centering\refstepcounter{figuraqillqa}{\bfseries FIGURA — N° \thefiguraqillqa}\par",
    ]
    if d["titulo"]:
        partes.append(rf"{{\itshape {escapar(d['titulo'])}}}\par")
    partes.append(r"\smallskip")
    partes.append(cuerpo)
    partes.append(r"\par\smallskip\raggedright")
    if d["fuente"]:
        partes.append(rf"{{\footnotesize\noindent Fuente: {texto_fuente(d['fuente'])}\par}}")
    if d["nota"]:
        partes.append(rf"{{\footnotesize\noindent\textit{{Nota.}} {escapar(d['nota'])}\par}}")
    partes.append(r"\end{minipage}\par\medskip")
    return "\n".join(partes)


def datos_planos(attrs: dict) -> tuple[list[str], list[list[str]]]:
    """La figura como cuadro de datos (cabecera y filas en texto), para el Word y el Markdown, que no dibujan TikZ."""
    d = leer(attrs)
    if d["tipo"] == "cronologia":
        return ["Fecha", "Hecho"], [[f["etiqueta"], f["texto"]] for f in d["filas"]]
    cab = ["Categoría"] + (d["series"] if len(d["series"]) > 1 else [d["eje"] or "Valor"])
    filas = []
    for f in d["filas"]:
        if f["hasta"] is not None and f["valores"][0] is not None:
            celdas = [f["rotulo"] or rango(f["valores"][0], f["hasta"], d["decimales"], d["unidad"])]
        else:
            celdas = [cifra(v, d["decimales"], d["unidad"]) for v in f["valores"]]
            if f["rotulo"] and len(celdas) == 1:
                celdas = [f["rotulo"]]
        filas.append([f["etiqueta"] + (" (estimación)" if f["estimado"] else "")] + celdas)
    return cab, filas


RE_TIKZ = re.compile(r"\\begin\{tikzpicture\}")
