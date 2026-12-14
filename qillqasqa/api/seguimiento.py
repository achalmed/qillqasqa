"""Seguimiento del documento: comentarios, responsable y registro en el STD.

Tres piezas que responden a los pedidos de Edison del 2026-09-04:

  §1  Registro en el STD del Congreso — el último paso de la ruta del oficio.
      El sistema EXIGE tener antes la constancia de recepción; el «check verde»
      de la bandeja sale de `servicios/tramite.py`.
  §3  Observaciones — el diputado no puede observar sin decir qué corregir
      (la guarda vive en `documentos.py::cambiar_estado`, que usa este módulo).
  §4  Encargos — al devolver a borrador se deja la indicación del trabajo y se
      asigna un responsable (el diputado u otra persona), con historial.

Va en su propio router para no seguir engordando `api/documentos.py`; comparte
el prefijo /api/documentos porque todo cuelga de un documento.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import Asignacion, Comentario, Documento
from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.servicios import ambito as svc_ambito
from qillqasqa.servicios import bitacora, envio, revision, tramite
from qillqasqa.servicios import visibilidad as svc_vis
from qillqasqa import eventos as qillqasqa_eventos
from qillqasqa import puertos
from qillqasqa.servicios import comentarios as svc_com

router = APIRouter(prefix="/api/documentos", tags=["seguimiento"])


# ------------------------------ entrada ------------------------------

class NuevoComentario(BaseModel):
    texto: str = Field(min_length=svc_com.LARGO_MINIMO, max_length=4000)
    tipo: str = "observacion"
    # A quién se dirige (opcional): por omisión, el responsable vigente.
    dirigido_a: int | None = None
    # Parte del documento a la que se refiere (clave de campo o de sección;
    # ver servicios/comentarios.py::ETIQUETA_SECCION). Vacío = general.
    seccion: str = Field(default="", max_length=40)


class PedidoContexto(BaseModel):
    # «revision» (prompt_20, antes de firmar) o «seguimiento» (prompt_15).
    para: str = Field(default="revision", pattern="^(revision|seguimiento)$")
    # Lo que el editor tiene en pantalla, guardado o no; sin ellos, lo guardado.
    campos: dict[str, str] | None = None
    cuerpo_texto: str | None = Field(default=None, max_length=200_000)


class ComentarioLote(BaseModel):
    texto: str = Field(min_length=svc_com.LARGO_MINIMO, max_length=4000)
    tipo: str = "observacion"
    seccion: str = Field(default="", max_length=40)


class LoteComentarios(BaseModel):
    comentarios: list[ComentarioLote] = Field(default_factory=list, max_length=60)
    origen: str = Field(default="", max_length=80)


class LevantarComentario(BaseModel):
    respuesta: str = Field(default="", max_length=4000)


class CambioResponsable(BaseModel):
    # None = quitar el responsable (el documento queda sin dueño).
    responsable_id: int | None = None
    # Indicación del trabajo encargado; se guarda como comentario 'indicacion'.
    nota: str = Field(default="", max_length=4000)
    # «firmante»: se le encarga FIRMARLO (2026-12-11). Con el documento aprobado, todo encargo lo es.
    funcion: str = Field(default="", max_length=20)


class RegistroStd(BaseModel):
    registrado: bool = True
    numero: str = Field(default="", max_length=120)
    fecha: str = Field(default="", max_length=20)  # ISO
    nota: str = Field(default="", max_length=1000)


# ------------------------------ helpers ------------------------------

async def _cargar(documento_id: int, sesion: AsyncSession) -> Documento:
    doc = await sesion.get(Documento, documento_id)
    if doc is None:
        raise HTTPException(404, "El documento no existe.")
    return doc


async def _nombres(sesion: AsyncSession, ids: set[int]) -> dict[int, str]:
    """Mapa id -> nombre completo para las cuentas citadas (una consulta)."""
    return await puertos.nombres_de(ids)   # las cuentas, por «identidad.v1» (Q4c)


async def _validar_usuario(sesion: AsyncSession, usuario_id: int) -> Usuario:
    u = await puertos.cuenta(usuario_id)
    if u is None or not u.activo:
        raise HTTPException(422, "La persona indicada no es una cuenta activa.")
    return u


# ------------------------------ comentarios --------------------------

@router.post("/{documento_id}/abrir")
async def abrir(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Registra que alguien ABRIÓ el documento para trabajarlo.

    Hoy tiene una sola consecuencia: si el diputado o un asesor abre un
    borrador, el documento pasa solo a «En revisión» (servicios/revision.py) —
    abrirlo ES el hecho de estar revisándolo, y la secretaría lo ve al
    instante sin que nadie tenga que acordarse de cambiar el estado.

    Es un POST y no un efecto colgado del GET del documento a propósito: ese
    GET se pide varias veces por documento (la ruta sondea el origen para
    elegir la vista, el editor refresca el estado tras cada acción) y un efecto
    ahí se dispararía donde nadie lo espera. Aquí la intención es explícita:
    la vista lo llama UNA vez, al montarse.
    """
    doc = await _cargar(documento_id, sesion)
    if not svc_vis.visible_para(doc, usuario):
        raise HTTPException(404, "El documento no existe.")
    movido = await revision.al_abrir(sesion, doc, usuario)
    if movido:
        await sesion.commit()
    return {"estado": doc.estado, "revision_automatica": movido}


@router.get("/{documento_id}/comentarios")
async def listar_comentarios(
    documento_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Observaciones, indicaciones y notas del documento (más reciente
    primero). El AUTOR sí se muestra a todos los roles: el objetivo del panel
    es saber quién pide qué corrección."""
    await _cargar(documento_id, sesion)
    filas = (
        (
            await sesion.execute(
                select(Comentario)
                .where(Comentario.documento_id == documento_id)
                .order_by(Comentario.creado_en.desc())
            )
        )
        .scalars()
        .all()
    )
    citados = {c.usuario_id for c in filas}
    citados |= {c.dirigido_a for c in filas if c.dirigido_a}
    citados |= {c.resuelto_por for c in filas if c.resuelto_por}
    nombres = await _nombres(sesion, citados)
    return [svc_com.vista(c, nombres) for c in filas]


@router.post("/{documento_id}/contexto-ia")
async def contexto_ia(
    documento_id: int,
    datos: PedidoContexto,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El documento como texto para pegar debajo de un prompt (servicios/contexto_ia.py). Solo lee."""
    from qillqasqa.servicios import contexto_ia
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.tipos import tipo_config

    doc = await _cargar(documento_id, sesion)
    texto = await contexto_ia.contexto(
        sesion, doc, para=datos.para,
        numero=numero_mostrado(doc) if doc.numero is not None else "",
        tipo_nombre=str(tipo_config(doc.tipo).get("nombre") or doc.tipo),
        campos=datos.campos, cuerpo_texto=datos.cuerpo_texto,
    )
    return {"texto": texto}


@router.post("/{documento_id}/comentarios/lote", status_code=201)
async def crear_comentarios_lote(
    documento_id: int,
    datos: LoteComentarios,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Las observaciones de una revisión con IA, cada una junto a su campo (2026-10-26). Las deja quien pegó la
    respuesta, en su propio documento: sin avisos ni cambio de estado (no es la revisión de otra persona), y una
    sola línea en la bitácora."""
    doc = await _cargar(documento_id, sesion)
    # Pegar DOS VECES la misma respuesta de la IA duplicaba cada observación, y había que cerrarlas una por
    # una (Edison, 2026-11-28: «he pegado dos veces el mismo resultado y se duplicaron»).
    filas = await sesion.execute(
        select(Comentario.texto, Comentario.seccion, Comentario.tipo, Comentario.resuelto).where(
            Comentario.documento_id == doc.id
        )
    )
    # La regla de qué se repite y qué no vive en `servicios/comentarios.py::cuales_faltan`, con sus pruebas.
    faltan = svc_com.cuales_faltan(
        [(texto, seccion, tipo, resuelto) for texto, seccion, tipo, resuelto in filas.all()],
        [(c.texto, c.seccion, c.tipo) for c in datos.comentarios],
    )
    repetidos = len(datos.comentarios) - len(faltan)
    creados = [
        svc_com.crear(
            sesion, doc.id, usuario, datos.comentarios[i].texto,
            tipo=datos.comentarios[i].tipo, dirigido_a=doc.responsable_id, seccion=datos.comentarios[i].seccion,
        )
        for i in faltan
    ]
    if creados:
        origen = f" ({datos.origen})" if datos.origen else ""
        bitacora.registrar(sesion, doc.id, usuario, "comentario", f"{len(creados)} observaciones de la revisión{origen}")
    await sesion.commit()
    return {"creados": len(creados), "repetidos": repetidos}


@router.post("/{documento_id}/comentarios", status_code=201)
async def crear_comentario(
    documento_id: int,
    datos: NuevoComentario,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Deja un comentario y, si es una OBSERVACIÓN de quien puede observar,
    mueve el documento a «Observado» en el mismo paso (Edison 2026-09-05).

    Antes había dos caminos que hacían falta a la vez: observar desde
    `PUT /estado` (que exige el comentario) o comentar aquí sin mover nada. El
    diputado escribía la observación y el documento seguía «En revisión». Ahora
    escribir la observación basta: `servicios/revision.py` decide si mueve —solo
    si esa persona podría haber hecho ese cambio a mano—. `PUT /estado` sigue
    funcionando igual para quien prefiera el camino explícito."""
    doc = await _cargar(documento_id, sesion)
    if datos.tipo not in svc_com.TIPOS:
        raise HTTPException(422, f"Tipo de comentario no válido: {datos.tipo}")
    if datos.dirigido_a:
        await _validar_usuario(sesion, datos.dirigido_a)
    c = svc_com.crear(
        sesion,
        doc.id,
        usuario,
        datos.texto,
        tipo=datos.tipo,
        dirigido_a=datos.dirigido_a or doc.responsable_id,
        seccion=datos.seccion,
    )
    donde = f" [{svc_com.ETIQUETA_SECCION[c.seccion]}]" if c.seccion else ""
    bitacora.registrar(
        sesion,
        doc.id,
        usuario,
        "comentario",
        f"{svc_com.ETIQUETA_TIPO.get(c.tipo, c.tipo)}{donde}: {c.texto[:200]}",
    )
    # La observación mueve el trámite: EN_REVISION → OBSERVADO, o ENVIADO →
    # OBSERVADO_ENVIADO si el documento ya salió de la entidad.
    movido = await revision.al_observar(sesion, doc, usuario, c)
    # Aviso a quien debe atenderla: el destinatario del comentario, el
    # responsable vigente o, en su defecto, quien creó el documento.
    donde = f" [{svc_com.ETIQUETA_SECCION[c.seccion]}]" if c.seccion else ""
    qillqasqa_eventos.avisar(
        sesion,
        c.dirigido_a or doc.responsable_id or doc.creado_por,
        f"{usuario.nombre_completo} dejó una {svc_com.ETIQUETA_TIPO.get(c.tipo, c.tipo).lower()}{donde}: "
        f"{c.texto[:120]}",
        tipo=c.tipo,
        documento_id=doc.id,
        evitar=usuario.id,
    )
    await sesion.commit()
    await sesion.refresh(c)
    nombres = await _nombres(sesion, {c.usuario_id, c.dirigido_a or 0})
    return {
        **svc_com.vista(c, nombres),
        "estado": doc.estado,
        "estado_automatico": movido,
    }


class MoverComentario(BaseModel):
    seccion: str = Field(default="", max_length=40)


@router.put("/{documento_id}/comentarios/{comentario_id}/seccion")
async def mover_comentario(
    documento_id: int,
    comentario_id: int,
    datos: MoverComentario,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lleva una observación a la parte que le toca (Edison, 2026-11-28: «deben estar en su formulario
    correspondiente, no sueltas»).

    La revisión con IA elige la parte y a veces se equivoca o la deja en «General»; el prompt ya exige
    acertar, pero lo automático necesita su ajuste a mano, y las que ya están guardadas no se arreglan
    solas. Mover no cambia el texto ni al autor: solo dónde se lee. Queda en la bitácora."""
    doc = await _cargar(documento_id, sesion)
    c = await sesion.get(Comentario, comentario_id)
    if c is None or c.documento_id != doc.id:
        raise HTTPException(404, "El comentario no existe.")
    if datos.seccion and datos.seccion not in svc_com.ETIQUETA_SECCION:
        raise HTTPException(422, f"Esa parte del documento no existe: {datos.seccion}")
    antes, ahora = c.seccion or "", datos.seccion or ""
    if antes == ahora:
        return {"seccion": ahora}
    c.seccion = ahora
    bitacora.registrar(
        sesion, doc.id, usuario, "comentario",
        f"Observación movida de «{svc_com.ETIQUETA_SECCION.get(antes, antes or 'General')}» "
        f"a «{svc_com.ETIQUETA_SECCION.get(ahora, ahora or 'General')}»",
    )
    await sesion.commit()
    return {"seccion": ahora}


@router.post("/{documento_id}/comentarios/{comentario_id}/levantar")
async def levantar_comentario(
    documento_id: int,
    comentario_id: int,
    datos: LevantarComentario,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Da por atendida una observación o indicación: quien corrigió explica
    cómo la levantó. No se borra nada — queda la traza completa.

    Si con esto ya no quedan observaciones pendientes, el documento vuelve solo
    al punto donde estaba (OBSERVADO → En revisión, OBSERVADO_ENVIADO →
    Enviado): así se cierra el circuito observación → corrección → reenvío sin
    que nadie tenga que acordarse de mover el estado."""
    doc = await _cargar(documento_id, sesion)
    c = await sesion.get(Comentario, comentario_id)
    if c is None or c.documento_id != documento_id:
        raise HTTPException(404, "El comentario no existe.")
    if c.resuelto:
        raise HTTPException(409, "Ese comentario ya estaba atendido.")
    svc_com.levantar(c, usuario, datos.respuesta)
    bitacora.registrar(
        sesion,
        documento_id,
        usuario,
        "comentario_levantado",
        f"{svc_com.ETIQUETA_TIPO.get(c.tipo, c.tipo)} atendida: {c.texto[:120]}"
        + (f" — {datos.respuesta[:120]}" if datos.respuesta.strip() else ""),
    )
    movido = await revision.al_levantar(sesion, doc, usuario)
    # Aviso a quien OBSERVÓ: la subsanación está lista para que la revise y dé
    # conformidad (Edison 2026-09-05). Queda pendiente de conformidad.
    c.conformidad = ""
    qillqasqa_eventos.avisar(
        sesion,
        c.usuario_id,
        f"{usuario.nombre_completo} subsanó su observación «{c.texto[:80]}». "
        "Revise la nueva versión y dé su conformidad.",
        tipo="subsanacion",
        documento_id=doc.id,
        evitar=usuario.id,
    )
    await sesion.commit()
    await sesion.refresh(c)
    nombres = await _nombres(sesion, {c.usuario_id, c.resuelto_por or 0})
    return {
        **svc_com.vista(c, nombres),
        "estado": doc.estado,
        "estado_automatico": movido,
    }


class Conformidad(BaseModel):
    valor: str = Field(pattern="^(conforme|pendiente)$")


@router.post("/{documento_id}/comentarios/{comentario_id}/conformidad")
async def conformidad_comentario(
    documento_id: int,
    comentario_id: int,
    datos: Conformidad,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Quien OBSERVÓ revisa la subsanación: «conforme» la cierra del todo;
    «pendiente» la REABRE (vuelve a resuelto=False y el documento vuelve a
    Observado, igual que una observación nueva). Cierra el circuito
    observación → subsanación → conformidad con trazabilidad completa."""
    doc = await _cargar(documento_id, sesion)
    c = await sesion.get(Comentario, comentario_id)
    if c is None or c.documento_id != documento_id:
        raise HTTPException(404, "El comentario no existe.")
    if not c.resuelto:
        raise HTTPException(409, "La observación todavía no fue subsanada.")
    if c.usuario_id != usuario.id and usuario.rol != "administrador":
        raise HTTPException(403, "Solo quien hizo la observación puede dar conformidad.")
    movido = False
    if datos.valor == "conforme":
        c.conformidad = "conforme"
        bitacora.registrar(sesion, doc.id, usuario, "conformidad",
                           f"Conforme con la subsanación: {c.texto[:120]}")
        qillqasqa_eventos.avisar(sesion, c.resuelto_por, f"{usuario.nombre_completo} dio conformidad a la subsanación de «{c.texto[:80]}».",
                        tipo="conformidad", documento_id=doc.id, evitar=usuario.id)
    else:
        c.conformidad = ""
        c.resuelto = False
        quien = c.resuelto_por
        c.resuelto_por = None
        c.resuelto_en = None
        bitacora.registrar(sesion, doc.id, usuario, "comentario",
                           f"Observación reabierta (sigue pendiente): {c.texto[:120]}")
        movido = await revision.al_observar(sesion, doc, usuario, c)
        qillqasqa_eventos.avisar(sesion, quien or doc.responsable_id or doc.creado_por,
                        f"{usuario.nombre_completo} indicó que la observación «{c.texto[:80]}» sigue pendiente.",
                        tipo="reapertura", documento_id=doc.id, evitar=usuario.id)
    await sesion.commit()
    await sesion.refresh(c)
    nombres = await _nombres(sesion, {c.usuario_id, c.resuelto_por or 0})
    return {**svc_com.vista(c, nombres), "estado": doc.estado, "estado_automatico": movido}


# ------------------------------ responsable --------------------------

@router.get("/{documento_id}/asignaciones")
async def listar_asignaciones(
    documento_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Historial de encargos del documento (quién lo tuvo y con qué
    indicación), más reciente primero."""
    await _cargar(documento_id, sesion)
    filas = (
        (
            await sesion.execute(
                select(Asignacion)
                .where(Asignacion.documento_id == documento_id)
                .order_by(Asignacion.creado_en.desc())
            )
        )
        .scalars()
        .all()
    )
    nombres = await _nombres(
        sesion,
        {a.asignado_por for a in filas} | {a.responsable_id for a in filas if a.responsable_id},
    )
    return [
        {
            "id": a.id,
            "responsable": nombres.get(a.responsable_id or 0, "") or "— sin responsable —",
            "responsable_id": a.responsable_id,
            "asignado_por": nombres.get(a.asignado_por, ""),
            # «revisor» si se le eligió al enviar a revisión (2026-12-11): la del más reciente nombra a quien lo tiene.
            "funcion": a.funcion,
            "nota": a.nota,
            "creado_en": a.creado_en.isoformat() if a.creado_en else None,
        }
        for a in filas
    ]


@router.put("/{documento_id}/responsable")
async def cambiar_responsable(
    documento_id: int,
    datos: CambioResponsable,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Encarga el documento a alguien (el diputado u otra persona) con la
    indicación de lo que debe hacer. Cada cambio se apunta en el historial y
    la indicación queda como comentario PENDIENTE del nuevo responsable."""
    doc = await _cargar(documento_id, sesion)
    destino = None
    if datos.responsable_id:
        destino = await _validar_usuario(sesion, datos.responsable_id)
    anterior = doc.responsable_id
    doc.responsable_id = destino.id if destino else None
    # En calidad de qué lo recibe (2026-12-11). Cambiar a quien lo tiene mientras está en revisión es cambiar de
    # revisor; encargarlo ya aprobado (o pedirlo así) es encargar la FIRMA (Edison: «que el revisor pueda asignar una
    # persona para que lo firme»). La tarea «Firmar y subir el firmado de…» no se crea aquí: la pone Tareas para quien
    # tiene el documento y la cierra sola cuando sube el firmado (minka, tareas_automaticas).
    funcion = ""
    if doc.responsable_id:
        if doc.estado == "EN_REVISION":
            funcion = "revisor"
        elif datos.funcion == "firmante" or doc.estado == "APROBADO":
            funcion = "firmante"
    sesion.add(
        Asignacion(
            documento_id=doc.id,
            responsable_id=doc.responsable_id,
            asignado_por=usuario.id,
            funcion=funcion,
            nota=datos.nota.strip(),
        )
    )
    # La indicación es un comentario dirigido al nuevo responsable: así la ve
    # en el documento, no solo en un historial que nadie abre.
    if datos.nota.strip():
        svc_com.crear(
            sesion,
            doc.id,
            usuario,
            datos.nota,
            tipo="indicacion",
            dirigido_a=doc.responsable_id,
        )
    qillqasqa_eventos.avisar(
        sesion, doc.responsable_id,
        f"{usuario.nombre_completo} le encargó {'firmar el' if funcion == 'firmante' else 'el'} documento"
        + (f": {datos.nota.strip()[:120]}" if datos.nota.strip() else "."),
        tipo="indicacion", documento_id=doc.id, evitar=usuario.id,
    )
    nombres = await _nombres(sesion, {anterior or 0, doc.responsable_id or 0})
    bitacora.registrar(
        sesion,
        doc.id,
        usuario,
        "responsable",
        f"{nombres.get(anterior or 0, '— sin responsable —')} → "
        f"{nombres.get(doc.responsable_id or 0, '— sin responsable —')}"
        + (" (para firmar)" if funcion == "firmante" else "")
        + (f" · {datos.nota.strip()[:200]}" if datos.nota.strip() else ""),
    )
    await sesion.commit()
    return {
        "ok": True,
        "responsable_id": doc.responsable_id,
        "responsable": nombres.get(doc.responsable_id or 0, ""),
    }


# ------------------------------ ámbito -------------------------------

class CambioAmbito(BaseModel):
    # '' = que lo deduzca el sistema; 'interno' | 'externo' = lo fija la persona.
    ambito: str = Field(default="", max_length=20)


@router.put("/{documento_id}/ambito")
async def cambiar_ambito(
    documento_id: int,
    datos: CambioAmbito,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Fija a mano si el documento es interno o externo, o devuelve la decisión
    al sistema (`ambito` vacío).

    Existe porque ninguna regla acierta siempre: el despacho conoce casos que
    el directorio no refleja todavía. Cambiar el ámbito cambia el trámite —un
    interno deja de esperar cargo de recepción—, así que queda en la bitácora.
    """
    valor = datos.ambito.strip().lower()
    if valor not in ("", svc_ambito.INTERNO, svc_ambito.EXTERNO):
        raise HTTPException(422, "El ámbito debe ser «interno», «externo» o vacío.")
    doc = await _cargar(documento_id, sesion)
    anterior = doc.ambito or "automático"
    doc.ambito = valor
    bitacora.registrar(
        sesion, doc.id, usuario, "ambito",
        f"Ámbito del documento: {anterior} → {valor or 'automático'}",
    )
    await sesion.commit()
    nuevo = await tramite.de_documento(sesion, doc)
    permitido, motivo = tramite.puede_registrar_std(nuevo)
    return {
        "ok": True,
        **nuevo,
        "std_nota": doc.std_nota or "",
        "plazo_legal": doc.plazo_legal or {},
        "puede_std": permitido,
        "motivo_std": motivo,
    }


# ------------------------------ registro en el STD -------------------

@router.get("/{documento_id}/tramite")
async def ver_tramite(
    documento_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Los cuatro hitos de la ruta del oficio y si el proceso está completo."""
    doc = await _cargar(documento_id, sesion)
    estado = await tramite.de_documento(sesion, doc)
    permitido, motivo = tramite.puede_registrar_std(estado)
    return {**estado, "std_nota": doc.std_nota or "", "plazo_legal": doc.plazo_legal or {}, "puede_std": permitido, "motivo_std": motivo,
            "plazo": await _plazo_de(sesion, doc)}


async def _plazo_de(sesion: AsyncSession, doc: Documento) -> dict | None:
    """El plazo de respuesta calculado de un documento (servicios/plazos.py), o None si no lleva."""
    from qillqasqa.servicios import adjuntos as svc_adjuntos, plazos

    cat = await svc_adjuntos.por_categoria(sesion, [doc.id])
    return (await plazos.de_documentos(sesion, [doc], svc_adjuntos.primera_recepcion(cat))).get(doc.id)


class PlazoManual(BaseModel):
    """`activo`: True lo pone aunque la regla no lo reconozca, False lo apaga, None lo devuelve a la regla. `dias` y
    `desde` corrigen el cómputo (vacío = el de la regla y la fecha del cargo)."""
    activo: bool | None = None
    dias: int | None = Field(None, ge=1, le=120)
    desde: str | None = Field(None, max_length=10)


@router.put("/{documento_id}/plazo")
async def poner_plazo(
    documento_id: int,
    datos: PlazoManual,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El plazo de respuesta a mano (2026-10-22, Edison: «identificar automáticamente y también activar manualmente»)."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite cambiar el seguimiento.")
    doc = await _cargar(documento_id, sesion)
    p = dict(doc.plazo_legal or {})
    for clave, valor in (("activo", datos.activo), ("dias", datos.dias), ("desde", (datos.desde or "").strip() or None)):
        if valor is None:
            p.pop(clave, None)
        else:
            p[clave] = valor
    doc.plazo_legal = p
    texto = ("Plazo de respuesta activado a mano" if datos.activo else "Plazo de respuesta apagado" if datos.activo is False
             else "Plazo de respuesta según la regla")
    detalle = ", ".join(x for x in (f"{datos.dias} días hábiles" if datos.dias else "", f"desde el {datos.desde}" if datos.desde else "") if x)
    bitacora.registrar(sesion, doc.id, usuario, "plazo_legal", texto + (f" ({detalle})" if detalle else ""))
    await sesion.commit()
    return {"ok": True, "plazo_legal": doc.plazo_legal, "plazo": await _plazo_de(sesion, doc)}


async def _reiteracion_de(sesion: AsyncSession, original: Documento) -> dict:
    """Lo que llevará la reiteración de `original`: tipo, campos (asunto, referencia, destinatario), párrafos y el plazo
    del original. Lo comparten la vista previa del diálogo y la creación, para que diga lo mismo que se crea."""
    from qillqasqa.servicios import plazos
    from qillqasqa.servicios.numeracion import numero_mostrado

    if original.numero is None:
        raise HTTPException(422, "Solo se reitera un documento ya numerado y enviado.")
    plazo = await _plazo_de(sesion, original) or {}
    o = original.campos or {}
    fecha_original = str(o.get("fecha") or "")  # ISO o «04 de agosto del 2026»: fecha_larga lee las dos
    referencia = numero_mostrado(original) + (f" ({plazos.fecha_larga(fecha_original)})" if fecha_original else "")
    campos = {"asunto": plazos.asunto_reiteracion(str(o.get("asunto") or "")), "referencia": referencia}
    for clave in ("destinatario_tratamiento", "destinatario_nombre", "destinatario_cargo", "destinatario_institucion"):
        if o.get(clave):
            campos[clave] = o[clave]
    parrafos = plazos.cuerpo_reiteracion(
        tratamiento=str(o.get("destinatario_tratamiento") or ""), recibido=str(plazo.get("desde") or fecha_original),
        vence=str(plazo.get("vence") or ""), estimado=bool(plazo.get("estimado", True)),
        expediente=original.expediente_entidad or "", pedido=plazo.get("regla", "pedido") == "pedido")
    return {"tipo": original.tipo if original.tipo.startswith("oficio") else "oficio", "campos": campos,
            "parrafos": parrafos, "plazo": plazo or None, "original": numero_mostrado(original),
            "dias": plazos.PLAZO_REITERACION}


@router.get("/{documento_id}/reiterar")
async def ver_reiteracion(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """La vista previa de la reiteración, para el diálogo «Reiterar el pedido» (2026-10-26): no crea nada."""
    return await _reiteracion_de(sesion, await _cargar(documento_id, sesion))


@router.post("/{documento_id}/reiterar")
async def reiterar(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El oficio BORRADOR que reitera un pedido sin respuesta (2026-10-22, Edison: «mandar un nuevo documento de
    reiteración en caso no responda o venza el plazo»): al mismo destinatario, con el original en la referencia y el
    texto de la casa (servicios/plazos.py). Lleva siete días hábiles desde que se reciba y queda anotado en el original;
    se revisa en el editor antes de numerar."""
    from qillqasqa.api.documentos import NuevoDocumento, crear as crear_documento
    from qillqasqa.servicios import plazos
    from qillqasqa.servicios.numeracion import numero_mostrado

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite crear documentos.")
    original = await _cargar(documento_id, sesion)
    r = await _reiteracion_de(sesion, original)
    parrafos = r["parrafos"]
    nuevo = await crear_documento(NuevoDocumento(tipo=r["tipo"]), usuario=usuario, sesion=sesion)
    doc = (await sesion.execute(select(Documento).where(Documento.id == nuevo["id"]))).scalar_one()
    doc.campos = {**(doc.campos or {}), **r["campos"]}
    doc.cuerpo = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": t}]} for t in parrafos]}
    doc.plazo_legal = {"reitera": original.id, "dias": plazos.PLAZO_REITERACION}
    original.plazo_legal = {**(original.plazo_legal or {}),
                            "reiteraciones": [*((original.plazo_legal or {}).get("reiteraciones") or []), doc.id]}
    bitacora.registrar(sesion, doc.id, usuario, "creado", f"Reitera el {numero_mostrado(original)}")
    bitacora.registrar(sesion, original.id, usuario, "reiteracion", "Se preparó su reiteración (borrador)")
    await sesion.commit()
    return {"documento_id": doc.id}


class ExpedienteEntidad(BaseModel):
    numero: str = Field(default="", max_length=120)


@router.put("/{documento_id}/expediente-entidad")
async def poner_expediente_entidad(
    documento_id: int,
    datos: ExpedienteEntidad,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Corrige o escribe a mano el n.º de expediente que la entidad dio al documento (el
    sistema lo lee solo del cargo de recepción cuando el PDF tiene texto)."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite cambiar el seguimiento.")
    doc = await _cargar(documento_id, sesion)
    doc.expediente_entidad = datos.numero.strip()
    bitacora.registrar(
        sesion, doc.id, usuario, "expediente_externo",
        f"N.º de expediente de la entidad: {doc.expediente_entidad}" if doc.expediente_entidad else "Quitó el n.º de expediente de la entidad",
    )
    await sesion.commit()
    return {"expediente_entidad": doc.expediente_entidad}


@router.put("/{documento_id}/std")
async def registrar_std(
    documento_id: int,
    datos: RegistroStd,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Marca (o desmarca) el registro del documento en el Sistema de Trámite
    Documentario del Congreso.

    REGLA DEL DESPACHO para los documentos EXTERNOS: para registrar hace falta
    la constancia de recepción — en Mesa de Partes / Oficialía Mayor se
    registra el cargo, no el oficio suelto. Sin ella, 409 con el motivo.

    En los INTERNOS es al revés: el registro en el STD ES la prueba de entrega,
    así que no se pide nada antes y, al marcarlo, el documento pasa solo a
    ENVIADO (Edison 2026-09-05; la regla vive en servicios/envio.py).

    Desmarcar siempre se permite (fue un error de digitación) y queda en la
    bitácora.
    """
    doc = await _cargar(documento_id, sesion)
    estado = await tramite.de_documento(sesion, doc)
    if datos.registrado:
        permitido, motivo = tramite.puede_registrar_std(estado)
        if not permitido:
            raise HTTPException(409, motivo)
        doc.std_registrado = True
        doc.std_numero = datos.numero.strip()
        doc.std_fecha = datos.fecha.strip()
        doc.std_nota = datos.nota.strip()
        doc.std_registrado_por = usuario.id
        detalle = "Registrado en el STD del Congreso" + (
            f" — expediente {doc.std_numero}" if doc.std_numero else ""
        ) + (f" ({doc.std_fecha})" if doc.std_fecha else "")
    else:
        doc.std_registrado = False
        doc.std_numero = ""
        doc.std_fecha = ""
        doc.std_nota = datos.nota.strip()
        doc.std_registrado_por = None
        detalle = "Se retiró la marca de registro en el STD"
    bitacora.registrar(sesion, doc.id, usuario, "std", detalle)
    # En un interno, registrarlo en el STD es lo que prueba que salió: el envío
    # automático se evalúa aquí y no espera a que suban un archivo.
    enviado_solo = await envio.verificar(sesion, doc, usuario) if datos.registrado else False
    await sesion.commit()
    nuevo = await tramite.de_documento(sesion, doc)
    permitido, motivo = tramite.puede_registrar_std(nuevo)
    return {
        "ok": True,
        **nuevo,
        "std_nota": doc.std_nota or "",
        "plazo_legal": doc.plazo_legal or {},
        "puede_std": permitido,
        "motivo_std": motivo,
        "envio_automatico": enviado_solo,
        "estado": doc.estado,
    }


# --- pegar el resultado del prompt de seguimiento (2026-10-12; servicios/pegado) ---------------
# `POST /{id}/pegar-seguimiento` interpreta el bloque `seguimiento-documento` y devuelve la vista
# previa: expediente de la entidad, plazo legal, actuaciones (nuevas o ya registradas), respuestas
# halladas en Recibidos y la tarea de próxima revisión. `POST /{id}/aplicar-seguimiento` escribe lo
# que la persona marcó, en una transacción, y deja la constancia en `pegados`. El estado del
# documento nunca se toca desde aquí: `estado_propuesto` solo se muestra.


class PegarSeguimiento(BaseModel):
    texto: str = Field(min_length=1, max_length=60000)


def ficha_para_cotejar(doc: Documento, numero: str, actuaciones: list[dict]) -> dict:
    """Lo que `seguimiento_pegado.coincidencia` mira del documento: su número, su tipo, su asunto, su fecha y los códigos
    que las entidades ya le dieron (el expediente y los de sus actuaciones vivas)."""
    from qillqasqa.tipos import asunto_de

    codigos = {doc.expediente_entidad or ""} | {a.get("codigo") or "" for a in actuaciones if not a.get("retirada")}
    return {"numero": numero, "numero_int": doc.numero, "tipo": doc.tipo or "", "asunto": asunto_de(doc.tipo, doc.campos) or "",
            "fecha": str((doc.campos or {}).get("fecha") or ""), "codigos": codigos - {""}}


@router.post("/{documento_id}/pegar-seguimiento")
async def pegar_seguimiento(
    documento_id: int,
    datos: PegarSeguimiento,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    from qillqasqa.servicios.personal import opcional

    from qillqasqa.servicios import actuaciones as svc_act
    from qillqasqa.servicios import seguimiento_pegado as svc_seg
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.puertos import pegado as svc_pegado   # el pegado es de la plataforma (Q4c)

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite cambiar el seguimiento.")
    doc = await _cargar(documento_id, sesion)
    # Un bloque por documento (formato 3, 2026-11-12): de varios, se lee el de ESTE documento y los demás se avisan.
    bloques = svc_pegado.bloques(datos.texto)
    lecturas = ([svc_pegado.interpretar(b, ("seguimiento-documento",)) for b in bloques] if len(bloques) > 1
                else [svc_pegado.interpretar(datos.texto, ("seguimiento-documento",))])
    validas = [x for x in lecturas if x.valido]
    if not validas:
        le = lecturas[0]
        raise HTTPException(422, {"codigo": "pegado_invalido", "errores": le.errores, "avisos": le.avisos,
                                  "formatos": [f for f in svc_pegado.formatos() if f["tipo"] == "seguimiento-documento"]})
    existentes = await svc_act.listar(sesion, f"doc:{doc.id}", con_retiradas=True)
    numero = numero_mostrado(doc) or ""
    ficha = ficha_para_cotejar(doc, numero, existentes)
    elegido, coincidencias = svc_seg.elegir([x.valores for x in validas], ficha)
    i = elegido if elegido is not None else 0
    le = validas[i]
    v = le.valores
    avisos = list(le.avisos)
    mismo = elegido is not None
    otros = [svc_seg.descripcion(x.valores) for j, x in enumerate(validas) if j != i]
    if otros:
        avisos.insert(0, f"Llegaron {len(validas)} bloques: se leyó el de este documento"
                         + (f" (por {coincidencias[i]['motivo']})" if mismo else "")
                         + f"; los otros ({', '.join(otros)}) son de otros documentos: péguelos en el suyo.")
    elif mismo and coincidencias[i]["nivel"] != "numero":
        avisos.append(f"El bloque no trae el número del documento: se reconoció por {coincidencias[i]['motivo']}.")
    if not mismo:
        avisos.append(f"El bloque es de {svc_seg.descripcion(v)} y este documento es {numero or 'un borrador sin número'}: "
                      "compruebe que pegó el seguimiento correcto.")
    if len(bloques) > 1 and len(validas) < len(lecturas):
        avisos.append(f"{len(lecturas) - len(validas)} bloque(s) no se pudieron leer y se dejaron de lado.")
    # Actuaciones: nuevas, ya registradas o ya retiradas (por destino: la misma recepción de dos entidades son dos).
    actuaciones = svc_act.deduplicar(v.get("actuaciones") or [], existentes)
    # Respuestas: se buscan en Recibidos por n.º STD o por el número del documento («recibidos.v1», Punku P2).
    respuestas = []
    recibidos = opcional("recibidos.v1")
    for r in v.get("respuestas") or []:
        hallada = await recibidos.buscar(r.get("std_numero") or "", r.get("documento") or "") if recibidos is not None else None
        ya = hallada is not None and hallada["respuesta_documento_id"] == doc.id
        respuestas.append({**r, "entrada": {k: hallada[k] for k in ("id", "asunto", "documento", "estado")} if hallada else None,
                           "estado": "vinculada" if ya else ("hallada" if hallada else "no_hallada")})
    plazo = v.get("plazo_legal") or {}
    propuesto = {
        "expediente_entidad": v.get("expediente_entidad") or "",
        "plazo_legal": plazo,
        "estado_propuesto": v.get("estado_propuesto") or "",
        "ubicacion": v.get("ubicacion") or "", "responsable_entidad": v.get("responsable_entidad") or "",
        "pendientes": v.get("pendientes") or [], "proxima_revision": v.get("proxima_revision") or "",
        "resumen": v.get("resumen") or "",
    }
    actual = {"expediente_entidad": doc.expediente_entidad or "", "plazo_legal": doc.plazo_legal or {}, "std_nota": doc.std_nota or ""}
    diferencias = svc_pegado.comparar(
        {k: propuesto[k] for k in ("expediente_entidad", "plazo_legal") if propuesto[k]},
        actual, {"expediente_entidad": "Expediente en la entidad", "plazo_legal": "Plazo legal"},
    )
    return {
        "lectura": {**le.como_dict(), "avisos": avisos}, "mismo_documento": mismo, "numero": numero,
        "diferencias": diferencias, "propuesto": propuesto, "actuaciones": actuaciones, "respuestas": respuestas,
        "descartados": [str(x) for x in v.get("descartados") or [] if x], "otros_bloques": otros,
        "tarea": {"titulo": f"Revisar el trámite de {numero or 'este documento'}", "vence": propuesto["proxima_revision"]} if propuesto["proxima_revision"] else None,
        "resto": le.resto,
    }


# Los estados en que un documento ya salió o está por salir: los únicos a los que un seguimiento puede ir.
ESTADOS_CON_SEGUIMIENTO = ("APROBADO", "FIRMADO", "ENVIADO", "OBSERVADO_ENVIADO", "ARCHIVADO")


@router.post("/repartir-seguimiento")
async def repartir_seguimiento(
    datos: PegarSeguimiento,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """«Pegar seguimiento» DESDE LA BANDEJA (2026-11-12, Edison: «sería más fácil si en la bandeja tenga una opción de
    pegar el resultado del prompt de seguimiento sin buscar el documento, y el sistema se encarga de mandarlo a su
    documento»; «puedo procesar el aviso de varios documentos»): cada bloque del pegado con el documento que le toca (por
    su número, un código que la entidad ya le dio o su asunto: servicios/seguimiento_pegado.repartir) o los candidatos
    para elegir. No escribe nada: cada bloque se revisa y se aplica en su documento (`pegar-seguimiento` y
    `aplicar-seguimiento`), como dentro de él."""
    from qillqasqa.modelos import Actuacion, Adjunto
    from qillqasqa.servicios import seguimiento_pegado as svc_seg
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.tipos import asunto_de
    from qillqasqa.puertos import pegado as svc_pegado

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite cambiar el seguimiento.")
    bloques = svc_pegado.bloques(datos.texto) or [datos.texto]
    lecturas = [svc_pegado.interpretar(b, ("seguimiento-documento",)) for b in bloques]
    docs = [d for d in (await sesion.execute(select(Documento).where(Documento.estado.in_(ESTADOS_CON_SEGUIMIENTO)))).scalars()
            if svc_vis.visible_para(d, usuario)]
    ids = [d.id for d in docs]
    codigos: dict[int, set[str]] = {d.id: {d.expediente_entidad or ""} for d in docs}
    for did, exp in (await sesion.execute(select(Adjunto.documento_id, Adjunto.expediente).where(
            Adjunto.documento_id.in_(ids), Adjunto.categoria.in_(("recepcion", "recepcion_copia")), Adjunto.expediente != "")) if ids else []):
        codigos[did].add(exp)
    entidades = {f"doc:{i}": i for i in ids}
    for entidad, codigo in (await sesion.execute(select(Actuacion.entidad, Actuacion.codigo).where(
            Actuacion.entidad.in_(list(entidades)), Actuacion.retirada_en.is_(None), Actuacion.codigo != "")) if ids else []):
        codigos[entidades[entidad]].add(codigo)
    fichas = [{"id": d.id, "numero": numero_mostrado(d) or "", "numero_int": d.numero, "tipo": d.tipo or "",
               "asunto": asunto_de(d.tipo, d.campos) or "", "fecha": str((d.campos or {}).get("fecha") or ""),
               "codigos": codigos[d.id] - {""}} for d in docs]
    por_id = {f["id"]: f for f in fichas}

    def ficha(fid: int, motivo: str) -> dict:
        f = por_id[fid]
        return {"id": fid, "numero": f["numero"], "asunto": f["asunto"], "motivo": motivo}

    salida = []
    for i, (texto, le) in enumerate(zip(bloques, lecturas)):
        if not le.valido:
            salida.append({"indice": i, "texto": texto, "valido": False, "errores": le.errores, "descripcion": "",
                           "documento": None, "candidatos": [], "actuaciones": 0, "descartados": 0})
            continue
        v = le.valores
        r = svc_seg.repartir(v, fichas)
        salida.append({
            "indice": i, "texto": texto, "valido": True, "errores": [], "descripcion": svc_seg.descripcion(v),
            "documento": ficha(r["id"], r["motivo"]) if r["id"] else None,
            "candidatos": [ficha(c["id"], c["motivo"]) for c in r["candidatos"]],
            "actuaciones": len(v.get("actuaciones") or []), "descartados": len(v.get("descartados") or []),
        })
    return {"bloques": salida}


class ActuacionPegada(BaseModel):
    fecha: str = Field(min_length=10, max_length=10)
    clase: str = "nota"
    texto: str = Field(min_length=1, max_length=4000)
    fuente: str = Field("", max_length=200)
    # La ruta dentro de la entidad (2026-11-07), si el prompt la trae.
    oficina: str = Field("", max_length=300)
    funcionario: str = Field("", max_length=300)
    codigo: str = Field("", max_length=120)
    enlace: str = Field("", max_length=500)
    # El destinatario o la copia de quien es (2026-11-12).
    destino: str = Field("", max_length=300)


class AplicarSeguimiento(BaseModel):
    expediente_entidad: str | None = Field(None, max_length=120)
    plazo_legal: dict | None = None
    std_nota_anexar: list[str] = []
    actuaciones: list[ActuacionPegada] = []
    vincular_entradas: list[int] = []
    tarea: dict | None = None            # {titulo, vence: AAAA-MM-DD}
    pegado: dict | None = None           # {tipo, version, fuente, texto, campos_propuestos, rechazados}
    # Lo que dice la fuente y no se guarda en el documento (estado propuesto, ubicación, responsable en la
    # entidad, qué falta, en resumen): solo viaja al estado del expediente que se publica en el chat.
    # Sin ella se toma de `pegado.campos_propuestos` (la vista previa de `pegar-seguimiento`).
    situacion: dict | None = None


@router.post("/{documento_id}/aplicar-seguimiento")
async def aplicar_seguimiento(
    documento_id: int,
    datos: AplicarSeguimiento,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    from types import SimpleNamespace

    from qillqasqa.servicios.personal import opcional

    from qillqasqa.servicios import actuaciones as svc_act
    from qillqasqa.puertos import pegado as svc_pegado

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite cambiar el seguimiento.")
    doc = await _cargar(documento_id, sesion)
    hecho: dict = {"actuaciones": 0, "vinculadas": 0, "tarea_id": None}
    pegado = None
    if datos.pegado and datos.pegado.get("texto"):
        # La constancia de lo pegado es de la plataforma: por «pegado.v1» (Qillqasqa Q4c), que da su id.
        pegado = SimpleNamespace(id=await svc_pegado.constancia(
            usuario.id, str(datos.pegado.get("tipo") or "seguimiento-documento"), str(datos.pegado["texto"]),
            datos.model_dump(exclude={"pegado"}), f"doc:{doc.id}", version=int(datos.pegado.get("version") or 1),
            fuente=str(datos.pegado.get("fuente") or "yaml"), propuestos=datos.pegado.get("campos_propuestos") or {},
            rechazados=list(datos.pegado.get("rechazados") or [])))
    if datos.expediente_entidad is not None and datos.expediente_entidad.strip() != (doc.expediente_entidad or ""):
        doc.expediente_entidad = datos.expediente_entidad.strip()
        bitacora.registrar(sesion, doc.id, usuario, "expediente_externo", f"N.º de expediente de la entidad (pegado): {doc.expediente_entidad}")
    if datos.plazo_legal is not None:
        # Se suman a lo que el despacho decidió (activo, reitera, reiteraciones): el pegado no lo borra (2026-10-22).
        doc.plazo_legal = {**(doc.plazo_legal or {}), **{k: v for k, v in datos.plazo_legal.items() if k in ("norma", "articulo", "dias", "desde", "vence") and v not in (None, "")}}
        bitacora.registrar(sesion, doc.id, usuario, "plazo_legal", f"Plazo legal: {doc.plazo_legal.get('norma', '')} {doc.plazo_legal.get('articulo', '')}, vence {doc.plazo_legal.get('vence', '')}".strip())
    if datos.std_nota_anexar:
        base = doc.std_nota or ""
        nuevas = [ln for ln in datos.std_nota_anexar if ln and ln not in base]
        if nuevas:
            doc.std_nota = (base + "\n" if base else "") + "\n".join(nuevas)
    for a in datos.actuaciones:
        svc_act.crear(sesion, entidad=f"doc:{doc.id}", fecha=a.fecha, clase=a.clase, texto=a.texto, fuente=a.fuente,
                      origen="pegado", usuario=usuario, pegado_id=pegado.id if pegado else None, oficina=a.oficina,
                      funcionario=a.funcionario, codigo=a.codigo, enlace=a.enlace, destino=a.destino)
        hecho["actuaciones"] += 1
    if hecho["actuaciones"]:
        bitacora.registrar(sesion, doc.id, usuario, "actuacion", f"{hecho['actuaciones']} actuación(es) desde el pegado de seguimiento, por confirmar")
    tareas = opcional("tareas.v1")   # Tareas y Agenda, por su contrato (fase 10.2b)
    if datos.tarea and datos.tarea.get("vence") and tareas is not None:
        hecho["tarea_id"] = await tareas.crear(
            str(datos.tarea.get("titulo") or f"Revisar el trámite de {doc.id}")[:300], descripcion="Propuesta por el pegado de seguimiento.",
            responsable_id=doc.responsable_id or usuario.id, plazo=str(datos.tarea["vence"])[:10], origen="pegado",
            externo_id=f"doc:{doc.id}:revision:{str(datos.tarea['vence'])[:10]}", creado_por=usuario.id, vinculos=[f"doc:{doc.id}"])
    await _publicar_estado(sesion, doc, datos, pegado, usuario)
    ficha = {"id": doc.id, "estado": doc.estado}
    await sesion.commit()
    # Los recibidos que este documento responde: los vincula la Mesa de Partes, después del commit («recibidos.v1»).
    recibidos = opcional("recibidos.v1")
    for eid in datos.vincular_entradas if recibidos is not None else ():
        if await recibidos.vincular(eid, ficha, usuario.id, "manual"):
            hecho["vinculadas"] += 1
    return {**hecho, "pegado_id": pegado.id if pegado else None}


async def _publicar_estado(sesion: AsyncSession, doc: Documento, datos: AplicarSeguimiento, pegado, usuario: Usuario) -> None:
    """El ESTADO DEL EXPEDIENTE en el chat (2026-10-18; evento `documento.seguimiento`, regla
    `canal-seguimiento-estado`, texto de `redaccion_chat.seguimiento`): dónde está, quién lo tiene,
    desde cuándo, el plazo, qué falta. Solo si la fuente dijo algo del trámite."""
    from datetime import datetime, timezone

    from qillqasqa.servicios import actuaciones as svc_act
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.servicios.actuaciones import fecha_movimiento
    from qillqasqa.tipos import asunto_de

    s = datos.situacion or ((datos.pegado or {}).get("campos_propuestos") or {})
    claves = ("estado_propuesto", "ubicacion", "responsable_entidad", "pendientes", "resumen")
    if not any(s.get(k) for k in claves) and not datos.actuaciones:
        return
    await sesion.flush()
    estado = {k: s.get(k) or ("" if k != "pendientes" else []) for k in claves}
    await qillqasqa_eventos.emitir(
        sesion, "documento.seguimiento", f"doc:{doc.id}",
        {"numero": numero_mostrado(doc) or "", "asunto": asunto_de(doc.tipo, doc.campos) or "", "expediente_entidad": doc.expediente_entidad or "",
         **estado, "plazo_legal": doc.plazo_legal or {}, "ultima_fecha": fecha_movimiento(await svc_act.listar(sesion, f"doc:{doc.id}"))},
        clave=f"doc:{doc.id}:seguimiento:" + (str(pegado.id) if pegado else datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")), usuario=usuario)
