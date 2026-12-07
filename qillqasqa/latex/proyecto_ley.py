"""PROYECTO DE LEY: de las partes estructuradas del proyecto al .tex del marco.

Piloto de la plataforma (2026-10-01; Edison: «datos estructurados → partes →
plantilla LaTeX → compilación → PDF»; la fuente sigue estructurada y el PDF es
un producto). Separa CONTENIDO (las partes, TipTap JSON), DATOS (la ficha del
proyecto), PLANTILLA (la clase `proyecto-de-ley` del marco y su esquema) y
GENERACIÓN (este módulo + build.sh).

Reglas que este módulo hace cumplir, no el usuario:
  · el ORDEN de las piezas es el del esquema oficial (Reglamento y Manual de
    Técnica Legislativa): finales → transitorias → modificatorias →
    derogatorias, aunque el texto de origen las traiga en otro orden;
  · los rótulos los pone la plantilla: un título repetido al comienzo de una
    parte («II. EFECTO DE LA VIGENCIA…») se omite;
  · «Artículo N.- Epígrafe» y «PRIMERA. - Epígrafe» se vuelven \\articulo y
    \\disposicion; los demás títulos, \\apartadolegislativo (I.1, I.7.1);
  · el texto citado de otra norma (un `blockquote` del editor) va sangrado en
    `textocitado`, y sus «“Artículo…» no se confunden con los propios;
  · un párrafo que empieza por su marca de inciso («a)», «1.», «i)», «–») es
    un inciso con sangría completa (\\itemlegislativo), aunque venga como
    párrafo suelto del texto importado;
  · la exposición de motivos se numera como la numera el TEXTO: el número de
    cada sección sale de sus apartados («III.1» → III) y una parte que vive
    dentro de otra sección («I.17. Antecedentes…») se rotula como apartado.
Puro (sin base de datos): pruebas en tests/test_proyecto_ley.py.
"""

from __future__ import annotations

import importlib.util
import logging
import os
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

from qillqasqa.latex import grafico
from qillqasqa.latex.generador import fecha_en_espanol
from qillqasqa.latex.serializador import _bloque, _parrafo, con_paquetes, escapar
from qillqasqa.servicios import comparativo as cuadro

CLASE = "proyecto-de-ley"
log = logging.getLogger(__name__)

# Las partes del esquema `proyecto-de-ley` que este módulo compone con su marcador (\\componente), dentro de la
# fórmula legal y de la exposición de motivos. El ORDEN no es de aquí: lo da el esquema de escritura
# (`esquemas/proyecto-de-ley.tex`, leído con su `core/esquema.py`), el mismo que LuaLaTeX exige al compilar
# («FUERA DE ORDEN»). Esta copia, en el orden de hoy, rige solo si escritura no está (Docker, la demo).
_FORMULA_PROPIAS = ["preliminar", "sustantiva", "dcf", "dct", "dcm", "dcd"]
_EXPOSICION_PROPIAS = ["fundamentos", "antecedentes", "efecto", "costo-beneficio", "ambiental", "agenda"]


def _esquema_de_escritura():
    """El esquema `proyecto-de-ley` leído por escritura, o None. Escritura se halla como manda `core/env.py`:
    `WRITING_DIR` del entorno o, si no, la del espacio de trabajo que contiene este archivo."""
    escritura = os.environ.get("WRITING_DIR")
    if not escritura:
        d = Path(__file__).resolve()
        while d != d.parent and not (d / "core" / "env.py").is_file():
            d = d.parent
        if d == d.parent:
            return None
        try:
            env = _modulo("qillqasqa_core_env", d / "core" / "env.py")
        except Exception:  # noqa: BLE001 — un core/env.py roto deja la copia, no tumba la compilación
            log.warning("No pude cargar core/env.py; el orden del proyecto de ley es la copia", exc_info=True)
            return None
        escritura = str(env.WRITING_DIR)
    lector = Path(escritura) / "core" / "esquema.py"
    if not lector.is_file():
        return None
    try:
        return _modulo("qillqasqa_escritura_esquema", lector).leer(CLASE)
    except Exception:  # noqa: BLE001 — sin el esquema, la copia; el marco avisará al compilar si difiere
        log.warning("No pude leer el esquema %s de escritura; el orden es la copia", CLASE, exc_info=True)
        return None


def _modulo(nombre: str, ruta: Path):
    """Carga un archivo de Python de otro repo como módulo. Va a `sys.modules` antes de ejecutarse: los
    `@dataclass` de `core/esquema.py` buscan ahí su módulo al resolver las anotaciones."""
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = m
    try:
        spec.loader.exec_module(m)
    except BaseException:
        del sys.modules[nombre]
        raise
    return m


def orden_del_esquema(esquema, padre: str, propias: list[str]) -> list[str]:
    """Las `propias` en el orden en que el esquema declara los hijos de `padre` (los componentes de nivel 2 que
    lo siguen). Si al esquema le falta alguna (o no hay esquema), las `propias` tal cual: un esquema que no las
    nombra no es este, y el marco lo dirá al compilar."""
    if esquema is None:
        return list(propias)
    hijos: list[str] = []
    dentro = False
    for c in esquema.componentes:
        if str(c.nivel) == "1":
            dentro = c.clave == padre
        elif dentro:
            hijos.append(c.clave)
    orden = [c for c in hijos if c in propias]
    if sorted(orden) != sorted(propias):
        log.warning("El esquema %s no declara %s bajo «%s»; el orden es la copia",
                    CLASE, sorted(set(propias) - set(orden)), padre)
        return list(propias)
    return orden


_ESQUEMA = _esquema_de_escritura()
FORMULA = orden_del_esquema(_ESQUEMA, "formula", _FORMULA_PROPIAS)
EXPOSICION = orden_del_esquema(_ESQUEMA, "exposicion", _EXPOSICION_PROPIAS)
BLOQUE = {"dcf": "finales", "dct": "transitorias", "dcm": "modificatorias", "dcd": "derogatorias"}
SINGULAR = {"finales": "final", "transitorias": "transitoria", "modificatorias": "modificatoria", "derogatorias": "derogatoria"}

# Guion o raya tras el número («Artículo 1.-», «SEGUNDA. –»).
RE_ARTICULO = re.compile(r"^Art[ií]culo\s+(\d+[A-Za-z]*)\s*\.?\s*[-–]?\s*(.*)$")
# El título preliminar es la excepción: sus artículos se identifican con números romanos (Manual de Técnica
# Legislativa, cap. VI, p. 61: «salvo los artículos del título preliminar que se identifican con números romanos»), y
# el verificador del Taller lo exige desde el 2026-11-30 (regla `preliminar_romanos`). Mientras `RE_ARTICULO` solo leía
# cifras, «Artículo I. Principios…» caía en `_apartado` y salía sin el separador ni la forma del artículo
# (2026-12-01). Va en su propio patrón y solo se prueba en la parte `preliminar`: en el articulado el número es
# arábigo, y un romano ahí es el defecto que el verificador señala, no algo que el generador deba componer como
# artículo. El romano exige que detrás no venga otra letra, o «Artículo Importante» saldría como «Artículo I».
# Lo que sale no es `\articulo` sino `\articulopreliminar` (2026-12-02): la mención del articulado va subrayada
# (Guía vigente, §6) y la del título preliminar solo en negrita (Manual, cap. IV, p. 44), y ese cambio de marca,
# con el de serie, es lo único que separa las dos partes, porque a la sustantiva la fuente no le da rótulo. Quién
# es quién lo sabe el generador, que lee por partes; el marco no podría deducirlo del número («artículo único»
# tampoco es arábigo y va subrayado).
RE_ARTICULO_ROMANO = re.compile(r"^Art[ií]culo\s+([IVXLC]+)(?![^\W\d_])\s*\.?\s*[-–]?\s*(.*)$")
# La mención de la división que encabeza el título preliminar. El Manual (cap. IV, p. 44) la pide «al centro, con
# letras mayúsculas y en negrita»: la misma forma que «TÍTULO I», así que la compone la misma macro.
PRELIMINAR_ROTULO = "TÍTULO PRELIMINAR"
RE_DISPOSICION = re.compile(
    r"^(PRIMERA|SEGUNDA|TERCERA|CUARTA|QUINTA|SEXTA|S[EÉ]PTIMA|OCTAVA|NOVENA|D[EÉ]CIMA|UND[EÉ]CIMA|DUOD[EÉ]CIMA|DECIMO\w+|VIG[EÉ]SIMA|[ÚU]NICA)\s*\.?\s*[-–]?\s*(.*)$",
    re.IGNORECASE,
)


def _plano(nodo: dict) -> str:
    partes: list[str] = []

    def rec(n: dict) -> None:
        if n.get("type") == "text":
            partes.append(n.get("text", ""))
        for h in n.get("content", []) or []:
            rec(h)

    rec(nodo)
    return "".join(partes).strip()


def _clave_titulo(t: str) -> str:
    t = re.sub(r"^[IVX]+(\.\d+)*\.?\s*", "", t.strip())
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z ]", "", t).strip()


def _sin_titulo_repetido(nodos: list[dict], titulo: str) -> list[dict]:
    """Quita un título inicial que repite el de la parte (lo pone la plantilla)."""
    if not nodos or nodos[0].get("type") != "heading":
        return nodos
    primero = _clave_titulo(_plano(nodos[0]))
    propio = _clave_titulo(titulo)
    if primero.startswith("DISPOSICI") or primero[:16] == propio[:16]:
        return nodos[1:]
    return nodos


def _nodos(seccion: dict) -> list[dict]:
    return (seccion.get("contenido") or {}).get("content", []) or []


# «Lima, 15 de septiembre de 2026»: lugar y fecha de cierre. Los pone la
# plantilla (con la fecha de presentación), como los rótulos: si una parte
# importada termina con ella, se omite para no repetirla (hallado en el piloto).
RE_LUGAR_FECHA = re.compile(r"^[A-ZÁÉÍÓÚ][\wáéíóúñ .]{1,40},\s+\d{1,2}\s+de\s+[a-záéíóú]+\s+del?\s+\d{4}\.?$")


def _sin_fecha_final(nodos: list[dict]) -> list[dict]:
    if nodos and nodos[-1].get("type") == "paragraph" and RE_LUGAR_FECHA.match(_plano(nodos[-1])):
        return nodos[:-1]
    return nodos


# Marca de inciso al comienzo de un párrafo: a) · iv) · 12) · 3. · – · •
# Nunca «5.1.» (numeral de una sección: no es inciso, va al margen).
# «(i)» y «(a)» también (2026-11-18: los objetivos específicos del proyecto de salud del asesor).
RE_INCISO = re.compile(r"^(\(?(?:[a-zñ]|[ivxlc]{1,5}|\d{1,2})\)|\d{1,2}\.(?=\s)|[-–•])\s+")


def _sin_prefijo(nodo: dict, largo: int) -> dict:
    """Copia de un párrafo sin sus primeros `largo` caracteres de texto."""
    resto = largo
    hijos: list[dict] = []
    for h in nodo.get("content", []) or []:
        if resto > 0 and h.get("type") == "text":
            texto = h.get("text", "")
            if len(texto) <= resto:
                resto -= len(texto)
                continue
            h = {**h, "text": texto[resto:]}
            resto = 0
        hijos.append(h)
    return {**nodo, "content": hijos}


def _parrafo_o_inciso(nodo: dict) -> str:
    """Un párrafo; si empieza por su marca de inciso, \\itemlegislativo (marca
    al margen y todas sus líneas alineadas con el texto)."""
    if nodo.get("type") == "paragraph" and not (nodo.get("attrs") or {}).get("sangria"):
        m = RE_INCISO.match(_plano(nodo))
        if m and len(_plano(nodo)) > len(m.group(0)):
            cuerpo = _parrafo(_sin_prefijo(nodo, len(m.group(0))))
            return f"\\itemlegislativo{{{escapar(m.group(1))}}}{{{cuerpo}}}"
    return _bloque(nodo, CLASE)


# «TÍTULO I», «CAPÍTULO II», «SECCIÓN PRIMERA»: divisiones de la fórmula legal.
# Niveles de agrupación del Manual de Técnica Legislativa (3.ª ed., pp. 57-59):
# LIBRO y SECCIÓN con ordinales en letras (LIBRO PRIMERO, SECCIÓN SEGUNDA),
# TÍTULO y CAPÍTULO con romanos, SUBCAPÍTULO con arábigos.
_ORDINALES = r"PRIMER[OA]|SEGUND[OA]|TERCER[OA]|CUART[OA]|QUINT[OA]|SEXT[OA]|S[EÉ]PTIM[OA]|OCTAV[OA]|NOVEN[OA]|D[EÉ]CIM[OA]|[ÚU]NIC[OA]"
RE_DIVISION = re.compile(rf"^(LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N|SUBCAP[ÍI]TULO)\s+([IVXLC]+|\d+|PRELIMINAR|{_ORDINALES})\b\.?\s*[-–.:]?\s*(.*)$", re.IGNORECASE)


# «I.10.1. Título»: numeral decimal de un apartado de la exposición.
RE_APARTADO = re.compile(r"^([IVX]+(?:\.\d+)+)\.?\s+(.+)$")
# «IV. INCIDENCIA AMBIENTAL»: rótulo de sección con su número romano.
RE_SECCION = re.compile(r"^([IVX]+)\.\s+\S")


def _apartado(nodo: dict) -> str:
    texto = _plano(nodo)
    m = RE_APARTADO.match(texto)
    if m:
        return f"\\apartadolegislativo[{m.group(1)}.]{{{escapar(m.group(2))}}}"
    return f"\\apartadolegislativo{{{_parrafo(nodo)}}}"


_ROMANOS = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def romano(n: int) -> str:
    salida = ""
    for valor, letra in _ROMANOS:
        while n >= valor:
            salida += letra
            n -= valor
    return salida


def entero_romano(r: str) -> int:
    valores = {"I": 1, "V": 5, "X": 10}
    total = 0
    for i, c in enumerate(r):
        v = valores[c]
        total += -v if i + 1 < len(r) and valores[r[i + 1]] > v else v
    return total


def numero_declarado(nodos: list[dict]) -> int | None:
    """El número de sección que el TEXTO de la parte declara («VIII. ANÁLISIS…» o su primer apartado
    «VIII.1»), o None si no declara ninguno y habría que deducirlo del lugar (`cabecera_exposicion`
    hace esa deducción para numerar; aquí solo interesa lo que el texto dice de sí mismo). Pura."""
    primero = _plano(nodos[0]) if nodos and nodos[0].get("type") == "heading" else ""
    if (m := RE_SECCION.match(primero)):
        return entero_romano(m.group(1))
    for nd in nodos:
        if nd.get("type") == "heading":
            if (a := RE_APARTADO.match(_plano(nd))):
                return entero_romano(a.group(1).split(".")[0])
            break
    return None


def cabecera_exposicion(titulo: str, nodos: list[dict], ultimo: int) -> tuple[str, list[dict], int]:
    """(\\cabeceraexplicita{…}, nodos sin el rótulo propio, número de la sección).

    El número lo da el texto: el rótulo romano con que empieza la parte
    («IV. INCIDENCIA AMBIENTAL»), o el de su primer apartado («III.1» → III).
    Si la parte empieza con un apartado de la sección en curso («I.17.
    Antecedentes…»), vive DENTRO de ella y se rotula como apartado. Sin
    pistas, la siguiente sección. El título es el de la parte (en mayúsculas y
    minúsculas): las mayúsculas del texto importado no se copian."""
    primero = _plano(nodos[0]) if nodos and nodos[0].get("type") == "heading" else ""
    m = RE_SECCION.match(primero)
    if m:
        n = entero_romano(m.group(1))
        return f"\\cabeceraexplicita{{\\seccionlegislativa[{romano(n)}]{{{escapar(titulo)}}}}}", nodos[1:], n
    a = RE_APARTADO.match(primero)
    if a and ultimo and entero_romano(a.group(1).split(".")[0]) == ultimo:
        return f"\\cabeceraexplicita{{{_apartado(nodos[0])}}}", nodos[1:], ultimo
    for nd in nodos:
        if nd.get("type") == "heading":
            a = RE_APARTADO.match(_plano(nd))
            if a:
                n = entero_romano(a.group(1).split(".")[0])
                if n > ultimo:
                    return f"\\cabeceraexplicita{{\\seccionlegislativa[{romano(n)}]{{{escapar(titulo)}}}}}", nodos, n
                break
    n = ultimo + 1
    return f"\\cabeceraexplicita{{\\seccionlegislativa[{romano(n)}]{{{escapar(titulo)}}}}}", nodos, n


def _cita(nodo: dict) -> str:
    """`blockquote` (texto citado de otra norma) → entorno `textocitado`:
    sangrado, con sus epígrafes tal cual (comillas incluidas)."""
    piezas: list[str] = []
    for h in nodo.get("content", []) or []:
        if h.get("type") == "heading":
            piezas.append(f"\\rubrocitado{{{_parrafo(h)}}}")
        else:
            b = _parrafo_o_inciso(h)
            if b.strip():
                piezas.append(b)
    return "\\begin{textocitado}\n" + "\n\n".join(piezas) + "\n\\end{textocitado}"


def grupo_de(seccion: dict) -> str:
    """El grupo de la parte: el que trae o, si no (partes de siempre), el que su clave indica."""
    g = seccion.get("grupo")
    if g:
        return g
    c = seccion.get("clave", "")
    if c == "titulo" or c in FORMULA:
        return "formula"
    return "final" if c == "comparativo" else "exposicion"


def parte_a_latex(clave: str, titulo: str, nodos: list[dict], grupo: str = "") -> str:
    # Una parte NUEVA de la fórmula legal (2026-10-19; clave propia, grupo «formula») lleva artículos
    # como la sustantiva; las disposiciones solo se reconocen en los cuatro bloques del esquema.
    formula = clave in FORMULA or grupo == "formula"
    salida: list[str] = []
    # «TÍTULO PRELIMINAR» al centro, en mayúsculas y en negrita (Manual, cap. IV, p. 44). No sale de ninguna otra
    # parte: el componente del esquema LaTeX es mudo (`\legislativo@muda{preliminar}`) y escribirla como primera
    # línea de la parte no sirve, porque `_sin_titulo_repetido` la quita por repetir el nombre de la parte. La pone
    # aquí el generador, con la macro que ya compone «TÍTULO I», y solo si la parte tiene texto (2026-12-01).
    rotulo_fijo = PRELIMINAR_ROTULO if clave == "preliminar" and nodos else ""
    if rotulo_fijo:
        salida.append(f"\\divisionlegislativa{{{escapar(rotulo_fijo)}}}{{}}")
    fijas = len(salida)              # lo que puso el generador: la unión de denominaciones no lo toca
    for n in _sin_fecha_final(_sin_titulo_repetido(nodos, titulo)):
        if n.get("type") == "blockquote":
            salida.append(_cita(n))
        elif n.get("type") == "heading":
            texto = _plano(n)
            m = RE_ARTICULO.match(texto) if formula else None
            romano = False
            if m is None and formula and clave == "preliminar":
                m = RE_ARTICULO_ROMANO.match(texto)
                romano = m is not None
            d = RE_DISPOSICION.match(texto) if clave in BLOQUE else None
            v = RE_DIVISION.match(texto) if formula else None
            if v:
                # «TÍTULO I» y, si el texto la trae en el mismo renglón, su
                # denominación; si viene en el título siguiente, se le une.
                rotulo = f"{v.group(1).upper()} {v.group(2).upper()}"
                if rotulo == rotulo_fijo:
                    continue         # la mención del preliminar ya la puso el generador: no se repite
                salida.append(f"\\divisionlegislativa{{{escapar(rotulo)}}}{{{escapar(v.group(3))}}}")
                continue
            if len(salida) > fijas and salida[-1].startswith("\\divisionlegislativa{") and salida[-1].endswith("}{}") and not m and not d:
                # La denominación de la división, en su propio título.
                salida[-1] = salida[-1][:-2] + "{" + escapar(texto) + "}"
                continue
            if m:
                macro = "articulopreliminar" if romano else "articulo"
                salida.append(f"\\{macro}{{{escapar(m.group(1))}}}{{{escapar(m.group(2))}}}")
            elif d:
                salida.append(f"\\disposicion{{{escapar(d.group(1).capitalize())}}}{{{escapar(d.group(2))}}}")
            else:
                salida.append(_apartado(n))
        else:
            bloque = _parrafo_o_inciso(n)
            if bloque.strip():
                salida.append(bloque)
    return "\n\n".join(salida)


def _disposiciones(clave: str, nodos: list[dict]) -> int:
    return sum(
        1 for n in nodos if n.get("type") == "heading" and RE_DISPOSICION.match(_plano(n))
    )


def metadata(proyecto: dict) -> str:
    d = proyecto.get("datos") or {}
    autor = (d.get("autor") or "").split(",")[0].strip()
    lineas = [
        f"%% GENERADO por qillqa desde el proyecto {proyecto.get('codigo', '')} ({date.today().isoformat()}); no editar a mano",
        f"\\setmeta{{numero}}{{{escapar(proyecto.get('numero_oficial') or 'S/N')}}}",
        f"\\setmeta{{fecha}}{{{fecha_en_espanol(proyecto.get('fecha_presentacion') or None)}}}",
        f"\\setmeta{{grupo}}{{{escapar(d.get('grupo', ''))}}}",
        "\\setmeta{cargofirmante}{Diputado de la Rep\\'ublica}",
    ]
    if autor:
        lineas.append(f"\\setmeta{{firmante}}{{{escapar(autor)}}}")
    if d.get("decenio"):
        lineas.append(f"\\setmeta{{decenio}}{{{escapar(d['decenio'])}}}")
    if d.get("lugar"):
        lineas.append(f"\\setmeta{{lugar}}{{{escapar(d['lugar'])}}}")
    sumilla = re.sub(r"^LEY\s+", "", (proyecto.get("titulo") or "").strip(), flags=re.IGNORECASE)
    lineas.append(f"\\setmeta{{sumilla}}{{{escapar(_recortar(sumilla, LARGO_SUMILLA))}}}")
    return "\n".join(lineas) + "\n"


#: Largo máximo de la sumilla que viaja en `metadata.tex`.
LARGO_SUMILLA = 80


def _recortar(texto: str, largo: int) -> str:
    """El texto hasta `largo` caracteres, cortado en el último espacio: «…educación superior n» era un corte a
    media palabra (2026-12-03, PL-2026-010). Hoy la clase declara `sumilla` muda y no se imprime, pero lo que se
    guarda tiene que poder leerse. Pura."""
    texto = " ".join((texto or "").split())
    if len(texto) <= largo:
        return texto
    corte = texto[:largo].rstrip()
    espacio = corte.rfind(" ")
    return (corte[:espacio] if espacio > 0 else corte).rstrip(" ,;:.")


def texto_presentacion(d: dict, autor: str, base: str) -> str:
    """El párrafo que presenta la proposición. Individual (lo de siempre): «El Diputado de la República que suscribe, X,
    integrante del Grupo…». Por el GRUPO (2026-11-18, el proyecto de salud del asesor, REC-2026-00229): «Los diputados que
    suscriben, integrantes del Grupo…, a iniciativa del diputado X, … presentan…» (`datos.presentacion = "grupo"`)."""
    grupo = escapar(d.get("grupo", ""))
    if d.get("presentacion") == "grupo":
        return (f"\\noindent Los diputados que suscriben, integrantes del {grupo}, a iniciativa del diputado "
                f"\\textbf{{{escapar(autor)}}}, en ejercicio de la atribuci\\'on que les confiere {escapar(base)}, "
                "presentan la siguiente proposici\\'on legislativa:")
    return (f"\\noindent El Diputado de la Rep\\'ublica que suscribe, \\textbf{{{escapar(autor.upper())}}}, "
            f"integrante del {grupo}, en ejercicio del derecho de iniciativa legislativa "
            f"que le confiere {escapar(base)}, presenta la siguiente proposici\\'on legislativa:")


def avisos_de_figuras(secciones: list[dict]) -> list[str]:
    """Lo que les falta a los gráficos del proyecto (título, fuente, datos): APA 7 y legibilidad. Pura."""
    salida: list[str] = []

    def rec(n: dict) -> None:
        if n.get("type") == "grafico":
            salida.extend(grafico.avisos(n.get("attrs") or {}))
        for h in n.get("content", []) or []:
            rec(h)

    for s in secciones:
        rec(s.get("contenido") or {})
    return list(dict.fromkeys(salida))


def titulo_de_la_ley(proyecto: dict, por: dict) -> str:
    """El texto de la parte «Título de la ley» (sin saltos) o el del proyecto."""
    parte = por.get("titulo")
    texto = " ".join(" ".join(_plano(n) for n in _nodos(parte)).split()) if parte else ""
    return texto or (proyecto.get("titulo") or "").strip()


def texto_proposicion(titulo: str) -> str:
    """Lo que sigue a «Proposición legislativa» en el rótulo de la primera hoja.
    «Ley que modifica…» → «que modifica…» (como el proyecto presentado); los
    demás títulos del Manual («Ley de…», «Ley Orgánica de…», «Resolución
    Legislativa que…») van enteros tras «de»: «Proposición legislativa de Ley
    Orgánica de…»."""
    if re.match(r"^LEY\s+QUE\b", titulo, flags=re.IGNORECASE):
        return re.sub(r"^LEY\s+", "", titulo, flags=re.IGNORECASE)
    return f"de {titulo}" if titulo else ""


RE_POR_COMPLETAR = re.compile(r"\[[^\]]{2,80}\]")


def _plan_formula(secciones: list[dict]) -> tuple[list[dict], bool]:
    """Las partes de la fórmula legal (sin el título) en el orden en que SALEN: las del esquema en el
    orden de la técnica legislativa (el esquema LaTeX lo exige y el Manual lo fija) y las nuevas
    (2026-10-19) donde el panel las puso: tras la parte fija que las precede. Devuelve también si el
    panel las traía en otro orden (se avisa)."""
    formula = [s for s in secciones if grupo_de(s) == "formula" and s["clave"] != "titulo"]
    fijas = [s["clave"] for s in formula if s["clave"] in FORMULA]
    desordenadas = fijas != sorted(fijas, key=FORMULA.index)
    rango: dict[str, float] = {}
    ultimo = -1.0
    for i, s in enumerate(formula):
        c = s["clave"]
        if c in FORMULA:
            ultimo = float(FORMULA.index(c))
            rango[c] = ultimo
        else:
            rango[c] = ultimo + 0.5
    return sorted(formula, key=lambda s: (rango[s["clave"]], formula.index(s))), desordenadas


def por_completar(secciones: list[dict]) -> list[str]:
    """Los títulos de las partes que conservan textos «[entre corchetes]» de la estructura base. La vista previa los
    admite y los avisa; el PDF que se firma, no sin confirmarlo (auditoría PL-06, `api/proyectos.py::generar_pdf`).
    Pura."""
    return [s["titulo"] for s in secciones if RE_POR_COMPLETAR.search(" ".join(_plano(n) for n in _nodos(s)))]


#: Las tres partes que la Sentencia 158/2026 del Tribunal Constitucional (Exp. 00018-2023-PI/TC,
#: f. 118.II) pide cuando el proyecto implica gasto en derechos sociales. Van JUNTAS: una sola no
#: satisface el estándar, porque el Tribunal pide a la vez qué derecho se garantiza, de dónde sale
#: el dinero y qué necesidad básica se atiende.
SENTENCIA_158: tuple[tuple[str, str], ...] = (
    ("desc", "los derechos económicos, sociales y culturales a garantizar"),
    ("financiamiento", "la identificación expresa de la fuente de financiamiento"),
    ("necesidades", "las necesidades sociales básicas que se atienden"),
)


def faltan_de_la_sentencia(llenas: set[str]) -> list[str]:
    """Las partes de la Sentencia 158/2026 que faltan cuando alguna de las tres ya está escrita.

    Escribir una es declarar que el proyecto implica gasto en derechos sociales, y entonces las tres
    son exigibles. Ninguna escrita no dice nada: puede ser un proyecto sin gasto, y eso no se
    adivina desde aquí (propuesta del Taller §9.3, paso 4 del PL-2026-010). Pura.
    """
    puestas = [c for c, _ in SENTENCIA_158 if c in llenas]
    if not puestas or len(puestas) == len(SENTENCIA_158):
        return []
    return [nombre for clave, nombre in SENTENCIA_158 if clave not in llenas]


#: Las secciones de la exposición de motivos que el ARTÍCULO 106 del Reglamento de la Cámara de
#: Diputados enumera, por su clave (el orden y el fundamento, en
#: `servicios/proyectos_plantillas.SECCIONES_PL`). Apagar una no se impide, porque el contenido de la
#: exposición varía según el tipo de proyecto (asesor, 2026-10-05); el aviso sí lo dice con las
#: palabras del artículo, para que el día que se presenta el proyecto no pase inadvertido.
ARTICULO_106 = ("problema", "evidencia", "objetivos", "fundamentos", "antecedentes", "sectores",
                "efecto", "costo-beneficio", "ambiental")


def avisos_de_apagadas(apagadas: list[dict]) -> list[str]:
    """El aviso de las partes que no salen en el PDF por estar APAGADAS (2026-12-02, Edison), con sus
    nombres, y cuáles de ellas exige el artículo 106. Una parte apagada conserva su texto y su
    historia: por eso su ausencia no se descubre leyendo el panel, y hay que decirla al generar.
    Pura.
    """
    if not apagadas:
        return []
    nombre = lambda s: f"«{s.get('titulo') or s.get('clave', '')}»"  # noqa: E731
    aviso = "No salen en el PDF, por estar apagadas: " + ", ".join(nombre(s) for s in apagadas) + "."
    exigidas = [s for s in apagadas if s.get("clave") in ARTICULO_106]
    if exigidas:
        aviso += (" El artículo 106 del Reglamento de la Cámara de Diputados exige "
                  + ", ".join(nombre(s) for s in exigidas) + ".")
    return [aviso]


#: Las partes de la fórmula legal que llevan artículos o disposiciones. El título de la ley no entra:
#: es una sola línea.
CON_CABECERA = ("preliminar", "sustantiva", "dcf", "dct", "dcm", "dcd")


def partes_sin_cabecera(secciones: list[dict]) -> list[str]:
    """Las partes de la fórmula que tienen texto y ni una sola cabecera de artículo (nivel 3).

    `web/src/estructuraLey.ts` fija que artículos y disposiciones son títulos de nivel 3, y el editor
    los inserta así, de modo que quien escribe EN EL EDITOR nunca se equivoca; cae lo que entra por
    otra puerta: la API, un pegado o la importación de Word. El verificador de técnica legislativa no
    lo detecta, porque aplana títulos y párrafos por igual, y el defecto solo se ve en el `.tex`,
    donde la cabecera sale como texto de cuerpo (paso 5 del PL-2026-010, 2026-12-01). Pura.
    """
    def tiene(nodo) -> bool:
        if not isinstance(nodo, dict):
            return False
        if nodo.get("type") == "heading" and (nodo.get("attrs") or {}).get("level") == 3:
            return True
        return any(tiene(h) for h in nodo.get("content") or [])

    return [s.get("titulo") or s.get("clave", "") for s in secciones
            if s.get("clave") in CON_CABECERA and _nodos(s) and not tiene(s.get("contenido"))]


def maestro(proyecto: dict, secciones: list[dict]) -> tuple[str, list[str]]:
    """(.tex maestro, avisos). `secciones`: [{clave, titulo, contenido[, grupo, obligatoria, apagada]}],
    en el ORDEN DEL PROYECTO (2026-10-19: las partes se añaden, quitan y reordenan por proyecto). La
    exposición de motivos y las partes nuevas salen en ese orden; la fórmula legal, en el de la
    técnica legislativa (`_plan_formula`). El esquema LaTeX solo admite sus marcadores
    ``\\componente{clave}`` hacia adelante: una parte del esquema que el panel puso antes que otra ya
    abierta se compone con su cabecera explícita y sin marcador, y el proyecto se declara «en
    avance» para que el esquema no exija lo que no se marcó. Una parte nueva (clave propia) nunca
    lleva marcador: el esquema no la contempla; su texto va bajo la parte que la precede.

    Una parte APAGADA (2026-12-02) no se compone: conserva su texto y su historia, pero este proyecto
    no la presenta. Se saca ANTES que nada para que todo lo que sigue hable del PDF que de verdad va
    a salir: lo que cuenta como escrito (`llenas`), los corchetes por completar, el cuadro
    comparativo, el «en avance» del esquema y las tres partes de la Sentencia 158/2026."""
    apagadas = [s for s in secciones if s.get("apagada")]
    secciones = [s for s in secciones if not s.get("apagada")]
    por = {s["clave"]: s for s in secciones}
    llenas = {c for c, s in por.items() if _nodos(s)}
    avisos: list[str] = avisos_de_apagadas(apagadas)
    # La estructura base del editor trae textos «[entre corchetes]» para
    # completar: se avisa cuáles partes los conservan.
    pendientes = por_completar(secciones)
    if pendientes:
        avisos.append("Quedan textos por completar [entre corchetes] en: " + ", ".join(pendientes) + ".")
    avisos.extend(avisos_de_figuras(secciones))
    faltan_tc = faltan_de_la_sentencia(llenas)
    if faltan_tc:
        avisos.append("La Sentencia 158/2026 del Tribunal Constitucional pide las tres juntas cuando hay gasto "
                      "en derechos sociales, y falta " + ", ".join(faltan_tc) + ".")
    sin_cabecera = partes_sin_cabecera(secciones)
    if sin_cabecera:
        avisos.append("Sin cabecera de artículo (título de nivel 3), así que su texto saldrá como cuerpo "
                      "y no como artículo: " + ", ".join(sin_cabecera) + ".")
    d = proyecto.get("datos") or {}
    # El título de la ley es UNO: la parte «Título de la ley» si tiene texto
    # (es lo que se edita) y, si no, el título con que se creó el proyecto.
    titulo = titulo_de_la_ley(proyecto, por)
    autor = (d.get("autor") or "").split(",")[0].strip()
    base = d.get("base_legal_texto") or (
        "el artículo 107 de la Constitución Política del Perú y los artículos 98 y 107 "
        "del Reglamento de la Cámara de Diputados"
    )
    t: list[str] = [
        f"%% GENERADO por qillqa desde el proyecto {proyecto.get('codigo', '')} ({date.today().isoformat()}); no editar a mano",
        f"\\documentclass{{{CLASE}}}",
        "\\input{metadata.tex}",
        # Forma de la Cámara de Diputados: «Artículo 1.-» y «PRIMERA. -» (primer
        # proyecto) o «PRIMERA.-» (segundo): la ficha puede fijar cada uno.
        f"\\setseparadorarticulo{{{escapar(d.get('separador_articulo') or '.-')}\\ }}",
        f"\\setseparadordisposicion{{{escapar(d.get('separador_disposicion') or '. -')}\\ }}",
    ]
    formula, desordenada = _plan_formula(secciones)
    if desordenada:
        avisos.append("La fórmula legal se compuso en el orden de la técnica legislativa (título preliminar, parte "
                      "sustantiva, disposiciones finales, transitorias, modificatorias y derogatorias), no en el del panel.")
    # La exposición en el orden del panel; marcadores del esquema solo hacia adelante.
    exposicion = [s for s in secciones if grupo_de(s) == "exposicion" and s["clave"] in llenas]
    marcadas = [EXPOSICION.index(s["clave"]) for s in exposicion if s["clave"] in EXPOSICION]
    marcadores_saltados = marcadas != sorted(marcadas)
    finales = [s for s in secciones if grupo_de(s) == "final" and s["clave"] in llenas and s["clave"] != "comparativo"]
    # Un proyecto en avance (sin exposición de motivos todavía) se compone
    # igual: el marco avisa en vez de detenerse; aquí se listan las partes.
    # El esquema del marco exige fundamentos, antecedentes, efecto y costo-beneficio:
    # con cualquiera vacía (o sin su marcador, por el orden del panel) se compone igual
    # (\\proyectoenavance avisa en el log). Sin articulado, también (2026-11-15): una idea de ley llevada a Proyectos
    # llega con las cuatro partes de la exposición escritas y la parte sustantiva por redactar, y el esquema se detenía.
    if marcadores_saltados or any(c not in llenas for c in ("fundamentos", "antecedentes", "efecto", "costo-beneficio", "sustantiva")):
        t.append("\\proyectoenavance")
    if not exposicion:
        avisos.append("La exposición de motivos está vacía: el Reglamento la exige (fundamentos, efecto de la "
                      "vigencia y análisis costo-beneficio, o lo que corresponda al tipo de proyecto).")
    for cond in ("ambiental", "agenda"):
        if cond in llenas:
            t.append(f"\\esquemacondicion{{{cond}}}")
    if "comparativo" in llenas:
        t.append("\\esquemacondicion{modificatoria}")
        faltan = cuadro.pendientes(por["comparativo"].get("contenido"))
        if faltan:
            avisos.append(
                f"Cuadro comparativo: falta pegar el texto vigente de {faltan} "
                f"artículo{'s' if faltan > 1 else ''} modificado{'s' if faltan > 1 else ''}."
            )
    elif "dcm" in llenas:
        avisos.append(
            "Modifica normas vigentes y no tiene cuadro comparativo: el Manual de Técnica "
            "Legislativa lo recomienda (parte «Cuadro comparativo»)."
        )
    t += ["\\begin{document}", ""]
    t.append(f"\\proposicionlegislativa{{{escapar(texto_proposicion(titulo))}}}")
    t += [
        "\\componente{presentacion}",
        texto_presentacion(d, autor, base),
        "",
        "\\componente{titulo}",
        "\\rotulolegislativo{F\\'ormula legal}",
        f"\\titulodelaley{{{escapar(titulo)}}}",
        "",
        "\\componente{formula}",
    ]
    for s in formula:
        clave = s["clave"]
        if clave not in llenas:
            continue
        if clave in FORMULA:
            t.append(f"\\componente{{{clave}}}")
        if clave in BLOQUE:
            n = _disposiciones(clave, _nodos(s))
            nombre = BLOQUE[clave]
            t.append(f"\\bloquedisposicion{{{SINGULAR[nombre]}}}" if n == 1 else f"\\bloquedisposiciones{{{nombre}}}")
        t.append(parte_a_latex(clave, s["titulo"], _nodos(s), "formula"))
        t.append("")
    t.append("\\componente{firmas}")
    t.append("\\begin{cuadrofirmas}")
    if autor:
        t.append(f"\\firmadigital{{{escapar(autor)}}}{{Diputado de la Rep\\'ublica}}")
    for adh in [x.strip() for x in (d.get("adherentes") or "").splitlines() if x.strip()]:
        t.append(f"\\firmadigital{{{escapar(adh)}}}{{Diputado de la Rep\\'ublica}}")
    t += ["\\end{cuadrofirmas}", ""]
    for s in secciones:
        if grupo_de(s) == "exposicion" and s["clave"] not in llenas and s.get("obligatoria"):
            avisos.append(f"Falta la parte obligatoria «{s['titulo']}».")
    if exposicion:
        # Sin ninguna parte escrita, no se imprime una hoja con el rótulo solo.
        t.append("\\componente{exposicion}")
    seccion = 0
    ultimo_marcador = -1
    numeros: list[int] = []
    for s in exposicion:
        clave = s["clave"]
        if clave == "preambulo":
            # La nota preliminar (2026-11-18): tras el rótulo y antes de la sección I, sin número ni cabecera.
            t.append(parte_a_latex(clave, s["titulo"], _nodos(s)))
            t.append("")
            continue
        cabecera, nodos, seccion = cabecera_exposicion(s["titulo"], _nodos(s), seccion)
        numeros.append(seccion)
        idx = EXPOSICION.index(clave) if clave in EXPOSICION else -1
        # Un rótulo de sección nunca solo al pie de la página (2026-11-18): con él, al menos unos renglones de su texto.
        t.append("\\needspace{5\\baselineskip}")
        if idx > ultimo_marcador:
            # La cabecera explícita la consume el marcador del esquema.
            t.append(cabecera)
            t.append(f"\\componente{{{clave}}}")
            ultimo_marcador = idx
        else:
            # Sin marcador (parte nueva, o del esquema pero fuera de su orden): la cabecera se
            # imprime directamente, numerada como las demás.
            t.append(cabecera.replace("\\cabeceraexplicita{", "{", 1))
        t.append(parte_a_latex(clave, s["titulo"], nodos))
        t.append("")
    # El número de cada sección lo da SU PROPIO TEXTO («VIII.1 …»), así que apagar una sección que
    # llevaba el suyo escrito deja ese número fuera y la exposición salta (VII, IX): comprobado
    # compilando el PL-2026-010 sin el análisis costo-beneficio (2026-12-02; 28 páginas pasan a 21 y
    # el esquema no se rompe, pero el hueco se ve). Renumerar aquí contradiría los apartados que el
    # autor escribió, así que se avisa y los corrige quien escribe. Solo cuenta el hueco INTERIOR: lo
    # que falta antes de la primera sección escrita no es un hueco, es una exposición que empieza más
    # adelante, y eso ya lo dicen los demás avisos.
    hasta = max(numeros, default=0)
    puestos = set(numeros)
    huecos = sorted({n for s in apagadas if grupo_de(s) == "exposicion"
                     and (n := numero_declarado(_nodos(s))) is not None
                     and n not in puestos                       # una parte que vivía DENTRO de una sección que sí sale
                     and min(numeros, default=0) < n < hasta})
    if huecos:
        avisos.append("La numeración de la exposición de motivos queda con un hueco donde iba "
                      + ", ".join(romano(n) for n in huecos)
                      + ": el número de cada sección sale de su propio texto, así que corríjalos ahí "
                      "si los quiere seguidos.")
    # Lugar y fecha cierran la exposición; el cuadro va DESPUÉS, como anexo.
    t += ["", "\\par\\vspace{1\\baselineskip}\\begin{flushright}\\meta{lugar}, \\ifmetadef{fecha}{\\meta{fecha}}{\\today}\\end{flushright}"]
    if "comparativo" in llenas:
        # Anexo en hoja propia (el rótulo lo pone \\componente); la tabla
        # parte entre páginas por filas (una por párrafo; servicios/comparativo.py).
        t.append("\\clearpage")
        t.append("\\componente{comparativo}")
        t.append(parte_a_latex("comparativo", por["comparativo"]["titulo"], _nodos(por["comparativo"])))
    for s in finales:
        # Un complemento nuevo (2026-10-19): hoja propia con su rótulo, sin marcador del esquema.
        t.append("\\clearpage")
        t.append(f"\\rotulolegislativo{{{escapar(s['titulo'])}}}")
        t.append(parte_a_latex(s["clave"], s["titulo"], _nodos(s)))
    t += ["\\end{document}", ""]
    # Tachado (cuadro comparativo) o celdas combinadas: su paquete, si se usan.
    return con_paquetes("\n".join(t)), avisos


def fotografias(partes: list[dict]) -> set[str]:
    """Nombres de archivo de las fotografías que citan las partes (nodos `fotografia`),
    para copiarlas junto al maestro antes de compilar. Una parte apagada no se compone, así que su
    fotografía ni se copia ni se echa en falta."""
    vistos: set[str] = set()

    def rec(n: dict) -> None:
        if n.get("type") == "fotografia":
            vistos.add(str((n.get("attrs") or {}).get("archivo") or ""))
        for h in n.get("content", []) or []:
            rec(h)

    for x in partes:
        if not x.get("apagada"):
            rec(x.get("contenido") or {})
    return {v for v in vistos if v}
