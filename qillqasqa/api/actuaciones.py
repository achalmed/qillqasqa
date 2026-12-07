"""API de las actuaciones del seguimiento (2026-10-12; servicios/actuaciones.py): listar las de una
entidad (`doc:N` o `entrada:M`), añadir una a mano, confirmar una que vino de un pegado y
retirarla. El pegado de seguimiento que las crea en lote vive en `api/seguimiento.py`
(`POST /api/documentos/{id}/pegar-seguimiento` y `/aplicar-seguimiento`).
"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from qillqasqa.servicios.personal import opcional

from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import Actuacion, Documento
from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.servicios import actuaciones as svc
from qillqasqa.servicios import bitacora
from qillqasqa import eventos as qillqasqa_eventos

router = APIRouter(prefix="/api/actuaciones", tags=["actuaciones"])
_ENTIDAD = re.compile(r"^(doc|entrada):\d{1,9}$")


def _puede_escribir(u: Usuario) -> None:
    if u.rol == "invitado":
        raise HTTPException(403, "La cuenta de invitado solo puede consultar.")


async def _existe(sesion: AsyncSession, entidad: str) -> None:
    if not _ENTIDAD.match(entidad or ""):
        raise HTTPException(422, "La entidad debe ser doc:N o entrada:M.")
    tipo, num = entidad.split(":")
    if tipo == "doc":
        existe = await sesion.get(Documento, int(num)) is not None
    else:
        # Lo recibido es de la Mesa de Partes: por «recibidos.v1» (Punku P2).
        recibidos = opcional("recibidos.v1")
        existe = recibidos is not None and int(num) in await recibidos.existen([int(num)])
    if not existe:
        raise HTTPException(404, "La entidad no existe.")


@router.get("")
async def listar(entidad: str = Query(..., max_length=80), _: Usuario = Depends(usuario_actual),
                 sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    await _existe(sesion, entidad)
    return {"actuaciones": await svc.listar(sesion, entidad), "clases": [{"v": c, "t": svc.ETIQUETA_CLASE[c]} for c in svc.CLASES]}


@router.get("/ruta")
async def ruta(entidad: str = Query(..., max_length=80), _: Usuario = Depends(usuario_actual),
               sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """La ruta del documento (2026-11-07): sus etapas con los días de cada una, dónde está, los códigos y enlaces de la
    entidad. Sale de las actuaciones registradas; sin ellas dice que falta la información."""
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo

    await _existe(sesion, entidad)
    return svc.ruta(await svc.listar(sesion, entidad), _dt.now(ZoneInfo("America/Lima")).date().isoformat())


class Nueva(BaseModel):
    entidad: str = Field(max_length=80)
    fecha: str = Field(min_length=10, max_length=10)
    clase: str = "nota"
    texto: str = Field(min_length=1, max_length=4000)
    fuente: str = Field("", max_length=200)
    # La ruta dentro de la entidad (2026-11-07).
    oficina: str = Field("", max_length=300)
    funcionario: str = Field("", max_length=300)
    codigo: str = Field("", max_length=120)
    enlace: str = Field("", max_length=500)
    # A quién del documento se refiere (2026-11-12): el destinatario o la copia; vacío = el documento entero.
    destino: str = Field("", max_length=300)


@router.post("")
async def crear(datos: Nueva, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    _puede_escribir(usuario)
    await _existe(sesion, datos.entidad)
    if datos.clase not in svc.CLASES:
        raise HTTPException(422, f"Clase desconocida; use una de: {', '.join(svc.CLASES)}.")
    if datos.enlace.strip() and not svc.enlace_valido(datos.enlace):
        raise HTTPException(422, "El enlace de consulta debe empezar con https://.")
    a = svc.crear(sesion, entidad=datos.entidad, fecha=datos.fecha, clase=datos.clase, texto=datos.texto,
                  fuente=datos.fuente, origen="persona", usuario=usuario, oficina=datos.oficina, funcionario=datos.funcionario,
                  codigo=datos.codigo, enlace=datos.enlace, destino=datos.destino)
    if datos.entidad.startswith("doc:"):
        bitacora.registrar(sesion, int(datos.entidad[4:]), usuario, "actuacion", f"{svc.ETIQUETA_CLASE[a.clase]} ({a.fecha}): {a.texto[:160]}")
    await sesion.flush()
    await qillqasqa_eventos.emitir(sesion, "documento.actuacion", datos.entidad,
                                        {"numero": datos.entidad, "clase": a.clase, "texto": a.texto[:200], "fecha": a.fecha, "fuente": a.fuente, "responsable_id": None},
                                        clave=f"{datos.entidad}:actuacion:{a.id}", usuario=usuario)
    await sesion.commit()
    await sesion.refresh(a)
    return svc.como_dict(a, {usuario.id: usuario.nombre_completo})


async def _una(sesion: AsyncSession, aid: int) -> Actuacion:
    a = await sesion.get(Actuacion, aid)
    if a is None or a.retirada_en is not None:
        raise HTTPException(404, "La actuación no existe.")
    return a


@router.post("/{aid}/confirmar")
async def confirmar(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Una actuación de origen 'pegado' pasa a contar: la confirma una persona."""
    _puede_escribir(usuario)
    a = await _una(sesion, aid)
    svc.confirmar(a, usuario)
    if a.entidad.startswith("doc:"):
        bitacora.registrar(sesion, int(a.entidad[4:]), usuario, "actuacion", f"Confirmó: {svc.ETIQUETA_CLASE.get(a.clase, a.clase)} ({a.fecha}): {a.texto[:140]}")
    await sesion.commit()
    return svc.como_dict(a, {usuario.id: usuario.nombre_completo})


@router.delete("/{aid}")
async def retirar(aid: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Aparta la actuación (nada se borra). Quien la creó o el administrador."""
    _puede_escribir(usuario)
    a = await _una(sesion, aid)
    if a.creado_por != usuario.id and usuario.rol != "administrador":
        raise HTTPException(403, "Solo quien la registró o el administrador puede retirarla.")
    svc.retirar(a)
    if a.entidad.startswith("doc:"):
        bitacora.registrar(sesion, int(a.entidad[4:]), usuario, "actuacion", f"Retiró: {svc.ETIQUETA_CLASE.get(a.clase, a.clase)} ({a.fecha}): {a.texto[:140]}")
    await sesion.commit()
    return {"ok": True}


# ------------------------------ el pegado de seguimiento de un RECIBIDO ------------------------------
# (2026-11-13, Edison: la pestaña Seguimiento de un recibido «debe tener su prompt, como la de Gestión documental».)
# El formato `seguimiento-recibido` (qillqa/backend/app/esquemas/pegado/seguimiento-recibido.yml) lo produce
# `prompts/06 legislativo/prompt_29_seguimiento_de_recibido`: lo que el despacho hizo para atender lo que pidió quien
# escribió. Leer no escribe nada (vista previa con cada actuación nueva o ya registrada); aplicar crea las que la persona
# dejó marcadas, con origen 'pegado' (no cuentan hasta que alguien las confirma) y, si se pidió, la tarea de revisión.
# El seguimiento de un documento PROPIO sigue en `api/seguimiento.py` (`/api/documentos/{id}/pegar-seguimiento`).

_RECIBIDO = re.compile(r"^entrada:\d{1,9}$")
FORMATO_RECIBIDO = "seguimiento-recibido"


def _solo_recibido(entidad: str) -> None:
    if not _RECIBIDO.match(entidad or ""):
        raise HTTPException(422, "El seguimiento pegado de aquí es el de un recibido (entrada:M); el de un documento propio va por el documento.")


class PegarRecibido(BaseModel):
    entidad: str = Field(max_length=80)
    texto: str = Field(min_length=1, max_length=60000)


@router.post("/pegar")
async def pegar(datos: PegarRecibido, usuario: Usuario = Depends(usuario_actual),
                sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """La vista previa: lee el bloque y dice, de cada actuación, si es nueva, si ya está o si alguien la retiró."""
    from qillqasqa.puertos import pegado as svc_pegado

    _puede_escribir(usuario)
    _solo_recibido(datos.entidad)
    await _existe(sesion, datos.entidad)
    le = svc_pegado.interpretar(datos.texto, (FORMATO_RECIBIDO,))
    if not le.valido:
        raise HTTPException(422, {"codigo": "pegado_invalido", "errores": le.errores, "avisos": le.avisos,
                                  "formatos": [f for f in svc_pegado.formatos() if f["tipo"] == FORMATO_RECIBIDO]})
    v = le.valores
    existentes = await svc.listar(sesion, datos.entidad, con_retiradas=True)
    proxima = v.get("proxima_revision") or ""
    return {
        "lectura": le.como_dict(),
        "recibido": v.get("recibido") or "",
        "actuaciones": svc.deduplicar(v.get("actuaciones") or [], existentes),
        "estado_propuesto": v.get("estado_propuesto") or "",
        "pendientes": [str(x) for x in v.get("pendientes") or [] if x],
        "resumen": v.get("resumen") or "",
        "proxima_revision": proxima,
        "descartados": [str(x) for x in v.get("descartados") or [] if x],
        "observaciones": [str(x) for x in v.get("observaciones") or [] if x],
        "tarea": {"titulo": f"Revisar la atención de {v.get('recibido') or 'este recibido'}", "vence": proxima} if proxima else None,
    }


class ActuacionDelPegado(BaseModel):
    fecha: str = Field(min_length=10, max_length=10)
    clase: str = "nota"
    texto: str = Field(min_length=1, max_length=4000)
    fuente: str = Field("", max_length=200)
    oficina: str = Field("", max_length=300)
    funcionario: str = Field("", max_length=300)
    codigo: str = Field("", max_length=120)
    enlace: str = Field("", max_length=500)
    destino: str = Field("", max_length=300)


class AplicarRecibido(BaseModel):
    entidad: str = Field(max_length=80)
    actuaciones: list[ActuacionDelPegado] = Field(default_factory=list, max_length=200)
    tarea: dict | None = None            # {titulo, vence: AAAA-MM-DD}
    pegado: dict | None = None           # {version, fuente, texto, campos_propuestos, rechazados}


@router.post("/aplicar")
async def aplicar(datos: AplicarRecibido, usuario: Usuario = Depends(usuario_actual),
                  sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Crea las actuaciones marcadas (origen 'pegado', por confirmar), deja la constancia de lo pegado y, si se pidió, la
    tarea de revisión en Tareas («tareas.v1»)."""
    from qillqasqa.puertos import pegado as svc_pegado

    _puede_escribir(usuario)
    _solo_recibido(datos.entidad)
    await _existe(sesion, datos.entidad)
    for a in datos.actuaciones:
        if a.clase not in svc.CLASES:
            raise HTTPException(422, f"Clase desconocida: {a.clase}.")
        if a.enlace.strip() and not svc.enlace_valido(a.enlace):
            a.enlace = ""
    pegado_id = None
    if datos.pegado and datos.pegado.get("texto"):
        pegado_id = await svc_pegado.constancia(
            usuario.id, FORMATO_RECIBIDO, str(datos.pegado["texto"]), datos.model_dump(exclude={"pegado"}), datos.entidad,
            version=int(datos.pegado.get("version") or 1), fuente=str(datos.pegado.get("fuente") or "yaml"),
            propuestos=datos.pegado.get("campos_propuestos") or {}, rechazados=list(datos.pegado.get("rechazados") or []))
    creadas = 0
    for a in datos.actuaciones:
        svc.crear(sesion, entidad=datos.entidad, fecha=a.fecha, clase=a.clase, texto=a.texto, fuente=a.fuente, origen="pegado",
                  usuario=usuario, pegado_id=pegado_id, oficina=a.oficina, funcionario=a.funcionario, codigo=a.codigo,
                  enlace=a.enlace, destino=a.destino)
        creadas += 1
    await sesion.commit()
    tarea_id = None
    tareas = opcional("tareas.v1")
    if datos.tarea and datos.tarea.get("vence") and tareas is not None:
        vence = str(datos.tarea["vence"])[:10]
        tarea_id = await tareas.crear(
            str(datos.tarea.get("titulo") or "Revisar la atención del recibido")[:300], descripcion="Propuesta por el pegado de seguimiento del recibido.",
            responsable_id=usuario.id, plazo=vence, origen="pegado", externo_id=f"{datos.entidad}:revision:{vence}",
            creado_por=usuario.id, vinculos=[datos.entidad])
    return {"actuaciones": creadas, "tarea_id": tarea_id, "pegado_id": pegado_id}
