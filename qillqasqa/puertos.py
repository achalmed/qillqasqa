"""Lo que Qillqasqa (Gestión documental, Proyectos de ley y Semana de representación) pide a la plataforma, en un solo
lugar (fase 10.2b, Q4c, 2026-10-21), como la Mesa de Partes (servicios/punku_puertos.py).

Qillqasqa ya no lee las tablas de cuentas, personas ni instituciones: las pide por el contrato de Tiqsi.

- «identidad.v1» (la necesita): los nombres de las cuentas, una cuenta por su id (con los campos que se leían de la
  fila: id, nombre_usuario, nombre_completo, nombres, cargo, dni, rol, activo) y las activas.
- «pegado.v1» (la necesita para pegar): leer un bloque pegado (`interpretar`, `formatos`), compararlo con lo actual
  (`comparar`) y dejar su constancia (`constancia`, que da su id);
- «biblioteca.v1» (la aprovecha): las rutas del espacio de trabajo (Calibre, datafw), un libro de Calibre, una obra de
  Zotero y la búsqueda de obras; sin ella, las fuentes enlazadas se ven con su clave, no se ofrecen notas normativas
  y no se citan obras;
- «directorio.v1» (la aprovecha): las instituciones (el ámbito de un documento, la institución destino), las fichas de
  personas, la institución por su nombre, lo citable y las personas por su nombre; sin él, nada se reconoce (un
  documento es externo, no hay a quién citar ni con quién comparar); y los contactos con su organización y su lugar,
  para la matriz de seguimiento (sin ellos, la matriz no sabe a quién de cada organización se envió).
- «redaccion.v1» (la aprovecha, 2026-12-07): de cada documento, si su aviso sigue en el grupo de Telegram, si lo tuvo
  y se quitó, o si nunca salió (`copias_telegram`); sin ella, la bandeja no pinta esa marca (no dice «sin copia»).
"""
from __future__ import annotations

import logging
from types import SimpleNamespace

from tiqsi.modulo import Perezosa
from qillqasqa.servicios.personal import opcional

identidad = Perezosa("identidad.v1")
pegado = Perezosa("pegado.v1")
log = logging.getLogger("qillqa.documentos")


# --- las cuentas ------------------------------------------------------------------------------------------------


def _cuenta(c: dict) -> SimpleNamespace:
    """Una cuenta de «identidad.v1» con los nombres de campo de la fila de antes (`nombre_usuario`)."""
    return SimpleNamespace(**c, nombre_usuario=c["usuario"])


async def nombres_de(ids=None) -> dict[int, str]:
    """{id: nombre completo} de las cuentas pedidas (las que existen); sin `ids`, de todas."""
    ids = None if ids is None else {int(x) for x in ids if x}
    if ids is not None and not ids:
        return {}
    return {c["id"]: c["nombre_completo"] for c in await identidad.cuentas() if ids is None or c["id"] in ids}


async def cuenta(uid: int | None) -> SimpleNamespace | None:
    """La cuenta `uid`, o None si no existe."""
    if not uid:
        return None
    c = await identidad.cuenta(int(uid))
    return _cuenta(c) if c else None


async def cuentas(solo_activas: bool = False) -> list[SimpleNamespace]:
    """Todas las cuentas (o solo las activas), en orden de id."""
    return [_cuenta(c) for c in await identidad.cuentas() if c["activo"] or not solo_activas]


# --- el directorio ---------------------------------------------------------------------------------------------


def _directorio():
    return opcional("directorio.v1")


async def instituciones() -> list[SimpleNamespace]:
    """Todas las instituciones ({id, nombre, siglas, parent_id, activo, tipo}), en el orden de la base."""
    d = _directorio()
    return [SimpleNamespace(**i) for i in await d.instituciones()] if d is not None else []


async def personas(ids) -> dict[int, SimpleNamespace]:
    """{id: persona} (nombre, cargo, tratamiento, institución…) de las que existen."""
    ids = {int(x) for x in ids or () if x}
    d = _directorio()
    if not ids or d is None:
        return {}
    return {int(k): SimpleNamespace(**v) for k, v in (await d.fichas(personas=ids))["personas"].items()}


async def instituciones_por_id(ids) -> dict[int, SimpleNamespace]:
    """{id: institución} ({id, nombre, siglas, ruc, activo}) de las que existen."""
    ids = {int(x) for x in ids or () if x}
    d = _directorio()
    if not ids or d is None:
        return {}
    return {int(k): SimpleNamespace(**v) for k, v in (await d.fichas(instituciones=ids))["instituciones"].items()}


async def institucion_por_texto(texto: str) -> SimpleNamespace | None:
    d = _directorio()
    i = await d.institucion_por_texto(texto) if d is not None else None
    return SimpleNamespace(**i) if i else None


async def buscar(palabra: str, limite: int = 200) -> dict:
    d = _directorio()
    return await d.buscar(palabra, limite) if d is not None else {"instituciones": [], "personas": []}


async def reconocer(nombre: str = "", institucion: str = "", persona_id: int | None = None,
                    institucion_id: int | None = None) -> dict | None:
    """La persona y la institución del destinatario según el Directorio («directorio.v1».reconocer, 2026-11-12):
    {persona, institucion, motivo}. None sin Directorio o con uno que aún no lo ofrece (quien llama sigue como antes)."""
    d = _directorio()
    f = getattr(d, "reconocer", None) if d is not None else None
    if f is None:
        return None
    try:
        return await f(nombre, institucion, persona_id, institucion_id)
    except AttributeError:
        return None


async def personas_por_nombre(nombres) -> list[dict]:
    d = _directorio()
    return await d.personas_por_nombre(nombres) if d is not None and nombres else []


async def diputados() -> list[str]:
    d = _directorio()
    return await d.diputados() if d is not None else []


async def contactos(usuario_id: int | None = None) -> list[dict]:
    """Los contactos activos con su organización, institución, lugar y si la cuenta los destaca (la matriz de
    seguimiento, 2026-10-30); sin Directorio (o uno que aún no los da), ninguno."""
    d = _directorio()
    if d is None or not hasattr(d, "contactos"):
        return []
    return await d.contactos(usuario_id)


# --- la biblioteca y Zotero -------------------------------------------------------------------------------------


def workspace():
    """`core/env.py` del espacio de trabajo (rutas de Calibre y datafw), o None (sin biblioteca o fuera de él)."""
    b = opcional("biblioteca.v1")
    return b.workspace() if b is not None else None


def libro(calibre_id: int) -> dict | None:
    b = opcional("biblioteca.v1")
    return b.libro(calibre_id) if b is not None else None


def obra(key: str) -> dict | None:
    b = opcional("biblioteca.v1")
    return b.obra(key) if b is not None else None


def buscar_obras(q: str, limite: int) -> list[dict]:
    b = opcional("biblioteca.v1")
    return b.buscar_obras(q, limite) if b is not None else []


# --- el chat: ¿el aviso de cada documento sigue en el grupo de Telegram? (2026-12-07) ----------------------------


async def copias_telegram(entidades) -> dict[str, list[dict]] | None:
    """{entidad: [copia]} de lo que el chat publicó en el grupo, en UNA sola lectura para toda la bandeja.

    El 2026-12-07, en Telegram Desktop, la casilla de moderación «Delete all from …» borró TODOS los mensajes del bot
    y nadie supo de qué documentos se había ido el aviso. Esto trae ese dato a la lista, como ya lo hace la Mesa de
    Partes (`punku/puertos.py`). Cada copia: {mensaje_id, canal_id, tema, copia_id, enviado_en, quitado_en}.

    `None` (no `{}`) cuando el chat no puede contestar: sin «redaccion.v1», sin esa operación todavía o si falla. La
    lista lo distingue a propósito: `{}` significa «ninguno de estos salió al grupo», y `None`, «no se sabe», que se
    pinta sin marca y sin hueco en la fila."""
    claves = [str(e) for e in entidades or () if e]
    if not claves:
        return {}
    try:
        redaccion = opcional("redaccion.v1")
    except Exception:  # noqa: BLE001 — sin anfitrión montado (una prueba, la ventana suelta): no se sabe, y ya
        return None
    if redaccion is None or not hasattr(redaccion, "copias_telegram"):
        return None
    try:
        filas = await redaccion.copias_telegram(claves)
    except Exception:  # noqa: BLE001 — la bandeja se abre igual, sin la marca
        log.warning("El chat no respondió por las copias en el grupo de %s documentos.", len(claves), exc_info=True)
        return None
    salida: dict[str, list[dict]] = {c: [] for c in claves}
    for fila in filas or ():
        clave = str((fila or {}).get("entidad") or "")
        if clave in salida:
            salida[clave].append(dict(fila))
    return salida
