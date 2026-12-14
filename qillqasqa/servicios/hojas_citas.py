"""Las citas a documentos de una hoja SIGUEN al documento (2026-12-11).

Edison, con la matriz de la Semana de Representación: «ese PDF debe compilarse automáticamente a medida que yo voy
avanzando […] cuando convierta en oficial el borrador, el PDF debe compilarse y actualizarse con el dato correcto».

Una cita enlazada a un documento (el nodo `referencia` del editor, `tipo: documento`) guarda a cuál apunta. Aquí se decide
qué dice HOY: mientras el documento es borrador, «#586»; cuando recibe su número, «OF-0284». La hoja guardada no se
reescribe: el texto vigente se calcula al abrirla y al componer su PDF (servicios/hojas.py), y el PDF se arma de nuevo
solo cuando un documento citado recibe su número.

Tres formas, y cada cita conserva la suya:
- corta («#586» → «OF-0284»), para cuadros y calendarios;
- corta con la palabra («Borrador #586» → «OF-0284»), donde el lector no conoce el «#»;
- larga («Oficio (borrador)» → «Oficio N°0284-2026-2027-…»), la que inserta el autocompletado.
Un texto que no es ninguna de las tres lo escribió la persona y no se toca.

Además dice si el documento YA SALIÓ (2026-12-13, Edison con la matriz: «los oficios enviados, que se marquen con verde o
un check»): la cita de un documento enviado lleva `enviado` en sus atributos, y con eso el editor y el PDF la pintan en
verde con su visto. Es un dato de hoy, como el texto: se pone y se quita al abrir la hoja, nunca lo escribe la persona.

Este módulo es puro: no lee la base (lo hace servicios/hojas.py).
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass

# «#586», «OF-0284», «OM-0019», «JPOF-0003».
_CORTA = re.compile(r"^(#\d+|[A-ZÑ]{1,8}-\d{3,6})$")
_CON_PALABRA = re.compile(r"^Borrador #\d+$")
# Lo que el autocompletado pone de un borrador («Oficio (borrador)»; servicios/numeracion.py).
_LARGA_DE_BORRADOR = re.compile(r"\(borrador\)$")


@dataclass(frozen=True)
class Cita:
    """Lo que un documento citado dice hoy de sí mismo."""

    corta: str
    larga: str
    numerado: bool
    enviado: bool = False


# Lo que cuenta como enviado: salió de la entidad (una observación posterior al envío no lo devuelve). Un archivado no:
# también se archiva el número que nunca salió.
ESTADOS_ENVIADO = frozenset({"ENVIADO", "OBSERVADO_ENVIADO"})
# El atributo de la cita y lo que vale cuando el documento ya salió.
ENVIADO = "enviado"
SI = "1"


def salio(estado: str | None) -> bool:
    return (estado or "") in ESTADOS_ENVIADO


def enviada(nodo: dict) -> bool:
    """¿La cita es de un documento que ya salió? (lo que lee quien la pinta: el serializador del PDF)."""
    attrs = nodo.get("attrs") or {}
    return attrs.get("tipo") == "documento" and bool(str(attrs.get(ENVIADO) or "").strip())


def corta(doc_id: int, serie: str | None, numero: int | None) -> str:
    """«OF-0284» si ya tiene número; «#586», el borrador (como se nombra un borrador en todo Qillqa)."""
    return f"{serie}-{numero:04d}" if numero is not None and serie else f"#{doc_id}"


def _es_cita(nodo: dict) -> int | None:
    if nodo.get("type") != "referencia":
        return None
    attrs = nodo.get("attrs") or {}
    ident = str(attrs.get("id") or "").strip()
    return int(ident) if attrs.get("tipo") == "documento" and ident.isdigit() else None


def _recorrer(nodo):
    if isinstance(nodo, dict):
        yield nodo
        for hijo in nodo.get("content") or []:
            yield from _recorrer(hijo)
    elif isinstance(nodo, list):
        for hijo in nodo:
            yield from _recorrer(hijo)


def citados(cuerpo: dict | None) -> set[int]:
    """Los documentos que la hoja cita con una cita enlazada."""
    return {doc_id for nodo in _recorrer(cuerpo or {}) if (doc_id := _es_cita(nodo)) is not None}


def texto_al_dia(texto: str, cita: Cita) -> str:
    """Lo que la cita debe decir hoy, en la forma en que está escrita."""
    limpio = (texto or "").strip()
    if _CORTA.match(limpio):
        return cita.corta
    if _CON_PALABRA.match(limpio):
        return cita.corta if cita.numerado else texto
    if cita.numerado and _LARGA_DE_BORRADOR.search(limpio):
        return cita.larga
    return texto


def al_dia(cuerpo: dict | None, citas: dict[int, Cita]) -> tuple[dict, bool]:
    """El cuerpo con sus citas al día y si alguna cambió. No toca el que recibe; sin cambios, devuelve el mismo."""
    if not cuerpo or not citas:
        return cuerpo or {}, False
    nuevo = copy.deepcopy(cuerpo)
    cambio = False
    for nodo in _recorrer(nuevo):
        doc_id = _es_cita(nodo)
        if doc_id is None or doc_id not in citas:
            continue
        antes = str(nodo["attrs"].get("texto") or "")
        ahora = texto_al_dia(antes, citas[doc_id])
        if ahora != antes:
            nodo["attrs"]["texto"] = ahora
            cambio = True
        # El visto de enviado: se pone y se QUITA (la hoja pudo guardarse con él y el documento, volver atrás).
        marca = SI if citas[doc_id].enviado else ""
        if str(nodo["attrs"].get(ENVIADO) or "") != marca:
            if marca:
                nodo["attrs"][ENVIADO] = marca
            else:
                nodo["attrs"].pop(ENVIADO, None)
            cambio = True
    return (nuevo, True) if cambio else (cuerpo, False)


def firma(cuerpo: dict | None) -> str:
    """Con qué citas se compuso un PDF («586=OF-0284|601=OF-0280✓», el visto en las enviadas): si la de hoy es otra, ese
    PDF ya no está al día."""
    pares = sorted({(doc_id, str((nodo.get("attrs") or {}).get("texto") or "") + ("✓" if enviada(nodo) else ""))
                    for nodo in _recorrer(cuerpo or {}) if (doc_id := _es_cita(nodo)) is not None})
    return "|".join(f"{doc_id}={texto}" for doc_id, texto in pares)
