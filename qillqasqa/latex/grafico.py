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

Desde el 2026-12-07 (Edison: «el mejor lugar para el formato de tablas y figuras, tanto del Observatorio como de
Consolidados, va a ser el módulo Hojas»), también las clases de figura de datafw que usan Consolidados y el Observatorio:
  · «columnas_apiladas» (barras_apiladas): las partes de un total por categoría, con el total encima;
  · «area» (area / area_apilada): una serie en el tiempo con su superficie; con varias, apiladas (la composición);
  · «combinado»: la primera serie en columnas y las demás en líneas; con «eje derecho», las líneas van contra él;
  · «dispersion» (puntos): dos variables por caso (x, y), con la recta de tendencia y su r si se pide;
  · «pendiente»: el cambio entre dos momentos, una línea por categoría;
  · «calor»: una matriz de categorías por columnas, el tono según la cifra (cifra escrita en cada celda).
Y en barras, columnas, líneas, áreas y combinado, LÍNEAS DE REFERENCIA (una meta, el promedio nacional), como en
Consolidados: discontinuas, en gris oscuro, con su etiqueta.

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

TIPOS = ("barras", "columnas", "columnas_apiladas", "lineas", "area", "combinado", "dispersion", "pendiente", "calor",
         "cronologia")
# Las clases de figura de datafw (datafw/resultados/esquema.py:CLASES_FIGURA) que se leen como un tipo de aquí: una
# figura que llega de Consolidados o del Observatorio con su clase cae en el dibujo que le corresponde.
ALIAS = {"barras_h": "barras", "barras_agrupadas": "columnas", "barras_apiladas": "columnas_apiladas",
         "apiladas": "columnas_apiladas", "linea": "lineas", "area_apilada": "area", "puntos": "dispersion",
         "barras_linea": "combinado", "horizontal": "barras", "rango": "barras", "divergente": "barras"}
MAX_SERIES = 12
ORDENES = ("desc", "asc", "no")

# La paleta de Qillqa (2026-12-07, Edison: las figuras ya tienen su diseño, el de Consolidados y el Observatorio; «no me
# crees una y otra cosa»): la MISMA de `qillqa/backend/app/servicios/graficos.py` (PALETA, TINTA, GRIS, GRIS_CLARO,
# REFERENCIA), que es la de `frontend/src/paleta.ts`: el azul de acento para la serie principal, tonos apagados para las
# demás, la tinta para las cifras, el gris para ejes y rótulos y la rejilla en hairline. Sin el vino ni el dorado del marco.
# Nombres propios (qg…): no chocan con los colores de la clase.
COLORES = {
    "qgserie1": "0061D0",  # acento: la serie principal, lo destacado
    "qgserie2": "88888C",  # gris apagado: segunda serie y lo que no se destaca
    "qgserie3": "346F70",
    "qgserie4": "4A5C7A",
    "qgserie5": "377245",
    "qgserie6": "AD4146",
    "qgserie7": "48484A",
    "qgserie8": "46679A",
    "qgtinta": "1D1D1F",    # las cifras
    "qggris": "66666B",     # ejes, rótulos de los ejes, la línea del cero
    "qgrejilla": "E5E5EA",  # la rejilla (hairline)
    "qgref": "515154",      # la línea de referencia, discontinua
}
# Ocho series con color propio, en el orden de Consolidados; de la novena en adelante se repiten.
SERIES = tuple(f"qgserie{i}" for i in range(1, 9))
# La letra de las figuras: la de los datos del marco (Inter, cifras tabulares) si la clase la trae; si no, la sans.
FUENTE = (r"\providecommand{\fuentegrafico}{\ifdefined\fuentedatos\fuentedatos\else\sffamily\fi}"
          r"\providecommand{\fuentegraficosemi}{\ifdefined\fuentedatossemi\fuentedatossemi\else\sffamily\bfseries\fi}"
          r"\providecolor{qgfondo}{HTML}{FAFAFB}")


def color_serie(k: int) -> str:
    return SERIES[k % len(SERIES)]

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
    tipo = ALIAS.get(str(attrs.get("tipo")), attrs.get("tipo"))
    tipo = tipo if tipo in TIPOS else "barras"
    series = [str(s) for s in (crudo.get("series") or []) if str(s).strip()][:MAX_SERIES]
    filas = []
    for f in (crudo.get("filas") or [])[:60]:
        if not isinstance(f, dict):
            continue
        valores = f.get("valores")
        if valores is None and "valor" in f:
            valores = [f.get("valor")]
        valores = [_numero(v) for v in (valores if isinstance(valores, list) else [valores])][:MAX_SERIES]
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
    elif tipo in ("dispersion", "pendiente"):
        n_series = 2   # x e y; o el antes y el después
    for f in filas:
        f["valores"] = (f["valores"] + [None] * n_series)[:n_series]
    if len(series) < n_series:
        nombres = {"dispersion": ["X", "Y"], "pendiente": ["Antes", "Después"]}.get(tipo, [])
        series += [nombres[i] if i < len(nombres) else f"Serie {i + 1}" for i in range(len(series), n_series)]
    orden = attrs.get("ordenar") if attrs.get("ordenar") in ORDENES else ("desc" if tipo == "barras" else "no")
    if tipo == "barras" and orden != "no":
        clave = lambda f: (f["hasta"] if f["hasta"] is not None else (f["valores"][0] or 0))  # noqa: E731
        filas.sort(key=clave, reverse=(orden == "desc"))
    # Sin «decimales», cada cifra con los que trae (-1): 1,8 no se redondea a 2 (antes del 2026-12-07 el -1 caía en 0).
    try:
        decimales = int(attrs.get("decimales")) if attrs.get("decimales") not in (None, "") else -1
        decimales = -1 if decimales < 0 else min(3, decimales)
    except (TypeError, ValueError):
        decimales = -1
    referencias = []
    for r in (crudo.get("referencias") or [])[:3]:
        if isinstance(r, dict) and _numero(r.get("valor")) is not None:
            referencias.append({"valor": _numero(r.get("valor")), "etiqueta": str(r.get("etiqueta") or "").strip()})
    return {
        "tipo": tipo, "series": series[:n_series], "filas": filas, "decimales": decimales,
        "referencias": referencias if tipo not in ("cronologia", "dispersion", "pendiente", "calor") else [],
        "eje2": str(crudo.get("eje2") or "").strip() if tipo == "combinado" else "",
        "tendencia": bool(crudo.get("tendencia")) and tipo == "dispersion",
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
    elif d["tipo"] == "dispersion" and sum(1 for f in d["filas"] if None not in f["valores"]) < 2:
        salida.append(f"{nombre} necesita al menos dos casos con sus dos cifras (x e y).")
    return salida


# --- el dibujo -----------------------------------------------------------------------------------------------------------


def _n(x: float) -> str:
    """Una coordenada para TikZ, corta y sin notación científica."""
    return f"{x:.4f}".rstrip("0").rstrip(".") or "0"


def _colores() -> str:
    return "".join(f"\\providecolor{{{k}}}{{HTML}}{{{v}}}" for k, v in COLORES.items()) + FUENTE


def _relleno(f: dict, color: str, hay_destacados: bool) -> str:
    return color if (f["destacado"] or not hay_destacados) else "qgserie2"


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
    vals = [x for f in filas for x in (f["valores"][0], f["hasta"]) if x is not None] + _valores_ref(d) or [0.0]
    marcas = escala(min(0.0, min(vals)), max(0.0, max(vals)))
    piso, tope = marcas[0], marcas[-1]
    u = lambda v: (v - piso) / (tope - piso)  # noqa: E731
    cero = u(0.0)
    destacados = any(f["destacado"] for f in filas)
    t = [r"\begin{tikzpicture}[x=0.56\linewidth, y=-1cm, font=\small]"]
    altos = [max(0.8, 0.42 * renglones(f["etiqueta"]) + 0.3) for f in filas]
    total = sum(altos)
    for m in marcas:
        if m:
            t.append(f"\\draw[qgrejilla, line width=0.4pt] ({_n(u(m))},0) -- ({_n(u(m))},{_n(total)});")
        t.append(f"\\node[anchor=north, font=\\footnotesize, text=qggris, inner sep=2pt] at ({_n(u(m))},{_n(total + 0.05)}) {{{escapar(cifra(m))}}};")
    y = 0.0
    for f, alto in zip(filas, altos):
        yc = y + alto / 2
        a0, a1 = yc - 0.25, yc + 0.25  # la barra, del mismo grosor en todas las filas
        t.append(f"\\node[anchor=east, align=right, text width=0.3\\linewidth, inner sep=1pt] at ({_n(-0.025)},{_n(yc)}) "
                 f"{{{escapar(f['etiqueta'])}}};")
        v, h = f["valores"][0], f["hasta"]
        color = _relleno(f, "qgserie1", destacados)
        fin = cero
        if v is not None and h is not None:
            # Un rango: claro hasta el mínimo, oscuro del mínimo al máximo.
            a, b = sorted((v, h))
            t.append(f"\\fill[qgserie1!30] ({_n(cero)},{_n(a0)}) rectangle ({_n(u(a))},{_n(a1)});")
            t.append(f"\\fill[{color}] ({_n(u(a))},{_n(a0)}) rectangle ({_n(u(b))},{_n(a1)});")
            fin = u(b)
            rotulo = f["rotulo"] or rango(a, b, d["decimales"], d["unidad"])
        elif v is not None:
            caja = f"({_n(cero)},{_n(a0)}) rectangle ({_n(u(v))},{_n(a1)})"
            if f["estimado"]:
                t.append(f"\\fill[qgserie1!10] {caja};")
                t.append(f"\\fill[pattern=north east lines, pattern color=qgserie1!60] {caja};")
                t.append(f"\\draw[qgserie1!60, line width=0.4pt] {caja};")
            else:
                t.append(f"\\fill[{color}] {caja};")
            fin = u(v)
            rotulo = f["rotulo"] or cifra(v, d["decimales"], d["unidad"])
        else:
            rotulo = f["rotulo"] or "s. d."
        lado, ancla = (fin + 0.015, "west") if (v or 0) >= 0 else (fin - 0.015, "east")
        t.append(f"\\node[anchor={ancla}, inner sep=1pt, font=\\footnotesize, text=qgtinta] at ({_n(lado)},{_n(yc)}) {{{escapar(rotulo)}}};")
        y += alto
    for r in d["referencias"]:
        t.append(f"\\draw[qgref, dash pattern=on 3pt off 2pt, line width=0.9pt] ({_n(u(r['valor']))},-0.15) -- ({_n(u(r['valor']))},{_n(y)});")
        t.append(f"\\node[anchor=south, font=\\footnotesize, text=qggris, inner sep=1pt] at ({_n(u(r['valor']))},-0.15) "
                 f"{{{escapar(_rotulo_ref(r, d))}}};")
    # La línea del cero, en gris (las marcas del eje ya están: rejilla y cifras).
    t.append(f"\\draw[qggris, line width=0.6pt] ({_n(cero)},0) -- ({_n(cero)},{_n(y)});")
    if d["eje"]:
        t.append(f"\\node[anchor=north, font=\\footnotesize, text=qggris] at (0.5,{_n(y + 0.6)}) {{{escapar(d['eje'])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _leyenda(d: dict, x0: float, y: float, lineas: tuple[int, ...] | range = ()) -> list[str]:
    """La leyenda de varias series, encima del gráfico (solo si hay más de una), como la de Consolidados: un cuadrito para
    la serie en barras y un trazo corto para la que va en línea (`lineas`: sus índices), con el nombre en gris; cada casilla
    mide lo que pide SU nombre y las que no caben en el renglón van a otro, ARRIBA (el dibujo no se mueve)."""
    if len(d["series"]) < 2:
        return []
    t = []
    for k, (nombre, (x, renglon, ancho)) in enumerate(zip(d["series"], _casillas(d, x0))):
        yk = y + 0.42 * renglon
        if k in lineas:
            t.append(f"\\draw[{color_serie(k)}, line width=1.4pt] ({_n(x - 0.006)},{_n(yk + 0.1)}) -- ++(0.024,0);")
        else:
            t.append(f"\\fill[{color_serie(k)}] ({_n(x)},{_n(yk)}) rectangle ++(0.012,0.2);")
        t.append(f"\\node[anchor=west, font=\\footnotesize, text=qggris, inner sep=2pt, text width={_n(ancho - 0.03)}\\linewidth] "
                 f"at ({_n(x + 0.02)},{_n(yk + 0.1)}) {{{escapar(nombre)}}};")
    return t


def _casillas(d: dict, x0: float = 0.0) -> list[tuple[float, int, float]]:
    """(x, renglón, ancho) de cada casilla de la leyenda: el cuadrito, el nombre (unas 0,0115 del ancho por letra en letra
    pequeña) y un aire; la que no cabe en el renglón empieza otro."""
    salida, x, renglon = [], x0, 0
    for nombre in d["series"]:
        ancho = min(1.0 - x0, 0.06 + 0.0115 * len(nombre))
        if x + ancho > 1.0 and x > x0:
            x, renglon = x0, renglon + 1
        salida.append((x, renglon, ancho))
        x += ancho
    return salida


def _alto_leyenda(d: dict) -> float:
    """Lo que la leyenda sube el título del eje: nada con una serie; 0,7 con un renglón y 0,42 más por cada otro."""
    if len(d["series"]) < 2:
        return 0.0
    return 0.7 + 0.42 * _casillas(d)[-1][1]


def _columnas(d: dict) -> str:
    """Columnas verticales (una o varias series por categoría), desde cero, con su cifra encima; las categorías debajo,
    giradas si son muchas o largas."""
    filas, k = d["filas"], len(d["series"])
    vals = [v for f in filas for v in f["valores"] if v is not None] + _valores_ref(d) or [0.0]
    marcas = escala(min(0.0, min(vals)), max(0.0, max(vals)))
    piso, tope = marcas[0], marcas[-1]
    alto = 5.5
    y = lambda v: alto * (v - piso) / (tope - piso)  # noqa: E731
    n = max(len(filas), 1)
    destacados = any(f["destacado"] for f in filas)
    girar = n > 12 or max((len(f["etiqueta"]) for f in filas), default=0) > max(6, int(78 / n))
    t = [r"\begin{tikzpicture}[x=0.82\linewidth, y=1cm, font=\small]"]
    t += _leyenda(d, 0.0, alto + 0.55)
    t += _eje_y(marcas, y, -0.005, rejilla=(0.0, 1.0))
    hueco = 0.2 / n
    ancho = (1 / n - 2 * hueco) / k
    for i, f in enumerate(filas):
        for s, v in enumerate(f["valores"]):
            if v is None:
                continue
            x0 = i / n + hueco + s * ancho
            color = color_serie(s) if k > 1 else _relleno(f, "qgserie1", destacados)
            caja = f"({_n(x0)},{_n(y(0))}) rectangle ({_n(x0 + ancho * 0.92)},{_n(y(v))})"
            if f["estimado"]:
                t.append(f"\\fill[qgserie1!10] {caja};\\fill[pattern=north east lines, pattern color=qgserie1!60] {caja};")
            else:
                t.append(f"\\fill[{color}] {caja};")
            rotulo = f["rotulo"] if (f["rotulo"] and k == 1) else cifra(v, d["decimales"], d["unidad"] if k == 1 else "")
            ancla = "south" if v >= 0 else "north"
            t.append(f"\\node[anchor={ancla}, font=\\footnotesize, text=qgtinta, inner sep=1.5pt] "
                     f"at ({_n(x0 + ancho * 0.46)},{_n(y(v))}) {{{escapar(rotulo)}}};")
        xc = (i + 0.5) / n
        if girar:
            t.append(f"\\node[anchor=north east, rotate=40, font=\\footnotesize, text=qggris, inner sep=1pt] at ({_n(xc)},{_n(y(min(0.0, piso)) - 0.12)}) "
                     f"{{{escapar(f['etiqueta'])}}};")
        else:
            t.append(f"\\node[anchor=north, align=center, text width={_n(0.82 / n * 0.95)}\\linewidth, font=\\footnotesize, text=qggris, inner sep=1pt] "
                     f"at ({_n(xc)},{_n(y(min(0.0, piso)) - 0.12)}) {{{escapar(f['etiqueta'])}}};")
    t.append(f"\\draw[qggris, line width=0.6pt] (0,{_n(y(0))}) -- (1,{_n(y(0))});")
    t += _referencias_h(d, y, 0.0, 1.0, fuera=True)
    if d["eje"]:
        t.append(f"\\node[anchor=south west, font=\\footnotesize, text=qggris, inner sep=0pt] at (0,{_n(alto + 0.2 + _alto_leyenda(d))}) "
                 f"{{{escapar(d['eje'])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _lineas(d: dict) -> str:
    """Series en el tiempo: la escala ajustada al rango (sin forzar el cero), rejilla horizontal tenue, un punto por dato,
    la cifra del último punto escrita y, con varias series, su nombre al final de la línea."""
    filas, k = d["filas"], len(d["series"])
    vals = [v for f in filas for v in f["valores"] if v is not None] + _valores_ref(d) or [0.0]
    marcas = escala(min(vals), max(vals))
    piso, tope = marcas[0], marcas[-1]
    alto = 5.5
    y = lambda v: alto * (v - piso) / (tope - piso)  # noqa: E731
    n = max(len(filas), 1)
    x = lambda i: 0.1 + 0.76 * (i / (n - 1) if n > 1 else 0.5)  # noqa: E731
    t = [r"\begin{tikzpicture}[x=0.9\linewidth, y=1cm, font=\small]"]
    t += _leyenda(d, 0.06, alto + 0.55, lineas=range(k))
    for m in marcas:
        t.append(f"\\draw[qgrejilla, line width=0.4pt] (0.08,{_n(y(m))}) -- (0.88,{_n(y(m))});")
        t.append(f"\\node[anchor=east, font=\\footnotesize, text=qggris, inner sep=2pt] at (0.075,{_n(y(m))}) {{{escapar(cifra(m))}}};")
    paso = max(1, math.ceil(n / 12))
    for i, f in enumerate(filas):
        if i % paso == 0 or i == n - 1:
            t.append(f"\\node[anchor=north, font=\\footnotesize, text=qggris, inner sep=2pt] at ({_n(x(i))},{_n(y(piso) - 0.08)}) {{{escapar(f['etiqueta'])}}};")
    for s in range(k):
        puntos = [(x(i), y(f["valores"][s])) for i, f in enumerate(filas) if f["valores"][s] is not None]
        if not puntos:
            continue
        color = color_serie(s)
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
        if s == 0:
            salto = 1 if n <= 12 else 2
            con_valor = [(i, f["valores"][s]) for i, f in enumerate(filas) if f["valores"][s] is not None]
            for j, (i, v) in enumerate(con_valor[:-1]):
                if j % salto == 0:
                    t.append(f"\\node[anchor=south, font=\\scriptsize, text={color}, inner sep=2.5pt] at ({_n(x(i))},{_n(y(v))}) "
                             f"{{{escapar(cifra(v, d['decimales']))}}};")
        ultimo = next(f for f in reversed(filas) if f["valores"][s] is not None)
        etiqueta = cifra(ultimo["valores"][s], d["decimales"], d["unidad"])
        if k > 1:
            etiqueta = f"{d['series'][s]}: {etiqueta}"
        t.append(f"\\node[anchor=west, font=\\footnotesize\\bfseries, text={color}, inner sep=2pt] at ({_n(puntos[-1][0] + 0.008)},{_n(puntos[-1][1])}) "
                 f"{{{escapar(etiqueta)}}};")
    t += _referencias_h(d, y, 0.08, 0.88)
    if d["eje"]:
        t.append(f"\\node[anchor=south west, font=\\footnotesize, text=qggris, inner sep=0pt] at (0,{_n(alto + 0.2 + _alto_leyenda(d))}) "
                 f"{{{escapar(d['eje'])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _cronologia(d: dict) -> str:
    """La línea de tiempo: la fecha a la izquierda (en negrita), un punto sobre la línea y el hecho a la derecha; los
    hitos destacados, en el azul de acento; cada texto ocupa lo que necesita y el siguiente va debajo."""
    t = [r"\begin{tikzpicture}[font=\small]"]
    previo = ""
    for i, f in enumerate(d["filas"]):
        color = "qgserie1" if f["destacado"] else "qggris"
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
            t.append(f"\\draw[qgrejilla, line width=1.2pt] (p0) -- (p{n - 1});")
        for i in range(n):
            color = "qgserie1" if d["filas"][i]["destacado"] else "qggris"
            t.append(f"\\fill[{color}] (p{i}) circle[radius=1.6mm];")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


# --- referencias y los tipos que llegaron de Consolidados y del Observatorio (2026-12-07) -------------------------------


def _valores_ref(d: dict) -> list[float]:
    return [r["valor"] for r in d.get("referencias") or []]


def _rotulo_ref(r: dict, d: dict) -> str:
    cif = cifra(r["valor"], d["decimales"], d["unidad"])
    return f"{r['etiqueta']}: {cif}" if r["etiqueta"] else cif


def _referencias_h(d: dict, y, x0: float, x1: float, fuera: bool = False) -> list[str]:
    """Las líneas de referencia horizontales (columnas, líneas, áreas, combinado): discontinuas, gris oscuro, con su
    etiqueta a la derecha: FUERA del dibujo si ese lado está libre (columnas), encima de la línea si no (donde las
    líneas escriben su última cifra). Como en Consolidados (servicios/graficos.py: REFERENCIA)."""
    t = []
    for r in d.get("referencias") or []:
        t.append(f"\\draw[qgref, dash pattern=on 3pt off 2pt, line width=0.9pt] ({_n(x0)},{_n(y(r['valor']))}) -- ({_n(x1)},{_n(y(r['valor']))});")
        if fuera:
            t.append(f"\\node[anchor=west, align=left, text width=0.12\\linewidth, font=\\scriptsize, text=qggris, inner sep=2pt] "
                     f"at ({_n(x1)},{_n(y(r['valor']))}) {{{escapar(_rotulo_ref(r, d))}}};")
        else:
            t.append(f"\\node[anchor=south east, font=\\footnotesize, text=qggris, fill=white, fill opacity=0.8, text opacity=1, "
                     f"inner sep=1pt] at ({_n(x1)},{_n(y(r['valor']))}) {{{escapar(_rotulo_ref(r, d))}}};")
    return t


def _eje_y(marcas: list[float], y, x: float, lado: str = "east", rejilla: tuple[float, float] | None = None) -> list[str]:
    """Las marcas de un eje vertical (a la izquierda: anchor east; a la derecha: west) y, si se pide, la rejilla tenue."""
    t = []
    for m in marcas:
        if rejilla and m:
            t.append(f"\\draw[qgrejilla, line width=0.4pt] ({_n(rejilla[0])},{_n(y(m))}) -- ({_n(rejilla[1])},{_n(y(m))});")
        t.append(f"\\node[anchor={lado}, font=\\footnotesize, text=qggris, inner sep=2pt] at ({_n(x)},{_n(y(m))}) {{{escapar(cifra(m))}}};")
    return t


def _categorias_x(filas: list[dict], xc, y0: float, n: int) -> list[str]:
    """Las categorías bajo las columnas: giradas si son muchas o largas; si no, centradas en su ancho."""
    girar = n > 12 or max((len(f["etiqueta"]) for f in filas), default=0) > max(6, int(78 / n))
    t = []
    for i, f in enumerate(filas):
        if girar:
            t.append(f"\\node[anchor=north east, rotate=40, font=\\footnotesize, text=qggris, inner sep=1pt] at ({_n(xc(i))},{_n(y0 - 0.12)}) "
                     f"{{{escapar(f['etiqueta'])}}};")
        else:
            t.append(f"\\node[anchor=north, align=center, text width={_n(0.82 / n * 0.95)}\\linewidth, font=\\footnotesize, text=qggris, inner sep=1pt] "
                     f"at ({_n(xc(i))},{_n(y0 - 0.12)}) {{{escapar(f['etiqueta'])}}};")
    return t


def _titulo_eje(d: dict, alto: float, k: int) -> list[str]:
    if not d["eje"]:
        return []
    return [f"\\node[anchor=south west, font=\\footnotesize, text=qggris, inner sep=0pt] at (0,{_n(alto + 0.2 + _alto_leyenda(d))}) "
            f"{{{escapar(d['eje'])}}};"]


def _columnas_apiladas(d: dict) -> str:
    """Las partes de un total: cada serie un tramo de la columna (los negativos, hacia abajo), su cifra dentro si cabe y
    el TOTAL en negrita encima. La leyenda dice qué es cada tramo."""
    filas, k = d["filas"], len(d["series"])
    arriba = [sum(v for v in f["valores"] if v is not None and v > 0) for f in filas]
    abajo = [sum(v for v in f["valores"] if v is not None and v < 0) for f in filas]
    marcas = escala(min([0.0] + abajo + _valores_ref(d)), max([0.0] + arriba + _valores_ref(d)))
    piso, tope = marcas[0], marcas[-1]
    alto = 5.5
    y = lambda v: alto * (v - piso) / (tope - piso)  # noqa: E731
    n = max(len(filas), 1)
    xc = lambda i: (i + 0.5) / n  # noqa: E731
    ancho = 0.6 / n
    t = [r"\begin{tikzpicture}[x=0.82\linewidth, y=1cm, font=\small]"]
    t += _leyenda(d, 0.0, alto + 0.55)
    t += _eje_y(marcas, y, -0.005, rejilla=(0.0, 1.0))
    for i, f in enumerate(filas):
        pos, neg = 0.0, 0.0
        for s, v in enumerate(f["valores"]):
            if v is None or v == 0:
                continue
            base = pos if v > 0 else neg
            cima = base + v
            caja = f"({_n(xc(i) - ancho / 2)},{_n(y(base))}) rectangle ({_n(xc(i) + ancho / 2)},{_n(y(cima))})"
            t.append(f"\\fill[{color_serie(s)}] {caja};\\draw[white, line width=0.5pt] {caja};")
            if abs(y(cima) - y(base)) > 0.42 and ancho > 0.05:
                t.append(f"\\node[font=\\scriptsize, text=white, inner sep=0pt] at ({_n(xc(i))},{_n(y((base + cima) / 2))}) "
                         f"{{{escapar(cifra(v, d['decimales']))}}};")
            if v > 0:
                pos = cima
            else:
                neg = cima
        if any(v is not None for v in f["valores"]):
            total = sum(v for v in f["valores"] if v is not None)
            t.append(f"\\node[anchor=south, font=\\footnotesize, text=qgtinta, inner sep=1.5pt] at ({_n(xc(i))},{_n(y(pos))}) "
                     f"{{{escapar(f['rotulo'] or cifra(total, d['decimales'], d['unidad']))}}};")
    t += _categorias_x(filas, xc, y(min(0.0, piso)), n)
    t.append(f"\\draw[qggris, line width=0.6pt] (0,{_n(y(0))}) -- (1,{_n(y(0))});")
    t += _referencias_h(d, y, 0.0, 1.0, fuera=True)
    t += _titulo_eje(d, alto, k)
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _area(d: dict) -> str:
    """Una serie en el tiempo con su superficie desde cero; con varias, APILADAS (cada banda es una parte del total) y el
    nombre de cada una al final de su banda."""
    filas, k = d["filas"], len(d["series"])
    n = max(len(filas), 1)
    acumulado = [[0.0] * n]
    for s in range(k):
        acumulado.append([acumulado[-1][i] + max(0.0, filas[i]["valores"][s] or 0.0) for i in range(n)])
    marcas = escala(0.0, max([0.0] + acumulado[-1] + _valores_ref(d)))
    piso, tope = marcas[0], marcas[-1]
    alto = 5.5
    y = lambda v: alto * (v - piso) / (tope - piso)  # noqa: E731
    x = lambda i: 0.1 + 0.7 * (i / (n - 1) if n > 1 else 0.5)  # noqa: E731
    t = [r"\begin{tikzpicture}[x=0.9\linewidth, y=1cm, font=\small]"]
    t += _eje_y(marcas, y, 0.075, rejilla=(0.08, 0.82))
    paso = max(1, math.ceil(n / 12))
    for i, f in enumerate(filas):
        if i % paso == 0 or i == n - 1:
            t.append(f"\\node[anchor=north, font=\\footnotesize, text=qggris, inner sep=2pt] at ({_n(x(i))},{_n(y(piso) - 0.08)}) {{{escapar(f['etiqueta'])}}};")
    for s in range(k):
        bajo, alto_s = acumulado[s], acumulado[s + 1]
        borde = " -- ".join(f"({_n(x(i))},{_n(y(alto_s[i]))})" for i in range(n))
        regreso = " -- ".join(f"({_n(x(i))},{_n(y(bajo[i]))})" for i in reversed(range(n)))
        color = color_serie(s)
        t.append(f"\\fill[{color}, fill opacity=0.82] {borde} -- {regreso} -- cycle;")
        t.append(f"\\draw[{color}, line width=1pt, line join=round] {borde};")
        medio = (alto_s[-1] + bajo[-1]) / 2
        ultimo = filas[-1]["valores"][s]
        rot = (f"{d['series'][s]}: " if k > 1 else "") + cifra(ultimo, d["decimales"], d["unidad"])
        t.append(f"\\node[anchor=west, font=\\footnotesize\\bfseries, text={color}, inner sep=2pt] at ({_n(x(n - 1) + 0.008)},{_n(y(medio))}) "
                 f"{{{escapar(rot)}}};")
    t.append(f"\\draw[qggris, line width=0.6pt] (0.08,{_n(y(0))}) -- (0.82,{_n(y(0))});")
    t += _referencias_h(d, y, 0.08, 0.82)
    t += _titulo_eje(d, alto, 1)
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _combinado(d: dict) -> str:
    """La primera serie en columnas y las demás en líneas con sus puntos (el gasto y su avance, el monto y su tasa). Con
    «eje derecho», las líneas se leen contra él: cada eje con su título y su escala, el izquierdo desde cero."""
    filas, k = d["filas"], len(d["series"])
    n = max(len(filas), 1)
    v1 = [f["valores"][0] for f in filas if f["valores"][0] is not None]
    v2 = [v for f in filas for v in f["valores"][1:] if v is not None]
    doble = bool(d["eje2"]) and bool(v2)
    if doble:
        m1 = escala(min([0.0] + v1 + _valores_ref(d)), max([0.0] + v1 + _valores_ref(d)))
        m2 = escala(min([0.0] + v2), max([0.0] + v2))
    else:
        m1 = m2 = escala(min([0.0] + v1 + v2 + _valores_ref(d)), max([0.0] + v1 + v2 + _valores_ref(d)))
    alto = 5.5
    y1 = lambda v: alto * (v - m1[0]) / (m1[-1] - m1[0])  # noqa: E731
    y2 = lambda v: alto * (v - m2[0]) / (m2[-1] - m2[0])  # noqa: E731
    xc = lambda i: 0.08 + 0.8 * (i + 0.5) / n  # noqa: E731
    ancho = 0.8 * 0.6 / n
    t = [r"\begin{tikzpicture}[x=0.9\linewidth, y=1cm, font=\small]"]
    t += _leyenda(d, 0.08, alto + 0.55, lineas=range(1, k))
    t += _eje_y(m1, y1, 0.075, rejilla=(0.08, 0.88))
    if doble:
        t += _eje_y(m2, y2, 0.885, lado="west")
        t.append(f"\\node[anchor=south east, font=\\footnotesize, text=qggris, inner sep=0pt] at (0.92,{_n(alto + 0.2 + _alto_leyenda(d))}) "
                 f"{{{escapar(d['eje2'])}}};")
    for i, f in enumerate(filas):
        v = f["valores"][0]
        if v is None:
            continue
        t.append(f"\\fill[{color_serie(0)}] ({_n(xc(i) - ancho / 2)},{_n(y1(0))}) rectangle ({_n(xc(i) + ancho / 2)},{_n(y1(v))});")
        if k == 1 or n <= 8:
            dentro = k > 1 and abs(y1(v) - y1(0)) > 0.6
            ancla = ("north" if v >= 0 else "south") if dentro else ("south" if v >= 0 else "north")
            t.append(f"\\node[anchor={ancla}, font=\\scriptsize, text={'white' if dentro else 'qgtinta'}, inner sep=2pt] at ({_n(xc(i))},{_n(y1(v))}) "
                     f"{{{escapar(cifra(v, d['decimales']))}}};")
    for s in range(1, k):
        y = y2 if doble else y1
        color = color_serie(s)
        tramos, actual = [], []
        for i, f in enumerate(filas):
            if f["valores"][s] is None:
                if actual:
                    tramos.append(actual)
                actual = []
            else:
                actual.append(f"({_n(xc(i))},{_n(y(f['valores'][s]))})")
        if actual:
            tramos.append(actual)
        for tr in tramos:
            if len(tr) > 1:
                t.append(f"\\draw[{color}, line width=1.4pt, line join=round] " + " -- ".join(tr) + ";")
        for i, f in enumerate(filas):
            if f["valores"][s] is not None:
                t.append(f"\\fill[white] ({_n(xc(i))},{_n(y(f['valores'][s]))}) circle[radius=2.2pt];"
                         f"\\fill[{color}] ({_n(xc(i))},{_n(y(f['valores'][s]))}) circle[radius=1.5pt];")
        ultimo = next((i for i in reversed(range(n)) if filas[i]["valores"][s] is not None), None)
        if ultimo is not None:
            t.append(f"\\node[anchor=west, font=\\footnotesize\\bfseries, text={color}, fill=white, fill opacity=0.85, text opacity=1, inner sep=1.5pt, xshift=2pt] at ({_n(xc(ultimo) + ancho / 2)},{_n(y(filas[ultimo]['valores'][s]))}) "
                     f"{{{escapar(cifra(filas[ultimo]['valores'][s], d['decimales']))}}};")
    paso = max(1, math.ceil(n / 12))
    for i, f in enumerate(filas):
        if i % paso == 0 or i == n - 1:
            t.append(f"\\node[anchor=north, font=\\footnotesize, text=qggris, inner sep=2pt] at ({_n(xc(i))},{_n(y1(m1[0]) - 0.08)}) {{{escapar(f['etiqueta'])}}};")
    t.append(f"\\draw[qggris, line width=0.6pt] (0.08,{_n(y1(0))}) -- (0.88,{_n(y1(0))});")
    t += _referencias_h(d, y1, 0.08, 0.88)
    t += _titulo_eje(d, alto, k)
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def ajuste(puntos: list[tuple[float, float]]) -> dict | None:
    """La recta de mínimos cuadrados y = a + b·x y la correlación r (pura; la misma que el Observatorio: ajuste())."""
    n = len(puntos)
    if n < 3:
        return None
    mx = sum(p[0] for p in puntos) / n
    my = sum(p[1] for p in puntos) / n
    sxx = sum((p[0] - mx) ** 2 for p in puntos)
    syy = sum((p[1] - my) ** 2 for p in puntos)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in puntos)
    if sxx == 0 or syy == 0:
        return None
    b = sxy / sxx
    return {"a": my - b * mx, "b": b, "r": sxy / math.sqrt(sxx * syy)}


def _dispersion(d: dict) -> str:
    """Dos variables por caso: un punto por fila (x, y), las escalas ajustadas a los datos (sin forzar el cero), los
    destacados en el azul de acento con su nombre (o todos, si son pocos) y, si se pide, la recta de tendencia con su r."""
    filas = [f for f in d["filas"] if None not in f["valores"][:2]]
    xs = [f["valores"][0] for f in filas] or [0.0]
    ys = [f["valores"][1] for f in filas] or [0.0]
    mx, my = escala(min(xs), max(xs)), escala(min(ys), max(ys))
    alto = 6.0
    x = lambda v: 0.1 + 0.85 * (v - mx[0]) / (mx[-1] - mx[0])  # noqa: E731
    y = lambda v: alto * (v - my[0]) / (my[-1] - my[0])  # noqa: E731
    destacados = any(f["destacado"] for f in filas)
    nombrar = len(filas) <= 15
    t = [r"\begin{tikzpicture}[x=0.86\linewidth, y=1cm, font=\small]"]
    t += _eje_y(my, y, 0.095, rejilla=(0.1, 0.95))
    for m in mx:
        t.append(f"\\draw[qgrejilla, line width=0.4pt] ({_n(x(m))},0) -- ({_n(x(m))},{_n(alto)});")
        t.append(f"\\node[anchor=north, font=\\footnotesize, text=qggris, inner sep=2pt] at ({_n(x(m))},-0.05) {{{escapar(cifra(m))}}};")
    t.append(f"\\draw[qggris, line width=0.6pt] (0.1,0) -- (0.95,0); \\draw[qggris, line width=0.6pt] (0.1,0) -- (0.1,{_n(alto)});")
    if d["tendencia"]:
        a = ajuste([(f["valores"][0], f["valores"][1]) for f in filas])
        if a:
            x0, x1 = mx[0], mx[-1]
            ya, yb = a["a"] + a["b"] * x0, a["a"] + a["b"] * x1
            # La recta, recortada al marco del gráfico.
            t.append(f"\\begin{{scope}}\\clip (0.1,0) rectangle (0.95,{_n(alto)});"
                     f"\\draw[qgref, dash pattern=on 3pt off 2pt, line width=0.9pt] ({_n(x(x0))},{_n(y(ya))}) -- ({_n(x(x1))},{_n(y(yb))});\\end{{scope}}")
            t.append(f"\\node[anchor=north east, font=\\footnotesize, text=qggris, inner sep=2pt] at (0.95,{_n(alto)}) "
                     f"{{{escapar('r = ' + cifra(round(a['r'], 2), 2))}}};")
    for f in filas:
        px, py = x(f["valores"][0]), y(f["valores"][1])
        color = "qgserie1" if (f["destacado"] or not destacados) else "qgserie2"
        t.append(f"\\fill[{color}, fill opacity=0.85] ({_n(px)},{_n(py)}) circle[radius=2.4pt];")
        if f["etiqueta"] and (f["destacado"] or (nombrar and not destacados)):
            t.append(f"\\node[anchor=west, font=\\scriptsize{chr(92) + 'bfseries' if f['destacado'] else ''}, inner sep=2pt] at ({_n(px + 0.006)},{_n(py)}) "
                     f"{{{escapar(f['etiqueta'])}}};")
    t.append(f"\\node[anchor=north, font=\\footnotesize, text=qggris] at (0.525,-0.55) {{{escapar(d['series'][0])}}};")
    t.append(f"\\node[anchor=south west, font=\\footnotesize, text=qggris, inner sep=0pt] at (0,{_n(alto + 0.2)}) {{{escapar(d['series'][1])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _pendiente(d: dict) -> str:
    """El cambio entre dos momentos: una línea por categoría del primero al segundo, la cifra a cada lado y el nombre a
    la izquierda; las destacadas en el azul de acento, las demás en gris (si no hay destacadas, las que suben en azul y
    las que bajan en gris)."""
    filas = [f for f in d["filas"] if None not in f["valores"][:2]]
    vals = [v for f in filas for v in f["valores"][:2]] or [0.0]
    m = escala(min(vals), max(vals))
    alto = 6.0
    y = lambda v: alto * (v - m[0]) / (m[-1] - m[0])  # noqa: E731
    xa, xb = 0.38, 0.68
    destacados = any(f["destacado"] for f in filas)
    t = [r"\begin{tikzpicture}[x=0.9\linewidth, y=1cm, font=\small]"]
    t.append(f"\\node[anchor=south, font=\\footnotesize\\bfseries] at ({_n(xa)},{_n(alto + 0.25)}) {{{escapar(d['series'][0])}}};")
    t.append(f"\\node[anchor=south, font=\\footnotesize\\bfseries] at ({_n(xb)},{_n(alto + 0.25)}) {{{escapar(d['series'][1])}}};")
    t.append(f"\\draw[qgrejilla, line width=0.6pt] ({_n(xa)},0) -- ({_n(xa)},{_n(alto)}); \\draw[qgrejilla, line width=0.6pt] ({_n(xb)},0) -- ({_n(xb)},{_n(alto)});")
    # Los rótulos de cada lado, separados al menos 0,34 cm (dos cifras parecidas no se montan): se ordenan por altura y
    # se empujan hacia arriba lo necesario.
    def separar(alturas: list[float]) -> list[float]:
        orden = sorted(range(len(alturas)), key=lambda i: alturas[i])
        salida = list(alturas)
        for j in range(1, len(orden)):
            previo, actual = orden[j - 1], orden[j]
            salida[actual] = max(salida[actual], salida[previo] + 0.34)
        return salida
    izq = separar([y(f["valores"][0]) for f in filas])
    der = separar([y(f["valores"][1]) for f in filas])
    for i, f in enumerate(filas):
        a, b = f["valores"][0], f["valores"][1]
        if destacados:
            color = "qgserie1" if f["destacado"] else "qgserie2"
        else:
            color = "qgserie1" if b >= a else "qggris"
        grosor = "1.6pt" if f["destacado"] else "1.1pt"
        t.append(f"\\draw[{color}, line width={grosor}] ({_n(xa)},{_n(y(a))}) -- ({_n(xb)},{_n(y(b))});")
        t.append(f"\\fill[{color}] ({_n(xa)},{_n(y(a))}) circle[radius=1.8pt]; \\fill[{color}] ({_n(xb)},{_n(y(b))}) circle[radius=1.8pt];")
        t.append(f"\\node[anchor=east, font=\\scriptsize, text={color}, inner sep=3pt] at ({_n(xa)},{_n(izq[i])}) "
                 f"{{{escapar(f['etiqueta'])} {escapar(cifra(a, d['decimales']))}}};")
        t.append(f"\\node[anchor=west, font=\\scriptsize\\bfseries, text={color}, inner sep=3pt] at ({_n(xb)},{_n(der[i])}) "
                 f"{{{escapar(cifra(b, d['decimales'], d['unidad']))}}};")
    t += _titulo_eje(d, alto + 0.5, 1)
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


def _calor(d: dict) -> str:
    """Una matriz: las categorías en filas, las series en columnas y cada celda con el tono del azul de acento según su cifra (del
    más claro al más oscuro) y la cifra escrita: el tono orienta, la cifra informa."""
    filas, k = d["filas"], len(d["series"])
    vals = [v for f in filas for v in f["valores"] if v is not None]
    lo, hi = (min(vals), max(vals)) if vals else (0.0, 1.0)
    tono = lambda v: 8 + 82 * ((v - lo) / (hi - lo) if hi > lo else 0.5)  # noqa: E731
    x0, ancho = 0.28, 0.72 / max(k, 1)
    alto = 0.62
    t = [r"\begin{tikzpicture}[x=\linewidth, y=-1cm, font=\small]"]
    for s, nombre in enumerate(d["series"]):
        t.append(f"\\node[anchor=south, align=center, text width={_n(ancho * 0.95)}\\linewidth, font=\\scriptsize\\bfseries, inner sep=2pt] "
                 f"at ({_n(x0 + ancho * (s + 0.5))},0) {{{escapar(nombre)}}};")
    for i, f in enumerate(filas):
        yc = alto * (i + 0.5)
        t.append(f"\\node[anchor=east, align=right, text width=0.26\\linewidth, font=\\footnotesize{chr(92) + 'bfseries' if f['destacado'] else ''}, inner sep=2pt] "
                 f"at ({_n(x0 - 0.005)},{_n(yc)}) {{{escapar(f['etiqueta'])}}};")
        for s, v in enumerate(f["valores"]):
            caja = f"({_n(x0 + ancho * s)},{_n(alto * i)}) rectangle ({_n(x0 + ancho * (s + 1))},{_n(alto * (i + 1))})"
            if v is None:
                t.append(f"\\fill[qgrejilla!50] {caja};\\draw[white, line width=1pt] {caja};")
                t.append(f"\\node[font=\\scriptsize, text=qggris] at ({_n(x0 + ancho * (s + 0.5))},{_n(yc)}) {{s. d.}};")
                continue
            p = tono(v)
            t.append(f"\\fill[qgserie1!{p:.0f}] {caja};\\draw[white, line width=1pt] {caja};")
            t.append(f"\\node[font=\\scriptsize, text={'white' if p > 52 else 'qgtinta'}] at ({_n(x0 + ancho * (s + 0.5))},{_n(yc)}) "
                     f"{{{escapar(cifra(v, d['decimales']))}}};")
    pie = alto * len(filas) + 0.35
    t.append(f"\\node[anchor=east, font=\\scriptsize, text=qggris, inner sep=3pt] at ({_n(x0 + 0.1)},{_n(pie)}) {{{escapar(cifra(lo, d['decimales'], d['unidad']))}}};")
    for j in range(10):
        t.append(f"\\fill[qgserie1!{8 + 82 * j / 9:.0f}] ({_n(x0 + 0.1 + 0.02 * j)},{_n(pie - 0.12)}) rectangle ++(0.02,0.24);")
    t.append(f"\\node[anchor=west, font=\\scriptsize, text=qggris, inner sep=3pt] at ({_n(x0 + 0.3)},{_n(pie)}) {{{escapar(cifra(hi, d['decimales'], d['unidad']))}}};")
    if d["eje"]:
        t.append(f"\\node[anchor=west, font=\\footnotesize, text=qggris, inner sep=0pt] at ({_n(x0 + 0.4)},{_n(pie)}) {{{escapar(d['eje'])}}};")
    t.append(r"\end{tikzpicture}")
    return "\n".join(t)


DIBUJOS = {"barras": _barras, "columnas": _columnas, "columnas_apiladas": _columnas_apiladas, "lineas": _lineas,
           "area": _area, "combinado": _combinado, "dispersion": _dispersion, "pendiente": _pendiente, "calor": _calor,
           "cronologia": _cronologia}


def dibujo(attrs: dict) -> str:
    """Solo el tikzpicture (para la vista previa y las pruebas)."""
    d = leer(attrs)
    if not d["filas"]:
        return ""
    return DIBUJOS[d["tipo"]](d)


def rotulo_elegante(clase: str, numero: str, titulo: str) -> str:
    """El rótulo de una figura o un cuadro de la hoja (2026-12-07, Edison: «el encabezado y el pie de tablas y figuras, y
    su fondo, uno elegante»): arriba, en versalitas espaciadas y en gris, «FIGURA 3»; debajo, el título en la letra de los
    datos, seminegrita y en tinta. A la izquierda, como el rótulo de Consolidados (informe_pdf.py::_rotulo)."""
    t = (_colores() + r"{\fuentegraficosemi\fontsize{7.2}{9}\selectfont\color{qggris}\addfontfeature{LetterSpace=8}"
         + clase.upper() + "~" + numero + r"\par}")
    if titulo:
        t += r"\vspace{1.5pt}{\fuentegraficosemi\fontsize{10.5}{13}\selectfont\color{qgtinta}" + titulo + r"\par}"
    return t


def pie_elegante(fuente: str, nota: str, con_linea: bool = True) -> str:
    """El pie: una línea fina y, en la letra de los datos, pequeña y en gris, «Fuente:» con su referencia y la «Nota.»."""
    t = _colores() + (r"{\noindent\color{qgrejilla}\rule{\linewidth}{0.4pt}\par}\vspace{2pt}" if con_linea else "")
    t += r"{\fuentegrafico\fontsize{7.5}{9.6}\selectfont\color{qggris}\raggedright\noindent"
    if fuente:
        t += r"{\fuentegraficosemi Fuente:} " + fuente + r"\par"
    if nota:
        t += (r"\vspace{1pt}" if fuente else "") + r"\textit{Nota.} " + nota + r"\par"
    return t + "}"


def a_latex(attrs: dict, texto_fuente=escapar, elegante: bool = False) -> str:
    """El nodo `grafico` → la figura completa: rótulo «FIGURA — N° n» y título encima (como el cuadro), el dibujo y,
    debajo, la fuente y la nota. Todo en un `minipage`: la figura no se parte entre páginas. `texto_fuente` compone la
    fuente (el serializador pasa la suya, que enlaza las direcciones web).

    `elegante` (la hoja, 2026-12-07): la figura en una tarjeta de fondo apenas gris (FAFAFB), con borde fino (E5E5EA) y
    esquinas redondeadas, el rótulo de `rotulo_elegante` arriba a la izquierda y el pie de `pie_elegante` abajo. Los
    oficios y los proyectos de ley conservan el rótulo institucional, centrado y en negro."""
    d = leer(attrs)
    cuerpo = dibujo(attrs)
    if not cuerpo:
        return ""
    if elegante:
        partes = [
            r"\par\medskip\noindent" + _colores(),
            r"\begin{tcolorbox}[colback=qgfondo, colframe=qgrejilla, boxrule=0.5pt, arc=5pt, left=11pt, right=11pt, "
            r"top=9pt, bottom=8pt, boxsep=0pt, before skip=0pt, after skip=0pt]",
            r"\refstepcounter{figuraqillqa}" + rotulo_elegante("Figura", r"\thefiguraqillqa", escapar(d["titulo"])),
            r"\medskip{\centering\fuentegrafico",
            cuerpo,
            r"\par}\smallskip",
        ]
        if d["fuente"] or d["nota"]:
            partes.append(pie_elegante(texto_fuente(d["fuente"]) if d["fuente"] else "", escapar(d["nota"]) if d["nota"] else ""))
        partes.append(r"\end{tcolorbox}\par\medskip")
        return "\n".join(partes)
    partes = [
        r"\par\medskip\noindent\begin{minipage}{\linewidth}" + _colores(),
        r"\centering\refstepcounter{figuraqillqa}{\bfseries FIGURA — N° \thefiguraqillqa}\par",
    ]
    if d["titulo"]:
        partes.append(rf"{{\itshape {escapar(d['titulo'])}}}\par")
    partes.append(r"\smallskip")
    partes.append("{\\fuentegrafico\n" + cuerpo + "\n}")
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
    if d["tipo"] in ("dispersion", "pendiente"):
        return (["Caso" if d["tipo"] == "dispersion" else "Categoría"] + d["series"],
                [[f["etiqueta"]] + [cifra(v, d["decimales"]) for v in f["valores"]] for f in d["filas"]])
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
