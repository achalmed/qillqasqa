"""Router de sincronización: el manifiesto de archivos que un dispositivo
autorizado debe copiar a su carpeta local. La DESCARGA de cada archivo
reutiliza los endpoints existentes (`/api/documentos/{id}/pdf` y
`/api/documentos/{id}/adjuntos/{adj_id}`), que ya validan sesión y permisos.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.db import obtener_sesion_qillqasqa
from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.servicios import sync as svc

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.get("/manifest")
async def manifest(
    sello: str = "",
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lista de archivos documentales (PDF + adjuntos) que el dispositivo del
    usuario debe tener localmente, con ruta relativa y versión para bajar solo
    lo nuevo o modificado. No incluye `.tex`, código ni archivos internos.

    `sello`: el que el dispositivo guardó la última vez (2026-12-07). Si nada cambió desde entonces,
    la respuesta es `sin_cambios` y viene sin la lista (son unos 200 KB por un enlace de celular):
    el dispositivo sabe así, en una sola petición, que no tiene nada que copiar.

    `esperan_firma`: los prefijos de carpeta de los documentos numerados sin firmado; el dispositivo busca los
    «…[R].pdf» solo ahí, en lugar de recorrer todas sus carpetas (2026-12-14)."""
    archivos = await svc.manifiesto(sesion, usuario)
    actual = svc.sello(archivos)
    # Dónde buscar firmados «…[R].pdf» (2026-12-14): viaja siempre, también sin cambios, porque firmar un documento
    # no cambia el manifiesto y es justo entonces cuando hay algo que recoger de la carpeta.
    esperan = await svc.esperan_firma(sesion, usuario)
    if sello and sello == actual:
        return {"sello": actual, "sin_cambios": True, "archivos": [], "total_archivos": len(archivos),
                "esperan_firma": esperan}
    return {
        "sello": actual,
        "sin_cambios": False,
        "esperan_firma": esperan,
        "archivos": archivos,
        "total_archivos": len(archivos),
        "total_bytes": sum(a["tamano"] for a in archivos),
    }


# --- Firmados que vuelven en el USB (2026-10-10) ------------------------------------------------
# Edison: «el USB se conecta a la laptop del firmador; el firmado queda junto al original con el
# sufijo [R]; al volver a conectar el USB y pulsar sincronizar, el sistema los absorbe como si se
# hubieran subido a mano, sin duplicar; si no identifica el documento, queda pendiente».
# El cliente (sync/sincronizador.ts::importarFirmados) recorre la carpeta buscando «…[R].pdf» y
# manda cada uno aquí con su ruta relativa; al incorporarlo, lo aparta a `.qillqa-importados/`.
import re as _re
from pathlib import Path as _Path

from fastapi import File, Form, UploadFile
from sqlalchemy import select

from qillqasqa.api.adjuntos import SIN_NUMERO, _exigir_firmado_valido
from qillqasqa.modelos import Adjunto, Documento, Evento
from qillqasqa.servicios import adjuntos as svc_adjuntos
from qillqasqa.servicios import bitacora, envio, nombres, validar_firmado, vigencia
from qillqasqa.servicios.carpetas import carpeta as carpeta_de

_RE_R = _re.compile(r"\s*\[\s*R\s*\]\s*$", _re.I)


def _cuando(momento) -> str:
    """« el 03/12/2026 a las 11:49», o vacío: para decir en palabras cuándo se quitó un firmado. Pura."""
    if momento is None:
        return ""
    try:
        local = momento.astimezone() if momento.tzinfo else momento
        return f" el {local.strftime('%d/%m/%Y a las %H:%M')}"
    except (ValueError, OSError):
        return ""


def codigo_del_firmado(nombre: str) -> tuple[str, int, str] | None:
    """(serie, número, periodo) que dice el nombre de un «…[R].pdf» («OF-0127-2026-2027_Asunto [R].pdf», también
    con el prefijo FIRM-), o None. El de un cargo, una respuesta o un adjunto (CR-, RESP-, ADJ-) no es el documento.
    Pura."""
    leido = nombres.leer(_RE_R.sub("", _Path(nombre).stem.strip()).upper())
    if not leido or leido[0] not in ("", "FIRM"):
        return None
    return leido[1], leido[2], leido[3]


async def _documento_de(sesion: AsyncSession, nombre: str, ruta: str) -> Documento | None:
    """El documento al que pertenece un «…[R].pdf»: por la serie, el número y el periodo de su nombre (auditoría
    SY-01, 2026-11-14), no por el nombre del PDF guardado, que un documento heredado, manual o migrado puede no tener;
    si el nombre no lo dice, por la carpeta del USB donde estaba, y solo entre los numerados (un borrador no se firma,
    GD-02). Solo si la identificación es única."""
    candidatos: list[Documento] = []
    if codigo := codigo_del_firmado(nombre):
        serie, numero, periodo = codigo
        candidatos = list((await sesion.execute(select(Documento).where(
            Documento.serie == serie, Documento.numero == numero, Documento.periodo == periodo))).scalars().all())
        if not candidatos:   # una serie guardada distinta de la impresa: el nombre del PDF, como antes
            candidatos = list((await sesion.execute(select(Documento).where(
                Documento.pdf_archivo.ilike(f"{nombres.base_de(serie, numero, periodo)}%")))).scalars().all())
    if not candidatos:
        partes = [p for p in ruta.split("/") if p]
        carpeta_usb = partes[-2] if len(partes) >= 2 else ""
        if carpeta_usb:
            docs = (await sesion.execute(select(Documento).where(
                Documento.oculto.is_(False), Documento.numero.is_not(None)))).scalars().all()
            candidatos = [d for d in docs if (c := carpeta_de(d)) is not None and c.name == carpeta_usb]
    return candidatos[0] if len(candidatos) == 1 else None


async def _anotar_anterior(sesion: AsyncSession, doc: Documento, usuario: Usuario, nombre: str, motivo: str) -> None:
    """Deja en el historial que llegó un firmado de una versión anterior, una sola vez por archivo y versión: si la
    carpeta no pudo apartarlo, lo manda en cada sincronización y el historial no tiene por qué repetirlo."""
    detalle = f"No se incorporó «{nombre}»: {motivo}"[:1000]
    ya = (await sesion.execute(select(Evento.id).where(
        Evento.documento_id == doc.id, Evento.accion == "firmado_anterior", Evento.detalle == detalle).limit(1))).first()
    if not ya:
        bitacora.registrar(sesion, doc.id, usuario, "firmado_anterior", detalle)
        await sesion.commit()


async def incorporar_en(
    sesion: AsyncSession, doc: Documento, archivo: UploadFile, contenido: bytes, nombre: str, usuario: Usuario,
    desde: str = "la carpeta sincronizada",
) -> dict:
    """El firmado de un documento YA identificado, con todas sus defensas y en su orden: repetido, quitado a propósito,
    de una versión anterior, y la validación de siempre. Lo comparten la carpeta sincronizada y la puerta de firma
    (api/puerta_firma.py), para que un firmado entre igual venga de donde venga. `desde` es cómo lo dice el historial."""
    huella = vigencia.sha256_bytes(contenido)
    repetido = (await sesion.execute(
        select(Adjunto.id).where(Adjunto.documento_id == doc.id, Adjunto.sha256 == huella)
    )).first()
    if repetido:
        return {"estado": "ya_estaba", "documento": doc.id, "numero": doc.pdf_archivo or ""}
    # Quitado a propósito (2026-12-03): el firmado se elimina para corregir el documento y volver a firmarlo, pero el
    # archivo sigue en la carpeta de quien lo trajo y, sin esta memoria, cada «Sincronizar» lo metía de nuevo: el
    # oficio 0263 reingresó cuatro veces y la secretaria no podía dejar el casillero vacío. El firmado NUEVO tiene
    # otra huella, así que entra sin estorbo; este, solo si alguien lo sube a mano desde la pantalla del documento.
    if retiro := await vigencia.retiro_de(sesion, doc, huella):
        return {"estado": "retirado", "documento": doc.id, "motivos": [
            f"Este firmado se quitó de Qillqa{_cuando(retiro.retirado_en)}: no se vuelve a incorporar solo.",
            "Si lo quiere de vuelta, súbalo desde la pantalla del documento.",
        ]}
    # Se firmó una versión que ya cambió (2026-12-11, el oficio múltiple 0019): la secretaria volvió a firmar el PDF
    # que seguía en su carpeta y entró como bueno. No es un «pendiente» que alguien pueda resolver dejándolo ahí: no
    # entra, se dice por qué y la carpeta lo aparta, para que no acompañe al PDF vigente como si fuera su firmado.
    base = carpeta_de(doc)
    generado = base / doc.pdf_archivo if base and doc.pdf_archivo else None
    if anterior := validar_firmado.version_anterior(contenido, generado):
        await _anotar_anterior(sesion, doc, usuario, nombre, anterior)
        return {"estado": "anterior", "documento": doc.id, "motivos": [anterior]}
    try:
        await _exigir_firmado_valido(sesion, doc, archivo, None, usuario)
    except Exception as e:  # noqa: BLE001 — 422 con los motivos
        det = getattr(e, "detail", None)
        motivos = det.get("motivos", [str(det)]) if isinstance(det, dict) else [str(det or e)]
        return {"estado": "pendiente", "documento": doc.id, "motivos": motivos}
    adj = await svc_adjuntos.guardar(sesion, doc, archivo, usuario, categoria="firmado")
    bitacora.registrar(sesion, doc.id, usuario, "adjunto", f"Firmado incorporado desde {desde} «{nombre}»")
    await vigencia.sellar_firmado(sesion, doc, adj)
    await envio.marcar_firmado(sesion, doc, usuario)
    enviado = await envio.verificar(sesion, doc, usuario)
    await sesion.commit()
    return {"estado": "incorporado", "documento": doc.id, "nombre": adj.nombre_original, "envio_automatico": enviado}


@router.post("/firmado")
async def incorporar_firmado(
    archivo: UploadFile = File(...),
    ruta: str = Form(""),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Incorpora un «…[R].pdf» hallado en la carpeta sincronizada como FIRMADO de su documento.
    Idempotente: el mismo archivo (sha256) no se registra dos veces. Respuestas:
    incorporado · ya_estaba · retirado (se quitó a propósito: no vuelve) · anterior (se firmó una versión que ya
    cambió: no entra y la carpeta lo aparta) · pendiente (con `motivos`, y el archivo se queda donde está)."""
    if usuario.rol == "invitado":
        return {"estado": "pendiente", "motivos": ["Su rol no permite subir firmados."]}
    contenido = await archivo.read()
    await archivo.seek(0)
    nombre = archivo.filename or _Path(ruta).name
    doc = await _documento_de(sesion, nombre, ruta)
    if doc is None:
        return {"estado": "pendiente", "motivos": ["No se pudo saber de qué documento es (ni por el nombre ni por la carpeta)."]}
    if doc.numero is None:   # el orden del trámite lo impone el servidor (GD-02)
        return {"estado": "pendiente", "documento": doc.id, "motivos": [SIN_NUMERO]}
    return await incorporar_en(sesion, doc, archivo, contenido, nombre, usuario)
