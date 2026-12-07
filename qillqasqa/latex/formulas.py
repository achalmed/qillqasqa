"""Las fórmulas de las tablas del editor, del lado del PDF y del Word (2026-11-12).

Espejo de ``src/hoja/formulas.ts`` de Tiqsi web (``@qillqa/tiqsi/hoja``): la misma gramática (A1, rangos, columnas enteras ``E:E``, ``$``), las
mismas funciones (SUMA, PROMEDIO, CONTAR, CONTARA, MAX, MIN, REDONDEAR, ABS, SI, en castellano o en inglés) y los
mismos errores. Los dos pasan los casos de ``web/pruebas/casos-hoja.json`` de Tiqsi.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Callable, Union

Valor = Union[float, str, bool]
ERRORES = ("#REF!", "#DIV/0!", "#VALOR!", "#NOMBRE?", "#CICLO!", "#ERROR!")


class Falla(Exception):
    def __init__(self, codigo: str):
        super().__init__(codigo)
        self.codigo = codigo


@dataclass
class Contexto:
    valor: Callable[[int, int], "Valor | None"]
    filas_de_datos: list[int]
    filas: int
    columnas: int


def letra(col: int) -> str:
    s, n = "", col + 1
    while n > 0:
        r = (n - 1) % 26
        s = chr(65 + r) + s
        n = (n - 1) // 26
    return s


def numero_de_letra(l: str) -> int:
    n = 0
    for ch in l.upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def direccion(fila: int, col: int) -> str:
    return f"{letra(col)}{fila + 1}"


_REF = re.compile(r"\$?[A-Za-z]{1,3}\$?\d+(?::\$?[A-Za-z]{1,3}\$?\d+)?|\$?[A-Za-z]{1,3}:\$?[A-Za-z]{1,3}(?![\w(])")
_NUM = re.compile(r"\d+(?:\.\d+)?")
_NOM = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúÑñ_][\wÁÉÍÓÚáéíóúÑñ.]*")
_OP = re.compile(r"<=|>=|<>|[-+*/^%(),;:=<>&]")


def _fichas(s: str) -> list[tuple[str, object]]:
    out: list[tuple[str, object]] = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
            continue
        if ch == '"':
            j, v = i + 1, ""
            while j < len(s) and not (s[j] == '"' and (j + 1 >= len(s) or s[j + 1] != '"')):
                if s[j] == '"':
                    j += 1
                v += s[j]
                j += 1
            if j >= len(s):
                raise Falla("#ERROR!")
            out.append(("txt", v))
            i = j + 1
            continue
        resto = s[i:]
        m = _REF.match(resto)
        if m and not re.match(r"[A-Za-z]+\(", resto):
            out.append(("ref", m.group(0).replace("$", "").upper()))
            i += m.end()
            continue
        m = _NUM.match(resto)
        if m:
            out.append(("num", float(m.group(0))))
            i += m.end()
            continue
        m = _NOM.match(resto)
        if m:
            out.append(("nom", m.group(0).upper()))
            i += m.end()
            continue
        m = _OP.match(resto)
        if m:
            out.append(("op", m.group(0)))
            i += m.end()
            continue
        raise Falla("#ERROR!")
    return out


def _analizar(texto: str):
    fs = _fichas(texto)
    pos = [0]

    def es(v: str) -> bool:
        return pos[0] < len(fs) and fs[pos[0]][0] == "op" and fs[pos[0]][1] == v

    def tomar(v: str) -> None:
        if not es(v):
            raise Falla("#ERROR!")
        pos[0] += 1

    def comparacion():
        a = concatena()
        while pos[0] < len(fs) and fs[pos[0]][0] == "op" and fs[pos[0]][1] in ("=", "<>", "<", ">", "<=", ">="):
            o = fs[pos[0]][1]
            pos[0] += 1
            a = ("bin", o, a, concatena())
        return a

    def concatena():
        a = suma()
        while es("&"):
            pos[0] += 1
            a = ("bin", "&", a, suma())
        return a

    def suma():
        a = producto()
        while es("+") or es("-"):
            o = fs[pos[0]][1]
            pos[0] += 1
            a = ("bin", o, a, producto())
        return a

    def producto():
        a = potencia()
        while es("*") or es("/"):
            o = fs[pos[0]][1]
            pos[0] += 1
            a = ("bin", o, a, potencia())
        return a

    def potencia():
        a = unario()
        if es("^"):
            pos[0] += 1
            return ("bin", "^", a, potencia())
        return a

    def unario():
        if es("-"):
            pos[0] += 1
            return ("neg", unario())
        if es("+"):
            pos[0] += 1
            return unario()
        a = primario()
        while es("%"):
            pos[0] += 1
            a = ("pct", a)
        return a

    def primario():
        if pos[0] >= len(fs):
            raise Falla("#ERROR!")
        t, v = fs[pos[0]]
        pos[0] += 1
        if t == "num":
            return ("num", v)
        if t == "txt":
            return ("txt", v)
        if t == "ref":
            m = re.fullmatch(r"([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?", str(v))
            if m:
                f1, c1 = int(m[2]) - 1, numero_de_letra(m[1])
                if not m[3]:
                    return ("ref", f1, c1)
                return ("rango", f1, c1, int(m[4]) - 1, numero_de_letra(m[3]))
            a, b = str(v).split(":")
            return ("col", numero_de_letra(a), numero_de_letra(b))
        if t == "nom":
            if v in ("VERDADERO", "TRUE"):
                return ("num", 1.0)
            if v in ("FALSO", "FALSE"):
                return ("num", 0.0)
            tomar("(")
            args = []
            if not es(")"):
                args.append(comparacion())
                while es(";") or es(","):
                    pos[0] += 1
                    args.append(comparacion())
            tomar(")")
            return ("fun", v, args)
        if t == "op" and v == "(":
            a = comparacion()
            tomar(")")
            return a
        raise Falla("#ERROR!")

    raiz = comparacion()
    if pos[0] < len(fs):
        raise Falla("#ERROR!")
    return raiz


_FUNCIONES = {
    "SUMA": "SUMA", "SUM": "SUMA", "PROMEDIO": "PROMEDIO", "AVERAGE": "PROMEDIO", "CONTAR": "CONTAR", "COUNT": "CONTAR",
    "CONTARA": "CONTARA", "COUNTA": "CONTARA", "MAX": "MAX", "MIN": "MIN", "REDONDEAR": "REDONDEAR", "ROUND": "REDONDEAR",
    "ABS": "ABS", "SI": "SI", "IF": "SI",
}


def _como_numero(v) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    raise Falla("#VALOR!")


def evaluar(formula: str, ctx: Contexto) -> Valor:
    """Calcula la fórmula (con o sin «=»); devuelve el valor o el código de error."""
    try:
        arbol = _analizar(re.sub(r"^\s*=", "", formula))

        def leer(f: int, c: int):
            if not (0 <= f < ctx.filas and 0 <= c < ctx.columnas):
                raise Falla("#REF!")
            v = ctx.valor(f, c)
            if isinstance(v, str) and v in ERRORES:
                raise Falla(v)
            return v

        def lista(n):
            if n[0] == "rango":
                _, f1, c1, f2, c2 = n
                return [leer(f, c) for f in range(min(f1, f2), max(f1, f2) + 1) for c in range(min(c1, c2), max(c1, c2) + 1)]
            if n[0] == "col":
                _, c1, c2 = n
                return [leer(f, c) for f in ctx.filas_de_datos for c in range(min(c1, c2), max(c1, c2) + 1)]
            return [calc(n)]

        def numeros(args):
            return [v for a in args for v in lista(a) if isinstance(v, (int, float)) and not isinstance(v, bool)]

        def calc(n):
            k = n[0]
            if k in ("num", "txt"):
                return n[1]
            if k == "ref":
                v = leer(n[1], n[2])
                return 0.0 if v is None else v
            if k in ("rango", "col"):
                raise Falla("#VALOR!")
            if k == "neg":
                return -_como_numero(calc(n[1]))
            if k == "pct":
                return _como_numero(calc(n[1])) / 100
            if k == "bin":
                _, o, na, nb = n
                a, b = calc(na), calc(nb)
                if o == "&":
                    return f"{_texto_js(a)}{_texto_js(b)}"
                if o in ("=", "<>", "<", ">", "<=", ">="):
                    if isinstance(a, str) or isinstance(b, str):
                        x, y = _texto_js(a).lower(), _texto_js(b).lower()
                    else:
                        x, y = _como_numero(a), _como_numero(b)
                    return {"=": x == y, "<>": x != y, "<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y}[o]
                x, y = _como_numero(a), _como_numero(b)
                if o == "+":
                    return x + y
                if o == "-":
                    return x - y
                if o == "*":
                    return x * y
                if o == "/":
                    if y == 0:
                        raise Falla("#DIV/0!")
                    return x / y
                try:
                    return math.pow(x, y)
                except (OverflowError, ValueError):
                    raise Falla("#DIV/0!")
            # función
            _, nombre, args = n
            f = _FUNCIONES.get(nombre)
            if not f:
                raise Falla("#NOMBRE?")
            if f == "SUMA":
                return float(sum(numeros(args)))
            if f == "PROMEDIO":
                v = numeros(args)
                if not v:
                    raise Falla("#DIV/0!")
                return sum(v) / len(v)
            if f == "CONTAR":
                return float(len(numeros(args)))
            if f == "CONTARA":
                return float(len([v for a in args for v in lista(a) if v is not None and v != ""]))
            if f == "MAX":
                v = numeros(args)
                return float(max(v)) if v else 0.0
            if f == "MIN":
                v = numeros(args)
                return float(min(v)) if v else 0.0
            if f == "ABS":
                if len(args) != 1:
                    raise Falla("#VALOR!")
                return abs(_como_numero(calc(args[0])))
            if f == "REDONDEAR":
                if not 1 <= len(args) <= 2:
                    raise Falla("#VALOR!")
                d = math.trunc(_como_numero(calc(args[1]))) if len(args) > 1 else 0
                m = 10.0 ** d
                x = _como_numero(calc(args[0]))
                return math.copysign(1, x) * _js_round(abs(x) * m + 1e-9) / m if x else 0.0
            if not 2 <= len(args) <= 3:
                raise Falla("#VALOR!")
            c = calc(args[0])
            verdad = c != "" if isinstance(c, str) else _como_numero(c) != 0
            return calc(args[1]) if verdad else (calc(args[2]) if len(args) > 2 else False)

        r = calc(arbol)
        if isinstance(r, float) and not math.isfinite(r):
            return "#DIV/0!"
        return r
    except Falla as e:
        return e.codigo
    except RecursionError:
        return "#ERROR!"


def _js_round(x: float) -> float:
    """Math.round de JavaScript (mitad hacia arriba)."""
    return float(math.floor(x + 0.5))


def _texto_js(v) -> str:
    """El texto de un valor como lo escribe JavaScript (`${v}`): 3 y no 3.0; true/false."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        if v.is_integer() and abs(v) < 1e21:
            return str(int(v))
        return repr(v)
    return str(v)


def es_formula(texto: str) -> bool:
    return bool(re.match(r"^\s*=\s*\S", texto or ""))


_REF_SUELTA = re.compile(r"(\$?)([A-Za-z]{1,3})(\$?)(\d+)(?![\w(])")


def _por_partes(formula: str, cambio) -> str:
    partes = re.split(r'("(?:[^"]|"")*")', formula)
    salida = []
    for k, p in enumerate(partes):
        if k % 2:
            salida.append(p)
            continue

        def sustituir(m: re.Match) -> str:
            antes = p[m.start() - 1] if m.start() > 0 else ""
            if re.match(r"[A-Za-z_]", antes):
                return m.group(0)
            return cambio(m)

        salida.append(_REF_SUELTA.sub(sustituir, p))
    return "".join(salida)


_RANGO_O_REF = re.compile(r"(\$?)([A-Za-z]{1,3})(\$?)(\d+)(?::(\$?)([A-Za-z]{1,3})(\$?)(\d+))?(?![\w(])")


def desplazar(formula: str, eje: str, desde: int, delta: int) -> str:
    def mover(n: int):
        if n < desde:
            return n
        if delta < 0 and n < desde - delta:
            return None
        return n + delta

    def ref(l: str, num: str, inicio=None):
        col, fila = numero_de_letra(l), int(num) - 1
        valor = col if eje == "col" else fila
        m = mover(valor)
        if m is None and inicio is not None:
            m = desde if inicio else desde - 1
        if m is None:
            return None
        return (fila, m) if eje == "col" else (m, col)

    def escribir(d1, d2, r):
        return f"{d1}{letra(r[1])}{d2}{r[0] + 1}"

    partes = re.split(r'("(?:[^"]|"")*")', formula)
    salida = []
    for k, p in enumerate(partes):
        if k % 2:
            salida.append(p)
            continue

        def sustituir(m: re.Match) -> str:
            antes = p[m.start() - 1] if m.start() > 0 else ""
            if re.match(r"[A-Za-z_]", antes):
                return m.group(0)
            a1, l1, a2, n1, b1, l2, b2, n2 = m.groups()
            if l2 is None:
                r = ref(l1, n1)
                return escribir(a1, a2, r) if r else "#REF!"
            r1, r2 = ref(l1, n1, True), ref(l2, n2, False)
            if not r1 or not r2 or r1[0] > r2[0] or r1[1] > r2[1]:
                return "#REF!"
            return f"{escribir(a1, a2, r1)}:{escribir(b1, b2, r2)}"

        salida.append(_RANGO_O_REF.sub(sustituir, p))
    return "".join(salida)


def trasladar(formula: str, df: int, dc: int) -> str:
    def cambio(m: re.Match) -> str:
        d1, l, d2, num = m.groups()
        col = numero_de_letra(l) if d1 else numero_de_letra(l) + dc
        fila = int(num) - 1 if d2 else int(num) - 1 + df
        if col < 0 or fila < 0:
            return "#REF!"
        return f"{d1}{letra(col)}{d2}{fila + 1}"

    return _por_partes(formula, cambio)
