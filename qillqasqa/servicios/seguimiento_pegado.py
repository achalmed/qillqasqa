"""A QUÉ DOCUMENTO VA CADA SEGUIMIENTO PEGADO (2026-11-12, Edison: «el prompt debe identificar a qué documento corresponde
el seguimiento con solo los datos del aviso»; «puedo procesar el aviso de varios documentos y el resultado debe ir al
documento correcto»).

El prompt_15 (formato `seguimiento-documento` 3) devuelve un bloque por documento propio. Cada bloque dice su número
(`documento`) y, como el aviso de una entidad casi nunca trae nuestro número, las señas con que se reconoció
(`identificacion`: asunto, entidad, fecha de envío, códigos que dio la entidad). Aquí se decide, sin base de datos, cuánto
se parece un bloque a un documento:

  numero      el número del bloque es el del documento (cifras y, si el bloque la dice, la serie)
  expediente  un código del bloque es uno que la entidad ya dio a este documento (su expediente o el de una actuación)
  asunto      el asunto se parece (Jaccard ≥ 0,5) y, si el bloque dice la fecha de envío, cae cerca de la del documento

Se usa al pegar dentro de un documento (de varios bloques se toma el suyo y los demás se avisan) y desde el chat (entre
los documentos con ese número, el de la misma serie). Pura; las pruebas, en tests/test_seguimiento_pegado.py.
"""
from __future__ import annotations

import re
from datetime import date

from qillqasqa.servicios.lectura_documental import normalizar, similitud

NIVELES = ("numero", "expediente", "asunto")
_PESO = {"numero": 3, "expediente": 2, "asunto": 1}

# La serie que el bloque nombra («Oficio N.º 0123-…», «Memorando Múltiple…»): la familia basta para no confundir el
# Oficio 123 con el Memorando 123.
_SERIES = (
    ("oficio_multiple", ("oficio multiple",)),
    ("oficio", ("oficio", "of")),
    ("memorando_multiple", ("memorando multiple", "memorandum multiple")),
    ("memorando", ("memorando", "memorandum", "mem")),
    ("carta", ("carta",)),
    ("informe", ("informe",)),
    ("solicitud", ("solicitud",)),
)


def serie_dicha(texto: str) -> str:
    """La familia de documento que nombra el texto (`oficio`, `memorando_multiple`…) o ''. Pura."""
    t = " " + normalizar(texto) + " "
    for serie, palabras in _SERIES:
        if any(f" {p} " in t for p in palabras):
            return serie
    return ""


def misma_serie(dicha: str, tipo: str) -> bool:
    """¿La serie que dice el bloque es la del tipo del documento? Sin serie dicha, no descarta. Pura."""
    if not dicha:
        return True
    t = (tipo or "").lower()
    if dicha.endswith("_multiple"):
        return t.startswith(dicha)
    return t.startswith(dicha) and "multiple" not in t


def cifras_coinciden(dicho: str, numero: str, numero_int: int | None) -> bool:
    """¿El número del bloque es el del documento? Se compara el PRIMER grupo de cifras, que es el número de serie
    («Oficio N.º 0381-2026-2027-…» → 381), con o sin ceros a la izquierda: los demás grupos son el año o el periodo y no
    distinguen un documento de otro (2026-11-12: «0398-2026-2027» pasaba por el 0381 porque los dos dicen 2026). Pura."""
    primero = re.search(r"\d+", dicho or "")
    if not primero:
        return False
    propio = str(numero_int) if numero_int else ((re.search(r"\d+", numero or "") or [""])[0])
    return bool(propio) and primero.group(0).lstrip("0") == propio.lstrip("0") and propio.lstrip("0") != ""


def _codigo(c: str) -> str:
    return re.sub(r"[^0-9a-z]", "", (c or "").lower())


def codigos_del_bloque(v: dict) -> set[str]:
    """Los códigos que la entidad dio y el bloque trae: el expediente, los de la identificación y los de cada
    actuación (normalizados: sin espacios, guiones ni mayúsculas). Pura."""
    ident = v.get("identificacion") or {}
    crudos = [v.get("expediente_entidad") or ""]
    crudos += list(ident.get("codigos") or []) if isinstance(ident.get("codigos"), list) else [str(ident.get("codigos") or "")]
    crudos += [a.get("codigo") or "" for a in v.get("actuaciones") or [] if isinstance(a, dict)]
    return {c for c in (_codigo(x) for x in crudos) if len(c) >= 5}


def _dias_entre(a: str, b: str) -> int | None:
    try:
        return abs((date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)
    except (TypeError, ValueError):
        return None


def coincidencia(v: dict, ficha: dict) -> dict:
    """Cuánto se parece el bloque `v` (valores del formato `seguimiento-documento`) al documento `ficha`
    ({numero, numero_int, tipo, asunto, fecha, codigos: set de códigos ya conocidos}). → {nivel, puntaje, motivo};
    `nivel` None si no se le parece. Pura."""
    dicho = str(v.get("documento") or "")
    ident = v.get("identificacion") or {}
    serie = serie_dicha(dicho)
    if dicho and cifras_coinciden(dicho, ficha.get("numero") or "", ficha.get("numero_int")) and misma_serie(serie, ficha.get("tipo") or ""):
        return {"nivel": "numero", "puntaje": _PESO["numero"], "motivo": f"el número «{dicho}»"}
    propios = {_codigo(c) for c in ficha.get("codigos") or set()} - {""}
    comunes = codigos_del_bloque(v) & propios
    if comunes:
        return {"nivel": "expediente", "puntaje": _PESO["expediente"], "motivo": "el código que dio la entidad"}
    asunto = str(ident.get("asunto") or "")
    if asunto and ficha.get("asunto") and similitud(asunto, ficha["asunto"]) >= 0.5:
        dias = _dias_entre(str(ident.get("fecha_envio") or ""), str(ficha.get("fecha") or ""))
        if dias is None or dias <= 45:
            return {"nivel": "asunto", "puntaje": _PESO["asunto"], "motivo": "el asunto"}
    return {"nivel": None, "puntaje": 0, "motivo": ""}


def elegir(valores: list[dict], ficha: dict) -> tuple[int | None, list[dict]]:
    """De varios bloques pegados, el que es de este documento (el de mayor coincidencia; a igualdad, el primero) y, de
    cada bloque, su coincidencia. → (índice o None, coincidencias). Pura."""
    coincidencias = [coincidencia(v, ficha) for v in valores]
    mejor = max(range(len(valores)), key=lambda i: (coincidencias[i]["puntaje"], -i), default=None)
    if mejor is None or not coincidencias[mejor]["nivel"]:
        return None, coincidencias
    return mejor, coincidencias


def descripcion(v: dict) -> str:
    """Cómo nombrar un bloque en un aviso: su número o, sin él, su asunto. Pura."""
    dicho = str(v.get("documento") or "").strip()
    if dicho:
        return dicho
    asunto = str((v.get("identificacion") or {}).get("asunto") or "").strip()
    return f"«{asunto[:80]}»" if asunto else "un documento sin número"


def repartir(valores: dict, fichas: list[dict], *, tope: int = 4) -> dict:
    """De TODOS los documentos posibles (`fichas`, cada una con su `id`), cuál es el de este bloque y cuáles podrían
    serlo (2026-11-12, Edison: «en la bandeja una opción de pegar el resultado del prompt de seguimiento sin buscar el
    documento; el sistema lo manda al documento respectivo»): {id, motivo, candidatos: [{id, motivo}]}. Elige solo si
    uno destaca: el número (y su serie) o un código de la entidad que tiene un solo documento; por el asunto, solo si
    nadie más se le parece igual. Lo demás queda como candidato, para que la persona elija. Pura."""
    puntuadas = [(f, coincidencia(valores, f)) for f in fichas]
    puntuadas = [(f, c) for f, c in puntuadas if c["nivel"]]
    puntuadas.sort(key=lambda x: (-x[1]["puntaje"], -(x[0].get("id") or 0)))
    candidatos = [{"id": f["id"], "motivo": c["motivo"], "nivel": c["nivel"]} for f, c in puntuadas[:tope]]
    if not puntuadas:
        return {"id": None, "motivo": "", "candidatos": []}
    mejor, segundo = puntuadas[0], (puntuadas[1] if len(puntuadas) > 1 else None)
    unico = segundo is None or segundo[1]["puntaje"] < mejor[1]["puntaje"]
    return {"id": mejor[0]["id"] if unico else None, "motivo": mejor[1]["motivo"] if unico else "", "candidatos": candidatos}
