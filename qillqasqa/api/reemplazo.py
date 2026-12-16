"""Los documentos de una reunión que se reemplazó por otra (2026-12-15; la Agenda, minka/reemplazo.py).

Desde la ficha del evento, por cada documento vinculado:

    POST /api/documentos/{id}/reescribir      la fecha, la hora o el tema: vista previa y, con `aplicar`, el guardado
                                              por el MISMO camino del editor (`PUT`): versión, firma que se anula en un
                                              numerado (se vuelve a firmar), compilación y agenda
    POST /api/documentos/{id}/archivar        el borrador que era de la reunión de antes (de otro asunto): se archiva,
                                              no se reutiliza
    POST /api/documentos/{id}/precisar        lo ya entregado: un borrador de oficio que lo precisa o lo deja sin
                                              efecto, al mismo destinatario y con la referencia; se numera como todo
                                              (`/generar`, con su revisión)

Con `avisar` falso nada sale al chat ni a Telegram (la Agenda lo manda falso también si el evento está reservado).
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.flujo import transicion_permitida
from qillqasqa.modelos import DocumentoRelacion
from qillqasqa.servicios import bitacora, envio, vigencia
from qillqasqa.servicios import colab as svc_colab
from qillqasqa.servicios import reescritura as rs
from qillqasqa.servicios import visibilidad as svc_vis
from qillqasqa.servicios.numeracion import numero_mostrado
from qillqasqa.tipos import tipo_config

router = APIRouter(prefix="/api/documentos", tags=["documentos"])


class Reemplazo(BaseModel):
    de: str = Field(..., max_length=500)
    a: str = Field("", max_length=500)


class PedidoReescribir(BaseModel):
    reemplazos: list[Reemplazo] = Field(default_factory=list, max_length=20)
    aplicar: bool = False
    version_base: int | None = None
    # Como en el PUT: None = se anula y se informa; False = 409 `anula_firma` sin tocar nada; True = confirmado.
    confirmar_anulacion: bool | None = None
    avisar: bool = True


def _cuerpo_vigente(doc) -> dict:
    """Lo último escrito: en edición simultánea, el texto compartido (si no, se perdería al reemplazar por fuera)."""
    if svc_colab.documento_en_vivo(doc) and doc.borrador and doc.borrador.get("cuerpo"):
        return doc.borrador["cuerpo"]
    return doc.cuerpo or {}


async def _documento(sesion, documento_id: int, usuario: Usuario):
    from qillqasqa.api.documentos import _cargar

    return await _cargar(documento_id, sesion, usuario=usuario)


@router.post("/{documento_id}/reescribir")
async def reescribir(documento_id: int, datos: PedidoReescribir, usuario: Usuario = Depends(usuario_actual),
                     sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Sin `aplicar`: la vista previa (qué párrafos y datos cambian, qué no se encontró y si anula la firma). Con
    `aplicar`: lo guarda como el editor y devuelve lo del `PUT` más la vista."""
    from qillqasqa.api.documentos import DatosDocumento, _exigir_equipo, _exigir_plataforma, guardar

    _exigir_equipo(usuario)
    doc = await _documento(sesion, documento_id, usuario)
    _exigir_plataforma(doc)
    if doc.origen != "qillqa":
        raise HTTPException(409, "Este documento se redactó fuera del editor: se corrige a mano o se precisa con otro oficio.")
    r = rs.reescribir(dict(doc.campos or {}), _cuerpo_vigente(doc), [x.model_dump() for x in datos.reemplazos])
    anula = bool(r["cambia"] and doc.numero is not None
                 and await vigencia.ciclo_activo(sesion, doc, await vigencia.firmado_vigente(sesion, doc)))
    resumen = {"vista": r["vista"], "no_encontrados": r["no_encontrados"], "cambia": r["cambia"],
               "anula_firma": anula, "version": doc.version_contenido, "mostrado": numero_mostrado(doc) or ""}
    if not datos.aplicar or not r["cambia"]:
        return {**resumen, "aplicado": False}
    pedido = DatosDocumento(campos=r["campos"], cuerpo=r["cuerpo"], version_base=datos.version_base,
                            confirmar_anulacion=datos.confirmar_anulacion)
    marca = rs.CALLADO.set(not datos.avisar)
    try:
        bitacora.registrar(sesion, doc.id, usuario, "editado",
                           "Reescrito por el cambio de reunión: " + "; ".join(f"«{x.de}» → «{x.a}»" for x in datos.reemplazos)[:400])
        guardado = await guardar(documento_id, pedido, usuario=usuario, sesion=sesion)
    finally:
        rs.CALLADO.reset(marca)
    return {**resumen, **guardado, "aplicado": True}


class PedidoArchivar(BaseModel):
    motivo: str = Field(..., min_length=1, max_length=500)
    avisar: bool = False


@router.post("/{documento_id}/archivar")
async def archivar(documento_id: int, datos: PedidoArchivar, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """El borrador que ya no corresponde (la reunión cambió de tema): archivado con el motivo, sin número. Un borrador de
    otro asunto no se reutiliza. Lo numerado no pasa por aquí: se corrige en él mismo o se precisa con otro oficio."""
    doc = await _documento(sesion, documento_id, usuario)
    if doc.numero is not None:
        raise HTTPException(409, "Ya tiene número: se corrige en él mismo o se precisa con otro oficio.")
    if not transicion_permitida(doc.estado, "ARCHIVADO", usuario.rol):
        raise HTTPException(403, "Su rol no permite archivar este documento.")
    anterior = doc.estado
    doc.estado = "ARCHIVADO"
    doc.privado = False
    doc.privado_con = []
    await envio.anunciar_estado(sesion, doc, usuario, anterior, avisar=datos.avisar)
    bitacora.registrar(sesion, doc.id, usuario, "estado", f"{anterior} → ARCHIVADO · {datos.motivo.strip()[:200]}")
    await sesion.commit()
    return {"ok": True, "estado": doc.estado}


class PedidoPrecisar(BaseModel):
    modo: str = Field(..., pattern="^(precisa|deja_sin_efecto)$")
    detalle: str = Field("", max_length=1000)   # lo que dice ahora la agenda: «la reunión será el lunes 21…»


@router.post("/{documento_id}/precisar")
async def precisar(documento_id: int, datos: PedidoPrecisar, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """Un borrador de oficio que precisa o deja sin efecto lo ya entregado: al mismo destinatario, con la referencia y
    vinculado a aquel. No se numera aquí: pasa por `/generar` y su revisión, como todo oficio."""
    from qillqasqa.api.documentos import _exigir_equipo, _nuevo_borrador

    _exigir_equipo(usuario)
    origen = await _documento(sesion, documento_id, usuario)
    if not svc_vis.visible_para(origen, usuario):
        raise HTTPException(404, "El documento no existe.")
    mostrado = numero_mostrado(origen) or f"documento {origen.id}"
    campos, cuerpo = rs.oficio_que_precisa(datos.modo, mostrado, dict(origen.campos or {}), datos.detalle)
    cfg = tipo_config("oficio")
    verbo = rs.MODOS[datos.modo]
    doc = await _nuevo_borrador(sesion, usuario, cfg, campos_extra={**campos, "fecha": date.today().isoformat()},
                                cuerpo=cuerpo, detalle=f"Borrador que {verbo} el {mostrado}")
    sesion.add(DocumentoRelacion(origen_id=doc.id, destino_id=origen.id, tipo="relacionado",
                                 nota=f"{verbo[:1].upper()}{verbo[1:]} el {mostrado}", creado_por=usuario.id))
    bitacora.registrar(sesion, origen.id, usuario, "vinculado", f"Se redacta un oficio que {verbo} este documento (id {doc.id})")
    await sesion.commit()
    return {"id": doc.id}
