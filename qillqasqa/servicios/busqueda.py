"""LO QUE SE BUSCA, EN TODAS LAS FORMAS EN QUE PUEDE ESTAR ESCRITO (2026-12-09).

Edison, 2026-12-09: «no encuentra lo que se está buscando; el usuario busca solo con palabras clave, porque no se
acuerda de muchos datos: busca con siglas, asunto, número o nombre incompletos y no logra ubicar el documento».

El buscador de referencias (`GET /api/referencias/buscar`, lo que llena «Vinculada a» de la Agenda y el autocompletado
de citas del editor) parte lo escrito en TÉRMINOS con `normalizar`. Aquí cada término se abre en sus VARIANTES —su
sigla o su nombre entero, sus equivalentes y su raíz—, porque quien busca no recuerda cómo está registrado:

    «MINEDU»                  → minedu, ministerio de educacion
    «ministerio de educacion» → ministerio de educacion, minedu   (un solo grupo: las palabras del nombre, juntas)
    «invitaciones»            → invitaciones, invit               (la raíz halla «invitación» e «invitamos»)

Un GRUPO es lo que un término exige: basta UNA de sus variantes (o). Entre grupos se exigen todos (y), como siempre.
Y cuando ni así aparece nada, queda el PARECIDO (`parecido`): «Manrrique» halla a «Manrique».

Todo aquí es PURO salvo la lectura de `catalogos/siglas.yml` (una vez por proceso). Lo prueba
tests/test_referencias_busqueda.py.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent.parent / "catalogos" / "siglas.yml"

# Cuántas variantes lleva un grupo y cuán larga ha de quedar una raíz para valer. Cinco letras: «dialogos» → «dialogo»
# sirve; «andes» → «and» no, que aparecería dentro de media lista.
MAXIMO_VARIANTES = 5
MINIMO_RAIZ = 5

# Los finales que se le quitan a una palabra para hallarla escrita de otro modo, del más largo al más corto. La raíz no
# pretende ser lingüística: solo que «invitacion», «invitamos» e «invitado» se encuentren por «invit».
SUFIJOS = (
    "amientos", "amiento", "imientos", "imiento", "aciones", "acion", "atorias", "atoria", "adores", "ador",
    "ciones", "cion", "siones", "sion", "antes", "ante", "encias", "encia", "ancias", "ancia", "mente",
    "ando", "endo", "aron", "amos", "emos", "imos", "ados", "adas", "idos", "idas", "ado", "ada", "ido", "ida",
    "es", "s",
)

# Palabras que no estrechan nada y que el buscador no exige («Ley N° …»: el «n»). También se descartan del nombre de
# una sigla, para reconocerlo escrito como lo escribe la persona («ministerio educacion»).
RELLENO = {"n", "no", "nro", "numero", "de", "del", "la", "el", "los", "las", "y", "e"}

# El tercer intento: cuánto ha de parecerse una palabra para darla por la buscada, y desde qué largo se compara. De
# cinco letras para abajo una sola letra cambiada ya es un cuarto de la palabra, y «caja» se parecería a «casa» tanto
# como «Manrrique» a «Manrique»: por debajo de eso no se adivina nada.
UMBRAL_PARECIDO = 0.74
MINIMO_PARECIDO = 5


def normalizar(texto: str) -> str:
    """minúsculas, sin tildes ni signos; los números sin ceros a la izquierda («0095» → «95»). Pura."""
    t = unicodedata.normalize("NFKD", (texto or "").replace("º", "°")).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    # «N°0095» y «SR02» se parten: letras y cifras pegadas son dos palabras.
    t = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", t)
    return " ".join(str(int(p)) if p.isdigit() and len(p) < 12 else p for p in t.split())


@lru_cache(maxsize=1)
def tabla() -> tuple[dict[str, str], tuple[tuple[str, ...], ...]]:
    """(siglas, equivalencias) de `catalogos/siglas.yml`, ya normalizadas como se compara el texto."""
    import yaml

    datos = (yaml.safe_load(ARCHIVO.read_text(encoding="utf-8")) or {}) if ARCHIVO.is_file() else {}
    siglas = {normalizar(s): normalizar(n) for s, n in (datos.get("siglas") or {}).items()}
    siglas = {s: n for s, n in siglas.items() if s and n}
    grupos = tuple(tuple(dict.fromkeys(x for x in map(normalizar, g or ()) if x))
                   for g in (datos.get("equivalencias") or ()))
    return siglas, tuple(g for g in grupos if len(g) > 1)


@lru_cache(maxsize=1)
def _nombres() -> dict[tuple[str, ...], tuple[str, str]]:
    """Las palabras del nombre de cada sigla → (el nombre entero, la sigla): ('ministerio', 'educacion') →
    ('ministerio de educacion', 'minedu'). La clave va sin relleno, que es como llegan las palabras de quien busca; el
    valor lleva el nombre ENTERO, con sus preposiciones, que es como está registrado."""
    salida: dict[tuple[str, ...], tuple[str, str]] = {}
    for sigla, nombre in tabla()[0].items():
        clave = tuple(p for p in nombre.split() if p not in RELLENO)
        if len(clave) > 1:
            salida.setdefault(clave, (nombre, sigla))
    return salida


@lru_cache(maxsize=4096)
def raiz(palabra: str) -> str:
    """La palabra sin su final variable, si queda algo con que buscar (pura): «invitaciones» → «invit», «dialogos» →
    «dialogo», «andes» → «andes» (quitarle el plural dejaría «and», que está dentro de media lista)."""
    if " " in palabra or len(palabra) <= MINIMO_RAIZ or not palabra.isalpha():
        return palabra
    for sufijo in SUFIJOS:
        if palabra.endswith(sufijo) and len(palabra) - len(sufijo) >= MINIMO_RAIZ:
            return palabra[:-len(sufijo)]
    return palabra


def variantes(palabra: str) -> list[str]:
    """Las formas con que puede estar escrito un término, la suya primero (pura): su nombre completo si es una sigla,
    sus equivalentes de `siglas.yml` y su raíz. Hasta `MAXIMO_VARIANTES`."""
    siglas, equivalencias = tabla()
    salida = [palabra]
    if palabra in siglas:
        salida.append(siglas[palabra])
    for grupo in equivalencias:
        if palabra in grupo:
            salida.extend(x for x in grupo if x != palabra)
    r = raiz(palabra)
    if r != palabra and not any(v.startswith(r) and v != palabra for v in salida[1:]):
        salida.append(r)
    return list(dict.fromkeys(salida))[:MAXIMO_VARIANTES]


def grupos_de(palabras: list[str], maximo: int = 10) -> list[list[str]]:
    """Lo que exige cada término, en orden y sin repetir (pura): una lista de formas equivalentes de las que basta UNA.
    Las palabras que son el nombre de una sigla se funden en un solo grupo con ella: «ministerio de educacion» →
    [['ministerio de educacion', 'minedu']], no dos exigencias sueltas."""
    nombres = _nombres()
    largo = max((len(k) for k in nombres), default=0)
    grupos: list[list[str]] = []
    i = 0
    while i < len(palabras):
        fundido = None
        for n in range(min(largo, len(palabras) - i), 1, -1):
            hallado = nombres.get(tuple(palabras[i:i + n]))
            if hallado:
                fundido = (n, [hallado[0], hallado[1]])
                break
        if fundido:
            grupos.append(fundido[1])
            i += fundido[0]
        else:
            grupos.append(variantes(palabras[i]))
            i += 1
    return grupos[:maximo]


def parecido(termino: str, palabras: list[str]) -> float:
    """Cuánto se parece el término a la palabra más cercana (0 a 1, pura): «manrrique» contra las palabras de
    «Meerson Radymir Manrique Puelles» da 0.94. Antes de comparar letra a letra se descarta lo que no puede parecerse
    (otro largo, otro principio y otro final), que es casi todo: así el tercer intento no cuesta nada."""
    if len(termino) < MINIMO_PARECIDO or " " in termino or termino.isdigit():
        return 0.0
    mejor = 0.0
    for p in palabras:
        if p.isdigit() or abs(len(p) - len(termino)) > 2 or (p[0] != termino[0] and p[-1] != termino[-1]):
            continue
        r = SequenceMatcher(None, termino, p).ratio()
        if r > mejor:
            mejor = r
    return mejor


# --- comparar por PRINCIPIO DE PALABRA (2026-12-09) -------------------------------------------------------------
# Antes se comparaba por FRAGMENTO («'mina' in texto») y, medido contra la base de producción de la Mesa de Partes,
# «mina» salía en 221 de 328 documentos: casaba dentro de «determinar», «determinación», «indeterminado»,
# «discriminación», «culminación», «terminal», «preliminar» y «denominado»; «agua», dentro de «paraguas». Eso es lo
# que Edison ve como «documentos que nada tienen que ver». Buscar el PRINCIPIO de una palabra deja «minas» y
# «minería» y descarta «denominación», y sigue siendo prefijo, para que «manri» halle a Manrique y «ayacu» a
# Ayacucho (`\b` también abre palabra después de un guion: «ayac» halla «1117-2026-DP-OD-AYAC»).


@lru_cache(maxsize=8192)
def _expresion(forma: str, entera: bool) -> re.Pattern[str]:
    return re.compile(r"\b" + re.escape(forma) + (r"\b" if entera else ""))


def empieza_palabra(texto: str, forma: str, entera: bool = False) -> bool:
    """¿Alguna PALABRA de `texto` empieza con `forma`? Con `entera`, que la palabra sea exactamente esa. Pura.
    Las dos partes han de venir normalizadas (`normalizar`)."""
    return bool(forma) and bool(_expresion(forma, entera).search(texto))


def formas_de(grupo) -> list[str]:
    """Las formas de un grupo; una palabra suelta es un grupo de una sola forma (pura)."""
    return [grupo] if isinstance(grupo, str) else [f for f in grupo if f]


def es_raiz(forma: str, termino: str) -> bool:
    """¿Esa forma es la raíz del término, y no un nombre que decirle a nadie? «puell» de «puelles», sí; «minedu» de
    «ministerio de educacion», no. Pura."""
    return termino.startswith(forma)


def formas_que_decir(grupos) -> list[str]:
    """Con qué otras formas se buscó, para contárselo a quien busca (pura): las que no escribió y le dicen algo, sin
    las raíces, que son del motor («puell» por «puelles»)."""
    return list(dict.fromkeys(f for g in grupos for f in formas_de(g)[1:] if not es_raiz(f, formas_de(g)[0])))


def medir_en_ambitos(grupos, fuerte: str, ficha: str, texto: str) -> tuple[int, int, int]:
    """(puntos, términos que dice la FICHA, términos que dice la ficha O el TEXTO) de un candidato. Pura.

    Los tres ámbitos van del más preciso al más amplio: `fuerte` es lo que identifica al documento (su número, su
    asunto, su destinatario), `ficha` es todo lo que alguien escribió o revisó en él, y `texto` es lo que dice el
    documento entero, que nadie redactó para identificarlo. Un documento que en su página 6 menciona «agua» no es un
    documento sobre el agua: por eso el texto cuenta aparte y la lista solo baja a él si la ficha no da nada.

    El puntaje pone la palabra ENTERA por delante, y eso lo enseñaron los datos: con el prefijo suelto, buscando
    «mina» el ministerio «MINAN» salía por encima de la pequeña minería.

        4  la palabra ENTERA tal como se escribió        «mina» en «la mina de Apurímac»
        3  ENTERA una forma equivalente suya             «MINEDU» por «Ministerio de Educación»
        2  una palabra que solo EMPIEZA igual            «mina» en «MINAN»; «invit» en «invitación»
        1  en el resto de la ficha, o solo en el texto
    """
    puntos = en_ficha = en_todo = 0
    for grupo in grupos:
        formas = formas_de(grupo)
        if not formas:
            continue
        if empieza_palabra(fuerte, formas[0], entera=True):
            suyo = 4
        elif any(empieza_palabra(fuerte, f, entera=True) for f in formas[1:]):
            suyo = 3
        elif any(empieza_palabra(fuerte, f) for f in formas):
            suyo = 2
        elif any(empieza_palabra(ficha, f) for f in formas):
            suyo = 1
        else:
            suyo = 0
        if suyo:
            puntos += suyo
            en_ficha += 1
            en_todo += 1
        elif any(empieza_palabra(texto, f) for f in formas):
            puntos += 1
            en_todo += 1
    return puntos, en_ficha, en_todo


def parecido_de_grupos(grupos, texto: str) -> tuple[float, float]:
    """(lo que más se parece, la suma de los parecidos) entre los términos buscados y las palabras de `texto`. Pura.
    El cuarto y último intento: nada decía lo que se buscó y esto se le parece («Manrrique» por «Manrique»)."""
    palabras = texto.split()
    mejor = suma = 0.0
    for grupo in grupos:
        cerca = max((parecido(f, palabras) for f in formas_de(grupo)), default=0.0)
        suma += cerca
        mejor = max(mejor, cerca)
    return mejor, suma
