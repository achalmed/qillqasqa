"""Serializador: JSON de TipTap (ProseMirror) -> LaTeX del framework.

Funciona por LISTA BLANCA: solo se traduce lo que este modulo conoce;
cualquier nodo o marca desconocida detiene la serializacion. Asi es
imposible, por construccion, inyectar LaTeX desde la web.

INVARIANTE DE REDACCION (ver docs/redaccion-administrativa.md, seccion 12):
este modulo NO corrige ni altera el texto (ni ortografia, ni mayusculas, ni
puntuacion). Solo TRADUCE nodos y ESCAPA caracteres. La revision
ortografica/administrativa es un paso EDITORIAL previo sobre el modelo
(campos/cuerpo), nunca un filtro silencioso aqui: auto-normalizar contenido
romperia la integridad del texto legal y la garantia anti-inyeccion.
"""

import re
import unicodedata
from contextvars import ContextVar
from qillqasqa.latex import grafico as _grafico
from qillqasqa.latex import hoja

# Número de la nota al pie que se está componiendo (2026-10-14): lo pone cuerpo_a_latex.
_NOTA_N: ContextVar[int] = ContextVar("_NOTA_N", default=0)
# Cuántas listas hay abiertas por encima (2026-11-28): una lista ANIDADA arranca donde empieza el
# texto del elemento que la contiene (labelindent=0pt). Sin esto, enumitem le sumaba otra sangría de
# párrafo y el segundo nivel se iba muy a la derecha, o quedaba al ras del primero.
_NIVEL_LISTA: ContextVar[int] = ContextVar("_NIVEL_LISTA", default=0)
# El entorno de la lista que contiene a esta: `label*` solo tiene sentido dentro de un `enumerate`
# (antepone la etiqueta del padre); colgando de un `itemize` antepondría la viñeta.
_PADRE_LISTA: ContextVar[str] = ContextVar("_PADRE_LISTA", default="")


def sin_numero_pegado(texto: str, numero: int) -> str:
    """Quita del inicio de una nota su propio número, pegado de Word una o más veces
    («1 1 1 Debe tenerse…» en la nota 1 → «Debe tenerse…»; 2026-10-14, oficios 133, 134 y 144).
    Solo el número de ESA nota: una nota que de verdad empieza con una cifra («15 días…») queda."""
    if numero <= 0:
        return texto
    return re.sub(rf"^\s*(?:{numero}[.)]?\s+)+", "", texto or "")


def _siguiente_nota() -> int:
    n = _NOTA_N.get() + 1
    _NOTA_N.set(n)
    return n


# --- la nota que cae DENTRO de un cuadro (2026-12-03) ------------------------------------------------------------
# `\footnote` dentro de un cuadro no se puede componer, y está comprobado compilando el PL-2026-010 con el motor
# del marco: `longtable` entrega su nota a `\footins` cuando la página ya está armada y la clase de la entidad apaga
# el filete para su propia banda del pie (`marco_documental/docs/escollos-y-trampas.md`, «El sello nunca encima de
# una nota»), así que la nota se imprime ENCIMA del último renglón del texto; y si el cuadro va en página apaisada
# (`pdflscape`), `\footins` no gira y la nota sale tumbada sobre la última fila del cuadro.
#
# Tampoco debe: en APA 7 la nota de una tabla va DEBAJO de la tabla, no en el pie de la página, y marcada con una
# letra voladita. Es lo que se hace aquí: mientras se compone un cuadro, `_NOTAS_CUADRO` recoge los textos y la
# llamada se vuelve `\textsuperscript{a}`; `_tabla` las imprime bajo la línea «Fuente:».
_NOTAS_CUADRO: ContextVar[list[str] | None] = ContextVar("_NOTAS_CUADRO", default=None)


def letra_nota_cuadro(n: int) -> str:
    """El marcador de la n-ésima nota de un cuadro: 1 → «a», 26 → «z», 27 → «aa». Pura."""
    letras = ""
    while n > 0:
        n, resto = divmod(n - 1, 26)
        letras = chr(ord("a") + resto) + letras
    return letras


def _nota_de_cuadro(texto: str) -> str | None:
    """Si se está componiendo un cuadro, apunta el texto de la nota y devuelve su llamada en letra voladita;
    None fuera de un cuadro, donde la nota es una `\\footnote` corriente."""
    notas = _NOTAS_CUADRO.get()
    if notas is None:
        return None
    notas.append(" ".join(limpiar(texto or "").split()))
    return rf"\textsuperscript{{{letra_nota_cuadro(len(notas))}}}"


class NodoNoSoportado(ValueError):
    """El cuerpo contiene un elemento que el sistema aun no traduce."""


_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

# Caracteres INVISIBLES que llegan al pegar desde Word/web y que rompen o
# ensucian la compilación: controles C0/C1 (salvo \n en bloques), espacios
# raros y ancho-cero. Se sustituyen ANTES de escapar (texto pegado -> texto
# limpio -> LaTeX). Ver docs/redaccion-administrativa.md (§9, typos).
_INVISIBLES = {
    " ": " ",   # espacio no separable (nbsp de Word)
    " ": " ",   # nbsp fino
    " ": " ",   # espacio de cifra
    " ": " ",   # espacio fino
    "\t": " ",
    "​": "",    # ancho cero
    "‌": "",
    "‍": "",
    "﻿": "",    # BOM
    "­": "",    # guion suave
    "\r": "",
}


# Word escribe los símbolos de sus fuentes Symbol y Wingdings en la zona de USO PRIVADO
# (U+F000–U+F0FF): el «°» de Symbol llega como U+F0B0, la viñeta como U+F0B7… Ninguna fuente
# del marco los dibuja y desaparecían del PDF. Se traducen al carácter real; el resto de la
# zona privada se descarta.
_PRIVADOS_WORD = {
    "\uf0b0": "°", "\uf0b7": "•", "\uf0a7": "•", "\uf0a8": "•", "\uf076": "•", "\uf0d8": "•",
    "\uf0fc": "✓", "\uf0fb": "✗", "\uf0e0": "→", "\uf0ae": "→", "\uf0ac": "←", "\uf0b1": "±",
    "\uf0b4": "×", "\uf0a3": "≤", "\uf0b3": "≥", "\uf0b9": "≠", "\uf02d": "-", "\uf02a": "*",
}
# Lo que las fuentes del marco (Source Serif 4, Archivo, Inter) no tienen: se compone en modo
# matemático, que sí lo dibuja.
_SIN_GLIFO = {
    "→": r"\ensuremath{\rightarrow}", "←": r"\ensuremath{\leftarrow}", "↔": r"\ensuremath{\leftrightarrow}",
    "⇒": r"\ensuremath{\Rightarrow}", "≤": r"\ensuremath{\leq}", "≥": r"\ensuremath{\geq}",
    "≠": r"\ensuremath{\neq}", "≈": r"\ensuremath{\approx}", "✓": r"\ensuremath{\surd}",
    "✔": r"\ensuremath{\surd}", "✗": "x", "✘": "x", "\u2011": "-", "−": "-",
    # Subíndices y signos de fórmula pegados como letra (2026-11-18: «Costo anual = Σ (Nᵢ × cᵢ)» del análisis
    # costo-beneficio del asesor): la letra del documento no los trae.
    "Σ": r"\ensuremath{\Sigma}", "∑": r"\ensuremath{\sum}",
    **{c: rf"\textsubscript{{{d}}}" for c, d in zip("₀₁₂₃₄₅₆₇₈₉ᵢⱼₙₖₜ", "0123456789ijnkt")},
}


def _visible(c: str) -> bool:
    """Fuera: controles C0 (salvo salto de línea) y C1, selectores de variante, zona privada y
    emoji (ninguna fuente del marco los tiene)."""
    o = ord(c)
    if c == "\n":
        return True
    if o < 32 or 0x7F <= o <= 0x9F or 0xFE00 <= o <= 0xFE0F or 0xE000 <= o <= 0xF8FF:
        return False
    return not (0x1F000 <= o <= 0x1FAFF or 0x2600 <= o <= 0x26FF or 0x2700 <= o <= 0x27BF and c not in _SIN_GLIFO)


def limpiar(texto: str) -> str:
    """Texto pegado de Word o de la web → texto limpio: forma Unicode compuesta (NFC: la «é»
    de dos piezas pasa a una), invisibles y espacios raros, separadores de línea Unicode, los
    símbolos de las fuentes de Word y fuera lo que no se puede imprimir."""
    texto = unicodedata.normalize("NFC", texto or "")
    texto = texto.replace("\u2028", "\n").replace("\u2029", "\n")
    texto = "".join(_PRIVADOS_WORD.get(c, _INVISIBLES.get(c, c)) for c in texto)
    return "".join(c for c in texto if _visible(c))


#: Una cifra y el signo de porcentaje que la sigue, ya escapado: «0,0023 \\%».
_CIFRA_Y_PORCENTAJE = re.compile(r"(\d)[ ]+(\\%)")


def escapar(texto: str) -> str:
    """Neutraliza los caracteres especiales de LaTeX en un solo paso
    (limpiando antes los caracteres invisibles del pegado).

    El espacio entre una cifra y su signo de porcentaje se vuelve `~`: `limpiar` convierte todo espacio duro en
    uno normal (si no, el nbsp que Word pega por todas partes estropearía la justificación), de modo que este es
    el único sitio donde se puede impedir que «0,0023 %» se parta en dos renglones (2026-12-03, PL-2026-010,
    página 27)."""
    escapado = "".join(_ESCAPES.get(c) or _SIN_GLIFO.get(c, c) for c in limpiar(texto))
    return _CIFRA_Y_PORCENTAJE.sub(r"\1~\2", escapado)


def escapar_linea(texto: str) -> str:
    """`escapar` para un campo de UNA línea (asunto, referencia): los saltos y las líneas en
    blanco pegadas de Word se vuelven un espacio. Una línea en blanco dentro de \\asunto{…}
    es un \\par que corta el argumento y el asunto no sale."""
    return escapar(" ".join(limpiar(texto).split()))


# URL confiable = esquema http(s)/mailto + SOLO caracteres RFC 3986. El
# conjunto excluye \ { } ^ ` espacio y controles, de modo que una URL
# valida NO puede cerrar un grupo LaTeX ni iniciar un comando: la
# inyeccion queda cerrada antes de cualquier escape.
_URL_VALIDA = re.compile(
    r"^(?:https?://|mailto:)[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+$"
)

# En el objetivo de \href, % y # se leen (comentario / parametro) ANTES
# de que hyperref recatcodee; & y $ tambien son especiales. Se
# neutralizan produciendo el caracter literal en el enlace (verificado
# compilando). ~ y _ hyperref los acepta crudos.
_ESCAPES_HREF = {"%": r"\%", "#": r"\#", "&": r"\&", "$": r"\$"}


def _validar_url(url: str) -> str:
    if not _URL_VALIDA.match(url):
        raise NodoNoSoportado(
            "El enlace no es una dirección web válida o contiene "
            "caracteres no permitidos. Use una dirección http(s) o de correo."
        )
    return url


def _escapar_url_href(url: str) -> str:
    return "".join(_ESCAPES_HREF.get(c, c) for c in url)


# URL dentro del TEXTO de una nota al pie (2026-10-01: se salían del margen).
# Las notas guardan texto plano; aquí cada URL se compone partible (xurl,
# cargado por el marco). \url sirve dentro del argumento de \footnote salvo con
# % o # (url.sty): esas se escriben como texto con cortes permitidos.
_URL_EN_TEXTO = re.compile(r"(?:https?://|www\.)[^\s<>\"“”«»]+[^\s<>\"“”«».,;:)\]]")


def _texto_con_urls(texto: str) -> str:
    salida: list[str] = []
    pos = 0
    for m in _URL_EN_TEXTO.finditer(texto):
        salida.append(escapar(texto[pos:m.start()]))
        url = m.group(0)
        if _URL_VALIDA.match(url) and "%" not in url and "#" not in url:
            salida.append(rf"\url{{{url}}}")
        else:
            salida.append(re.sub(r"([/.\-_?=&])", r"\1\\allowbreak{}", escapar(url)))
        pos = m.end()
    salida.append(escapar(texto[pos:]))
    return "".join(salida)


# El TABULADOR dentro de una celda de la hoja (2026-12-10, el calendario de la matriz: «estos datos están algo
# desordenados, ¿podríamos ordenarlos, que se vean alineados verticalmente?»): lo que sigue al tabulador va al borde
# derecho de la celda, como la tabulación derecha de Word. Así el nombre queda a la izquierda y su número de oficio,
# en columna a la derecha; si no caben en el renglón, el número baja entero y sigue al borde. Fuera de una celda de la
# hoja el tabulador es un espacio, como siempre.
_TAB_AL_BORDE: ContextVar[bool] = ContextVar("tab_al_borde", default=False)
_AL_BORDE = r"\unskip\nobreak\hfill\penalty50\hskip0.6em\null\nobreak\hfill{}"


def _cita_enviada(nodo: dict) -> bool:
    """La cita enlazada a un documento que ya salió (el atributo `enviado` lo pone servicios/hojas_citas.py al abrir la
    hoja; aquí solo se lee)."""
    attrs = nodo.get("attrs") or {}
    return attrs.get("tipo") == "documento" and bool(str(attrs.get("enviado") or "").strip())


# El visto se DIBUJA (pict2e), no se escribe: la letra de la hoja apaisada (Inter) no trae «✓». Toma el color y el
# tamaño del texto que acompaña. El verde es el funcional del marco (`exito`, colores.tex), nunca uno de marca.
_CITA_ENVIADA = (
    r"\newcommand{\citaenviada}[1]{\textcolor[HTML]{2E7D32}{#1\kern0.16em"
    r"{\setlength{\unitlength}{1em}\begin{picture}(0.62,0.6)\linethickness{0.085em}\roundcap\roundjoin"
    r"\polyline(0.04,0.29)(0.23,0.07)(0.6,0.6)\end{picture}}}}"
)


def _texto(nodo: dict) -> str:
    crudo = nodo.get("text", "")
    if "\t" in crudo and _TAB_AL_BORDE.get():
        latex = _AL_BORDE.join(escapar(trozo) for trozo in crudo.split("\t"))
    else:
        latex = escapar(crudo)
    for marca in nodo.get("marks", []):
        tipo = marca.get("type")
        if tipo == "bold":
            latex = rf"\textbf{{{latex}}}"
        elif tipo == "italic":
            latex = rf"\textit{{{latex}}}"
        elif tipo in ("underline", "insercion"):
            # Subrayado con \underLine de lua-ul (2026-11-16): \underline es una caja que no parte
            # renglones y un título subrayado se salía por el margen derecho (OF-0219); \uline de ulem
            # tampoco parte cuando envuelve \textbf o \textit. lua-ul subraya los nodos ya
            # compuestos, así que parte y justifica con cualquier anidación. Una sugerencia de
            # inserción (control de cambios, 2026-10-19) sale subrayada igual hasta que se acepte.
            latex = rf"\underLine{{{latex}}}"
        elif tipo in ("strike", "supresion"):
            # Tachado (2026-10-05, lo que se suprime en el cuadro comparativo; y la supresión
            # sugerida), con \strikeThrough de lua-ul por la misma razón.
            latex = rf"\strikeThrough{{{latex}}}"
        elif tipo == "superscript":
            latex = rf"\textsuperscript{{{latex}}}"
        elif tipo == "subscript":
            latex = rf"\textsubscript{{{latex}}}"
        elif tipo == "colorTexto":
            # Color de texto (2026-10-19): solo un hex de 6 dígitos de la paleta del editor; otra
            # cosa se ignora (xcolor va en el núcleo del marco, colores.tex).
            color = str(marca.get("attrs", {}).get("color", "")).strip().lstrip("#")
            if re.fullmatch(r"[0-9A-Fa-f]{6}", color):
                latex = rf"\textcolor[HTML]{{{color.upper()}}}{{{latex}}}"
        elif tipo == "link":
            href = str(marca.get("attrs", {}).get("href", "")).strip()
            if not _URL_VALIDA.match(href):
                # Un enlace que no es web ni correo (el ancla «#_ftn1» de una nota pegada de Word,
                # una ruta local, «javascript:…») ya no aborta la compilación entera (2026-10-12:
                # borradores sin vista previa y «el documento no existe»): se conserva el TEXTO sin
                # enlace, como con las marcas desconocidas. La lista blanca sigue intacta.
                continue
            url = _validar_url(href)
            if escapar(url) == latex or not latex.strip():
                # URL sola: \url la tipografia verbatim (hyperref catcodea
                # % # & _ ~); la validacion ya descarto \ { } -> es segura.
                latex = rf"\url{{{url}}}"
            else:
                latex = rf"\href{{{_escapar_url_href(url)}}}{{{latex}}}"
        else:
            # Marca desconocida (color, resaltado, estilos que Word pega):
            # se IGNORA el formato y se conserva el texto. La lista blanca
            # sigue intacta: solo se emite LaTeX conocido y texto escapado;
            # antes esto abortaba la compilacion entera (pedido de Edison
            # 2026-08-14: pegar de Word no debe tumbar la vista previa).
            continue
    return latex


def _hijos(nodo: dict) -> list[dict]:
    return nodo.get("content", []) or []


def _parrafo(nodo: dict) -> str:
    partes: list[str] = []
    for hijo in _hijos(nodo):
        tipo = hijo.get("type")
        if tipo == "text":
            partes.append(_texto(hijo))
        elif tipo == "hardBreak":
            # Al inicio del párrafo no hay renglón que terminar: LaTeX aborta
            # con «There's no line here to end» (vista previa del 2026-10-05).
            if not "".join(partes).strip():
                continue
            # «{}» corta la búsqueda de \\[espacio]: un renglón que empieza
            # con «[» («[Pegue aquí…]», «[sic]») no se lee como argumento.
            partes.append("\\\\{}\n")
        elif tipo == "footnote":
            # Nota al pie: texto en el atributo, escapado (no admite
            # formato interno — LaTeX pone número, tamaño y filete).
            # Las URL de la nota se componen partibles (no rebasan el margen).
            crudo = str(hijo.get("attrs", {}).get("texto", ""))
            # Dentro de un cuadro va como nota del cuadro, no al pie de la página (ver `_NOTAS_CUADRO`). Ahí no se
            # le quita número pegado de Word: el que traería es el de la página, que aquí ya no se conoce.
            marca = _nota_de_cuadro(crudo)
            if marca:
                partes.append(marca)
            else:
                nota = _texto_con_urls(sin_numero_pegado(crudo, _siguiente_nota()))
                partes.append(f"\\footnote{{{nota}}}")
        elif tipo == "referencia":
            # Cita insertada desde el autocompletado (2026-10-06): en el PDF es
            # SOLO su texto, escapado, como si se hubiera escrito a mano. Una obra
            # (de Zotero, que formatea su referencia; antes, un libro de Calibre)
            # lleva además su referencia como nota al pie (atributo `nota`), igual
            # que una nota escrita por el autor.
            # Lleva las marcas que tenga (negrita, color), como cualquier texto (2026-12-11: las citas a documentos
            # de un calendario de Hojas van en tenue).
            attrs = hijo.get("attrs", {}) or {}
            marcas = hijo.get("marks") or []
            if _cita_enviada(hijo):
                # La cita a un documento que YA SE ENVIÓ (2026-12-13, la matriz de Hojas: «los oficios enviados, que
                # se marquen con verde o un check»): en verde y con su visto. El color que traía (el tenue del
                # calendario) se le quita: por dentro le ganaría al verde.
                sin_color = [m for m in marcas if m.get("type") != "colorTexto"]
                partes.append(rf"\citaenviada{{{_texto({'text': str(attrs.get('texto', '')), 'marks': sin_color})}}}")
            else:
                partes.append(_texto({"text": str(attrs.get("texto", "")), "marks": marcas}))
            nota = str(attrs.get("nota", "") or "").strip()
            if nota:
                marca = _nota_de_cuadro(nota)
                partes.append(marca or f"\\footnote{{{_texto_con_urls(sin_numero_pegado(nota, _siguiente_nota()))}}}")
        else:
            # Nodo en línea desconocido (imagen pegada, emoji-objeto, etc.):
            # se rescata su texto interno si lo tiene; si no, se OMITE en
            # vez de abortar la compilación (tolerancia al pegado de Word).
            partes.append(_solo_texto(hijo))
    return "".join(partes)


def _solo_texto(nodo: dict) -> str:
    """Texto plano (escapado) de un nodo desconocido, recursivo."""
    if nodo.get("type") == "text":
        return escapar(nodo.get("text", ""))
    return "".join(_solo_texto(h) for h in _hijos(nodo))


# Numeración de una lista ordenada (atributo `type` del editor): 1. · a) · A) · i) · I).
# El CONTADOR de cada tipo de lista; el delimitador lo pone el documento (atributo `delim`).
# «ordinal» y «ordinala» numeran con palabras: PRIMERO, SEGUNDO… (core/config/listas.tex del marco).
_CONTADORES_LISTA = {
    None: r"\arabic*", "a": r"\alph*", "A": r"\Alph*", "i": r"\roman*", "I": r"\Roman*",
    # Los ordinales usan `\ordinalqillqa*`, la numeración propia que el marco registra en enumitem
    # con `\AddEnumerateCounter` (core/config/listas.tex).
    "ordinal": r"\ordinalqillqa*", "ordinala": r"\ordinalaqillqa*",
}
# Lo que va antes y después del número, por delimitador (MarcaLista.ts, mismo cuadro).
_SIGNOS_LISTA = {".": ("", "."), ")": ("", ")"), "()": ("(", ")"), ":": ("", ":"), ".-": ("", ".-"), "°": ("", "\\textdegree{}")}
# La VIÑETA elegida en la barra (MarcaLista.VINETAS). Sin elegir, manda la del nivel que fija
# core/config/listas.tex: cuadrada arriba, hueca debajo, que es la identidad de los documentos.
_VINETAS_LISTA = {
    "\u2022": r"{\textbullet}",
    "\u25e6": r"{\footnotesize$\circ$}",
    "\u25aa": r"{\small\textcolor{tinta}{\rule[0.06em]{0.55em}{0.55em}}}",
    "\u2013": r"{\textendash}",
}
# La CADENA de marcas por nivel, para la lista que no dice la suya (la del botón de la barra o la
# que nace de un Tab): 1. · a) · i) · (1) · (a). La misma de MarcaLista.ts, para que la pantalla y
# el PDF nunca se separen.
_CADENA_NIVELES = [(None, "."), ("a", ")"), ("i", ")"), (None, "()"), ("a", "()")]


def _marca_del_nivel(nivel: int) -> tuple:
    return _CADENA_NIVELES[min(max(nivel, 1), len(_CADENA_NIVELES)) - 1]


def _etiqueta_lista(attrs: dict, padre: str = "", nivel: int = 1) -> str:
    """La opción `label` (o `label*`) de una lista numerada, tal como se escribió en el editor.

    Sin `type` ni `delim` manda la cadena de niveles (1. · a) · i) · (1) · (a)), para que dos
    niveles no se vean iguales. Un documento de antes de 2026-11-28 que SÍ trae tipo conserva el
    delimitador de siempre: paréntesis en letras y romanos, que es lo que este módulo escribía."""
    por_nivel = _marca_del_nivel(nivel)
    tipo = attrs.get("type") or (por_nivel[0] if not attrs.get("delim") else None)
    contador = _CONTADORES_LISTA.get(tipo)
    if contador is None:
        return ""
    delim = attrs.get("delim") or (")" if attrs.get("type") else por_nivel[1])
    abre, cierra = _SIGNOS_LISTA.get(delim, ("", "."))
    # Numeración compuesta: `label*` antepone la etiqueta del padre («1.» + «1.» = «1.1.»), así
    # sigue bien aunque se reordene; suelta, el prefijo va escrito (solo dígitos y puntos).
    if attrs.get("conPadre") and padre == "enumerate":
        return "label*={%s%s%s}" % (abre, contador, cierra)
    prefijo = re.sub(r"[^0-9.]", "", str(attrs.get("prefijo") or ""))[:16]
    return "label={%s%s%s%s}" % (prefijo, abre, contador, cierra)


def _lista(nodo: dict, entorno: str, clase: str, tabla_tamano: str = "\\small") -> str:
    # El padre es el entorno vigente ANTES de entrar en esta lista.
    padre = _PADRE_LISTA.get()
    anidada = _NIVEL_LISTA.get() > 0
    marca_nivel = _NIVEL_LISTA.set(_NIVEL_LISTA.get() + 1)
    marca_padre = _PADRE_LISTA.set(entorno)
    try:
        return _lista_cuerpo(nodo, entorno, clase, tabla_tamano, anidada, padre, _NIVEL_LISTA.get())
    finally:
        _NIVEL_LISTA.reset(marca_nivel)
        _PADRE_LISTA.reset(marca_padre)


def _sin_etiqueta(texto: str) -> str:
    """Un renglón que empieza con «[» (los «[Inserta aquí: …]» de los formatos) lo leía `\\item` como su etiqueta: la
    viñeta desaparecía y el texto iba al margen (2026-12-07, la ayuda memoria). Unas llaves vacías cortan esa lectura."""
    return "{}" + texto if texto.startswith("[") else texto


def _lista_cuerpo(nodo: dict, entorno: str, clase: str, tabla_tamano: str, anidada: bool, padre: str, nivel: int = 1) -> str:
    filas = []
    for item in _hijos(nodo):
        if item.get("type") != "listItem":
            # Elemento suelto en la lista (pegado raro): rescatar su texto.
            texto = _solo_texto(item).strip()
            if texto:
                filas.append(f"  \\item {_sin_etiqueta(texto)}")
            continue
        contenido = " ".join(
            _bloque(sub, clase, tabla_tamano) for sub in _hijos(item)
        ).strip()
        filas.append(f"  \\item {_sin_etiqueta(contenido)}")
    if not filas:
        return ""
    cuerpo = "\n".join(filas)
    opciones: list[str] = []
    if entorno == "itemize":
        vineta = _VINETAS_LISTA.get((nodo.get("attrs") or {}).get("vineta") or "")
        if vineta:
            opciones.append(f"label={vineta}")
    if entorno == "enumerate":
        attrs = nodo.get("attrs") or {}
        etiqueta = _etiqueta_lista(attrs, padre, nivel)
        if etiqueta:
            opciones.append(etiqueta)
        try:
            inicio = int(attrs.get("start") or 1)
        except (TypeError, ValueError):
            inicio = 1
        if 1 < inicio < 1000:
            opciones.append(f"start={inicio}")
        # El ancho de la etiqueta se mide con la del ÚLTIMO elemento y no con la más ancha que la
        # numeración podría dar (2026-11-28): alineadas a la izquierda, un «I.» dejaba el hueco de
        # un «VIII.» y un «PRIMERO:» el de un «DECIMOSÉPTIMO:».
        if etiqueta and filas:
            opciones.append(f"widest*={min(len(filas) + inicio - 1, 999)}")
    if anidada:
        # Anidada: la etiqueta arranca al ras del texto de su elemento padre.
        opciones.append("labelindent=0pt")
    elif clase.startswith("celdahoja"):
        # Dentro de una celda de la hoja (2026-12-10, la matriz: «poner en modo lista» las instituciones de una celda):
        # sin aire entre elementos y, con la caja, el primer elemento a la altura del primer renglón de las celdas
        # vecinas (sin ella la lista bajaba un renglón).
        if any(o.startswith("label=") for o in opciones):
            # La viñeta que se eligió a propósito en el editor se respeta.
            opciones += ["nosep", "leftmargin=*", "labelsep=0.35em"]
        else:
            # Sin viñeta (Edison, al ver la matriz: «hay abuso de este puntito, basta con una sangría»; nada que
            # distraiga): cada elemento en su renglón y, si dobla, lo que sigue entra un poco, que es lo que deja ver
            # dónde empieza el siguiente. Bajo un renglón que la anuncia (la hora, la ley), la lista entera va sangrada.
            entra = 0.7 if clase == "celdahoja-sangrada" else 0.0
            opciones += ["label={}", "labelwidth=0pt", "labelsep=0pt", "nosep", f"leftmargin={entra + 0.6:.1f}em",
                         "itemindent=-0.6em"]
        if clase == "celdahoja-sangrada":
            # Va suelta, sin caja (ver abajo): en bandera, como el resto de la celda.
            opciones.append("before=\\raggedright")
    extra = f"[{', '.join(opciones)}]" if opciones else ""
    lista = f"\\begin{{{entorno}}}{extra}\n{cuerpo}\n\\end{{{entorno}}}"
    if clase.startswith("celdahoja") and not anidada:
        # El puntal al final del último elemento: sin él la caja mide lo que su último renglón, y una lista que
        # termina en palabras sin letras que bajen («Sierra Azul») quedaba pegada a la línea de la fila.
        # (salvo que acabe en otra lista: ahí el puntal abriría un renglón vacío).
        if not re.search(r"\\end\{[a-z*]+\}\s*$", cuerpo):
            lista = f"\\begin{{{entorno}}}{extra}\n{cuerpo}\\strut\n\\end{{{entorno}}}"
        if clase == "celdahoja-sangrada":
            # La lista que sigue a un renglón (la hora y sus convocados) va SUELTA. Medido (2026-12-10) en un cuadro con
            # las celdas centradas de arriba abajo: metida en la caja, la celda no contaba el fondo de la lista al
            # centrarse y el bloque quedaba descolgado medio alto de la lista; suelta mide y se centra bien, y con las
            # celdas al ras queda igual. La caja solo hace falta en la lista que ABRE la celda (sin ella bajaba un renglón).
            return lista
        return "\\begin{minipage}[t]{\\linewidth}\\raggedright\n" + lista + "\n\\end{minipage}"
    return lista


def _encabezado(nodo: dict, clase: str) -> str:
    """Un encabezado del editor. En informes es una \\seccion; en los
    demás tipos, un párrafo en negrita (no existe \\seccion en esas
    clases)."""
    texto = "".join(
        _texto(h) for h in _hijos(nodo) if h.get("type") == "text"
    )
    if clase == "informe":
        return f"\\seccion{{{texto}}}"
    if clase == "acta":
        # En el acta los encabezados son ESTACIONES (control de
        # asistencia, orden del día, aprobación del acta, ...).
        return f"\\estacion{{{texto}}}"
    if clase == "mocion":
        # En la moción, los subtítulos de los considerandos («I. Marco normativo»), sin sangría (2026-10-26).
        return f"\\rotulomocion{{{texto}}}"
    if clase == "hoja":
        # En la hoja, el nivel decide (hoja.cls: \hojaencabezado; 2026-12-07, la ayuda memoria): el 2, el de la barra, en
        # negrita como siempre; el 1, el 3, el 4 y el 5, el título, el subtítulo, el antetítulo y la fecha.
        try:
            nivel = min(6, max(1, int((nodo.get("attrs") or {}).get("level") or 2)))
        except (TypeError, ValueError):
            nivel = 2
        return f"\\hojaencabezado{{{nivel}}}{{{texto}}}"
    return f"\\textbf{{{texto}}}"


def _balanceado(t: str) -> bool:
    """¿Las llaves de `t` cierran todas en orden? (para quitar un \\textbf{…} que envuelve TODA la celda)."""
    nivel = 0
    for i, ch in enumerate(t):
        if ch == "{" and (i == 0 or t[i - 1] != "\\"):
            nivel += 1
        elif ch == "}" and (i == 0 or t[i - 1] != "\\"):
            nivel -= 1
            if nivel < 0:
                return False
    return nivel == 0


_ALINEACIONES = {"left", "center", "right"}  # lista blanca del attr align


def _celda(celda: dict, clase: str = "") -> tuple[str, int, str, int]:
    """Contenido de una celda (párrafos unidos), su colspan, su alineación
    ('left'|'center'|'right', del menú contextual del editor) y su rowspan."""
    # Una celda admite lo mismo que el cuerpo (2026-10-01): varios párrafos
    # (separados con \\par), listas, negritas, enlaces y notas. Antes solo se
    # tomaban los párrafos y una lista dentro de una celda se perdía.
    # El salto de línea (Mayús+Intro) dentro de una celda es \\newline: el «\\\\» que escribe `_parrafo` ahí cierra la
    # FILA del cuadro, y lo que seguía caía en una fila nueva (2026-12-10, la rejilla del calendario: la hora y, en el
    # renglón siguiente, la institución).
    # En la hoja, una lista dentro de una celda va compacta (`_lista_cuerpo`: «celdahoja»); en las demás clases, como siempre.
    hijos = [h for h in _hijos(celda)]
    marca_tab = _TAB_AL_BORDE.set(clase == "hoja")
    try:
        partes = [
            _parrafo(h).replace("\\\\{}\n", "\\newline{}\n") if h.get("type") == "paragraph"
            # La lista que abre la celda va al ras; la que sigue a un renglón (la hora y, debajo, los convocados), sangrada.
            else _bloque(h, ("celdahoja-sangrada" if k else "celdahoja") if clase == "hoja" else "celda")
            for k, h in enumerate(hijos)
        ]
    finally:
        _TAB_AL_BORDE.reset(marca_tab)
    if clase == "hoja":
        # En la hoja, entre párrafo y párrafo de una celda va un poco de aire, como se ve al escribirla: dentro de una
        # celda LaTeX pone \\parskip a cero y dos actividades del mismo día salían pegadas. Una lista va pegada al
        # renglón que la anuncia (la hora y, debajo, las instituciones).
        trozos: list[str] = []
        for h, parte in zip(hijos, partes):
            if not parte.strip():
                continue
            if trozos:
                trozos.append("\\par " if h.get("type") in ("bulletList", "orderedList") else "\\par\\vspace{0.4\\baselineskip}")
            trozos.append(parte)
        texto = "".join(trozos).strip()
        if len(trozos) == 1 and texto.endswith("\\end{minipage}"):
            # La celda que es SOLO una lista cierra su párrafo aquí. Medido (2026-12-10): con las celdas centradas de
            # arriba abajo (columnas m{}), sin este \par la caja de la lista colgaba del centro de la fila en vez de
            # centrarse; con las celdas al ras (p{}) no cambia nada. Si la lista sigue a un renglón (la hora y sus
            # convocados) NO se pone: ahí el \par le quitaba a la celda casi un renglón de alto y el último se montaba
            # sobre la línea de la fila.
            texto += "\\par"
    else:
        texto = "\\par ".join(p for p in partes if p.strip()).strip()
    attrs = celda.get("attrs", {}) or {}
    colspan = max(1, int(attrs.get("colspan") or 1))
    rowspan = max(1, int(attrs.get("rowspan") or 1))
    align = attrs.get("align") or "left"
    if align not in _ALINEACIONES:
        align = "left"
    return texto, colspan, align, rowspan


def _largo_palabra(w: str) -> float:
    """El largo de una palabra en «letras»: las cifras y sus signos son más angostos que una letra."""
    return sum(0.85 if ch in "0123456789.,/-" else 1.0 for ch in w)


def _texto_llano(nodo: dict) -> str:
    """El texto plano de un nodo SIN escapar: los glifos que de verdad se imprimen. `_solo_texto` devuelve el texto ya
    escapado, donde «matricula_total» mide 16 letras («matricula\\_total») y no 15; para medir el ancho de una columna
    hay que contar glifos (2026-12-02, para que el editor pueda medir lo mismo que el PDF: orientacionTabla.ts)."""
    if nodo.get("type") == "text":
        return str(nodo.get("text", ""))
    return "".join(_texto_llano(h) for h in _hijos(nodo))


def _medidas(filas: list[dict], ncols: int, enteras: frozenset[int] = frozenset()) -> tuple[list[list[int]], list[float]]:
    """Lo que mide el contenido de cada columna: los largos de sus celdas y el de su palabra más larga (en «letras»).
    Lo usan el reparto del ancho y la decisión de la orientación, que así miden lo mismo."""
    largos: list[list[int]] = [[] for _ in range(ncols)]
    palabra: list[float] = [0.0] * ncols
    for f in filas:
        j = 0
        for c in _hijos(f):
            span = int((c.get("attrs") or {}).get("colspan") or 1)
            if span == 1 and j < ncols:
                texto = _texto_llano(c)
                largos[j].append(len(texto))
                # Las columnas de cifras de una hoja (2026-11-12): su texto no se parte («S/ 1,250,000.00» va entero).
                trozos = [texto.strip()] if j in enteras else texto.split()
                palabra[j] = max([palabra[j], *(_largo_palabra(w) for w in trozos)])
            j += span
    return largos, palabra


def _pisos(palabra: list[float], holgura_de_pagina: float = 1.0) -> list[float]:
    """El ancho MÍNIMO de cada columna, en fracción del ancho del texto: aquel con que su palabra más larga no se parte
    (2026-11-10: «Saura-ma», «Huaman-ga», «Lambaye-que» en la columna Distrito del cuadro de un oficio con varios CUI).
    Cada letra ocupa ~1,2 % del ancho del texto en vertical (las cifras, menos) más los dos \tabcolsep que la columna
    resta. `holgura_de_pagina` es cuántas veces más ancho es el renglón que el de la página vertical: en apaisado la
    misma palabra ocupa una fracción menor, así que su piso baja (ver _ANCHO_APAISADO)."""
    return [min(0.3, (w * 0.012 + 0.035) / holgura_de_pagina) for w in palabra]


# El renglón de una página apaisada es 1,4 veces el de una vertical: A4 con los márgenes del marco (core/config/margenes.tex
# y classes/proyecto-de-ley.cls) da 15,9 cm de texto en vertical y 22,6 cm en horizontal, porque `lscape` intercambia
# \textwidth y \textheight. Es una referencia para medir los pisos, no un ancho que se escriba en el .tex.
_ANCHO_APAISADO = 1.4


def _pide_apaisado(filas: list[dict], ncols: int, enteras: frozenset[int] = frozenset()) -> bool:
    """¿El cuadro necesita una página horizontal? Sí cuando lo que su contenido pide como MÍNIMO no cabe en el ancho del
    texto en vertical: la suma de los pisos de sus columnas pasa de 1 (2026-12-02, el cuadro de costos y beneficios del
    PL-2026-010, de nueve columnas: pedía 1,6 veces el ancho de la página). Mide las dos cosas a la vez, el número de
    columnas y el ancho que pide su texto, porque el piso de cada columna sale de su palabra más larga. Con tres
    columnas o menos nunca se cumple (el piso está topado en 0,3), así que un cuadro angosto no se gira por una URL."""
    if ncols < 2:
        return False
    return sum(_pisos(_medidas(filas, ncols, enteras)[1])) > 1


def _anchos_proporcionales(
    filas: list[dict], ncols: int, enteras: frozenset[int] = frozenset(), apaisado: bool = False
) -> list[float]:
    """Fracción del ancho para cada columna según su CONTENIDO real (2026-10-01:
    en «Efecto de la vigencia» la columna «Resultado» necesitaba más que «Norma»).
    Peso = largo medio del texto de la columna, sin bajar de la palabra más
    larga (que no debe partirse) ni de un mínimo; luego se reparte el 100 %."""
    largos, palabra = _medidas(filas, ncols, enteras)
    pesos = []
    for j in range(ncols):
        medio = sum(largos[j]) / len(largos[j]) if largos[j] else 10
        # Raíz cuadrada: una columna con el triple de texto no necesita el
        # triple de ancho (gana alto); así las cortas no se aplastan.
        pesos.append(max(medio, palabra[j] * 1.6, 8) ** 0.5)
    total = sum(pesos)
    fr = [p / total for p in pesos]
    # Ninguna columna por debajo de la mitad del reparto igual.
    minimo = 0.5 / ncols
    fr = [max(x, minimo) for x in fr]
    s = sum(fr)
    fr = [x / s for x in fr]
    # Ni tan angosta que parta su palabra más larga: el piso de _pisos(). Lo que falta se quita, en proporción, a las
    # columnas que tienen holgura (la del texto largo) y NUNCA por debajo de su propio piso: con nueve columnas el exceso
    # se lo comía entero la única columna con holgura y salía NEGATIVA (2026-12-02, el cuadro de costos y beneficios del
    # PL-2026-010: p{-0.179\linewidth} componía «Sustento» a una palabra por línea, con filas más altas que la página, y
    # longtable sacaba una fila por página; el mismo descuento dejaba «Objetivo» en 0,128 en el cuadro de objetivos e
    # indicadores, por debajo de su piso, partido en una palabra por línea).
    piso = _pisos(palabra, _ANCHO_APAISADO if apaisado else 1.0)
    # Si ni los pisos caben, se bajan todos en proporción (el cuadro no entra en este ancho: _pide_apaisado ya lo gira,
    # salvo que se haya pedido vertical a mano). Así el reparto siempre suma 1 y ninguna columna queda en cero.
    if sum(piso) > 1:
        piso = [m / sum(piso) for m in piso]
    fr = [max(x, m) for x, m in zip(fr, piso)]
    for _ in range(ncols):
        exceso = sum(fr) - 1
        holgura = [x - m for x, m in zip(fr, piso)]
        if exceso <= 1e-9 or sum(holgura) <= 1e-9:
            break
        # min(exceso, holgura): quitar más de la holgura que hay dejaría columnas en su piso y la suma por debajo de 1;
        # el bucle vuelve a repartir lo que quede entre las que aún tienen holgura.
        quita = min(exceso, sum(holgura))
        fr = [max(m, x - quita * h / sum(holgura)) for x, h, m in zip(fr, holgura, piso)]
    s = sum(fr)
    return [x / s for x in fr]


# Los fondos de celda del editor (lista blanca) y su color tenue en el PDF.
_FONDOS = {"gris": "black!10", "amarillo": "yellow!25", "verde": "green!15", "rojo": "red!15", "azul": "blue!12"}

# Clases cuyas tablas reparten el ancho según el contenido y alinean el
# texto a la izquierda (justificar en columnas estrechas abría huecos).
_TABLA_PROPORCIONAL = {"proyecto-de-ley"}


# Una fila más alta que esto (en caracteres de su celda más larga) se parte por párrafos (2026-11-13).
_FILA_ALTA = 900


def _partir_filas_altas(filas: list[dict]) -> tuple[list[dict], set[int]]:
    """LaTeX no parte una fila de longtable entre páginas: una fila de una página entera (la propuesta de articulado de
    un oficio, 2026-11-13) saltaba a la página siguiente y dejaba la anterior en blanco bajo el rótulo. La fila cuya celda
    más larga pasa de `_FILA_ALTA` caracteres y tiene varios párrafos se vuelve una fila por párrafo de esa celda: la
    primera con las demás celdas, las siguientes con ellas vacías y sin línea entre medio (el índice va en el conjunto).
    Las filas con celdas combinadas o de la hoja (subtotal, total) no se tocan."""
    salida: list[dict] = []
    continuas: set[int] = set()
    for f in filas:
        celdas = _hijos(f)
        larga = max(range(len(celdas)), key=lambda k: len(_solo_texto(celdas[k])), default=None)
        partes = _hijos(celdas[larga]) if larga is not None else []
        if (
            larga is None
            or hoja.tipo_de_fila(f)
            or any(int((c.get("attrs") or {}).get("colspan") or 1) > 1 for c in celdas)
            or len(partes) < 2
            or len(_solo_texto(celdas[larga])) <= _FILA_ALTA
        ):
            salida.append(f)
            continue
        # Tramos de párrafos: el primero, al menos el doble de lo que ocupan las demás celdas (son más angostas y van
        # centradas a su lado: con un tramo corto quedaba un hueco debajo); los demás, de unos 500 caracteres.
        otras = max((len(_solo_texto(c)) for j, c in enumerate(celdas) if j != larga), default=0)
        tramos: list[list[dict]] = [[]]
        for parte in partes:
            minimo = 2 * otras if len(tramos) == 1 else 500
            if tramos[-1] and sum(len(_solo_texto(x)) for x in tramos[-1]) >= minimo:
                tramos.append([])
            tramos[-1].append(parte)
        for k, tramo in enumerate(tramos):
            nuevas = [
                {**c, "content": tramo} if j == larga else (c if k == 0 else {**c, "content": [{"type": "paragraph"}]})
                for j, c in enumerate(celdas)
            ]
            if k:
                continuas.add(len(salida))
            salida.append({**f, "content": nuevas})
    return salida, continuas


def _tabla(nodo: dict, tamano: str = "\\small", proporcional: bool = False, centrado: bool = False, clase: str = "") -> str:
    """Tabla del editor (pegada de Word/Excel) -> longtable del
    framework (booktabs). SIEMPRE a todo el ancho del texto (columnas
    p{} que reparten \\linewidth de extremo a extremo) y parte entre
    páginas. `tamano` = comando de tamaño de letra de la tabla
    (fmt_tabla_tamano del panel Formato). `centrado`: cada celda centrada de
    arriba abajo (columnas m{} del paquete array; 2026-11-10, Edison: «los
    encabezados y el contenido deben estar centrados de arriba y abajo» en el
    cuadro de un oficio con varios CUI)."""
    # Hoja de cálculo (2026-11-12, qillqasqa/latex/hoja.py): número de orden, subtotales, totales y formatos, recalculados
    # aquí con las mismas reglas del editor. Una tabla sin nada de eso sale exactamente como antes.
    con_hoja = hoja.es_hoja(nodo)
    nodo = hoja.completar_tabla(nodo)
    filas = [f for f in _hijos(nodo) if f.get("type") == "tableRow"]
    if not filas:
        return ""

    def ancho(f: dict) -> int:
        return sum(
            int(c.get("attrs", {}).get("colspan") or 1) for c in _hijos(f)
        )

    ncols = max((ancho(f) for f in filas), default=1) or 1
    primera = _hijos(filas[0])
    es_encabezado = bool(primera) and all(
        c.get("type") == "tableHeader" for c in primera
    )

    # Ancho de columna: uniforme, o según el contenido (la tabla SIEMPRE va de
    # extremo a extremo: las fracciones suman 1).
    ancho_col = rf"\dimexpr\linewidth/{ncols} - 2\tabcolsep\relax"
    attrs_tabla = nodo.get("attrs") or {}
    numerar = bool(attrs_tabla.get("numerar"))
    # Las cifras, a la derecha (como en una hoja de cálculo); el número de orden, al centro. Solo en las tablas que
    # usan la hoja: las de siempre no cambian.
    derecha: set[int] = set()
    if con_hoja:
        formatos = hoja.formato_de_columnas(nodo)
        derecha = {j for j, sumar in enumerate(hoja.sumables(nodo)) if sumar}
        derecha |= {j for j, f in enumerate(formatos) if f in ("numero", "moneda", "porcentaje")}
        derecha.discard(0 if numerar else -1)
    # La ORIENTACIÓN de la página del cuadro (2026-12-02, Edison: «debo tener en el editor opción de poder cambiar a
    # horizontal o vertical una tabla, y debe ser automático también dependiendo de la información que contenga»): tres
    # estados en el propio nodo de la tabla, `orientacion` = '' (automático), 'horizontal' o 'vertical'. En automático
    # decide _pide_apaisado por el ancho que pide el contenido. `horizontal` (el interruptor de antes, 2026-11-10) sigue
    # valiendo como 'horizontal' para los documentos ya guardados.
    orientacion = str(attrs_tabla.get("orientacion") or "")
    if orientacion not in ("horizontal", "vertical"):
        orientacion = "horizontal" if attrs_tabla.get("horizontal") else ""
    apaisado = orientacion == "horizontal" or (orientacion == "" and _pide_apaisado(filas, ncols, frozenset(derecha)))
    fracciones = _anchos_proporcionales(filas, ncols, frozenset(derecha), apaisado) if proporcional and ncols > 1 else None
    lineas = str(attrs_tabla.get("lineas") or "")
    # Anchos pedidos en el editor (colwidth de la primera fila) y la columna «N.°», angosta: fijos; el resto se reparte
    # lo que queda según el reparto de siempre (igual o por contenido).
    fijos = hoja.anchos_explicitos(nodo, ncols)
    if numerar and fijos[0] is None and ncols > 1:
        fijos[0] = 0.045 + 0.012 * len(str(len(filas)))
    if ncols > 1 and any(x is not None for x in fijos):
        base = fracciones or [1 / ncols] * ncols
        ocupado = sum(x for x in fijos if x is not None)
        if ocupado > 0.92:
            fijos = [x * 0.92 / ocupado if x is not None else None for x in fijos]
            ocupado = 0.92
        libres = sum(b for b, x in zip(base, fijos) if x is None)
        resto = 1 - ocupado
        fracciones = [x if x is not None else (b / libres * resto if libres else 0) for b, x in zip(base, fijos)]
        if not libres:
            fracciones = [x / ocupado for x in fracciones]
    # Alineación por celda DENTRO de la columna p{} (cada celda de tabular
    # es un grupo, así \centering/\raggedleft no se escapan): no requiere
    # el paquete array ni cambia el ancho de extremo a extremo.
    _ALINEA_CELDA = {"center": r"\centering", "right": r"\raggedleft"}

    # Celdas combinadas en vertical (rowspan, 2026-10-05): en el JSON las filas
    # siguientes OMITEN la celda tapada; LaTeX necesita una celda vacía en su
    # lugar. `tapadas` = columna -> filas que aún tapa.
    tapadas: dict[int, int] = {}

    def render(f: dict, negrita: bool = False, color_fila: str = "") -> str:
        celdas = []
        en_esta = {k for k, v in tapadas.items() if v > 0}
        j = 0

        def saltar_tapadas() -> None:
            nonlocal j
            while j in en_esta:
                celdas.append("")
                j += 1

        for c in _hijos(f):
            saltar_tapadas()
            texto, colspan, align, rowspan = _celda(c, clase)
            if j in derecha and colspan == 1:
                texto = texto.replace("S/ ", "S/~")  # el símbolo no se separa de su cifra
            if align == "left" and colspan == 1:
                if numerar and j == 0:
                    align = "center"
                elif j in derecha:
                    align = "right"
            # Una celda que empieza con «[» tras el «\\» de la fila anterior se
            # leía como \\[espacio] y abortaba la compilación (hallado con el
            # cuadro comparativo, 2026-10-01: «[Pegue aquí el texto vigente]»).
            if texto.startswith("["):
                texto = "{}" + texto
            # El fondo de la celda (2026-11-12; lista blanca: el nombre del editor -> un color tenue de xcolor).
            fondo = _FONDOS.get(str((c.get("attrs") or {}).get("fondo") or ""))
            # En el encabezado, el subtotal y el total la letra ya es seminegrita: una negrita encima (la que trae la celda)
            # la ensanchaba sin verse distinta (2026-11-12, el total del oficio de los 33 CUI salía achicado).
            if negrita and texto.startswith(r"\textbf{") and texto.endswith("}") and _balanceado(texto[8:-1]):
                texto = texto[8:-1]
            if negrita and texto and j in derecha and colspan == 1 and hoja.tipo_de_fila(f):
                # El subtotal o el total en seminegrita es más ancho que las cifras de su columna (2026-11-12, el oficio
                # de los 33 CUI: «S/ 2,682,451,522.85» se partía y salía del margen): si no cabe, se reduce lo justo.
                texto = rf"\sbox0{{\fuentedatossemi {texto}}}\ifdim\wd0>\linewidth\resizebox{{\linewidth}}{{!}}{{\usebox0}}\else\usebox0\fi"
            elif negrita and texto:
                texto = rf"{{\fuentedatossemi {texto}}}"
            if rowspan > 1:
                # \multirow{n}{=}: el ancho de la columna p{} (multirow 2.x). En «datos» la celda unida va ARRIBA, en su
                # primera fila y sin \multirow (2026-12-10, la matriz: cada antecedente frente a su respuesta): centrada
                # quedaba lejos del primer renglón, y un texto más alto que sus filas se montaba sobre la fila siguiente.
                if not datos_hoja:
                    texto = rf"\multirow{{{rowspan}}}{{=}}{{{texto}}}"
                for k in range(j, j + colspan):
                    tapadas[k] = rowspan - 1
            j += colspan
            if fondo:
                texto = rf"\cellcolor{{{fondo}}}" + texto
            if colspan > 1:
                letra = {"center": "c", "right": "r"}.get(align, "l")
                celdas.append(rf"\multicolumn{{{colspan}}}{{{letra}}}{{{texto}}}")
            elif fondo and texto.startswith(r"\cellcolor") and (align in _ALINEA_CELDA or proporcional or centrado):
                # \cellcolor va fuera del grupo de alineación (colortbl lo exige al empezar la celda).
                cuerpo = texto[len(rf"\cellcolor{{{fondo}}}"):]
                envoltura = _ALINEA_CELDA.get(align, r"\raggedright" if proporcional else "")
                celdas.append(rf"\cellcolor{{{fondo}}}{{{envoltura} {cuerpo}\par}}")
            elif align in _ALINEA_CELDA and texto:
                celdas.append(rf"{{{_ALINEA_CELDA[align]} {texto}\par}}")
            elif centrado and texto and len(_solo_texto(c)) > 40 and principal in (None, j - colspan):
                # El texto largo del cuadro por contenido (el proyecto de inversión), JUSTIFICADO (2026-11-10, Edison: «los
                # datos de proyectos de inversión deben estar justificados, no alineados a la izquierda»); lo corto
                # (distrito, provincia) sigue en bandera: justificado, «San Juan / Bautista» se estiraba.
                # Columna angosta: justificado sin huecos solo si corta palabras largas con guion.
                celdas.append(rf"{{\hyphenpenalty=0\exhyphenpenalty=0\righthyphenmin=3 {texto}\par}}")
            elif proporcional and texto:
                # En bandera (izquierda), con guiones: sin los huecos que deja
                # justificar una columna estrecha.
                celdas.append(rf"{{\raggedright\hyphenpenalty=50 {texto}\par}}")
            else:
                celdas.append(texto)
        saltar_tapadas()
        for k in en_esta:
            tapadas[k] -= 1
        return color_fila + " & ".join(celdas) + r" \\"

    estilo = str(attrs_tabla.get("estilo") or "")
    # La columna PRINCIPAL (la más ancha: el proyecto de inversión): solo ahí se justifica el texto largo (2026-11-10, Edison:
    # «los datos de proyectos de inversión deben estar justificados»); en las angostas (distrito, entidad), justificar
    # abría huecos y partía palabras: van en bandera (2026-11-12, el oficio de los 33 CUI).
    # Solo si la tabla tiene sus anchos pedidos (todas sus columnas): sin ellos, como siempre (un documento que nadie tocó no
    # cambia de largo).
    principal = max(range(ncols), key=lambda k: fracciones[k]) if fracciones and all(x is not None for x in fijos) else None
    tipo = "m" if centrado or attrs_tabla.get("vertical") == "centro" else "p"
    # «cuadricula» (2026-11-12): todas las líneas, verticales incluidas; cada raya vertical resta su grosor.
    cuadricula = lineas == "cuadricula"
    resta = r" - \arrayrulewidth" if cuadricula else ""
    col = rf"{tipo}{{\dimexpr\linewidth/{ncols} - 2\tabcolsep{resta}\relax}}" if cuadricula else rf"{tipo}{{{ancho_col}}}"
    if fracciones:
        cols = [rf"{tipo}{{\dimexpr {x:.3f}\linewidth - 2\tabcolsep{resta}\relax}}" for x in fracciones]
    else:
        cols = [col] * ncols
    # Las columnas no llevan \tabcolsep en los bordes (@{}): se reparte. La cuadrícula sí (la raya necesita su aire).
    spec = ("|" + "|".join(cols) + "|") if cuadricula else ("@{} " + " ".join(cols) + " @{}")
    arriba, medio, abajo = (r"\hline", r"\hline", r"\hline") if cuadricula else (r"\toprule", r"\midrule", r"\bottomrule")
    fina = r"\arrayrulecolor{black!25}\specialrule{0.3pt}{2pt}{2pt}\arrayrulecolor{black}"
    # «datos», el de la tabla de Consolidados (2026-12-07, Edison: las tablas ya tienen su diseño; informe_pdf.py::_tabla):
    # sin las rayas negras de booktabs; la cabecera sobre el gris de superficie (EFEFF1) con una línea firme debajo (D1D1D6),
    # una hairline (E5E5EA) entre filas y al final, y la letra de los datos (Inter con cifras tabulares) si la clase la trae.
    datos = estilo == "datos" and not cuadricula
    # Lo que se afinó para la matriz de la Semana (2026-12-10: cabecera más alta, celdas unidas como bloque) vale solo en
    # la hoja: un oficio o un informe con su cuadro de datos ya compuesto no cambia de alto ni de forma.
    datos_hoja = datos and clase == "hoja"
    previo = ""
    if datos:
        from qillqasqa.latex.grafico import FUENTE
        previo = (r"\providecolor{qgcabecera}{HTML}{EFEFF1}\providecolor{qgborde}{HTML}{D1D1D6}"
                  r"\providecolor{qgrejilla}{HTML}{E5E5EA}" + FUENTE + r"\fuentegrafico")
        if datos_hoja:
            # \cmidrule (la línea parcial bajo las filas de una celda unida) con el mismo aire que la línea entera.
            previo += r"\setlength{\aboverulesep}{2pt}\setlength{\belowrulesep}{2pt}"
        arriba = ""
        medio = r"\arrayrulecolor{qgborde}\specialrule{0.6pt}{0pt}{2pt}\arrayrulecolor{black}"
        fina = r"\arrayrulecolor{qgrejilla}\specialrule{0.4pt}{2pt}{2pt}\arrayrulecolor{black}"
        abajo = r"\arrayrulecolor{qgrejilla}\specialrule{0.4pt}{2pt}{0pt}\arrayrulecolor{black}"
    # Desde aquí y hasta cerrar el cuadro, una nota al pie que caiga en una celda se recoge como NOTA DEL CUADRO
    # (ver `_NOTAS_CUADRO`): un `\footnote` dentro de `longtable` se imprime encima del texto.
    notas_cuadro: list[str] = []
    marca_notas = _NOTAS_CUADRO.set(notas_cuadro)
    out = [f"{{{tamano}{previo}", rf"\begin{{longtable}}{{{spec}}}", *([arriba] if arriba else [])]
    cuerpo_desde = 0
    if es_encabezado:
        # En la hoja la cabecera lleva un poco más de alto (2026-12-10, Edison: «está muy flaquito»): un puntal invisible.
        realce = (r"\rowcolor{qgcabecera}\rule[-1.1ex]{0pt}{3.5ex}" if datos_hoja else r"\rowcolor{qgcabecera}" if datos
                  else r"\rowcolor{black!8}" if estilo in ("realce", "completo") else "")
        out += [render(filas[0], negrita=True, color_fila=realce), medio, r"\endhead"]
        cuerpo_desde = 1
    def grupo_unido(i: int) -> tuple[int, str] | None:
        """Un bloque de filas con celdas unidas en vertical, en «datos», como UNA fila: lo unido va en sus columnas
        y las columnas libres (seguidas), en un cuadro interior con una fila por cada par (2026-12-10, la matriz de la
        Semana: cada antecedente frente a su respuesta, y cada institución frente a su teléfono). Así la fila mide lo
        que mida lo más alto, sea lo unido o la suma de los pares: con \\multirow, un texto unido más alto que sus filas
        se montaba sobre la fila siguiente. Devuelve cuántas filas abarca y su LaTeX; None si el bloque no es regular."""
        def n_de(c: dict, clave: str) -> int:
            return max(1, int((c.get("attrs") or {}).get(clave) or 1))

        hijos = _hijos(filas_cuerpo[i])
        n = max((n_de(c, "rowspan") for c in hijos), default=1)
        if n < 2 or i + n > len(filas_cuerpo) or len(hijos) != ncols:
            return None
        if any(n_de(c, "colspan") > 1 or n_de(c, "rowspan") not in (1, n) for c in hijos):
            return None
        libres = [k for k, c in enumerate(hijos) if n_de(c, "rowspan") == 1]
        if not libres or libres != list(range(libres[0], libres[-1] + 1)):
            return None
        resto = filas_cuerpo[i + 1:i + n]
        if any(len(_hijos(r)) != len(libres) or any(n_de(c, "colspan") > 1 or n_de(c, "rowspan") > 1 for c in _hijos(r))
               for r in resto):
            return None
        if any(hoja.tipo_de_fila(r) for r in filas_cuerpo[i:i + n]):
            return None

        def suelta(c: dict) -> str:
            texto, _colspan, align, _rowspan = _celda(c, clase)
            if texto.startswith("["):
                texto = "{}" + texto
            return rf"{{{_ALINEA_CELDA[align]} {texto}\par}}" if align in _ALINEA_CELDA and texto else texto

        pares = [[suelta(hijos[k]) for k in libres]] + [[suelta(c) for c in _hijos(r)] for r in resto]
        # Con las celdas centradas de arriba abajo (columnas m{}), el cuadro interior se centra con ellas: anclado a
        # su primer renglón, lo unido a los lados se centraba sobre ese renglón y no sobre el bloque.
        interior = (r"\begin{tabular}[" + ("c" if tipo == "m" else "t") + r"]{@{}" + " ".join(cols[k] for k in libres) + r"@{}}"
                    + (r" \\ " + fina + " ").join(" & ".join(par) for par in pares) + r"\end{tabular}")
        # El cuadro interior ocupa justo el ancho de sus columnas con el aire de entre columnas; en los bordes del
        # cuadro, donde no hay \tabcolsep (@{}), tampoco aquí.
        spec_union = ("@{}" if libres[0] == 0 else "") + "l" + ("@{}" if libres[-1] == ncols - 1 else "")
        celdas = [suelta(hijos[k]) for k in range(libres[0])]
        celdas.append(rf"\multicolumn{{{len(libres)}}}{{{spec_union}}}{{{interior}}}")
        celdas += [suelta(hijos[k]) for k in range(libres[-1] + 1, ncols)]
        return n, " & ".join(celdas) + r" \\"

    continuas = set()
    filas_cuerpo = filas[cuerpo_desde:]
    if not any(int((c.get("attrs") or {}).get("rowspan") or 1) > 1 for f in filas for c in _hijos(f)):
        filas_cuerpo, continuas = _partir_filas_altas(filas_cuerpo)
    saltar = 0
    for i, f in enumerate(filas_cuerpo):
        if saltar:
            saltar -= 1
            continue
        grupo = grupo_unido(i) if datos_hoja else None
        if grupo:
            if i:
                out.append(fina)
            saltar = grupo[0] - 1
            out.append(grupo[1])
            continue
        especial = hoja.tipo_de_fila(f)
        if i in continuas:
            # La continuación de una fila alta partida (_partir_filas_altas): sin línea, el mismo renglón a la vista.
            pass
        elif i and especial == "total":
            # El total, tras una línea como la del encabezado; el subtotal, tras una fina.
            out.append(medio)
        elif i and especial == "subtotal":
            out.append(r"\hline" if cuadricula else fina)
        elif i and cuadricula:
            out.append(r"\hline")
        elif i and datos_hoja and any(v > 0 for v in tapadas.values()):
            # Bajo una celda unida en vertical que sigue abierta, la línea va solo en las columnas libres: lo unido se
            # lee como un bloque y, dentro, cada fila (un antecedente y su respuesta) queda separada de la siguiente.
            libres = [k for k in range(ncols) if tapadas.get(k, 0) <= 0]
            tramos: list[tuple[int, int]] = []
            for k in libres:
                if tramos and tramos[-1][1] == k - 1:
                    tramos[-1] = (tramos[-1][0], k)
                else:
                    tramos.append((k, k))
            out.append(r"\arrayrulecolor{qgrejilla}" + "".join(rf"\cmidrule[0.4pt]{{{a + 1}-{b + 1}}}" for a, b in tramos)
                       + r"\arrayrulecolor{black}")
        elif i and (lineas == "filas" or datos):
            out.append(fina)
        elif proporcional and i:
            # Tablas por contenido: un poco de aire entre filas (con celdas de
            # varias líneas, sin él las filas se pegaban).
            # Centradas de arriba abajo, entre fila y fila una línea gris muy fina con aire (2026-11-10, Edison: «un pequeño y
            # sutil espacio para que se diferencie que está comenzando otra celda»).
            out.append(r"\arrayrulecolor{black!20}\specialrule{0.3pt}{4pt}{4pt}\arrayrulecolor{black}" if centrado else r"\addlinespace[3pt]")
        # Filas alternas con fondo tenue (estilo «cebra» o «completo»): las de datos pares.
        cebra = r"\rowcolor{black!4}" if estilo in ("cebra", "completo") and not especial and i % 2 == 1 else ""
        out.append(render(f, negrita=bool(especial), color_fila=cebra))
    out += [abajo, r"\end{longtable}}"]
    _NOTAS_CUADRO.reset(marca_notas)
    # Cuadro con rótulo (2026-10-05): «CUADRO — N° n» y su título encima, la
    # fuente debajo; mismo estilo que la fotografía (partes-comunes.tex). El
    # contador lo declara con_paquetes() solo si hay cuadros.
    attrs = nodo.get("attrs") or {}
    titulo = escapar(" ".join(str(attrs.get("titulo") or "").split()))
    fuente = _texto_con_urls(" ".join(str(attrs.get("fuente") or "").split()))
    if titulo or fuente:
        # Y con notas, el sitio que ellas piden (2026-12-03): un cuadro corto que terminaba justo al pie de la página
        # dejaba su línea «Nota:» sola en la siguiente, con las letras de las celdas en una hoja y su explicación en
        # otra. Pidiendo el sitio desde el principio, el cuadro entero baja con su pie. Dos renglones por nota y
        # nunca más de seis: lo que pida un cuadro que de todos modos parte páginas no lo arregla nadie.
        alto_notas = min(6, 2 * len(notas_cuadro))
        rotulo = (
            rf"\par\needspace{{{7 + alto_notas}\baselineskip}}\medskip\begingroup\raggedright\refstepcounter{{cuadroqillqa}}"
            + _grafico.rotulo_elegante("Cuadro", r"\thecuadroqillqa", titulo)
            + r"\endgroup\nopagebreak\smallskip"
        ) if clase == "hoja" else (
            # Nunca el rótulo solo al pie de una página (2026-11-18, el cuadro de derechos del proyecto de salud): si no
            # caben el rótulo, el título y unas filas, el cuadro empieza en la siguiente.
            rf"\par\needspace{{{7 + alto_notas}\baselineskip}}\medskip\begingroup\centering\refstepcounter{{cuadroqillqa}}"
            # En negro (2026-11-13, Edison: el título del cuadro «en color rojo» no va en un oficio).
            r"{\bfseries CUADRO — N° \thecuadroqillqa}\par"
            + (rf"{{\itshape {titulo}}}\par" if titulo else "")
            + r"\endgroup\nopagebreak\smallskip"
        )
        if clase == "hoja":
            # Pegado al cuadro, sin otra línea: la tabla ya cierra con su línea fina, y el espacio que longtable deja
            # debajo (\LTpost) separaba la fuente de su cuadro como si fuera de otro (visto en la ayuda memoria).
            pie = (r"\nopagebreak\vspace{-\LTpost}\vspace{5pt}" + _grafico.pie_elegante(fuente, "", con_linea=False)) if fuente else ""
        else:
            pie = rf"{{\footnotesize\noindent Fuente: {fuente}\par}}" if fuente else ""
        out = [rotulo, *out, *([pie] if pie else [])]
    # Las notas del cuadro, bajo él y tras la fuente (APA 7: la nota general primero, las específicas después), cada
    # una con la letra de su llamada. Van aquí y no al pie de la página: ver `_NOTAS_CUADRO`. `\nopagebreak` las
    # pega a lo anterior: sin él, la línea se iba sola a la página siguiente y la letra de la celda quedaba sin su
    # nota (visto al compilar el PL-2026-010).
    if notas_cuadro:
        renglones = " ".join(
            rf"\textsuperscript{{{letra_nota_cuadro(i)}}}\,{_texto_con_urls(t)}" + ("" if t.endswith(".") else ".")
            for i, t in enumerate(notas_cuadro, 1)
        )
        out.append(r"\nopagebreak" + (("" if fuente else r"\vspace{-\LTpost}\vspace{5pt}") + _grafico.pie_elegante("", renglones, con_linea=False)) if clase == "hoja"
                   else rf"\nopagebreak{{\footnotesize\noindent Nota: {renglones}\par}}")
    if titulo or fuente or notas_cuadro:
        out.append(r"\medskip")
    # Un cuadro muy ancho, en una página horizontal (pdflscape: el visor la muestra girada). `landscape` deja el cuadro
    # en páginas propias (abre y cierra con \clearpage): es el precio de girar el papel, y por eso solo se gira el que
    # no cabe de otro modo.
    if apaisado:
        out = [r"\begin{landscape}", *out, r"\end{landscape}"]
    return "\n".join(out)


# Sangría por párrafo (tecla Tab del editor): nivel 0..6 en pasos de
# 0.75 cm, con tres modos. Los valores vienen ACOTADOS aquí (lista blanca:
# entero pequeño y modo conocido), así que no abren inyección.
_PASO_SANGRIA_CM = 0.75
_MODOS_SANGRIA = {"completa", "primera", "francesa", "ambos"}


def _con_sangria(nodo: dict, contenido: str) -> str:
    attrs = nodo.get("attrs") or {}
    try:
        nivel = int(attrs.get("sangria") or 0)
    except (TypeError, ValueError):
        nivel = 0
    nivel = max(0, min(6, nivel))
    modo = attrs.get("sangriaTipo") or "completa"
    if nivel == 0 or modo not in _MODOS_SANGRIA or not contenido.strip():
        return contenido
    cm = f"{nivel * _PASO_SANGRIA_CM:.2f}cm"
    if modo == "primera":
        # Sangría extra SOLO en la primera línea.
        return f"{{\\setlength{{\\parindent}}{{{cm}}}{contenido}\\par}}"
    if modo == "francesa":
        # Primera línea al margen; las siguientes, adentro (colgante).
        return f"{{\\hangindent={cm}\\hangafter=1 {contenido}\\par}}"
    if modo == "ambos":
        # Cita (2026-11-16): el bloque entra lo mismo por los dos lados, para el texto que se reproduce literal.
        # \addtolength, no \setlength: conserva el estiramiento que \raggedright o \centering ponen afuera.
        return f"{{\\addtolength{{\\leftskip}}{{{cm}}}\\addtolength{{\\rightskip}}{{{cm}}}\\noindent {contenido}\\par}}"
    # completa: todo el bloque corrido a la derecha, primera línea incluida.
    return (
        f"{{\\setlength{{\\leftskip}}{{{cm}}}\\noindent {contenido}\\par}}"
    )


# Alineación de párrafo (botones del editor; lista blanca). Justificado es el
# valor por omisión del documento: no emite nada.
_ALINEA_PARRAFO = {"left": r"\raggedright", "center": r"\centering", "right": r"\raggedleft"}


def _alineado(nodo: dict, contenido: str) -> str:
    align = (nodo.get("attrs") or {}).get("textAlign")
    if align in _ALINEA_PARRAFO and contenido.strip():
        return f"{{{_ALINEA_PARRAFO[align]} {contenido}\\par}}"
    return contenido


# Fotografía subida desde el editor (2026-10-05): el archivo vive en la carpeta
# `imagenes/` del proyecto y quien compone lo copia junto al maestro; aquí solo
# se acepta el nombre que el servidor le dio (hash + extensión), nunca una ruta.
RE_ARCHIVO_IMAGEN = re.compile(r"^[0-9a-f]{16,64}\.(?:jpg|png)$")


def fotografia(nodo: dict) -> str:
    """Nodo `fotografia` → \\fotografia{imagenes/<archivo>}{<ancho>}{<título>}{<fuente>}.
    El rótulo «FOTOGRAFÍA — N° n» lo numera la clase; la fuente va a nota al pie."""
    attrs = nodo.get("attrs") or {}
    archivo = str(attrs.get("archivo") or "")
    if not RE_ARCHIVO_IMAGEN.match(archivo):
        return ""
    try:
        ancho = min(max(float(attrs.get("ancho") or 0.8), 0.3), 1.0)
    except (TypeError, ValueError):
        ancho = 0.8
    titulo = escapar(" ".join(str(attrs.get("titulo") or "").split()))
    fuente = _texto_con_urls(" ".join(str(attrs.get("fuente") or "").split()))
    return f"\\fotografia{{imagenes/{archivo}}}{{{ancho:.2f}}}{{{titulo}}}{{{fuente}}}"


def _bloque(nodo: dict, clase: str, tabla_tamano: str = "\\small") -> str:
    tipo = nodo.get("type")
    if tipo == "fotografia":
        return fotografia(nodo)
    if tipo == "grafico":
        # Gráfico estadístico con sus datos (2026-11-18; latex/grafico.py): «FIGURA — N° n», dibujado en TikZ.
        return _grafico.a_latex(nodo.get("attrs") or {}, texto_fuente=lambda f: _texto_con_urls(f), elegante=clase == "hoja")
    if tipo == "paragraph":
        compuesto = _alineado(nodo, _con_sangria(nodo, _parrafo(nodo)))
        if not compuesto.strip() and clase == "hoja":
            # HOJA = «modo Word»: un párrafo VACÍO es una línea en blanco de
            # verdad, como la ve quien escribe. `cuerpo_a_latex` descarta los
            # bloques vacíos, así que sin esto el aire desaparecía al componer
            # el PDF y la firma quedaba pegada al texto (2026-12-07, Edison:
            # «no dejaste espacio para firmar», hoja del texto sustitutorio).
            # Solo en la hoja: en un proyecto de ley o un dictamen un párrafo
            # vacío es basura del pegado y no debe mover la caja.
            return "\\vspace*{\\baselineskip}"
        return compuesto
    if tipo == "saltoPagina":
        # Salto de página pedido en el editor (2026-10-01).
        return r"\clearpage"
    if tipo == "heading":
        return _encabezado(nodo, clase)
    if tipo == "bulletList":
        return _lista(nodo, "itemize", clase, tabla_tamano)
    if tipo == "orderedList":
        return _lista(nodo, "enumerate", clase, tabla_tamano)
    if tipo == "table":
        # `anchos: "contenido"` en la tabla (2026-11-09; el cuadro de proyectos de un oficio con varios CUI): columnas según su
        # contenido en cualquier clase. Sin el atributo, como siempre (uniformes, salvo las clases de _TABLA_PROPORCIONAL).
        por_contenido = str((nodo.get("attrs") or {}).get("anchos") or "") == "contenido"
        # El cuadro por contenido, además, centrado de arriba abajo; las tablas del proyecto de ley siguen arriba (textos
        # largos que se comparan renglón a renglón).
        return _tabla(nodo, tabla_tamano, proporcional=por_contenido or clase in _TABLA_PROPORCIONAL, centrado=por_contenido,
                      clase=clase)
    # Bloque desconocido (p. ej. imagen pegada de Word): se rescata su
    # texto interno; si no tiene, se OMITE sin abortar la compilación.
    return _solo_texto(nodo)


def cuerpo_a_latex(
    documento_json: dict, clase: str = "oficio", tabla_tamano: str = "\\small"
) -> str:
    """Convierte el documento TipTap completo a LaTeX del cuerpo. La
    CLASE decide cómo se traducen ciertos nodos (p. ej. encabezados);
    `tabla_tamano` fija la letra de las tablas (fmt_tabla_tamano)."""
    if not documento_json or documento_json.get("type") != "doc":
        return ""
    marca = _NOTA_N.set(0)
    try:
        bloques = [_bloque(n, clase, tabla_tamano) for n in _hijos(documento_json)]
    finally:
        _NOTA_N.reset(marca)
    return "\n\n".join(b for b in bloques if b.strip())


# Paquetes que una marca o una tabla del cuerpo necesita y que el marco no
# carga (2026-10-05). Se añaden al .tex generado SOLO si se usan, antes de
# \begin{document}: el marco no se toca y el resto de documentos no cambia.
_PAQUETES = (
    ("\\underLine{", "\\usepackage{lua-ul}"),
    ("\\strikeThrough{", "\\usepackage{lua-ul}"),
    ("\\multirow{", "\\usepackage{multirow}"),
    ("{cuadroqillqa}", "\\newcounter{cuadroqillqa}"),
    # Los gráficos (2026-11-18, latex/grafico.py): TikZ, su rayado (lo estimado) y el contador de figuras.
    ("\\begin{tikzpicture}", "\\usepackage{tikz}"),
    ("pattern=", "\\usetikzlibrary{patterns}"),
    ("{figuraqillqa}", "\\newcounter{figuraqillqa}"),
    # La figura de la hoja va en una tarjeta (2026-12-07; latex/grafico.py: a_latex con elegante).
    ("\\begin{tcolorbox}", "\\usepackage{tcolorbox}"),
    ("\\needspace{", "\\usepackage{needspace}"),
    # La línea gris entre filas del cuadro por contenido (colortbl; carga array).
    ("\\arrayrulecolor", "\\usepackage{colortbl}"),
    ("\\rowcolor", "\\usepackage{colortbl}"),
    ("\\cellcolor", "\\usepackage{colortbl}"),
    ("\\begin{landscape}", "\\usepackage{pdflscape}"),
    # El visto de la cita a un documento enviado (2026-12-13): el paquete que lo dibuja y su definición.
    ("\\citaenviada{", "\\usepackage{pict2e}"),
    ("\\citaenviada{", _CITA_ENVIADA),
    ("\\resizebox", "\\usepackage{graphicx}"),
    # Las columnas centradas de arriba abajo (m{}) son del paquete array.
    ("{m{", "\\usepackage{array}"),
    (" m{", "\\usepackage{array}"),
)


def con_paquetes(tex: str) -> str:
    faltan = list(dict.fromkeys(paquete for uso, paquete in _PAQUETES if uso in tex and paquete not in tex))
    if not faltan or "\\begin{document}" not in tex:
        return tex
    return tex.replace("\\begin{document}", "\n".join(faltan) + "\n\\begin{document}", 1)
