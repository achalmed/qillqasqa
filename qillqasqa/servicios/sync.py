"""Manifiesto de sincronización a dispositivos autorizados.

Lista QUÉ archivos DOCUMENTALES puede copiar un dispositivo a una carpeta
local: el PDF oficial de cada documento + sus adjuntos (firmado, constancias
de recepción, anexos y adjuntos genéricos). Para cada archivo da su RUTA
RELATIVA con la carpeta que elige el usuario como RAÍZ directa
(`<Clasificación en español>/<carpeta>/…`, p. ej. `Oficios/OF-0002-…/`), su
tamaño y una VERSIÓN (tamaño+fecha-mod) que permite descarga incremental.

NUNCA incluye `.tex`, `metadata.tex`, `expediente/`, código ni dependencias:
solo emite el PDF concreto de cada documento y los adjuntos REGISTRADOS en la
BD (no escanea la carpeta), así el ruido queda fuera por construcción.

No hay ACL por documento (cualquier usuario autenticado ve todos): el router
pasa por `usuario_actual`, de modo que hereda cualquier regla de visibilidad
que se agregue en el futuro.
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.config import config, raiz_documentos
from qillqasqa.modelos import Adjunto, Documento
from tiqsi.puertos import Usuario
from qillqasqa.servicios.carpetas import carpeta
from qillqasqa.servicios import visibilidad as svc_vis


def _version(ruta: Path) -> str:
    """Clave de versión barata (sin leer el archivo): tamaño-mtime."""
    st = ruta.stat()
    return f"{st.st_size}-{int(st.st_mtime)}"


def sello(items: list[dict]) -> str:
    """Huella de TODO el manifiesto: cambia si cambia cualquier ruta o versión (2026-12-07).

    Con ella, la sincronización que no tiene nada que copiar (el caso de siempre) se resuelve en una
    petición: el dispositivo guarda el último sello en su índice y, si el servidor devuelve el mismo,
    no toca un solo archivo de la carpeta. Antes abría los 1 172 archivos para confirmar que seguían
    ahí, que en un USB son minutos. Pura."""
    h = hashlib.sha256()
    for it in sorted(items, key=lambda i: i["ruta"]):
        h.update(f"{it['ruta']}\x00{it['version']}\n".encode())
    return h.hexdigest()[:32]


# Rótulo en español de cada CLASIFICACIÓN documental. Se indexa por la
# SUBCARPETA de tipo en disco (que agrupa, p. ej., oficio + oficio múltiple en
# «oficios»), no por el nombre de tipo. Es el primer nivel bajo la carpeta que
# elige el usuario al sincronizar. Un slug no listado cae en «Otros documentos».
ETIQUETA_CLASIFICACION = {
    "oficios": "Oficios",
    "cartas": "Cartas",
    "memorandos": "Memorándums",
    "informes": "Informes",
    "solicitudes": "Solicitudes",
    "actas": "Actas",
    "agendas": "Agendas",
    "bancada": "Bancada",
    # Los documentos de otros emisores (documentos/emisores/<código>/…; servicios/emisores.py).
    "emisores": "Emisores",
}


def _rel(dir_doc: Path) -> str:
    """Ruta del documento relativa a la carpeta que ELIGE el usuario, en POSIX:
    «<Clasificación>/<carpeta del documento>» (p. ej. «Oficios/OF-0002-…»).

    Antes colgaba de un nivel «documentos/<tipo>» extra bajo la raíz elegida
    (quedaba Qillqa/documentos/oficios/…); Edison pidió (2026-09-01) que la
    carpeta elegida sea la raíz DIRECTA de las clasificaciones y que estas
    vayan rotuladas en español. Si el documento vive fuera de
    `mdd_ruta/documentos`, se ancla en «Otros documentos/<carpeta>»."""
    raiz = raiz_documentos()
    try:
        partes = dir_doc.relative_to(raiz).parts
    except ValueError:
        return (Path("Otros documentos") / dir_doc.name).as_posix()
    if not partes:
        return dir_doc.name
    etiqueta = ETIQUETA_CLASIFICACION.get(partes[0], "Otros documentos")
    return Path(etiqueta, *partes[1:]).as_posix()


def _pdf_oficial(doc: Documento, dir_doc: Path) -> Path | None:
    """El PDF del documento (nunca el `.tex`): `pdf_archivo` si existe en
    disco; si no, el `*.pdf` más reciente en la raíz de la carpeta."""
    if doc.pdf_archivo:
        p = dir_doc / doc.pdf_archivo
        if p.is_file():
            return p
    pdfs = sorted(dir_doc.glob("*.pdf"), key=lambda p: p.stat().st_mtime)
    return pdfs[-1] if pdfs else None


async def manifiesto(sesion: AsyncSession, usuario: Usuario) -> list[dict]:
    """Archivos sincronizables (un item por PDF y por adjunto). Alcance:
    todos los documentos que tienen un PDF compilado en disco; los OCULTOS
    por el administrador no se sincronizan a los demás roles."""
    docs = (await sesion.execute(select(Documento))).scalars().all()
    # Ni los privados de otros (2026-10-29): servicios/visibilidad.py.
    docs = [d for d in docs if svc_vis.visible_para(d, usuario)]
    # Adjuntos de TODOS los documentos en una sola consulta (sin N+1).
    filas = (await sesion.execute(select(Adjunto).order_by(Adjunto.id))).scalars().all()
    por_doc: dict[int, list[Adjunto]] = {}
    for a in filas:
        por_doc.setdefault(a.documento_id, []).append(a)

    items: list[dict] = []
    for doc in docs:
        dir_doc = carpeta(doc)
        if dir_doc is None or not dir_doc.is_dir():
            continue
        pdf = _pdf_oficial(doc, dir_doc)
        if pdf is None:
            continue  # alcance: solo documentos con PDF
        base = _rel(dir_doc)
        items.append(
            {
                "ruta": f"{base}/{pdf.name}",
                "tamano": pdf.stat().st_size,
                "version": _version(pdf),
                "url": f"/api/documentos/{doc.id}/pdf",
            }
        )
        # Adjuntos: se escriben con su NOMBRE ORIGINAL (convención del
        # despacho) dentro de `adjuntos/`. Se de-duplica el nombre si dos
        # adjuntos coincidieran, para no sobrescribir en el disco del cliente.
        usados: set[str] = set()
        for a in por_doc.get(doc.id, []):
            fis = dir_doc / "adjuntos" / a.nombre_archivo
            if not fis.is_file():
                continue
            nombre = a.nombre_original or a.nombre_archivo
            if nombre.lower() in usados:
                raiz, ext = os.path.splitext(nombre)
                nombre = f"{raiz} ({a.id}){ext}"
            usados.add(nombre.lower())
            items.append(
                {
                    "ruta": f"{base}/adjuntos/{nombre}",
                    "tamano": fis.stat().st_size,
                    "version": _version(fis),
                    "url": f"/api/documentos/{doc.id}/adjuntos/{a.id}",
                }
            )
    items.extend(await _recibidos(sesion))
    return items


# «OF-0178-20261028-asunto» → «OF-0178-»: lo que NO cambia cuando al documento le cambian la fecha o el asunto.
_RE_CARPETA = re.compile(r"^([A-Z]{2,6}-\d{2,6}-)\d{8}(?:-|$)")


def prefijo_de_carpeta(rel: str) -> str:
    """De «Oficios/OF-0178-20261028-asunto», «Oficios/OF-0178-»: con eso la carpeta sincronizada encuentra la del
    documento también si quedó con el nombre de antes de un cambio de asunto o de fecha. Una carpeta que no sigue la
    convención se devuelve entera (sin barra final: solo coincide consigo misma). Pura."""
    clase, _, nombre = rel.rpartition("/")
    m = _RE_CARPETA.match(nombre)
    return f"{clase}/{m.group(1)}" if m and clase else rel


async def esperan_firma(sesion: AsyncSession, usuario: Usuario) -> list[str]:
    """Dónde puede aparecer un «…[R].pdf» (2026-12-14): las carpetas de los documentos numerados que no tienen
    firmado registrado, como prefijos (`prefijo_de_carpeta`).

    Edison: «sincronizar funcionaba muy bien, incluso rápido, y ahora demora». Con el sello, copiar ya costaba lo
    que faltaba; buscar firmados seguía costando el archivo entero: la carpeta listaba sus 360 carpetas de documento
    en cada sincronización, y cada documento nuevo sumaba una. Los que esperan firma son unas cuarenta. El resto se
    mira en la revisión de cada semana."""
    firmados = set((await sesion.execute(
        select(Adjunto.documento_id).where(Adjunto.categoria == "firmado").distinct())).scalars().all())
    docs = (await sesion.execute(select(Documento).where(Documento.numero.is_not(None)))).scalars().all()
    prefijos: set[str] = set()
    for doc in docs:
        if doc.id in firmados or not svc_vis.visible_para(doc, usuario):
            continue
        dir_doc = carpeta(doc)
        if dir_doc is not None and dir_doc.is_dir():
            prefijos.add(prefijo_de_carpeta(_rel(dir_doc)))
    return sorted(prefijos)


def ruta_recibido(archivo: str, nombre: str) -> str:
    """Ruta en la carpeta del PDF de un RECIBIDO (2026-10-18): «Recibidos/<AAAA-MM>/<nombre>»,
    con el mes de su carpeta en el archivo documental (`recibidos/entradas/AAAA-MM/…`)."""
    partes = [p for p in Path(archivo).parts[:-1] if p not in ("recibidos", "entradas")]
    return Path("Recibidos", *partes, nombre).as_posix()


async def _recibidos(sesion: AsyncSession) -> list[dict]:
    """Los PDF de los documentos RECIBIDOS (2026-10-18, Edison: «el modo sin conexión debe abrir
    directamente esos archivos desde los módulos: bandeja, editor, mesa de partes, recibidos»).
    La descarga es la del módulo, `/api/entradas/{id}/pdf`, que ya valida la sesión. Qué PDF hay y dónde, lo dice la
    Mesa de Partes por «recibidos.v1» (Punku P2)."""
    from qillqasqa.servicios.personal import opcional

    recibidos = opcional("recibidos.v1")
    items: list[dict] = []
    for a in await recibidos.archivos() if recibidos is not None else ():
        fis = Path(a["ruta"])
        if not fis.is_file():
            continue
        items.append(
            {
                "ruta": ruta_recibido(a["archivo"], fis.name),
                "tamano": fis.stat().st_size,
                "version": _version(fis),
                "url": f"/api/entradas/{a['id']}/pdf",
            }
        )
    return items
