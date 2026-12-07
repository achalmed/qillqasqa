"""Documentos repetidos sin querer (2026-10-22, Edison: «tener la capacidad de identificar duplicados: a veces, sin darse
cuenta, hacen el mismo oficio dos veces»). Puro.

El criterio es el de «lo parecido antes de crear» de la plataforma (`docs/decisiones.md`, 2026-10-18; minka
`tareas_reglas.parecido`): las palabras significativas del asunto (Jaccard ≥ 0,6) y, si los dos asuntos citan números
distintos (dos oficios, dos leyes), no se parecen. Para un documento se pide además lo que hace de dos oficios EL MISMO:
la misma clase de documento, el mismo destinatario o la misma institución, y que estén cerca en el tiempo (90 días).
Se avisa; nunca se impide: dos oficios iguales a dos entidades distintas, o uno que se reitera, son legítimos.
"""
from __future__ import annotations

import re
from datetime import date

from qillqasqa.servicios.lectura_documental import normalizar, similitud

UMBRAL = 0.6
VENTANA_DIAS = 90
# Lo que se manda: un memorando y un oficio con el mismo asunto no son el mismo documento.
_FAMILIA = (("oficio", "oficio"), ("carta", "carta"), ("memorando", "memorando"), ("informe", "informe"), ("solicitud", "solicitud"))
_REITERA = re.compile(r"^\s*reiter", re.I)


def familia(tipo: str) -> str:
    return next((f for prefijo, f in _FAMILIA if (tipo or "").startswith(prefijo)), tipo or "")


def _cifras(texto: str) -> set[str]:
    return {c.lstrip("0") or "0" for c in re.findall(r"\d{2,}", texto or "")}


def _personas(f: dict) -> set[str]:
    nombres = list(f.get("destinatarios") or []) or [f.get("destinatario") or ""]
    return {normalizar(n) for n in nombres if normalizar(n)}


def _instituciones(f: dict) -> set[str]:
    return {normalizar(i) for i in f.get("instituciones") or [] if normalizar(i)}


def _fecha(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def parecido(a: dict, b: dict) -> float:
    """0 a 1: cuánto se parecen dos documentos (filas de la bandeja o sus campos: tipo, asunto, destinatario(s),
    instituciones, fecha). 0 si no pueden ser el mismo."""
    if familia(a.get("tipo", "")) != familia(b.get("tipo", "")):
        return 0.0
    asunto_a, asunto_b = a.get("asunto") or "", b.get("asunto") or ""
    if bool(_REITERA.search(asunto_a)) != bool(_REITERA.search(asunto_b)):
        return 0.0   # la reiteración de un pedido no es su duplicado
    ca, cb = _cifras(asunto_a), _cifras(asunto_b)
    if ca and cb and ca != cb:
        return 0.0
    if not (_personas(a) & _personas(b) or _instituciones(a) & _instituciones(b)):
        return 0.0
    fa, fb = _fecha(a.get("fecha")), _fecha(b.get("fecha"))
    if fa and fb and abs((fa - fb).days) > VENTANA_DIAS:
        return 0.0
    return similitud(asunto_a, asunto_b)


def en_lista(filas: list[dict], umbral: float = UMBRAL, maximo: int = 3) -> dict[int, list[dict]]:
    """id → los documentos de la lista que parecen el mismo (los más parecidos primero, a lo más `maximo`). Se agrupa
    por destinatario e institución antes de comparar: la bandeja entera no se compara par a par."""
    grupos: dict[str, list[dict]] = {}
    for f in filas:
        for clave in _personas(f) | _instituciones(f):
            grupos.setdefault(clave, []).append(f)
    vistos: set[tuple[int, int]] = set()
    salida: dict[int, list[tuple[float, dict]]] = {}
    for grupo in grupos.values():
        for i, a in enumerate(grupo):
            for b in grupo[i + 1:]:
                par = (min(a["id"], b["id"]), max(a["id"], b["id"]))
                if par in vistos or a["id"] == b["id"]:
                    continue
                vistos.add(par)
                p = parecido(a, b)
                if p >= umbral:
                    salida.setdefault(a["id"], []).append((p, b))
                    salida.setdefault(b["id"], []).append((p, a))
    return {
        i: [{"id": f["id"], "numero_completo": f.get("numero_completo") or "", "asunto": f.get("asunto") or "",
             "fecha": f.get("fecha") or "", "estado": f.get("estado") or "", "parecido": round(p, 2)}
            for p, f in sorted(lista, key=lambda x: -x[0])[:maximo]]
        for i, lista in salida.items()
    }
