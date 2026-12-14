"""Las HOJAS de la entidad (2026-11-19): escribir libre, en modo Word, con el papel de la entidad.

Edison: «modo Word, sin formularios, para que el usuario se sienta libre de tomar sus apuntes, sus notas, generar
oralizaciones, notas para el despacho… no tiene nada de trámite documentario ni firma; que tenga la libertad de construir
lo que quiera». Una hoja es solo su nombre y su texto (el JSON del editor): no tiene número, estado, destinatario, firma
ni versiones del trámite, y no entra a la bandeja de Gestión documental. Su PDF es el papel de la entidad —membrete, pie
institucional, marca de agua y folio— con el texto tal como se escribió (clase `hoja` del marco).

Quién la ve: es de quien la crea; si la comparte, la ven y la editan los demás del equipo (el invitado solo la lee). Solo
su dueño la comparte, la deja de compartir o la quita; quitarla la aparta (`eliminada_en`), no borra la fila.
"""
from __future__ import annotations

import asyncio
import logging
import re
import shutil
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from tiqsi.puertos import Usuario

from qillqasqa.config import config, raiz_documentos
from qillqasqa.modelos import Documento, Hoja
from qillqasqa.servicios import hojas_citas as citas
from qillqasqa.servicios import hojas_formatos as formatos

log = logging.getLogger(__name__)

SIN_TITULO = "Hoja sin título"
CUERPO_VACIO = {"type": "doc", "content": [{"type": "paragraph"}]}
PDF = "hoja.pdf"
# Con qué citas a documentos se compuso el PDF (hojas_citas.firma): si hoy dirían otra cosa, ese PDF ya no está al día.
FIRMA_CITAS = "citas.txt"


def es_dueno(h: Hoja, usuario: Usuario) -> bool:
    return h.dueno_id == usuario.id


def puede_ver(h: Hoja, usuario: Usuario) -> bool:
    return h.eliminada_en is None and (es_dueno(h, usuario) or h.compartida)


def puede_editar(h: Hoja, usuario: Usuario) -> bool:
    """La suya siempre; la compartida, cualquiera del equipo menos el invitado."""
    return puede_ver(h, usuario) and (es_dueno(h, usuario) or usuario.rol != "invitado")


def _textos(nodo: dict) -> list[str]:
    if nodo.get("type") == "text":
        return [str(nodo.get("text") or "")]
    return [t for h in nodo.get("content") or [] for t in _textos(h)]


def primera_linea(cuerpo: dict | None) -> str:
    """La primera línea con texto del cuerpo (para nombrar una hoja que aún no tiene nombre)."""
    for bloque in (cuerpo or {}).get("content") or []:
        linea = " ".join("".join(_textos(bloque)).split())
        if linea:
            return linea
    return ""


def nombre_visible(h: Hoja) -> str:
    """El nombre que se muestra: el escrito o, si falta, la primera línea del texto (recortada)."""
    titulo = " ".join((h.titulo or "").split())
    if titulo:
        return titulo
    linea = primera_linea(h.cuerpo)
    return (linea[:60].rstrip() + "…") if len(linea) > 60 else (linea or SIN_TITULO)


def palabras(cuerpo: dict | None) -> int:
    return len(" ".join(_textos(cuerpo or {})).split())


def ficha(h: Hoja, usuario: Usuario, nombres: dict[int, str] | None = None, cuerpo: dict | None = None) -> dict:
    """Lo que la lista necesita (sin el cuerpo). Con `cuerpo` (el de las citas al día), el PDF solo cuenta como al día
    si se compuso con esas mismas citas."""
    return {
        "id": h.id,
        "titulo": h.titulo or "",
        "nombre": nombre_visible(h),
        "imprimir_titulo": bool(h.imprimir_titulo),
        "papel": formatos.papel_valido(h.papel),
        "compartida": bool(h.compartida),
        "mia": es_dueno(h, usuario),
        "dueno": (nombres or {}).get(h.dueno_id, ""),
        "palabras": palabras(h.cuerpo),
        "version": h.version,
        "actualizada_en": h.actualizada_en.isoformat() if h.actualizada_en else None,
        "editable": puede_editar(h, usuario),
        "pdf_al_dia": pdf_al_dia(h, cuerpo),
    }


def completa(h: Hoja, usuario: Usuario, nombres: dict[int, str] | None = None, cuerpo: dict | None = None) -> dict:
    """Con su cuerpo. `cuerpo` es el de las citas al día (`cuerpo_al_dia`): es el que se entrega y contra el que se mide
    el PDF; la hoja guardada no cambia hasta que la persona guarde."""
    return {**ficha(h, usuario, nombres, cuerpo), "cuerpo": cuerpo or h.cuerpo or CUERPO_VACIO}


async def cuerpo_al_dia(sesion: AsyncSession, h: Hoja) -> dict:
    """El cuerpo de la hoja con sus citas a documentos como están HOY («#586» → «OF-0284», y el visto de las que ya se
    enviaron; servicios/hojas_citas.py)."""
    from qillqasqa.servicios.numeracion import numero_mostrado

    cuerpo = h.cuerpo or CUERPO_VACIO
    ids = citas.citados(cuerpo)
    if not ids:
        return cuerpo
    docs = (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars().all()
    hoy = {d.id: citas.Cita(corta=citas.corta(d.id, d.serie, d.numero),
                            larga=numero_mostrado(d) if d.numero is not None else "",
                            numerado=d.numero is not None, enviado=citas.salio(d.estado)) for d in docs}
    return citas.al_dia(cuerpo, hoy)[0]


def carpeta(h: Hoja) -> Path:
    """Donde se compone su PDF: fuera de las carpetas de los documentos del trámite."""
    return raiz_documentos() / "hojas" / f"hoja-{h.id:05d}"


def campos_pdf(h: Hoja) -> dict:
    """Lo que la clase `hoja` lee: el título solo si se pidió imprimirlo; el nombre del archivo, del nombre de la hoja."""
    nombre = nombre_visible(h)
    return {"titulo": nombre if h.imprimir_titulo and nombre != SIN_TITULO else "", "asunto": nombre, "lugar": config.lugar,
            # La letra de los cuadros la decide el papel (en el apaisado, pequeña: hojas_formatos.TABLA_DEL_PAPEL).
            "fmt_tabla_tamano": formatos.tabla_del_papel(h.papel)}


def nombre_pdf(h: Hoja) -> str:
    base = re.sub(r"[^\wÁÉÍÓÚÑÜáéíóúñü -]+", "", nombre_visible(h))[:60].strip() or "Hoja"
    return f"{base}.pdf"


# Una hoja se compone de una en una: la persona y el aviso de un documento numerado pueden pedirla a la vez.
_CANDADOS: dict[int, asyncio.Lock] = {}


async def componer_pdf(h: Hoja, cuerpo: dict | None = None) -> tuple[bool, str]:
    """Compila la hoja con la clase `hoja` del marco y deja su PDF como `hoja.pdf` en su carpeta. `cuerpo` es el de las
    citas al día (`cuerpo_al_dia`); sin él, el guardado."""
    from qillqasqa.latex.compilador import compilar_en_carpeta
    from qillqasqa.servicios.catalogos_legislativos import perfil

    destino = carpeta(h)
    cuerpo = cuerpo or h.cuerpo or CUERPO_VACIO
    async with _CANDADOS.setdefault(h.id, asyncio.Lock()):
        r = await compilar_en_carpeta(destino, "hoja", "Hoja", campos_pdf(h), cuerpo, None,
                                      tipo_cfg={"serie": "HOJA", "sin_siglas": True,
                                                # El papel lo aplica la clase al empezar el documento (hoja.cls).
                                                "metadata_extra": {"papel": formatos.papel_valido(h.papel),
                                                                   # El pie del papel de la ayuda memoria, del perfil.
                                                                   "piedespacho": formatos.pie_despacho(perfil())}})
        if not r.exito or r.ruta_pdf is None:
            return False, r.mensaje
        final = destino / PDF
        if Path(r.ruta_pdf) != final:
            shutil.move(str(r.ruta_pdf), final)
        (destino / FIRMA_CITAS).write_text(citas.firma(cuerpo), encoding="utf-8")
    return True, "PDF listo."


def pdf_de(h: Hoja) -> Path | None:
    ruta = carpeta(h) / PDF
    return ruta if ruta.is_file() else None


def _firma_del_pdf(h: Hoja) -> str:
    try:
        return (carpeta(h) / FIRMA_CITAS).read_text(encoding="utf-8")
    except OSError:
        return ""


def pdf_al_dia(h: Hoja, cuerpo: dict | None = None) -> bool:
    """¿El PDF que hay se armó después del último guardado? La vista PDF de la web no lo arma de nuevo si es así
    (2026-12-11, Edison: «compila cada vez que entro»). Con `cuerpo` (el de las citas al día), además tiene que
    haberse compuesto con esas mismas citas: un documento citado que ya recibió su número lo deja atrasado."""
    try:
        ruta = pdf_de(h)
        if ruta is None:
            return False
        if cuerpo is not None and _firma_del_pdf(h) != citas.firma(cuerpo):
            return False
        return h.actualizada_en is None or ruta.stat().st_mtime >= h.actualizada_en.timestamp()
    except (OSError, ValueError):
        return False


# AL NUMERARSE UN DOCUMENTO (y al enviarse: servicios/envio.py, 2026-12-13), las hojas que lo citan arman su PDF de nuevo,
# solas (2026-12-11). Lo avisa
# servicios/numeracion.py dentro de la transacción que numera, así que aquí se espera a que cierre: si a la tercera el
# documento sigue sin número (la numeración se deshizo), no se hace nada. Si esto fallara, la hoja se pone al día igual
# al abrirla: `pdf_al_dia` compara las citas y la vista PDF de la web la compone.
_SQL_LAS_QUE_CITAN = text(
    "SELECT id FROM hojas WHERE eliminada_en IS NULL AND jsonb_path_exists(cuerpo, "
    "'$.** ? (@.type == \"referencia\" && @.attrs.tipo == \"documento\" && (@.attrs.id == $id || @.attrs.id == $n))', "
    "jsonb_build_object('id', CAST(:id AS TEXT), 'n', CAST(:n AS INTEGER)))"
)
_ESPERAS = (3, 12, 40)
_TAREAS: set[asyncio.Task] = set()


async def recomponer_las_que_citan(doc_id: int, esperas: tuple[float, ...] = _ESPERAS) -> int:
    """Arma de nuevo el PDF de las hojas que citan ese documento y lo tenían atrasado. Cuántas armó."""
    from qillqasqa.db import SesionQillqasqa

    for espera in esperas:
        await asyncio.sleep(espera)
        async with SesionQillqasqa() as sesion:
            doc = await sesion.get(Documento, doc_id)
            if doc is None:
                return 0
            if doc.numero is None:
                continue
            ids = (await sesion.execute(_SQL_LAS_QUE_CITAN, {"id": str(doc_id), "n": doc_id})).scalars().all()
            armadas = 0
            for hid in ids:
                h = await sesion.get(Hoja, hid)
                # La que nunca tuvo PDF no se compone aquí: nadie lo pidió todavía.
                if h is None or pdf_de(h) is None:
                    continue
                cuerpo = await cuerpo_al_dia(sesion, h)
                if pdf_al_dia(h, cuerpo):
                    continue
                try:
                    ok, mensaje = await componer_pdf(h, cuerpo)
                except Exception:  # noqa: BLE001 — una hoja que no compila no detiene a las demás
                    log.exception("La hoja %s no se pudo componer al numerarse el documento %s", hid, doc_id)
                    continue
                if ok:
                    armadas += 1
                else:
                    log.warning("La hoja %s no se compuso al numerarse el documento %s: %s", hid, doc_id, mensaje)
            return armadas
    return 0


def avisar_numerado(doc_id: int) -> None:
    """Deja en segundo plano la puesta al día de las hojas que citan el documento: al numerarse y, desde el 2026-12-13,
    al enviarse (la cita pasa a verde con su visto). Nunca falla ni espera: numerar o enviar no dependen de esto."""
    try:
        tarea = asyncio.get_running_loop().create_task(recomponer_las_que_citan(doc_id))
    except RuntimeError:  # sin bucle (una prueba, un guion): no hay a quién dejarle la tarea
        return
    _TAREAS.add(tarea)
    tarea.add_done_callback(_TAREAS.discard)
