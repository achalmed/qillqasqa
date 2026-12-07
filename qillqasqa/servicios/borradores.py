"""Descarte de borradores vacíos.

Abrir «Nuevo documento» y no escribir nada NO debe dejar basura: un
borrador que nunca recibió número, sigue en BORRADOR y no tiene datos ni
cuerpo se considera descartable y se elimina al listar la bandeja.

2026-10-22 (Edison: «entro, edito, salgo y no se había guardado como borrador»): la purga se llevaba borradores
del Formato Word con texto. Miraba solo cinco campos y el cuerpo guardado, no el borrador vivo de la edición
simultánea (`borrador`, lo que escribe el servidor compartido antes del guardado) ni lo ya guardado alguna vez
(`version_contenido`), y corría en el mismo instante en que la pestaña que se cerraba guardaba (el GET de la
bandeja leía la fila vacía y la borraba aunque el PUT llegara después). Ahora un borrador solo se descarta si
nadie lo tocó en `GRACIA` y no tiene nada en ninguno de esos tres lugares.
"""

import shutil
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import Adjunto, Documento, Evento, VersionDocumento
from qillqasqa.servicios.carpetas import carpeta

_CAMPOS_CONTENIDO = ("asunto", "destinatario_nombre", "para", "de", "referencia", "sumilla", "sumilla_solicito", "organo")
# Un borrador creado o tocado hace menos que esto no se descarta: alguien puede estar escribiéndolo.
GRACIA = timedelta(hours=12)


def _cuerpo_tiene_texto(cuerpo: dict) -> bool:
    """True si el cuerpo TipTap contiene algún texto real."""
    pila = [cuerpo]
    while pila:
        n = pila.pop()
        if isinstance(n, dict):
            if n.get("type") == "text" and (n.get("text") or "").strip():
                return True
            pila.extend(n.get("content", []) or [])
    return False


def _con_datos(campos: dict | None) -> bool:
    c = campos or {}
    return any(str(c.get(k) or "").strip() for k in _CAMPOS_CONTENIDO)


def sin_contenido(doc: Documento) -> bool:
    """Un borrador que nadie llenó: sin asunto, destinatario, referencia ni texto, ni guardado ni en la edición
    simultánea. No se muestra en la bandeja (Edison 2026-10-26: «no debe aparecer el borrador si no se hizo ningún
    cambio; para que quede como borrador debe haber información, al menos un asunto o unas letras»). Pura."""
    if doc.origen != "qillqa" or doc.numero is not None or doc.estado != "BORRADOR":
        return False
    if (doc.version_contenido or 0) > 0:
        return False
    vivo = doc.borrador or {}
    if _con_datos(vivo.get("campos")) or _cuerpo_tiene_texto(vivo.get("cuerpo") or {}):
        return False
    return not _con_datos(doc.campos) and not _cuerpo_tiene_texto(doc.cuerpo or {})


def es_vacio(doc: Documento, ahora: datetime | None = None) -> bool:
    """Sin contenido y sin tocar en `GRACIA`: se elimina. Antes de eso solo se oculta (`sin_contenido`)."""
    if not sin_contenido(doc):
        return False
    ahora = ahora or datetime.now(timezone.utc)
    tocado = max((t for t in (doc.creado_en, doc.actualizado_en, doc.borrador_en) if t is not None), default=None)
    return tocado is not None and ahora - tocado >= GRACIA


async def purgar_vacios(
    sesion: AsyncSession, docs: list[Documento]
) -> list[Documento]:
    """Elimina los borradores vacíos de la lista y devuelve los vivos."""
    vivos, borrar = [], []
    ahora = datetime.now(timezone.utc)
    for d in docs:
        (borrar if es_vacio(d, ahora) else vivos).append(d)
    for d in borrar:
        dir_doc = carpeta(d)
        if dir_doc and dir_doc.exists():
            shutil.rmtree(dir_doc, ignore_errors=True)
        # Borrar primero las filas hijas (el borrador ya tiene el evento
        # "creado") para no violar la llave foránea.
        for tabla in (VersionDocumento, Evento, Adjunto):
            await sesion.execute(delete(tabla).where(tabla.documento_id == d.id))
        await sesion.delete(d)
    if borrar:
        await sesion.commit()
    return vivos
