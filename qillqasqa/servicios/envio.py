"""Regla de ENVÍO AUTOMÁTICO.

Un documento pasa solo a ENVIADO cuando queda probado que salió de la entidad.
Qué lo prueba depende del ámbito (Edison 2026-09-05):

  · EXTERNO: el PDF firmado cargado Y cada destinatario con su constancia de
    recepción o con un envío declarado por WhatsApp, correo o en físico (2026-10-31).
  · INTERNO: el registro en el STD del Congreso, que es el acto por el que el
    documento entra al circuito institucional y devuelve número de expediente.
    Pedirle además un cargo sellado sería pedir algo que nadie devuelve.

Complementa (NO reemplaza) el cambio manual del endpoint `/estado`, que sigue
disponible.

Es una POLÍTICA del sistema: corre sin importar el rol de quien completó los
archivos, pero SOLO avanza desde estados donde ENVIADO es transición válida
(APROBADO o FIRMADO; ver flujo.py), para no saltarse el flujo. Nunca revierte:
si luego se borra un archivo, el estado no retrocede automáticamente.

Desde el 2026-10-19 todo paso automático (FIRMADO, ENVIADO, la vuelta a APROBADO al
quitar el firmado) anuncia el cambio IGUAL que el manual (`anunciar_estado`): el
evento `documento.estado` y la conciliación de los recibidos que el oficio responde.
Y `al_dia` pone en FIRMADO lo que ya tiene su firmado vigente y se quedó en APROBADO
(firmados subidos antes de la regla, el barrido de carpetas, la reactivación desde
ARCHIVADO): Edison, 2026-10-19, «Por firmar» mostraba oficios con el check verde.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import Adjunto, Documento
from tiqsi.puertos import Usuario
from qillqasqa.servicios import ambito as svc_ambito
from qillqasqa.servicios import bitacora

# ENVIADO es transición válida desde estos estados (flujo.TRANSICIONES).
_ESTADOS_ORIGEN = {"APROBADO", "FIRMADO"}


def _destinatarios(doc: Documento) -> list[str]:
    """Mismo criterio que la bandeja: líneas «Nombre — Cargo» de
    destinatario_nombre, tomando el texto antes de « — »."""
    from qillqasqa.servicios.destinos import principales

    return principales(doc.campos)


async def condiciones_cumplidas(sesion: AsyncSession, doc: Documento) -> bool:
    """¿Está probado que el documento salió de la entidad?

    En los INTERNOS basta el registro en el STD. En los EXTERNOS hace falta el
    documento firmado Y que cada destinatario esté cubierto: por su constancia
    de recepción o, desde el 2026-10-31, por un envío por WhatsApp, correo o en
    físico que una persona declaró (servicios/envios.py; confirmación manual).
    El conteo coincide con el indicador n/m de la bandeja.
    """
    from qillqasqa.servicios import adjuntos as svc_adjuntos

    if svc_ambito.clasificar(doc, await svc_ambito.indice_congreso(sesion)) == (
        svc_ambito.INTERNO
    ):
        return bool(doc.std_registrado)
    c = (await svc_adjuntos.por_categoria(sesion, [doc.id])).get(doc.id, {})
    requeridas = max(1, len(_destinatarios(doc)))
    return c.get("firmado") is not None and svc_adjuntos.cubiertos(c, requeridas) >= requeridas


async def anunciar_estado(
    sesion: AsyncSession, doc: Documento, usuario: Usuario | None, anterior: str, *, avisar: bool = True,
    extra: dict | None = None, clave: str | None = None,
) -> None:
    """Lo que acompaña a TODO cambio de estado, a mano (`PUT /estado`) o automático (este
    módulo): el evento `documento.estado`, que las reglas publican en el chat o en Telegram,
    y la conciliación de los recibidos que el oficio responde (FIRMADO o ENVIADO los da por
    respondidos). Antes solo el manual lo hacía. `avisar=False` (la puesta al día de estados
    viejos) concilia sin emitir: un «Firmado» de hace un mes en el chat sería ruido. `extra` va en los datos del evento
    (2026-11-17): `aviso_texto`, el aviso ajustado a mano, y `sin_aviso_chat`, que calla el chat y Telegram sin apagar
    las demás reglas (notificar, tareas). `clave`: la del evento cuando la de siempre (estado y versión) puede repetirse,
    como al anular la firma (`firma.anular_firma`): una clave repetida no emite nada."""
    from qillqasqa.servicios import conciliacion_recibidos
    from qillqasqa import eventos as qillqasqa_eventos
    from qillqasqa.servicios.documentos_contrato import datos_evento

    if avisar:
        await qillqasqa_eventos.emitir(
            sesion, "documento.estado", f"doc:{doc.id}",
            {**datos_evento(doc, usuario), "estado": doc.estado, "estado_anterior": anterior, **(extra or {})},
            clave=clave or f"doc:{doc.id}:estado:{doc.estado}:{doc.version_contenido}", usuario=usuario,
        )
    await conciliacion_recibidos.conciliar_seguro(sesion, doc, usuario.id if usuario else None)
    _avisar_a_las_hojas(doc, anterior)


def _avisar_a_las_hojas(doc: Documento, anterior: str) -> None:
    """Las hojas que citan este documento lo marcan como enviado (o dejan de hacerlo) y arman su PDF de nuevo
    (servicios/hojas.py, 2026-12-13). En segundo plano, cuando la transacción cierra; el cambio de estado nunca depende
    de ello."""
    try:
        from qillqasqa.servicios import hojas, hojas_citas

        if doc.id is not None and hojas_citas.salio(anterior) != hojas_citas.salio(doc.estado):
            hojas.avisar_numerado(doc.id)
    except Exception:  # noqa: BLE001
        pass


CATEGORIAS_DE_CARGO = ("recepcion", "recepcion_copia")


def cargo_tardio(categoria: str, estado: str, envio_automatico: bool) -> bool:
    """¿Este cargo llega con el documento ya ENVIADO? (pura). Si con él pasó a ENVIADO, el aviso de `documento.estado`
    ya lo lleva y no hace falta otro."""
    return categoria in CATEGORIAS_DE_CARGO and estado == "ENVIADO" and not envio_automatico


# Una entrega antes de completar el envío (2026-11-12, Edison: «cuando se envíe a uno de los destinatarios el sistema debe
# marcarse enviado parcialmente para que el bot reconozca que se envió a un destinatario; ahora espera que se envíe a todos
# y recién avisa»): el documento firmado que llega a uno de sus destinos (cargo o envío declarado) publica su aviso en
# «Enviados» con a quién ya llegó; cada entrega siguiente lo reemplaza, hasta «Enviado a todos». El estado no cambia: sigue
# siendo ENVIADO cuando están todos los destinatarios (las copias se siguen aparte).
ESTADOS_DE_ENTREGA_PARCIAL = ("APROBADO", "FIRMADO")


def entrega_parcial(categoria: str, estado: str, envio_automatico: bool) -> bool:
    """¿Este cargo es una entrega antes de completar el envío? (pura)."""
    return categoria in CATEGORIAS_DE_CARGO and estado in ESTADOS_DE_ENTREGA_PARCIAL and not envio_automatico


async def anunciar_entrega(sesion: AsyncSession, doc: Documento, usuario: Usuario | None, clave: str, *, cargo: str = "",
                           categoria: str = "") -> None:
    """El evento `documento.cargo` de una entrega (un cargo o un envío declarado) con el documento aún sin completar
    (`parcial`) o ya enviado: su aviso de Enviados se publica otra vez con a quién ya llegó (`documentos.v1.entrega`)."""
    from qillqasqa import eventos as qillqasqa_eventos
    from qillqasqa.servicios.documentos_contrato import datos_evento

    await qillqasqa_eventos.emitir(
        sesion, "documento.cargo", f"doc:{doc.id}",
        {**datos_evento(doc, usuario), "estado": doc.estado, "cargo": cargo, "categoria": categoria,
         "parcial": doc.estado in ESTADOS_DE_ENTREGA_PARCIAL},
        clave=f"doc:{doc.id}:entrega:{clave}", usuario=usuario,
    )


async def anunciar_cargo(sesion: AsyncSession, doc: Documento, adj: Adjunto, usuario: Usuario | None) -> None:
    """El evento `documento.cargo` (2026-11-10, Edison: «si un documento fue enviado, también considerar enviar su cargo»):
    llegó un cargo de un documento que ya estaba ENVIADO (dado por enviado a mano, por un envío declarado o el cargo de una
    copia), y el aviso de Enviados se publica otra vez con él. En la transacción de quien sube; sale tras el commit."""
    from qillqasqa import eventos as qillqasqa_eventos
    from qillqasqa.servicios.documentos_contrato import datos_evento

    await qillqasqa_eventos.emitir(
        sesion, "documento.cargo", f"doc:{doc.id}",
        {**datos_evento(doc, usuario), "estado": doc.estado, "cargo": adj.nombre_original or "", "categoria": adj.categoria,
         "parcial": doc.estado in ESTADOS_DE_ENTREGA_PARCIAL},
        clave=f"doc:{doc.id}:cargo:{adj.id}", usuario=usuario,
    )


async def verificar(
    sesion: AsyncSession, doc: Documento, usuario: Usuario, *, avisar: bool = True
) -> bool:
    """Si el estado lo permite y se cumplen las condiciones, pasa el documento a
    ENVIADO y registra el evento en la MISMA transacción (el llamador hace el
    commit). Devuelve True si HIZO la transición (para avisarlo en la respuesta).
    """
    if doc.estado not in _ESTADOS_ORIGEN:
        return False
    if not await condiciones_cumplidas(sesion, doc):
        return False
    anterior = doc.estado
    doc.estado = "ENVIADO"
    interno = (
        svc_ambito.clasificar(doc, await svc_ambito.indice_congreso(sesion))
        == svc_ambito.INTERNO
    )
    bitacora.registrar(
        sesion,
        doc.id,
        usuario,
        "envio_automatico",
        f"{anterior} → ENVIADO automáticamente ("
        + (
            "documento interno registrado en el STD del Congreso"
            if interno
            else "documento firmado y entregado a cada destinatario"
        )
        + ")",
    )
    await anunciar_estado(sesion, doc, usuario, anterior, avisar=avisar)
    return True


async def marcar_firmado(
    sesion: AsyncSession, doc: Documento, usuario: Usuario,
    motivo: str = "se cargó el documento firmado", *, avisar: bool = True,
) -> bool:
    """Con el PDF firmado cargado, un documento APROBADO pasa solo a FIRMADO
    (revisión de usabilidad 2026-10-01: quien subía el firmado lo seguía
    viendo en «Por firmar» de la bandeja). Es la misma política que el envío
    automático y el espejo de `firma.anular_firma` (que lo devuelve a
    APROBADO). Solo desde APROBADO: nunca salta ni retrocede otro estado.
    El llamador hace el commit; devuelve True si hizo la transición."""
    if doc.estado != "APROBADO":
        return False
    doc.estado = "FIRMADO"
    bitacora.registrar(
        sesion, doc.id, usuario, "firmado_automatico",
        f"APROBADO → FIRMADO automáticamente ({motivo})",
    )
    await anunciar_estado(sesion, doc, usuario, "APROBADO", avisar=avisar)
    return True


async def desmarcar_firmado(sesion: AsyncSession, doc: Documento, usuario: Usuario) -> bool:
    """Si se quita el último firmado de un documento FIRMADO (aún no
    enviado), vuelve a APROBADO: «Por firmar» de nuevo, como corresponde."""
    if doc.estado != "FIRMADO":
        return False
    quedan = (
        await sesion.execute(
            select(Adjunto.id).where(Adjunto.documento_id == doc.id, Adjunto.categoria == "firmado")
        )
    ).first()
    if quedan:
        return False
    doc.estado = "APROBADO"
    bitacora.registrar(
        sesion, doc.id, usuario, "firmado_retirado",
        "FIRMADO → APROBADO (se quitó el documento firmado)",
    )
    await anunciar_estado(sesion, doc, usuario, "FIRMADO")
    return True


# --- Puesta al día: APROBADO con su firmado vigente → FIRMADO -----------------------------

def motivo_pendiente(estado: str, oculto: bool, firma: str) -> str | None:
    """Por qué un documento debería estar en FIRMADO y no lo está, o None. Pura.
    `firma` es el `estado` de `vigencia.estado_firma`: solo un firmado VIGENTE cuenta
    (uno desactualizado ya no certifica lo impreso: ese sí espera otra firma)."""
    if estado != "APROBADO" or oculto:
        return None
    if firma != "vigente":
        return None
    return "tiene su documento firmado vigente y seguía en Aprobado"


async def al_dia(
    sesion: AsyncSession, doc: Documento, usuario: Usuario,
    motivo: str = "ya tenía su documento firmado", *, avisar: bool = True,
) -> bool:
    """Si el documento está APROBADO y ya tiene su firmado vigente, pasa a FIRMADO (y, si
    con eso se completa el envío, a ENVIADO). Para los caminos que registran un firmado sin
    pasar por la subida: el barrido de carpetas, la reactivación desde ARCHIVADO y la
    puesta al día de lo subido antes de la regla. No hace commit. Devuelve si cambió."""
    from qillqasqa.servicios import vigencia

    firma = (await vigencia.estado_firma(sesion, doc))["estado"]
    if motivo_pendiente(doc.estado, bool(doc.oculto), firma) is None:
        return False
    await marcar_firmado(sesion, doc, usuario, motivo, avisar=avisar)
    await verificar(sesion, doc, usuario, avisar=avisar)
    return True


async def pendientes_de_firmado(sesion: AsyncSession) -> list[Documento]:
    """Los APROBADO visibles que tienen algún firmado (la vigencia se mira después)."""
    con_firmado = select(Adjunto.documento_id).where(Adjunto.categoria == "firmado")
    return list((await sesion.execute(
        select(Documento).where(
            Documento.estado == "APROBADO", Documento.oculto.is_(False), Documento.id.in_(con_firmado)
        ).order_by(Documento.id)
    )).scalars().all())


async def poner_al_dia(sesion: AsyncSession, usuario: Usuario, aplicar: bool) -> list[dict]:
    """Recorre los APROBADO con firmado y dice cuáles pasan a FIRMADO y por qué; con
    `aplicar`, los pasa (sin publicar en el chat: son estados viejos). No hace commit: el
    llamador confirma o, al simular, deshace (la vigencia anota la huella de los firmados
    anteriores a 2026-10-06 al leerla)."""
    from qillqasqa.servicios import vigencia
    from qillqasqa.servicios.numeracion import numero_mostrado
    from qillqasqa.tipos import asunto_de

    filas: list[dict] = []
    for doc in await pendientes_de_firmado(sesion):
        firma = await vigencia.estado_firma(sesion, doc)
        motivo = motivo_pendiente(doc.estado, bool(doc.oculto), firma["estado"])
        adj = await vigencia.firmado_vigente(sesion, doc)
        fila = {
            "id": doc.id, "numero": numero_mostrado(doc) or "", "tipo": doc.tipo,
            "asunto": asunto_de(doc.tipo, doc.campos) or "",
            "firmado": (adj.nombre_original if adj else ""),
            "firmado_subido": adj.subido_en.isoformat() if adj and adj.subido_en else "",
            "firma": firma["estado"], "pasa": motivo is not None,
            "motivo": motivo or firma.get("motivo") or "el firmado no está vigente",
            "enviado": False,
        }
        if aplicar and motivo is not None:
            await marcar_firmado(sesion, doc, usuario, "puesta al día: ya tenía su documento firmado", avisar=False)
            fila["enviado"] = await verificar(sesion, doc, usuario, avisar=False)
        elif motivo is not None:
            fila["enviado"] = await condiciones_cumplidas(sesion, doc)
        if aplicar or motivo is None:
            fila["estado_final"] = doc.estado
        else:
            fila["estado_final"] = "ENVIADO" if fila["enviado"] else "FIRMADO"
        filas.append(fila)
    return filas
