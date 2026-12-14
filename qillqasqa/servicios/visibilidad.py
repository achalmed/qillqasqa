"""Quién ve cada documento: una sola regla (2026-10-29).

Hasta hoy la única restricción era «oculto» (solo el administrador lo ve), escrita a mano en unos veinticinco
lugares. Edison pidió además borradores PRIVADOS: «como los borradores salen primero en la bandeja, estorbaban a los
demás para llegar a los documentos ya generados». El interruptor del documento, encendido (lo predeterminado), lo
muestra a todos; apagado, solo a su autor. Al recibir número, o al pasar a revisión (el revisor tiene que verlo), lo
ven todos y ya no se puede ocultar.

    visible_para(doc, usuario)   la regla, para un documento ya leído
    condicion(usuario)           la misma regla como condición SQL (listados)
    publico()                    lo que ve cualquiera, sin cuenta: contratos con otros módulos, mapa, sincronía global

Un privado lo ven su autor (`creado_por`) y su responsable (a quien se le encargó); nadie más, tampoco el
administrador en la bandeja: así lo pidió Edison («solo lo ve su autor»). El administrador sigue viendo lo oculto.

Un privado se puede COMPARTIR con algunas personas (2026-12-11, Edison: «agregar a usuarios para que me revisen, solo a
algunos, para que visualicen y editen sin antes publicar a todos; para trabajar en grupos»): `privado_con` guarda sus
cuentas y para ellas el borrador es uno más, lo abren y lo editan. Solo el autor decide con quién; los invitados no
pueden sumar a otros ni mostrarlo a todos. Al numerarlo o pasarlo a revisión lo ven todos, como siempre.

Lo PERSONAL (2026-11-18, servicios/personal.py) va antes que todo: solo lo ve el dueño del espacio personal, con número
o sin él, y nadie más (tampoco el administrador). Y no se mezcla: el filtro en la raíz (servicios/personal.py) lo deja fuera
de toda consulta de la entidad, también para el dueño; dentro del espacio personal, solo existe lo personal. Para lo que ve
cualquiera (`publico`: contratos, avisos, Mapa, sincronía) lo personal no existe.
"""

from sqlalchemy import and_, false, or_, true

from qillqasqa.modelos import Documento
from qillqasqa.servicios import personal as _personal

# Los estados en que un documento sin número puede ser privado: el borrador. En revisión u observado ya lo tiene que
# ver quien revisa.
ESTADOS_PRIVABLES = frozenset({"BORRADOR"})


def es_privado(doc: Documento) -> bool:
    """¿Rige ahora la privacidad? Marcado, sin número y en borrador."""
    return bool(getattr(doc, "privado", False)) and doc.numero is None and doc.estado in ESTADOS_PRIVABLES


def es_suyo(doc: Documento, usuario) -> bool:
    uid = getattr(usuario, "id", None)
    return uid is not None and uid in (doc.creado_por, doc.responsable_id)


def compartido_con(doc: Documento) -> list[int]:
    """Las cuentas con las que el autor comparte el borrador privado (sin repetir, sin el autor)."""
    vistos: list[int] = []
    for x in getattr(doc, "privado_con", None) or []:
        if isinstance(x, int) and not isinstance(x, bool) and x != doc.creado_por and x not in vistos:
            vistos.append(x)
    return vistos


def lo_ve(doc: Documento, usuario) -> bool:
    """¿Entra esta cuenta a un borrador privado? Su autor, su responsable y aquellos con quienes se comparte."""
    return es_suyo(doc, usuario) or getattr(usuario, "id", None) in compartido_con(doc)


def puede_compartir(doc: Documento, usuario) -> bool:
    """Elegir con quién se comparte es solo de su autor, y solo mientras el borrador sea privable."""
    return puede_privar(doc, usuario)[0]


def visible_para(doc: Documento, usuario) -> bool:
    if _personal.es_personal(doc):
        return _personal.es_dueno(usuario)
    if doc.oculto and getattr(usuario, "rol", "") != "administrador":
        return False
    return not es_privado(doc) or lo_ve(doc, usuario)


def puede_privar(doc: Documento, usuario) -> tuple[bool, str]:
    """¿Puede esta persona volverlo privado? Solo su autor, solo un borrador del sistema sin número."""
    if _personal.es_personal(doc):
        return False, "Un documento personal ya lo ve solo su dueño."
    if doc.origen != "qillqa" or doc.numero is not None or doc.estado not in ESTADOS_PRIVABLES:
        return False, "Solo un borrador sin número puede ser privado; numerado o en revisión, lo ven todos."
    if getattr(usuario, "id", None) != doc.creado_por:
        return False, "Solo su autor puede volverlo privado."
    return True, ""


def _privado_vigente():
    return and_(Documento.privado.is_(True), Documento.numero.is_(None), Documento.estado.in_(ESTADOS_PRIVABLES))


def condicion(usuario):
    """La regla como condición SQL para `select(Documento).where(...)`."""
    uid = getattr(usuario, "id", None)
    oculto = true() if getattr(usuario, "rol", "") == "administrador" else Documento.oculto.is_(False)
    # `@>` sobre el jsonb: la lista de invitados contiene esta cuenta.
    suyo = or_(Documento.creado_por == uid, Documento.responsable_id == uid,
               Documento.privado_con.contains([uid])) if uid is not None else false()
    # Lo personal no hace falta nombrarlo: el filtro en la raíz (servicios/personal.py) ya lo deja fuera de la entidad y,
    # dentro del espacio personal, deja solo lo personal (que nunca es oculto ni privado).
    return and_(oculto, or_(~_privado_vigente(), suyo))


def condicion_personal(usuario):
    """La lista del espacio personal: sus documentos, solo para su dueño; para cualquier otra cuenta, nada."""
    return Documento.personal.is_(True) if _personal.es_dueno(usuario) else false()


def publico():
    """Lo que puede ver cualquiera de la entidad: ni oculto ni privado."""
    return and_(Documento.personal.is_(False), Documento.oculto.is_(False), ~_privado_vigente())


def es_publico(doc: Documento) -> bool:
    return not _personal.es_personal(doc) and not doc.oculto and not es_privado(doc)
