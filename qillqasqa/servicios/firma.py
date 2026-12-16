"""Anulación de la firma (la ejecuta la regla de servicios/vigencia.py).

Regla (pedido de Edison 2026-09-01, ampliada 2026-10-06): si un documento YA
firmado cambia en lo que se imprime, la firma anterior deja de corresponder y
el sistema la ANULA solo. Qué cuenta como «lo que se imprime» y cuándo se
llama lo decide `vigencia.aplicar`; aquí solo se ejecuta la anulación:

  1. El/los firmado(s) pasan a ``adjuntos/anulados/`` (no se borran: es
     recuperable, como el ``gio trash`` de los Word) y se borra su registro.
  2. Los cargos de recepción de esa versión pasan a «recepcion_anulada»: se
     conservan y se ven como historia, pero ya no cuentan. Antes sobrevivían y,
     al subir el nuevo firmado, el documento saltaba a ENVIADO al instante con
     los cargos de la versión anulada.
  3. El registro en el STD, que era de la versión anulada, se retira (queda
     en la bitácora y en la nota del STD).
  4. Los envíos declarados (WhatsApp, correo, en físico) vuelven a «pendiente»:
     se envió la versión anulada. Antes seguían contando y, al subir el nuevo
     firmado, el documento pasaba a ENVIADO sin haberse enviado (2026-12-15, el
     oficio 0298). El envío hecho queda en la bitácora.
  5. El expediente firmado se aparta a ``expediente/anulados/``.
  6. El documento vuelve a «pendiente de firma» = APROBADO si estaba
     FIRMADO / ENVIADO / OBSERVADO_ENVIADO. El NÚMERO no cambia.
  7. Ese paso de estado se anuncia como cualquier otro (`envio.anunciar_estado`,
     con `firma_anulada`): el aviso «Firmado — listo para enviar» de la versión
     anulada sale del chat y de Telegram, y en su lugar queda «Firma anulada —
     volver a firmar». Antes se quedaba hasta el firmado nuevo y mostraba el PDF
     que ya no valía (2026-12-15, el oficio 0309 y el oficio múltiple 0020).

Los archivos se mueven con `vigencia.mover`: si la transacción no llega al
commit, vuelven a su lugar.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import Adjunto, Documento
from tiqsi.puertos import Usuario
from qillqasqa.servicios import bitacora, vigencia
from qillqasqa.servicios.adjuntos import _dir_adjuntos, ruta_en_disco

# Estados que implican una firma ya aplicada. Al invalidarla se vuelve a
# «pendiente de firma» = APROBADO (numerado, sin firmar).
_ESTADOS_FIRMADO = vigencia.ESTADOS_FIRMADO


async def _firmados(sesion: AsyncSession, documento_id: int) -> list[Adjunto]:
    return list(
        (
            await sesion.execute(
                select(Adjunto).where(
                    Adjunto.documento_id == documento_id,
                    Adjunto.categoria == "firmado",
                )
            )
        ).scalars().all()
    )


async def anular_firma(
    sesion: AsyncSession, doc: Documento, usuario: Usuario, motivo: str
) -> dict | None:
    """Anula el ciclo de firma en curso, sea cual sea el motivo. No hace
    commit (lo hace el llamador). Devuelve qué se anuló —firmados, cargos que
    dejan de contar, registro STD, expediente retirado— o None si no había
    nada que anular."""
    firmados = await _firmados(sesion, doc.id)
    cargos = await vigencia.cargos_vigentes(sesion, doc)
    habia_std = bool(doc.std_registrado)
    if not firmados and not cargos and not habia_std and doc.estado not in _ESTADOS_FIRMADO:
        return None

    dir_adj = _dir_adjuntos(doc)
    for adj in firmados:
        ruta = ruta_en_disco(doc, adj)
        if ruta is not None and dir_adj is not None:
            vigencia.mover(sesion, ruta, dir_adj / vigencia.CARPETA_ANULADOS / ruta.name)
        await sesion.delete(adj)

    for c in cargos:
        c.categoria = vigencia.CARGO_ANULADO

    std = ""
    if habia_std:
        std = doc.std_numero or "sin número"
        previo = f"Registro STD de la versión anulada: {std}" + (f" ({doc.std_fecha})" if doc.std_fecha else "")
        doc.std_nota = f"{previo}. {doc.std_nota}".strip() if doc.std_nota else previo
        doc.std_registrado = False
        doc.std_numero = ""
        doc.std_fecha = ""
        doc.std_registrado_por = None

    # Aquí y no arriba: `envios` depende de `envio`, y `vigencia` llama a este módulo.
    from qillqasqa.servicios import envios as svc_envios

    envios = await vigencia.envios_declarados(sesion, doc)
    for e in envios:
        await svc_envios.declarar(sesion, doc, e, usuario, "pendiente")

    expediente = vigencia.retirar_expediente(sesion, doc)

    anterior = doc.estado
    if doc.estado in _ESTADOS_FIRMADO:
        doc.estado = "APROBADO"
    salto = f" ({anterior} → APROBADO)" if anterior != doc.estado else ""
    partes = []
    if firmados:
        partes.append(f"{len(firmados)} archivo(s) firmado(s) movido(s) a adjuntos/anulados/")
    if cargos:
        partes.append(
            "cargos que ya no cuentan (de la versión anulada): "
            + ", ".join(c.etiqueta or c.nombre_original for c in cargos)
        )
    if habia_std:
        partes.append(f"registro en el STD retirado ({std})")
    if envios:
        partes.append(f"{len(envios)} envío(s) de la versión anulada de vuelta a pendiente")
    if expediente:
        partes.append(f"expediente firmado retirado a expediente/anulados/ ({expediente})")
    bitacora.registrar(
        sesion,
        doc.id,
        usuario,
        "firma_invalidada",
        f"Firma anulada por {motivo}{salto}"
        + (f"; {'; '.join(partes)}" if partes else "")
        + ". Debe volver a firmarse. El número no cambia.",
    )
    if anterior != doc.estado:
        # Aquí y no arriba, como `envios`: `envio` llama a `vigencia`, que llama a este módulo. La clave lleva la hora
        # porque la de siempre (estado y versión) puede repetir la de un APROBADO anterior y entonces no avisaría.
        import time

        from qillqasqa.servicios import envio

        from qillqasqa.servicios.reescritura import CALLADO

        await envio.anunciar_estado(
            sesion, doc, usuario, anterior, extra={"firma_anulada": True, "motivo_anulacion": motivo,
                                                   **({"sin_aviso_chat": True} if CALLADO.get() else {})},
            clave=f"doc:{doc.id}:firma_anulada:{anterior}:{time.time_ns()}",
        )
    return {
        "motivo": motivo,
        "firmados": len(firmados),
        "cargos": [c.etiqueta or c.nombre_original for c in cargos],
        "std": std,
        "envios": len(envios),
        "expediente": expediente or "",
        "estado_anterior": anterior,
    }
