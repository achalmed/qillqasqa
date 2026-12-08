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

import re
import shutil
from pathlib import Path

from tiqsi.puertos import Usuario

from qillqasqa.config import config, raiz_documentos
from qillqasqa.modelos import Hoja
from qillqasqa.servicios import hojas_formatos as formatos

SIN_TITULO = "Hoja sin título"
CUERPO_VACIO = {"type": "doc", "content": [{"type": "paragraph"}]}
PDF = "hoja.pdf"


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


def ficha(h: Hoja, usuario: Usuario, nombres: dict[int, str] | None = None) -> dict:
    """Lo que la lista necesita (sin el cuerpo)."""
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
    }


def completa(h: Hoja, usuario: Usuario, nombres: dict[int, str] | None = None) -> dict:
    return {**ficha(h, usuario, nombres), "cuerpo": h.cuerpo or CUERPO_VACIO}


def carpeta(h: Hoja) -> Path:
    """Donde se compone su PDF: fuera de las carpetas de los documentos del trámite."""
    return raiz_documentos() / "hojas" / f"hoja-{h.id:05d}"


def campos_pdf(h: Hoja) -> dict:
    """Lo que la clase `hoja` lee: el título solo si se pidió imprimirlo; el nombre del archivo, del nombre de la hoja."""
    nombre = nombre_visible(h)
    return {"titulo": nombre if h.imprimir_titulo and nombre != SIN_TITULO else "", "asunto": nombre, "lugar": config.lugar}


def nombre_pdf(h: Hoja) -> str:
    base = re.sub(r"[^\wÁÉÍÓÚÑÜáéíóúñü -]+", "", nombre_visible(h))[:60].strip() or "Hoja"
    return f"{base}.pdf"


async def componer_pdf(h: Hoja) -> tuple[bool, str]:
    """Compila la hoja con la clase `hoja` del marco y deja su PDF como `hoja.pdf` en su carpeta."""
    from qillqasqa.latex.compilador import compilar_en_carpeta
    from qillqasqa.servicios.catalogos_legislativos import perfil

    destino = carpeta(h)
    r = await compilar_en_carpeta(destino, "hoja", "Hoja", campos_pdf(h), h.cuerpo or CUERPO_VACIO, None,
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
    return True, "PDF listo."


def pdf_de(h: Hoja) -> Path | None:
    ruta = carpeta(h) / PDF
    return ruta if ruta.is_file() else None
