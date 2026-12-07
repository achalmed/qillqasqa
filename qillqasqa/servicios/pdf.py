"""Utilidades sobre archivos PDF.

contar_paginas: número de páginas de un PDF, para AUTOCOMPLETAR los
folios del documento al compilar (el usuario puede corregirlos a mano
desde la bandeja; ver PUT /api/documentos/{id}/folios).

principal: QUÉ archivo es «el PDF del documento». Vive aquí, en un solo sitio,
porque lo consultan la descarga, el visor y la copia como imagen: si cada uno
lo resolviera a su manera, acabarían repartiendo archivos distintos.
"""

from pathlib import Path

from tiqsi.pdf import contar_paginas  # noqa: F401  (vive en Tiqsi desde Punku P1c, 2026-10-20: un solo lugar)

from qillqasqa.modelos import Documento


def principal(doc: Documento) -> Path | None:
    """El PDF oficial del documento: el que registra `pdf_archivo` y, como
    respaldo para documentos importados que no lo tengan, el PDF más reciente
    de su carpeta."""
    from qillqasqa.servicios.carpetas import carpeta

    dir_doc = carpeta(doc)
    if dir_doc is None or not dir_doc.is_dir():
        return None
    if doc.pdf_archivo:
        ruta = dir_doc / doc.pdf_archivo
        if ruta.is_file():
            return ruta
    # Un PDF VACÍO no es el documento (2026-12-07): mientras LuaLaTeX escribe el suyo, la carpeta tiene un `oficio.pdf`
    # a medio hacer y el respaldo lo elegía por ser el más reciente; el 2026-12-01 un aviso subió uno de 0 bytes al grupo.
    pdfs = sorted((p for p in dir_doc.glob("*.pdf") if p.stat().st_size > 0), key=lambda p: p.stat().st_mtime)
    return pdfs[-1] if pdfs else None
