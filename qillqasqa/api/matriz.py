"""MATRIZ DE SEGUIMIENTO (2026-10-30): a quién se envió cada documento y a quién falta. Ver servicios/matriz.py.

- `GET /api/matriz`: una fila por destinatario de cada documento propio de la entidad (no lo recibido), con su contacto,
  su organización, su lugar y en qué va su envío; y los contactos del Directorio con su organización y su lugar, para
  ver por persona y por organización qué recibió cada uno.
- `PUT /api/matriz/vinculo`: vincula a mano un destinatario (o lo enviado a una organización sin destinatario) con uno o
  más contactos. No toca el contenido del documento ni su versión.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import set_committed_value

from qillqasqa import puertos
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.flujo import transiciones_para
from qillqasqa.latex.redaccion import campos_en_texto
from qillqasqa.modelos import Documento, DocumentoRelacion
from qillqasqa.servicios import adjuntos as svc_adjuntos
from qillqasqa.servicios import bitacora, borradores
from qillqasqa.servicios import etiquetado as svc_etiquetado
from qillqasqa.servicios import instituciones_destino as svc_inst
from qillqasqa.servicios import matriz as svc_matriz
from qillqasqa.servicios import plazos as svc_plazos
from qillqasqa.servicios import visibilidad as svc_vis
from qillqasqa.servicios.instituciones_destino import plano
from qillqasqa.servicios.numeracion import numero_mostrado
from qillqasqa.tipos import asunto_de, es_externo, tipo_config
from tiqsi.puertos import Usuario, usuario_actual

router = APIRouter(prefix="/api/matriz", tags=["matriz"])


def _documentos_de_la_matriz(docs: list[Documento], usuario: Usuario) -> list[Documento]:
    """Lo que el despacho envía (no lo recibido), visible para la cuenta, con algo escrito; lo archivado sin número
    (un borrador descartado) no cuenta."""
    salida = []
    for d in docs:
        if es_externo(d.tipo) or not svc_vis.visible_para(d, usuario):
            continue
        if d.estado == "ARCHIVADO" and d.numero is None:
            continue
        if any(isinstance(v, (list, tuple)) for v in (d.campos or {}).values()):
            set_committed_value(d, "campos", campos_en_texto(d.campos))  # solo en memoria (api/documentos.py)
        if borradores.sin_contenido(d):
            continue
        salida.append(d)
    return salida


@router.get("")
async def matriz(usuario: Usuario = Depends(usuario_actual),
                 sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    docs = list((await sesion.execute(select(Documento).order_by(Documento.actualizado_en.desc()))).scalars().all())
    docs = _documentos_de_la_matriz(docs, usuario)
    ids = [d.id for d in docs]
    idx = await svc_inst.indice(sesion)
    fichas_por_id = {getattr(f, "id", 0): f for f in idx.ficha_por_nombre.values()}
    crudos = await puertos.contactos(usuario.id)
    contactos = svc_matriz.Contactos.de(crudos)
    cat = await svc_adjuntos.por_categoria(sesion, ids)
    respondidos = await svc_plazos.con_respuesta_documental(sesion, ids)
    catalogo = {e.id: e for e in await svc_etiquetado.catalogo(sesion, solo_activas=False)}

    filas: list[dict] = []
    for d in docs:
        destinos = svc_matriz.destinos(d.campos)
        if not destinos:
            if d.numero is None:
                continue  # un borrador sin destinatario aún no tiene a quién enviarse: está en la lista de arriba
            destinos = [svc_matriz.Destino(clave=svc_matriz.SIN_NOMBRE, nombre="")]
        recepciones = cat.get(d.id, {}).get("recepciones", [])
        sindicato = [catalogo[i].nombre for i in (d.etiquetas or [])
                     if i in catalogo and catalogo[i].grupo == svc_matriz.GRUPO_SINDICATO]
        vinculos = d.vinculos or {}
        for dest in destinos:
            org, siglas, ficha = svc_matriz.organizacion_de_texto(dest.institucion, contactos, idx) if dest.institucion else ("", "", None)
            a_mano = [int(x) for x in vinculos.get(dest.clave, []) if int(x) in contactos.por_id]
            if a_mano:
                personas, candidatos = a_mano, []
            else:
                personas, candidatos = svc_matriz.elegir_contacto(dest, contactos, plano(siglas) or plano(org))
            # Manda lo que dice el documento; el contacto completa la organización y el lugar solo si es de la misma
            # organización (o si el documento no la dice): el mismo nombre puede ir a otra institución.
            p = contactos.por_id.get(personas[0]) if personas else None
            lugar = ficha
            if p is not None:
                o2, s2, ficha_p = svc_matriz.organizacion_de_contacto(p, idx, fichas_por_id)
                if svc_matriz.misma_organizacion((org, siglas), (o2, s2)):
                    org, siglas, ficha = o2 or org, s2 or siglas, ficha or ficha_p
                    lugar = p if (p.get("distrito") or p.get("provincia")) else ficha
            if lugar is None:
                lugar = contactos.lugares.get(plano(siglas)) or contactos.lugares.get(plano(org))
            envios = svc_matriz.envios_de(dest, cat.get(d.id, {}).get("envios", []), len(destinos))
            # Un envío confirmado por el destinatario vale como su cargo (2026-10-31).
            con_cargo = (svc_matriz.tiene_cargo(dest, recepciones, len(destinos))
                         or any(e["estado"] == "confirmado" for e in envios))
            envio = svc_matriz.estado_envio(d.estado, d.numero is not None, con_cargo, d.id in respondidos, bool(envios))
            texto_org = org or dest.institucion or dest.cargo
            filas.append({
                "id": f"{d.id}:{dest.clave}",
                "documento_id": d.id,
                "clave": dest.clave,
                "numero_completo": numero_mostrado(d),
                "numero": d.numero,
                "numerado": d.numero is not None,
                "tipo": d.tipo,
                "tipo_nombre": tipo_config(d.tipo)["nombre"],
                "asunto": asunto_de(d.tipo, d.campos),
                "fecha": (d.campos or {}).get("fecha") or "",
                "estado": d.estado,
                "transiciones": transiciones_para(d.estado, usuario.rol),
                "envio": envio,
                # El nombre ESCRITO en el documento (vacío = va a la organización); los contactos vinculados van en `personas`.
                "destinatario": dest.nombre,
                "cargo": dest.cargo if dest.nombre else "",
                "personas": personas,
                "candidatos": candidatos,
                "vinculado_a_mano": bool(a_mano),
                "organizacion": org or dest.institucion,
                "siglas": siglas,
                "tipo_organizacion": svc_matriz.tipo_organizacion(texto_org, ficha, sindicato),
                "provincia": (getattr(lugar, "provincia", None) if not isinstance(lugar, dict) else lugar.get("provincia")) or "",
                "distrito": (getattr(lugar, "distrito", None) if not isinstance(lugar, dict) else lugar.get("distrito")) or "",
                "etiquetas": list(d.etiquetas or []),
                # Por dónde se le hizo llegar, si se declaró (whatsapp, correo, presencial).
                "envio_via": envios[-1]["via"] if envios else "",
                "cargo_recepcion": next((r for r in recepciones if len(destinos) <= 1 or (r.get("etiqueta") or "") == dest.clave), None),
                "responsable_id": d.responsable_id,
                "creado_por": d.creado_por,
                # «Mis documentos» con la regla de la bandeja (web/src/encargo.ts): el encargo manda; sin él, quien lo hizo.
                "mio": (d.responsable_id == usuario.id) if d.responsable_id else d.creado_por == usuario.id,
            })

    salida_contactos = []
    for c in crudos:
        org, siglas, ficha = svc_matriz.organizacion_de_contacto(c, idx, fichas_por_id)
        salida_contactos.append({
            "id": c["id"], "nombre": c["nombre"], "cargo": c.get("organizacion_cargo") or c.get("cargo") or "",
            "organizacion": org, "siglas": siglas,
            "tipo_organizacion": svc_etiquetado.tipo_destinatario(org, ficha) or ("Organización" if org else ""),
            "provincia": c.get("provincia") or getattr(ficha, "provincia", "") or "",
            "distrito": c.get("distrito") or getattr(ficha, "distrito", "") or "",
            "departamento": c.get("departamento") or "",
            "etiquetas": c.get("etiquetas") or [], "destacado": bool(c.get("destacado")), "favorito": bool(c.get("favorito")),
        })
    # Las relaciones entre los documentos de la matriz (responde a, relacionado con): el espacio las muestra y las edita.
    relaciones = []
    if ids:
        for r in (await sesion.execute(select(DocumentoRelacion).where(
                DocumentoRelacion.origen_id.in_(ids), DocumentoRelacion.destino_id.in_(ids)))).scalars():
            relaciones.append({"id": r.id, "origen_id": r.origen_id, "destino_id": r.destino_id, "tipo": r.tipo})
    return {"filas": filas, "contactos": salida_contactos, "relaciones": relaciones, "envio": svc_matriz.ENVIO}


class DatosVinculo(BaseModel):
    documento_id: int
    clave: str = Field(max_length=300)
    personas: list[int] = Field(default_factory=list, max_length=40)


@router.put("/vinculo")
async def vincular(datos: DatosVinculo, usuario: Usuario = Depends(usuario_actual),
                   sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    """A qué contactos corresponde un destinatario del documento (o, con la clave «*», a quiénes se entregó lo enviado
    a una organización sin destinatario). Una lista vacía quita el vínculo y vuelve al reconocimiento por nombre."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "El rol invitado solo puede leer.")
    doc = await sesion.get(Documento, datos.documento_id, with_for_update=True)
    if doc is None or not svc_vis.visible_para(doc, usuario):
        raise HTTPException(404, "El documento no existe.")
    claves = {d.clave for d in svc_matriz.destinos(campos_en_texto(doc.campos or {}))} | {svc_matriz.SIN_NOMBRE}
    if datos.clave not in claves:
        raise HTTPException(422, "Ese destinatario ya no está en el documento: recargue la matriz.")
    personas = list(dict.fromkeys(int(x) for x in datos.personas if x))
    vinculos = dict(doc.vinculos or {})
    if personas:
        vinculos[datos.clave] = personas
    else:
        vinculos.pop(datos.clave, None)
    doc.vinculos = vinculos
    nombres = [p.nombre for p in (await puertos.personas(personas)).values()] if personas else []
    destino = "la organización" if datos.clave == svc_matriz.SIN_NOMBRE else datos.clave
    bitacora.registrar(sesion, doc.id, usuario, "vinculo",
                       f"{destino} → {', '.join(nombres)}" if nombres else f"{destino}: sin contacto vinculado")
    await sesion.commit()
    return {"documento_id": doc.id, "clave": datos.clave, "personas": personas}
