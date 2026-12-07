"""ENVÍOS por WhatsApp, correo o en físico (2026-10-31; servicios/envios.py y servicios/mensajes_envio.py).

- `GET /api/documentos/{id}/envio`: lo que la ventana «Enviar» necesita (destinatarios con su contacto, plantillas con
  sus valores iniciales, el PDF, quién envía y los envíos ya registrados).
- `POST /api/documentos/{id}/envio/vista`: el mensaje compuesto en el servidor con los datos protegidos.
- `POST /api/documentos/{id}/envios`: registra el envío (copiar, abrir WhatsApp o el correo lo dejan pendiente) y,
  con `estado`, lo declara.
- `PATCH /api/documentos/{id}/envios/{envio_id}`: lo declarado (pendiente, enviado, confirmado o anulado).
- `GET|PUT|DELETE /api/ajustes/mensajes-envio[/{finalidad}]`: las plantillas por finalidad (Administración).
- `PUT /api/ajustes/mensajes-envio/cuenta`: lo que la cuenta cambió en el formulario (la firma y los valores de cada
  finalidad), que se recuerda para los documentos siguientes (2026-10-31).

Toda ruta exige que la cuenta vea el documento (`visibilidad.visible_para`) y no sea invitada: el destinatario, sus
números y sus correos salen del Directorio solo para un documento visible.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import Documento, EnvioDocumento
from qillqasqa.servicios import envios as svc
from qillqasqa.servicios import mensajes_envio as msj
from qillqasqa.servicios import visibilidad as svc_vis
from tiqsi.puertos import Usuario, solo_administrador, usuario_actual

router = APIRouter(prefix="/api/documentos", tags=["envíos"])
router_ajustes = APIRouter(prefix="/api/ajustes/mensajes-envio", tags=["envíos"])

SIN_NUMERO = "Primero genere el número oficial: sin número no hay qué enviar."


async def _doc(documento_id: int, usuario: Usuario, sesion: AsyncSession) -> Documento:
    if usuario.rol == "invitado":
        raise HTTPException(403, "Esta información no está disponible para invitados.")
    doc = await sesion.get(Documento, documento_id)
    if doc is None or not svc_vis.visible_para(doc, usuario):
        raise HTTPException(404, "El documento no existe.")
    return doc


@router.get("/{documento_id}/envio")
async def preparacion(documento_id: int, usuario: Usuario = Depends(usuario_actual),
                      sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    doc = await _doc(documento_id, usuario, sesion)
    return await svc.preparacion(sesion, doc, usuario)


@router.get("/{documento_id}/envios")
async def listar(documento_id: int, usuario: Usuario = Depends(usuario_actual),
                 sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> list[dict]:
    """Los envíos registrados del documento (sin el Directorio: para la sección de entrega y el seguimiento)."""
    doc = await _doc(documento_id, usuario, sesion)
    return await svc.listar(sesion, doc.id)


class Composicion(BaseModel):
    destino: str = Field("", max_length=200)
    finalidad: str = Field("remision", max_length=20)
    valores: dict[str, str] = Field(default_factory=dict)
    # La forma del nombre con que firma quien envía (`firmas` de la preparación); vacía, la que la cuenta eligió.
    firma: str = Field("", max_length=20)


@router.post("/{documento_id}/envio/vista")
async def vista(documento_id: int, datos: Composicion, usuario: Usuario = Depends(usuario_actual),
                sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    doc = await _doc(documento_id, usuario, sesion)
    mensaje, plantilla, _ = await svc.componer(sesion, doc, usuario, datos.destino, datos.finalidad, datos.valores,
                                               datos.firma)
    return {**mensaje, "finalidad": plantilla["clave"], "version": plantilla["version"]}


class Registro(Composicion):
    via: str = Field(..., max_length=20)
    contacto: str = Field("", max_length=200)
    # Vacío: solo registrar lo preparado (copiar, abrir); «enviado» o «confirmado»: además, declararlo.
    estado: str = Field("", max_length=20)


async def _respuesta(sesion: AsyncSession, doc: Documento, e: EnvioDocumento, pasa: bool, extra: dict) -> dict:
    from qillqasqa.servicios import vigencia

    await sesion.commit()
    await sesion.refresh(doc)
    envios = await svc.listar(sesion, doc.id)
    # Como el cargo (Edison 2026-10-26), un envío declarado cierra el paso solo con el firmado: se dice si falta.
    return {**extra, "envio": next((x for x in envios if x["id"] == e.id), None), "envios": envios,
            "documento_estado": doc.estado, "envio_automatico": pasa,
            "falta_firmado": await vigencia.firmado_vigente(sesion, doc) is None}


@router.post("/{documento_id}/envios")
async def registrar(documento_id: int, datos: Registro, usuario: Usuario = Depends(usuario_actual),
                    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    from qillqasqa.servicios import vigencia

    doc = await _doc(documento_id, usuario, sesion)
    if datos.via not in svc.VIAS:
        raise HTTPException(422, "Vía desconocida: WhatsApp, correo o en físico.")
    if datos.estado and datos.estado not in ("enviado", "confirmado"):
        raise HTTPException(422, "Estado desconocido.")
    if doc.numero is None:
        raise HTTPException(409, SIN_NUMERO)
    mensaje, plantilla, dest = await svc.componer(sesion, doc, usuario, datos.destino, datos.finalidad, datos.valores,
                                                  datos.firma)
    texto = mensaje["texto"] if datos.via != "presencial" else ""
    firmado = await vigencia.firmado_vigente(sesion, doc)
    personas = dest.get("personas") or []
    e = await svc.registrar(
        sesion, doc, usuario, clave=dest["clave"], destinatario=dest.get("texto") or "", via=datos.via,
        contacto=datos.contacto.strip(), finalidad=plantilla["clave"] if texto else "",
        plantilla_version=plantilla["version"] if texto else 1, texto=texto,
        adjunto_id=firmado.id if firmado else None, persona_id=personas[0]["id"] if len(personas) == 1 else None,
    )
    pasa = await svc.declarar(sesion, doc, e, usuario, datos.estado) if datos.estado else False
    return await _respuesta(sesion, doc, e, pasa, {"texto": texto, "asunto_correo": mensaje["asunto_correo"]})


class Declaracion(BaseModel):
    estado: str = Field(..., max_length=20)


@router.patch("/{documento_id}/envios/{envio_id}")
async def declarar(documento_id: int, envio_id: int, datos: Declaracion, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    doc = await _doc(documento_id, usuario, sesion)
    e = await sesion.get(EnvioDocumento, envio_id)
    if e is None or e.documento_id != doc.id or e.anulado_en is not None:
        raise HTTPException(404, "Ese envío no existe.")
    if datos.estado not in (*svc.ESTADOS, "anulado"):
        raise HTTPException(422, "Estado desconocido.")
    pasa = await svc.declarar(sesion, doc, e, usuario, datos.estado)
    return await _respuesta(sesion, doc, e, pasa, {})


# --- las plantillas (Administración) -------------------------------------------------------------------------------

@router_ajustes.get("")
async def ver_plantillas(usuario: Usuario = Depends(usuario_actual),
                         sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    return {"plantillas": list((await svc.plantillas(sesion)).values()),
            "datos": list(msj.DATOS), "editables": list(msj.EDITABLES), "etiquetas": msj.ETIQUETA_EDITABLE}


class Recordar(BaseModel):
    finalidad: str = Field("", max_length=20)
    # Los valores del formulario para esa finalidad; None = no cambian; {} = olvidarlos (restablecer).
    valores: dict[str, str] | None = None
    firma: str | None = Field(None, max_length=20)
    # El documento tiene su reunión en la Agenda: su coordinación es de él y no se recuerda.
    con_reunion: bool = False


# Antes de `/{finalidad}`: «cuenta» no es una finalidad y la ruta fija debe casar primero.
@router_ajustes.put("/cuenta")
async def recordar(datos: Recordar, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Lo que la cuenta cambió en el formulario de mensajes se mantiene para los documentos siguientes (Edison,
    2026-10-31): se guarda en el servidor, por cuenta, y vale en todos sus equipos."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "Esta información no está disponible para invitados.")
    prefs = await svc.preferencias(sesion, usuario.id)
    if datos.firma is not None:
        if datos.firma and datos.firma not in msj.FIRMAS:
            raise HTTPException(422, "Esa forma del nombre no existe.")
        prefs["firma"] = datos.firma
    if datos.valores is not None:
        vigentes = await svc.plantillas(sesion)
        if datos.finalidad not in vigentes:
            raise HTTPException(422, "Esa finalidad no existe.")
        prefs = msj.recordar(prefs, vigentes[datos.finalidad], datos.valores, datos.con_reunion)
    await svc.guardar_ajuste(sesion, prefs, svc.clave_cuenta(usuario.id))
    await sesion.commit()
    return prefs


class Plantilla(BaseModel):
    texto: str = Field(..., max_length=4000)
    valores: dict[str, str] = Field(default_factory=dict)


@router_ajustes.put("/{finalidad}")
async def guardar_plantilla(finalidad: str, datos: Plantilla, usuario: Usuario = Depends(solo_administrador),
                            sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    try:
        nuevo = msj.guardar(await svc.ajuste(sesion), finalidad, datos.texto, datos.valores)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    await svc.guardar_ajuste(sesion, nuevo)
    await sesion.commit()
    return {"plantillas": list(msj.plantillas(nuevo).values())}


@router_ajustes.delete("/{finalidad}")
async def restaurar_plantilla(finalidad: str, usuario: Usuario = Depends(solo_administrador),
                              sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    if finalidad not in msj.FINALIDADES:
        raise HTTPException(404, "Esa finalidad no existe.")
    nuevo = msj.restaurar(await svc.ajuste(sesion), finalidad)
    await svc.guardar_ajuste(sesion, nuevo)
    await sesion.commit()
    return {"plantillas": list(msj.plantillas(nuevo).values())}
