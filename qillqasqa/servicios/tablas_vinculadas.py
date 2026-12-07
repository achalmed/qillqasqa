"""LAS TABLAS VINCULADAS A UN CONSOLIDADO (2026-11-12; `documentos.v1.tabla_vinculada`).

Una tabla del cuerpo con el atributo `consolidado` es la SALIDA de un consolidado de Qillqa (tabla `consolidados_documento`
del anfitrión): cuando su configuración cambia, el anfitrión manda el nodo nuevo y aquí se reemplaza el que tenga el mismo
`consolidado`. Lo puro (`tablas_de`, `reemplazar`) se prueba en tests/test_tablas_vinculadas.py; la escritura, por el mismo
camino del guardado (versión, bitácora, PDF) en documentos_contrato.tabla_vinculada.
"""
from __future__ import annotations

import copy

# Firmado (o archivado), lo impreso no cambia solo: la tabla queda como foto.
CONGELADOS = {"FIRMADO", "ENVIADO", "OBSERVADO_ENVIADO", "ARCHIVADO"}


def _vinculo(nodo: dict) -> str:
    return str(((nodo or {}).get("attrs") or {}).get("consolidado") or "")


def tablas_de(cuerpo: dict | None) -> list[dict]:
    """Las tablas vinculadas del cuerpo, en orden: [{consolidado, version}] (puro)."""
    salida: list[dict] = []

    def recorrer(n: dict) -> None:
        if not isinstance(n, dict):
            return
        if n.get("type") == "table" and _vinculo(n):
            salida.append({"consolidado": _vinculo(n), "version": str((n.get("attrs") or {}).get("consolidado_version") or "")})
            return
        for h in n.get("content") or []:
            recorrer(h)

    recorrer(cuerpo or {})
    return salida


# Lo que se elige en el documento sobre la tabla (la hoja de cálculo, 2026-11-12) y que el consolidado no decide: se
# conserva al ponerla al día. En la tabla, sus líneas, estilo y página; en cada columna (emparejada por su rótulo), su
# ancho, su formato y si se suma.
_DE_LA_TABLA = ("lineas", "estilo", "vertical", "horizontal")
_DE_LA_COLUMNA = ("formato", "sumar")


def _texto(n: dict) -> str:
    if n.get("type") == "text":
        return n.get("text") or ""
    return "".join(_texto(h) for h in n.get("content") or [] if isinstance(h, dict))


def conservar_presentacion(viejo: dict, nuevo: dict) -> dict:
    """`nuevo` con la presentación que el documento le dio a `viejo` (puro; `nuevo` ya es una copia)."""
    va = viejo.get("attrs") or {}
    for k in _DE_LA_TABLA:
        if va.get(k) and not (nuevo.get("attrs") or {}).get(k):
            nuevo.setdefault("attrs", {})[k] = va[k]
    filas_v = [f for f in viejo.get("content") or [] if f.get("type") == "tableRow"]
    filas_n = [f for f in nuevo.get("content") or [] if f.get("type") == "tableRow"]
    if not filas_v or not filas_n:
        return nuevo
    por_rotulo: dict[str, dict] = {}
    for c in filas_v[0].get("content") or []:
        por_rotulo.setdefault(_texto(c).strip().lower(), c.get("attrs") or {})
    anchos_n: list = []
    for c in filas_n[0].get("content") or []:
        previa = por_rotulo.get(_texto(c).strip().lower()) or {}
        copiar = {k: previa[k] for k in (*_DE_LA_COLUMNA, "colwidth") if previa.get(k)}
        if copiar:
            c["attrs"] = {**(c.get("attrs") or {}), **copiar}
        anchos_n.append((c.get("attrs") or {}).get("colwidth"))
    # El ancho va en todas las celdas de la columna (como lo deja el editor al arrastrar).
    if any(anchos_n):
        for f in filas_n[1:]:
            for k, c in enumerate(f.get("content") or []):
                if k < len(anchos_n) and anchos_n[k] and int((c.get("attrs") or {}).get("colspan") or 1) == 1:
                    c.setdefault("attrs", {})["colwidth"] = anchos_n[k]
    return nuevo


def _clave(texto: str) -> str:
    """El texto sin mayúsculas, tildes ni espacios: dos celdas con la misma clave dicen lo mismo."""
    import unicodedata

    sin = "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))
    return "".join(sin.lower().split())


def conservar_correcciones(viejo: dict, nuevo: dict) -> dict:
    """Las correcciones hechas a mano en el documento que el consolidado no trae (2026-11-12, Edison: los nombres de lugares
    del cuadro del oficio de los 33 CUI, corregidos durante el día, volvieron en minúscula al vincularlo): si una celda nueva
    dice lo mismo que una de la misma columna del documento salvo mayúsculas, tildes o espacios, se queda la del documento
    (con su formato). `nuevo` ya es una copia (puro)."""
    filas_v = [f for f in viejo.get("content") or [] if f.get("type") == "tableRow"]
    filas_n = [f for f in nuevo.get("content") or [] if f.get("type") == "tableRow"]
    if not filas_v or not filas_n:
        return nuevo
    rot_v = [_texto(c).strip().lower() for c in filas_v[0].get("content") or []]
    rot_n = [_texto(c).strip().lower() for c in filas_n[0].get("content") or []]
    previas: dict[str, dict[str, dict]] = {}
    for f in filas_v[1:]:
        for k, c in enumerate(f.get("content") or []):
            if k < len(rot_v):
                t = _texto(c)
                if t.strip():
                    previas.setdefault(rot_v[k], {}).setdefault(_clave(t), c)
    for f in filas_n[1:]:
        for k, c in enumerate(f.get("content") or []):
            if k >= len(rot_n) or rot_n[k] not in previas:
                continue
            t = _texto(c)
            previa = previas[rot_n[k]].get(_clave(t)) if t.strip() else None
            if previa is not None and _texto(previa) != t:
                c["content"] = copy.deepcopy(previa.get("content") or [])
    # Lo escrito donde el consolidado no tiene dato (2026-11-12, Edison: los distritos de tres CUI del oficio de los 33, que
    # la ficha no trae, volvían a «—» en cada puesta al día): la misma fila (su registro, o su CUI) y la misma columna (su
    # rótulo); si el consolidado SÍ trae un dato, manda el consolidado.
    previas_fila: dict[str, dict] = {}
    for f in filas_v[1:]:
        for k in _ids_fila(f, rot_v):
            previas_fila.setdefault(k, f)
    for f in filas_n[1:]:
        vieja = next((previas_fila[k] for k in _ids_fila(f, rot_n) if k in previas_fila), None)
        if vieja is None:
            continue
        celdas_v = vieja.get("content") or []
        for k, c in enumerate(f.get("content") or []):
            if k >= len(rot_n) or not sin_dato(_texto(c)) or rot_n[k] not in rot_v:
                continue
            j = rot_v.index(rot_n[k])
            if j < len(celdas_v) and not sin_dato(_texto(celdas_v[j])):
                c["content"] = copy.deepcopy(celdas_v[j].get("content") or [])
    return nuevo


SIN_DATO = {"", "—", "–", "-", "s/d", "sin dato"}


def sin_dato(texto: str) -> bool:
    """La celda que el consolidado deja sin dato («—» o vacía)."""
    return texto.strip().lower() in SIN_DATO


def _ids_fila(fila: dict, rotulos: list[str]) -> list[str]:
    """Quién es la fila: su `registro` del consolidado y su CUI (la columna «código…», «clave…» o «CUI…»); con las dos, una
    tabla de antes (sin registro) también se empareja."""
    salida = []
    registro = str((fila.get("attrs") or {}).get("registro") or "")
    if registro:
        salida.append("r:" + registro)
    celdas = fila.get("content") or []
    for k, r in enumerate(rotulos):
        if r.startswith(("código", "codigo", "clave", "cui")) and k < len(celdas):
            t = _texto(celdas[k]).strip()
            if t and not sin_dato(t):
                salida.append("c:" + t)
            break
    return salida


def reemplazar(cuerpo: dict | None, nodo: dict, adoptar: bool = False) -> tuple[dict, int, bool]:
    """El cuerpo con cada tabla del mismo `consolidado` cambiada por `nodo` (puro) → (cuerpo, cuántas, si cambió algo).
    El título y la fuente que alguien escribió en la tabla del documento se conservan si el nodo no trae los suyos. Con
    `adoptar` (el oficio con varios CUI nace con su cuadro como foto) y sin ninguna del mismo consolidado, la PRIMERA tabla
    sin vínculo pasa a ser esta."""
    cid = _vinculo(nodo)
    if not cid:
        return copy.deepcopy(cuerpo or {}), 0, False
    n_reemplazos = 0
    cambio = False
    suelta = adoptar and not any(t["consolidado"] == cid for t in tablas_de(cuerpo))

    def recorrer(n):
        nonlocal n_reemplazos, cambio, suelta
        if not isinstance(n, dict):
            return n
        es_la_suelta = suelta and n.get("type") == "table" and not _vinculo(n)
        if es_la_suelta:
            suelta = False
        if n.get("type") == "table" and (_vinculo(n) == cid or es_la_suelta):
            n_reemplazos += 1
            nuevo = copy.deepcopy(nodo)
            viejo = n.get("attrs") or {}
            for k in ("titulo", "fuente"):
                if not (nuevo.get("attrs") or {}).get(k) and viejo.get(k):
                    nuevo.setdefault("attrs", {})[k] = viejo[k]
            conservar_presentacion(n, nuevo)
            conservar_correcciones(n, nuevo)
            if nuevo != n:
                cambio = True
            return nuevo
        if n.get("content"):
            return {**n, "content": [recorrer(h) for h in n["content"]]}
        return n

    salida = recorrer(copy.deepcopy(cuerpo or {}))
    return salida, n_reemplazos, cambio
