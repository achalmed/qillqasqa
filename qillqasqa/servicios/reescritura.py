"""Reescribir en un documento la fecha, la hora o el tema de una reunión que cambió (2026-12-15).

La Agenda (minka/reemplazo.py) dice qué texto del documento ya no vale («sábado 19 de diciembre de 2026», «a las
9:00 a. m.», «Foro») y qué diría ahora; la persona lo ve y lo corrige antes de aplicarlo. Aquí se busca cada par
`{de, a}` en los datos (asunto, referencia…) y en el cuerpo TipTap, párrafo por párrafo, aunque el texto esté partido en
trozos con formato distinto («el **sábado 19** de diciembre»): lo nuevo toma el formato del primer trozo. `reescribir`
es pura: devuelve los datos y el cuerpo nuevos y la vista previa (antes y después de cada párrafo o dato tocado). Lo
aplica `api/reemplazo.py` por el MISMO camino que el editor (`PUT /api/documentos/{id}`: versión, firma, compilación).
"""

import contextvars
import copy
from collections import Counter

# Mientras se aplica una reescritura pedida «sin avisar» (o de una actividad reservada): la firma que se anula no se
# anuncia en el chat ni en Telegram (`firma.anular_firma` lo lee). Lo demás (bitácora, tareas) sigue igual.
CALLADO: contextvars.ContextVar[bool] = contextvars.ContextVar("qillqa_reescritura_callada", default=False)

# Los datos que se imprimen con texto libre y pueden nombrar la reunión. Los demás (destinatario, copias, número) no
# se tocan: un cambio de convocados es otro documento.
CAMPOS_TEXTO = ("asunto", "referencia", "anexo")


def _limpios(reemplazos: list[dict]) -> list[tuple[str, str]]:
    salida, vistos = [], set()
    for r in reemplazos or []:
        de, a = str(r.get("de") or ""), str(r.get("a") or "")
        if de.strip() and de != a and de not in vistos:
            vistos.add(de)
            salida.append((de, a))
    # Lo más largo primero: «sábado 19 de diciembre de 2026» antes que «19 de diciembre».
    return sorted(salida, key=lambda p: -len(p[0]))


def _en_texto(texto: str, pares, cuenta: Counter) -> str:
    for de, a in pares:
        n = texto.count(de)
        if n:
            cuenta[de] += n
            texto = texto.replace(de, a)
    return texto


def _texto_de_bloque(hijos: list) -> str:
    return "".join(h.get("text") or "" for h in hijos if isinstance(h, dict) and h.get("type") == "text")


def _corridas(hijos: list) -> list[list[int]]:
    """Índices de los nodos de texto seguidos (una referencia o un salto de línea corta la corrida)."""
    corridas, actual = [], []
    for i, h in enumerate(hijos):
        if isinstance(h, dict) and h.get("type") == "text":
            actual.append(i)
        elif actual:
            corridas.append(actual)
            actual = []
    if actual:
        corridas.append(actual)
    return corridas


def _reemplazar_en_corrida(hijos: list, idx: list[int], de: str, a: str) -> int:
    """Reemplaza `de` en la corrida de nodos `idx` (texto unido). Lo nuevo queda en el nodo donde empieza cada
    aparición, con su formato; lo cubierto en los siguientes se quita. Devuelve cuántas reemplazó."""
    n = 0
    while True:
        textos = [hijos[i].get("text") or "" for i in idx]
        unido = "".join(textos)
        pos = unido.find(de)
        if pos < 0:
            return n
        fin = pos + len(de)
        inicio_nodo = 0
        for k, t in enumerate(textos):
            ini, fn = inicio_nodo, inicio_nodo + len(t)
            if fn <= pos or ini >= fin:
                inicio_nodo = fn
                continue
            a_ini, a_fin = max(pos, ini) - ini, min(fin, fn) - ini
            primero = ini <= pos < fn
            hijos[idx[k]]["text"] = t[:a_ini] + (a if primero else "") + t[a_fin:]
            inicio_nodo = fn
        n += 1


def _bloques(nodo: dict):
    """Los bloques con texto en línea (párrafos, encabezados, celdas…), en orden."""
    hijos = nodo.get("content") or []
    if any(isinstance(h, dict) and h.get("type") == "text" for h in hijos):
        yield nodo
        return
    for h in hijos:
        if isinstance(h, dict):
            yield from _bloques(h)


def reescribir(campos: dict, cuerpo: dict, reemplazos: list[dict]) -> dict:
    """{campos, cuerpo, vista: [{donde, antes, despues}], aplicados: {de: n}, no_encontrados: [de], cambia}. Pura: no
    toca lo que recibe."""
    pares = _limpios(reemplazos)
    cuenta: Counter = Counter()
    campos_n = dict(campos or {})
    vista = []
    for clave in CAMPOS_TEXTO:
        v = campos_n.get(clave)
        if isinstance(v, str) and v:
            nuevo = _en_texto(v, pares, cuenta)
            if nuevo != v:
                campos_n[clave] = nuevo
                vista.append({"donde": clave, "antes": v, "despues": nuevo})
    cuerpo_n = copy.deepcopy(cuerpo or {})
    for i, bloque in enumerate(_bloques(cuerpo_n)):
        hijos = bloque.get("content") or []
        antes = _texto_de_bloque(hijos)
        for de, a in pares:
            for corrida in _corridas(hijos):
                cuenta[de] += _reemplazar_en_corrida(hijos, corrida, de, a)
        bloque["content"] = [h for h in hijos if not (isinstance(h, dict) and h.get("type") == "text" and not h.get("text"))]
        despues = _texto_de_bloque(bloque["content"])
        if despues != antes:
            vista.append({"donde": f"párrafo {i + 1}", "antes": antes, "despues": despues})
    return {"campos": campos_n, "cuerpo": cuerpo_n, "vista": vista, "aplicados": dict(cuenta),
            "no_encontrados": [de for de, _ in pares if not cuenta.get(de)], "cambia": bool(vista)}


# --- El oficio que precisa o deja sin efecto lo ya entregado ---------------------------------------------------------

MODOS = {"precisa": "precisa", "deja_sin_efecto": "deja sin efecto"}
_DESTINATARIO = ("destinatario_tratamiento", "destinatario_nombre", "destinatario_cargo", "destinatario_institucion",
                 "destinatario_lugar")


def _parrafo(texto: str) -> dict:
    return {"type": "paragraph", "content": [{"type": "text", "text": texto}]} if texto else {"type": "paragraph"}


def oficio_que_precisa(modo: str, mostrado: str, campos_origen: dict, detalle: str) -> tuple[dict, dict]:
    """(campos, cuerpo) del borrador que precisa o deja sin efecto el documento `mostrado` ya entregado: el mismo
    destinatario, la referencia a aquel y un cuerpo breve que la persona completa. No inventa la fecha ni el tema: los
    lleva `detalle` (lo que dice ahora la agenda). El motivo interno del cambio no se escribe en el oficio. Pura."""
    if modo not in MODOS:
        raise ValueError("Modo desconocido: «precisa» o «deja_sin_efecto».")
    campos = {k: campos_origen[k] for k in _DESTINATARIO if campos_origen.get(k)}
    campos["referencia"] = mostrado
    asunto_origen = str(campos_origen.get("asunto") or "").strip()
    if modo == "precisa":
        campos["asunto"] = f"Precisión sobre {asunto_origen[:1].lower() + asunto_origen[1:]}" if asunto_origen \
            else f"Precisión sobre el {mostrado}"
        primero = (f"Me dirijo a usted, en atención al documento de la referencia, para precisarle que {detalle.strip()}"
                   if detalle.strip() else "Me dirijo a usted, en atención al documento de la referencia, para precisarle que ")
    else:
        campos["asunto"] = f"Se deja sin efecto el {mostrado}"
        primero = ("Me dirijo a usted para comunicarle que queda sin efecto el documento de la referencia"
                   + (f", {detalle.strip()}" if detalle.strip() else "") + ".")
    return campos, {"type": "doc", "content": [_parrafo(primero)]}
