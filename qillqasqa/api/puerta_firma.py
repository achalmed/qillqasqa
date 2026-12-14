"""La puerta de firma: firmar en otra laptop sin USB, sin instalar nada y sin abrir sesión (2026-12-11).

Las reglas están en servicios/puerta_firma.py. Aquí, sus dos caras:

Con sesión (`/api/puerta-firma`), para quien la abre desde Qillqa:
- `GET    ""`      — los documentos que esperan firma y las puertas que tiene abiertas.
- `POST   ""`      — abre una puerta para unos documentos y un tiempo; devuelve el código UNA sola vez.
- `DELETE "/{id}"` — la cierra.

PÚBLICA (`/api/publico/firma`), para la otra laptop. No pide sesión: pide el código, en la cabecera `X-Puerta-Firma`.
- `POST /entrar`                       — qué documentos hay y cuánto falta para que se cierre.
- `GET  /documentos/{id}/pdf`          — el PDF VIGENTE de uno de ESOS documentos.
- `POST /documentos/{id}/firmado`      — su firmado, con la misma validación que cualquier otro.
- `POST /terminar`                     — cierra la puerta y dice qué archivos borrar de esa laptop.

Defensas de la cara pública: el código no se adivina (59 bits) y aun así cada equivocación cuenta contra su origen
(`Freno`; sin tope común, para que nadie de fuera pueda cerrarle la puerta a quien sí tiene el código); un código vencido, cerrado o inventado reciben la misma respuesta; solo se alcanzan los documentos de la
puerta, y solo mientras esperen firma; el firmado entra a nombre de quien abrió la puerta, con un rol que no puede
forzar nada; el tamaño se comprueba antes de leer; nada se guarda en cachés. Lo que la puerta NO da: el texto editable,
los adjuntos, otros documentos, el directorio ni ninguna otra ruta de Qillqa.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi.puertos import Usuario, usuario_actual
from tiqsi.web import enviar_archivo

from qillqasqa import puertos
from qillqasqa.api import sync as api_sync
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import Documento, PuertaFirma
from qillqasqa.servicios import bitacora, compilacion
from qillqasqa.servicios import puerta_firma as pf
from qillqasqa.servicios import visibilidad as svc_vis
from qillqasqa.servicios.adjuntos import MAX_BYTES
from qillqasqa.servicios.carpetas import carpeta as carpeta_de
from qillqasqa.servicios.numeracion import numero_mostrado
from qillqasqa.servicios.personal import es_personal

log = logging.getLogger("qillqa.puerta_firma")

SIN_CACHE = {"Cache-Control": "no-store", "Pragma": "no-cache", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}

NO_ABRE = "Ese código no abre ninguna puerta: revíselo, o pida uno nuevo si ya venció."
DEMASIADOS = "Demasiados intentos desde esta conexión. Espere unos minutos y vuelva a intentarlo."
YA_NO_ESPERA = "Este documento ya no espera firma: se firmó o volvió a edición. Pregunte a quien abrió la puerta."
MAX_DOCUMENTOS = 40
# Con su firmado ya en Qillqa (el envío automático puede llevarlo de FIRMADO a ENVIADO en el mismo paso).
YA_FIRMADO = ("FIRMADO", "ENVIADO")

FRENO = pf.Freno()


def _cabeceras(respuesta: Response) -> None:
    for k, v in SIN_CACHE.items():
        respuesta.headers[k] = v


router = APIRouter(prefix="/api/puerta-firma", tags=["puerta de firma"])
router_publico = APIRouter(prefix="/api/publico/firma", tags=["puerta de firma (pública)"], dependencies=[Depends(_cabeceras)])


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _pdf_de(doc: Documento):
    """El PDF generado del documento (no un firmado ni otro de su carpeta), o None."""
    base = carpeta_de(doc)
    ruta = base / doc.pdf_archivo if base and doc.pdf_archivo else None
    return ruta if ruta is not None and ruta.is_file() else None


def _sale(doc: Documento | None) -> bool:
    return doc is not None and not es_personal(doc) and pf.sale_por_la_puerta(doc.estado, doc.numero, _pdf_de(doc) is not None)


def _ficha(doc: Documento) -> dict:
    return {"id": doc.id, "numero": numero_mostrado(doc), "asunto": str((doc.campos or {}).get("asunto") or ""), "nombre": doc.pdf_archivo or ""}


async def _documentos(sesion: AsyncSession, ids: list[int]) -> dict[int, Documento]:
    if not ids:
        return {}
    filas = (await sesion.execute(select(Documento).where(Documento.id.in_(ids)))).scalars().all()
    return {d.id: d for d in filas}


# ------------------------------------------------------------------ con sesión: abrir, mirar y cerrar


class Abrir(BaseModel):
    documentos: list[int] = Field(min_length=1, max_length=MAX_DOCUMENTOS)
    minutos: int = pf.DURACION_POR_OMISION


def _exigir_equipo(usuario: Usuario) -> None:
    if usuario.rol == "invitado":
        raise HTTPException(403, "El rol invitado no puede abrir una puerta de firma.")


async def _vista(sesion: AsyncSession, puerta: PuertaFirma, nombres: dict[int, str]) -> dict:
    ahora = _ahora()
    docs = await _documentos(sesion, list(puerta.documentos or []))
    return {
        "id": puerta.id,
        "situacion": pf.situacion(puerta.vence_en, puerta.cerrada_en, ahora),
        "segundos": pf.segundos_restantes(puerta.vence_en, puerta.cerrada_en, ahora),
        "abierta_en": puerta.abierta_en.isoformat() if puerta.abierta_en else None,
        "vence_en": puerta.vence_en.isoformat(),
        "abierta_por": nombres.get(puerta.abierta_por, ""),
        "entradas": puerta.entradas or 0,
        "primera_entrada": puerta.primera_entrada.isoformat() if puerta.primera_entrada else None,
        "documentos": [
            {
                **_ficha(d), "estado": d.estado,
                "descargado": pf.paso(puerta.movimientos, d.id, "descargado"),
                "firmado": d.estado in YA_FIRMADO,
            }
            for i in (puerta.documentos or []) if (d := docs.get(i)) is not None
        ],
    }


@router.get("")
async def estado(
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lo que espera firma (y esta persona ve) y sus puertas abiertas; el administrador ve las de todos."""
    _exigir_equipo(usuario)
    filas = (await sesion.execute(
        select(Documento).where(Documento.estado.in_(pf.ESPERAN_FIRMA), Documento.numero.is_not(None)).order_by(Documento.id.desc())
    )).scalars().all()
    candidatos = [_ficha(d) for d in filas if svc_vis.visible_para(d, usuario) and _sale(d)]
    consulta = select(PuertaFirma).where(PuertaFirma.cerrada_en.is_(None), PuertaFirma.vence_en > _ahora()).order_by(PuertaFirma.id.desc())
    if usuario.rol != "administrador":
        consulta = consulta.where(PuertaFirma.abierta_por == usuario.id)
    puertas = (await sesion.execute(consulta)).scalars().all()
    nombres = await puertos.nombres_de({p.abierta_por for p in puertas}) if puertas else {}
    return {
        "candidatos": candidatos,
        "puertas": [await _vista(sesion, p, nombres) for p in puertas],
        "duraciones": list(pf.DURACIONES),
        "duracion": pf.DURACION_POR_OMISION,
    }


@router.post("")
async def abrir(
    datos: Abrir,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Abre una puerta. El código se devuelve aquí y solo aquí: en la base queda su huella."""
    _exigir_equipo(usuario)
    ids = list(dict.fromkeys(datos.documentos))
    docs = await _documentos(sesion, ids)
    for i in ids:
        d = docs.get(i)
        if d is None or not svc_vis.visible_para(d, usuario):
            raise HTTPException(404, "Uno de los documentos no existe.")
        if not _sale(d):
            raise HTTPException(422, f"«{numero_mostrado(d)}» no espera firma: solo sale un documento numerado, aprobado y con su PDF.")
    codigo = pf.nuevo_codigo()
    ahora = _ahora()
    puerta = PuertaFirma(huella=pf.huella(codigo), abierta_por=usuario.id, vence_en=pf.vence_en(ahora, datos.minutos), documentos=ids, movimientos=[])
    sesion.add(puerta)
    for i in ids:
        bitacora.registrar(sesion, i, usuario, "puerta_abierta", f"Salió a firmarse por una puerta de firma de {pf.duracion_valida(datos.minutos)} minutos")
    await sesion.commit()
    await sesion.refresh(puerta)
    log.info("puerta de firma %s abierta por %s: %s documento(s), %s min", puerta.id, usuario.id, len(ids), pf.duracion_valida(datos.minutos))
    nombres = await puertos.nombres_de({usuario.id})
    return {"codigo": codigo, "puerta": await _vista(sesion, puerta, nombres)}


@router.delete("/{puerta_id}")
async def cerrar(
    puerta_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    puerta = await sesion.get(PuertaFirma, puerta_id)
    if puerta is None or (puerta.abierta_por != usuario.id and usuario.rol != "administrador"):
        raise HTTPException(404, "Esa puerta no existe.")
    if puerta.cerrada_en is None:
        puerta.cerrada_en = _ahora()
        await sesion.commit()
    return {"ok": True}


# ------------------------------------------------------------------ pública: la otra laptop, con el código


def _origen(peticion: Request) -> str:
    return pf.ip_real(peticion.client.host if peticion.client else "", peticion.headers.get("x-forwarded-for", ""))


async def _puerta(peticion: Request, sesion: AsyncSession) -> PuertaFirma:
    """La puerta abierta de ese código, o la misma respuesta para todo lo demás (inventado, vencido, cerrado)."""
    origen, reloj = _origen(peticion), time.monotonic()
    if not FRENO.permite(origen, reloj):
        raise HTTPException(429, DEMASIADOS, headers={"Retry-After": str(FRENO.espera_s(origen, reloj)), **SIN_CACHE})
    presentado = peticion.headers.get(pf.CABECERA)
    if not presentado:
        # Sin la cabecera no es un intento: no cuenta. Así otra página no puede, con un formulario que el navegador
        # manda solo, gastarle los intentos a quien la visita (una cabecera propia no viaja entre sitios).
        raise HTTPException(404, NO_ABRE, headers=SIN_CACHE)
    huella = pf.huella(presentado)
    puerta = None
    if huella:
        puerta = (await sesion.execute(select(PuertaFirma).where(PuertaFirma.huella == huella))).scalars().first()
    if puerta is None or pf.situacion(puerta.vence_en, puerta.cerrada_en, _ahora()) != "abierta":
        FRENO.fallo(origen, reloj)
        log.warning("puerta de firma: código que no abre, desde %s", origen)
        raise HTTPException(404, NO_ABRE, headers=SIN_CACHE)
    return puerta


async def _actor(puerta: PuertaFirma) -> SimpleNamespace:
    """Quien abrió la puerta responde por lo que entra. Si su cuenta ya no está activa, la puerta no sirve. El rol es
    uno que ninguna regla conoce: por la puerta no se fuerza ni se aprueba nada."""
    cuenta = await puertos.cuenta(puerta.abierta_por)
    if cuenta is None or not getattr(cuenta, "activo", True) or getattr(cuenta, "rol", "") == "invitado":
        raise HTTPException(404, NO_ABRE, headers=SIN_CACHE)
    return SimpleNamespace(id=cuenta.id, rol="puerta_firma", nombre_usuario="")


async def _documento_de_puerta(sesion: AsyncSession, puerta: PuertaFirma, documento_id: int) -> Documento:
    if documento_id not in (puerta.documentos or []):
        raise HTTPException(404, "Ese documento no está en esta puerta.", headers=SIN_CACHE)
    doc = await sesion.get(Documento, documento_id)
    if doc is None:
        raise HTTPException(404, "Ese documento no está en esta puerta.", headers=SIN_CACHE)
    return doc


def _por_borrar(puerta: PuertaFirma) -> list[str]:
    """Lo que esta puerta dejó en la otra laptop: cada PDF que salió por ella, con el firmado que queda a su lado."""
    return pf.por_borrar([str(m.get("nombre") or "") for m in (puerta.movimientos or []) if m.get("que") == "descargado"])


def _publica(puerta: PuertaFirma, docs: dict[int, Documento]) -> dict:
    ahora = _ahora()
    return {
        "segundos": pf.segundos_restantes(puerta.vence_en, puerta.cerrada_en, ahora),
        # Va desde la entrada: si la puerta vence o la cierran desde Qillqa, la página ya no puede preguntarlo, y lo
        # que ella recuerda se pierde con una recarga.
        "por_borrar": _por_borrar(puerta),
        "documentos": [
            {
                **_ficha(d),
                # Si alguien quita el firmado en Qillqa, el documento vuelve a esperar firma y aquí se ve otra vez.
                "firmado": pf.paso(puerta.movimientos, d.id, "firmado") and d.estado in YA_FIRMADO,
                # Ya no espera firma y no fue por esta puerta: se firmó por otro lado o volvió a edición.
                "disponible": _sale(d),
            }
            for i in (puerta.documentos or []) if (d := docs.get(i)) is not None
        ],
    }


@router_publico.post("/entrar")
async def entrar(peticion: Request, sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    puerta = await _puerta(peticion, sesion)
    await _actor(puerta)
    puerta.entradas = (puerta.entradas or 0) + 1
    if puerta.primera_entrada is None:
        puerta.primera_entrada = _ahora()
    docs = await _documentos(sesion, list(puerta.documentos or []))
    await sesion.commit()
    return _publica(puerta, docs)


@router_publico.get("/documentos/{documento_id}/pdf")
async def pdf_vigente(documento_id: int, peticion: Request, sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> Response:
    """El PDF vigente, recién leído del archivo: si el documento cambió hace un minuto, sale el de hace un minuto."""
    puerta = await _puerta(peticion, sesion)
    actor = await _actor(puerta)
    await _documento_de_puerta(sesion, puerta, documento_id)
    await sesion.commit()   # se suelta la conexión: la espera de una compilación puede durar (el pool, 2026-10-24)
    await compilacion.esperar_compilacion(documento_id)
    doc = await sesion.get(Documento, documento_id, populate_existing=True)
    ruta = _pdf_de(doc) if _sale(doc) else None
    if ruta is None:
        raise HTTPException(409, YA_NO_ESPERA, headers=SIN_CACHE)
    primera = not pf.paso(puerta.movimientos, doc.id, "descargado")
    anotados = pf.con_movimiento(puerta.movimientos, doc.id, "descargado", _ahora(), ruta.name)
    if len(anotados) != len(puerta.movimientos or []):   # otro nombre = otro archivo que quedó en esa laptop
        puerta.movimientos = anotados
        if primera:
            bitacora.registrar(sesion, doc.id, actor, "puerta_descarga", f"Se descargó «{ruta.name}» por la puerta de firma, para firmarlo")
        await sesion.commit()
    respuesta = enviar_archivo(ruta, ruta.name, "application/pdf")
    respuesta.headers.update(SIN_CACHE)
    return respuesta


@router_publico.post("/documentos/{documento_id}/firmado")
async def recibir_firmado(documento_id: int, peticion: Request, sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """El firmado de ese documento (multipart, campo `archivo`). Responde como la carpeta sincronizada: incorporado ·
    ya_estaba · retirado · anterior (se firmó una versión que cambió: hay que bajar el vigente) · pendiente (con
    `motivos`).

    Toma solo la petición, sin `UploadFile` en la firma: así el código y el tamaño se comprueban ANTES de leer el
    cuerpo. Con `File(...)`, el servidor guardaría en disco lo que mande cualquiera, tenga código o no."""
    puerta = await _puerta(peticion, sesion)
    actor = await _actor(puerta)
    largo = peticion.headers.get("content-length", "")
    if not largo.isdigit():
        raise HTTPException(411, "Falta el tamaño del envío.", headers=SIN_CACHE)
    if int(largo) > MAX_BYTES + 64 * 1024:
        raise HTTPException(413, "El archivo pesa más de lo que se acepta como firmado.", headers=SIN_CACHE)
    await _documento_de_puerta(sesion, puerta, documento_id)
    await sesion.commit()   # sin conexión tomada mientras llega el archivo
    try:
        formulario = await peticion.form(max_files=1, max_fields=4)
    except Exception:  # noqa: BLE001 — un cuerpo que no es un formulario
        raise HTTPException(400, "No se pudo leer el envío.", headers=SIN_CACHE) from None
    archivo = formulario.get("archivo")
    if archivo is None or isinstance(archivo, str):
        raise HTTPException(400, "Falta el archivo firmado.", headers=SIN_CACHE)
    doc = await _documento_de_puerta(sesion, puerta, documento_id)
    contenido = await archivo.read()
    await archivo.seek(0)
    if len(contenido) > MAX_BYTES:
        raise HTTPException(413, "El archivo pesa más de lo que se acepta como firmado.", headers=SIN_CACHE)
    nombre = archivo.filename or "firmado.pdf"
    if not _sale(doc):
        # Ya lo recibió esta puerta (y sigue firmado), o se firmó por otro lado o volvió a edición.
        if pf.paso(puerta.movimientos, doc.id, "firmado") and doc.estado in YA_FIRMADO:
            return {"estado": "ya_estaba", "documento": doc.id, "motivos": []}
        return {"estado": "pendiente", "documento": doc.id, "motivos": [YA_NO_ESPERA]}
    r = await api_sync.incorporar_en(sesion, doc, archivo, contenido, nombre, actor, desde="la puerta de firma")
    if r.get("estado") in ("incorporado", "ya_estaba"):
        puerta.movimientos = pf.con_movimiento(puerta.movimientos, doc.id, "firmado", _ahora(), nombre)
        await sesion.commit()
    log.info("puerta de firma %s: firmado del documento %s → %s", puerta.id, doc.id, r.get("estado"))
    return {"estado": r.get("estado"), "documento": doc.id, "motivos": r.get("motivos") or []}


@router_publico.post("/terminar")
async def terminar(peticion: Request, sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Cierra la puerta desde la otra laptop y dice qué archivos quedaron en ella, para borrarlos."""
    puerta = await _puerta(peticion, sesion)
    puerta.cerrada_en = _ahora()
    await sesion.commit()
    return {"ok": True, "por_borrar": _por_borrar(puerta)}
