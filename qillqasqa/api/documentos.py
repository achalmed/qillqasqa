"""Router de documentos: CRUD, flujo de estados, numeración y PDF.

Solo orquesta HTTP y valida permisos; la lógica vive en app/servicios/*
(carpetas, numeracion, compilacion, bitacora, borradores, eliminacion).
"""

import asyncio
import json
import unicodedata
from datetime import date
from pathlib import Path
from typing import Annotated

import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy import delete, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import set_committed_value

from tiqsi.web import enviar_archivo
from qillqasqa.config import config
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.flujo import ETIQUETA as ETIQUETA_ESTADO, puede_numerar, transicion_permitida, transiciones_para, ve_autoria
from qillqasqa.latex.generador import numero_completo as _fmt_numero
from qillqasqa.modelos import Adjunto, Asignacion, Documento, DocumentoRelacion, Evento, VersionDocumento
from tiqsi.puertos import Usuario, solo_administrador, usuario_actual
from qillqasqa.latex.redaccion import campos_en_texto, normalizar_campos
from qillqasqa.servicios import adjuntos as svc_adjuntos
from qillqasqa.servicios import plazos as svc_plazos
from qillqasqa.servicios import duplicados as svc_duplicados
from qillqasqa import puertos
from qillqasqa import eventos as qillqasqa_eventos
from qillqasqa.servicios import ambito as svc_ambito
from qillqasqa.servicios import bitacora
from qillqasqa.servicios import copias as svc_copias
from qillqasqa.servicios import verificacion as svc_verif
from qillqasqa.servicios import borradores, compilacion, eliminacion, envio, tramite, vigencia
from qillqasqa.servicios import busqueda as bsq
from qillqasqa.servicios import colab as svc_colab
from qillqasqa.servicios import minimos
from qillqasqa.servicios import personal as svc_personal
from qillqasqa.servicios import etiquetado as svc_etiquetado
from qillqasqa.servicios import visibilidad as svc_vis
from qillqasqa.servicios import emisores as svc_emisores
from qillqasqa.servicios import comentarios as svc_com
from qillqasqa.servicios import incorporacion as svc_incorporacion
from qillqasqa.servicios import pdf as svc_pdf
from qillqasqa.servicios import relaciones as svc_relaciones
from qillqasqa.servicios import conciliacion_recibidos
from qillqasqa.servicios import recibidos_documento as svc_recibidos_doc
from qillqasqa.servicios.carpetas import carpeta
from qillqasqa.servicios.comun import CUERPO_VACIO, ESTADOS_VALIDOS
from qillqasqa.servicios import instituciones_destino as svc_inst
from qillqasqa.servicios.destinatario_vinculo import vinculo as destinatario_vinculo
from qillqasqa.servicios.numeracion import asignar_siguiente, numero_mostrado, tipodoc
from qillqasqa.tipos import SQL_ASUNTO, asunto_de, destinatario_de, es_externo, tipo_config

# Los campos que viajan con los eventos de un documento: un solo lugar (servicios/documentos_contrato.py).
from qillqasqa.servicios.documentos_contrato import datos_evento as _datos_evento_doc


router = APIRouter(prefix="/api/documentos", tags=["documentos"])
log = logging.getLogger("qillqa.documentos")


# ------------------------------ modelos de entrada -------------------

# Los campos que llegan a la API, siempre texto como los manda la web: una lista se vuelve
# una línea por elemento ANTES de tocar nada (2026-10-26: un script mandó listas y tumbó la
# bandeja de todos). Lo usan el PUT, /previsualizar, /generar, los manuales y los parecidos.
CamposTexto = Annotated[dict, AfterValidator(campos_en_texto)]


class DatosDocumento(BaseModel):
    campos: CamposTexto = Field(default_factory=dict)
    # Los datos sobre los que la pantalla editó (al abrir o al último guardado; 2026-10-29): solo cuenta lo que
    # cambió desde ahí y lo demás queda como está guardado (servicios/colab.fusionar_campos). None = reemplaza todo.
    campos_base: dict | None = None
    cuerpo: dict = Field(default_factory=lambda: dict(CUERPO_VACIO))
    # Solo en /generar: la persona revisó destinatario, asunto, fecha y copias
    # uno por uno. Sin esto, numerar se rechaza con 409 (ver
    # servicios/verificacion.py). El nombre viene de cuando la revisión era
    # solo de copias; se conserva para no romper llamadas en vuelo.
    copias_verificadas: bool = False
    # Control de concurrencia (2026-09-14): la versión del contenido sobre la
    # que se editó (`version` del GET). Si ya no es la vigente, el servidor
    # responde 409 `documento_modificado` y NO pisa nada. None = cliente
    # antiguo o script que no la manda: se acepta, como antes.
    version_base: int | None = None
    # Edición simultánea (paso 5.6): la generación del texto compartido desde
    # el que se guarda. Si es la vigente, lo que llega es el texto unido de
    # todos y no se exige `version_base` (ver `_preparar_escritura`).
    generacion: int | None = None
    # Vigencia (2026-10-06): None = cliente que no conoce el aviso previo
    # (scripts, pestañas viejas): si el cambio anula la firma, se anula y se
    # informa. False = responder 409 `anula_firma` con las consecuencias sin
    # guardar nada. True = la persona ya lo confirmó.
    confirmar_anulacion: bool | None = None
    # Guardado automático de la web (2026-10-08): agrupa versiones y eventos
    # (bitacora.automatico_reciente). Un cliente que no lo manda guarda como siempre.
    auto: bool = False


class NuevoDocumento(BaseModel):
    tipo: str = "oficio"
    # Quién emite (servicios/emisores.py); None = el despacho.
    emisor_id: int | None = None


class CambioEmisor(BaseModel):
    emisor_id: int | None = None


def _numero_de_fila(tipo: str, periodo: str, numero: int | None, serie: str, emisor_id: int | None,
                    impreso: str | None) -> str:
    """El número mostrado de una fila suelta de `documentos` (búsquedas), con su emisor: como `numero_mostrado`."""
    if numero is not None and impreso:
        return impreso
    cfg = svc_emisores.cfg_documento(tipo_config(tipo), emisor_id, serie)
    return _fmt_numero(numero, periodo, config.siglas, cfg["tipodoc"], cfg)


def _emisor_permitido(cfg: dict, emisor_id: int | None) -> int | None:
    """Valida el emisor para un tipo: existe y está activo, y el tipo admite otro emisor (no los externos, la moción
    ni los que ya traen identidad propia, como los de la bancada). Devuelve el id o None (el despacho)."""
    if not emisor_id:
        return None
    emisor = svc_emisores.de_id(emisor_id)
    if emisor is None or not emisor.get("activo"):
        raise HTTPException(422, "Ese emisor no existe o está desactivado (Administración → Emisores).")
    if not svc_emisores.admite_emisor(cfg):
        raise HTTPException(422, f"«{cfg['nombre']}» lo emite siempre el despacho.")
    return emisor_id


def _campos_entrantes(tipo: str, campos: dict) -> dict:
    """Normalización de redacción administrativa (mayúsculas ->
    convenciones), SALVO en los tipos cuyo formato usa MAYÚSCULAS a
    propósito (normalizar=False en tipos.py, p. ej. la bancada). Las listas,
    antes, en texto (`campos_en_texto`): también llegan por aquí los campos del
    borrador nuevo desde un Word, que no pasan por `DatosDocumento`."""
    campos = campos_en_texto(campos)
    if tipo_config(tipo).get("normalizar", True):
        return normalizar_campos(campos)
    return campos


class CambioEstado(BaseModel):
    estado: str
    # §3/§4 (Edison 2026-09-04): el cambio de estado puede traer el comentario
    # que lo explica. Es OBLIGATORIO al observar (qué corregir) y opcional al
    # devolver a borrador (qué trabajo hacer) o en cualquier otro paso (nota).
    comentario: str = ""
    # Al devolver a borrador se puede encargar el documento a alguien.
    responsable_id: int | None = None
    # El aviso del chat y de Telegram (2026-11-17, Edison: «que me muestre qué mensaje va a mandar… ajustar algunos
    # detalles… y desactivar el mensaje de ese documento, solo para mí, el administrador»): el texto que se vio y
    # ajustó en la vista previa (vacío = el automático) y, solo el administrador, no avisar.
    aviso_texto: str = Field("", max_length=4000)
    silenciar: bool = False


class VistaAviso(BaseModel):
    estado: str
    responsable_id: int | None = None


class ReenvioAviso(BaseModel):
    aviso_texto: str = Field("", max_length=4000)


class CambioFolios(BaseModel):
    folios: int | None = None


class CambioOculto(BaseModel):
    oculto: bool


# ------------------------------ helpers HTTP -------------------------

def _resumen(doc: Documento) -> dict:
    return {
        "id": doc.id,
        "tipo": doc.tipo,
        "tipo_nombre": tipo_config(doc.tipo)["nombre"],
        "numero": doc.numero,
        "numero_completo": numero_mostrado(doc),
        "estado": doc.estado,
        "origen": doc.origen,
        "asunto": asunto_de(doc.tipo, doc.campos),
        "destinatario": destinatario_de(doc.campos),
        # Fecha OFICIAL del documento (la que se edita y sale en el PDF), no
        # confundir con actualizado_en (última modificación del registro). La
        # bandeja mostraba solo actualizado_en, por eso un cambio de fecha
        # parecía "no aplicarse" (pedido de Edison 2026-09-01).
        "fecha": doc.campos.get("fecha"),
        "folios": doc.folios,
        "oculto": doc.oculto,
        # Solo lo ven su autor y su responsable (2026-10-29; servicios/visibilidad.py).
        "privado": svc_vis.es_privado(doc),
        # Con quién lo comparte su autor mientras es privado (2026-12-11): ids de cuentas.
        "privado_con": svc_vis.compartido_con(doc) if svc_vis.es_privado(doc) else [],
        # Sus etiquetas, ids del catálogo (2026-10-29; servicios/etiquetado.py).
        "etiquetas": list(doc.etiquetas or []),
        "responsable_id": doc.responsable_id,
        "actualizado_en": doc.actualizado_en.isoformat(),
        "version": doc.version_contenido,
        "emisor_id": doc.emisor_id,
        "emisor": (svc_emisores.de_id(doc.emisor_id) or {}).get("nombre", ""),
        # Lo que le falta para enviar a revisión (2026-10-29): la bandeja lo dice antes de intentarlo.
        "faltan": _faltan_para(doc) if doc.estado in ("BORRADOR", "OBSERVADO") else [],
    }


async def _ultimo_editor(sesion: AsyncSession, doc_id: int) -> dict:
    """Quién tocó por última vez el CONTENIDO del documento y cuándo, para
    decirlo en el 409 de concurrencia («fue modificado por X a las HH:MM»)."""
    fila = (
        await sesion.execute(
            select(Evento.fecha, Evento.usuario_id)
            .where(
                Evento.documento_id == doc_id,
                Evento.accion.in_(("editado", "generado", "restaurado")),
            )
            .order_by(Evento.id.desc())
            .limit(1)
        )
    ).first()
    if fila is None:
        return {"editado_por": "", "editado_en": ""}
    nombre = (await puertos.nombres_de([fila[1]])).get(fila[1], "")   # la cuenta, por «identidad.v1» (Q4c)
    return {"editado_por": nombre or "", "editado_en": fila[0].isoformat()}


async def _ultima_edicion(sesion: AsyncSession, doc_id: int, usuario: Usuario) -> dict:
    """La misma consulta de `_ultimo_editor`, con el nombre oculto a quien no
    ve la autoría: {"por": nombre, "en": ISO} (vacíos si nadie editó aún)."""
    quien = await _ultimo_editor(sesion, doc_id)
    return {
        "por": quien["editado_por"] if ve_autoria(usuario) else "",
        "en": quien["editado_en"],
    }


async def _exigir_version_vigente(
    sesion: AsyncSession, doc: Documento, datos: "DatosDocumento"
) -> None:
    """Rechaza con 409 `documento_modificado` un guardado hecho sobre una
    versión que ya no es la vigente (2026-09-14).

    El caso real: el servidor se reinició a media mañana; una pestaña del
    despacho recargó el documento desde la copia local (modo sin conexión),
    siguió editando sobre esa copia vieja y, al volver el servidor, cada
    «vista previa» mandó campos+cuerpo completos y PISÓ el interlineado, las
    referencias y la fecha que ya estaban guardados. Con esto, la pestaña
    vieja recibe el aviso y elige; nunca pisa en silencio."""
    if datos.version_base is None or datos.version_base == doc.version_contenido:
        return
    quien = await _ultimo_editor(sesion, doc.id)
    raise HTTPException(
        409,
        {
            "codigo": "documento_modificado",
            "mensaje": (
                "Este documento fue guardado desde otro lugar después de que "
                "usted lo abrió. Sus cambios de esta pestaña NO se guardaron "
                "para no pisar los de la otra persona."
            ),
            "version": doc.version_contenido,
            "version_base": datos.version_base,
            "actualizado_en": doc.actualizado_en.isoformat(),
            **quien,
        },
    )


async def _preparar_escritura(
    sesion: AsyncSession, doc: Documento, datos: "DatosDocumento"
) -> None:
    """Antes de escribir el contenido (2026-10-05, edición simultánea).

    Desde el editor compartido con la generación vigente, lo que llega es el
    texto unido de todos: no hay versión ajena que pisar y no se exige
    `version_base`; el borrador vivo queda absorbido en lo guardado. Desde
    cualquier otro lado rige el control de siempre (409 si la base es vieja)
    y, si el documento tenía texto compartido, se reinicia: el contenido se
    reemplazó por fuera de Yjs y unir el estado viejo lo duplicaría.

    Los datos del formulario no viajan por Yjs (2026-10-29): en los dos casos cuenta solo lo que la pantalla
    cambió desde su `campos_base`; lo demás queda como está guardado."""
    if datos.campos_base is not None:
        datos.campos = svc_colab.fusionar_campos(doc.campos, campos_en_texto(datos.campos_base), datos.campos)
    if svc_colab.documento_en_vivo(doc) and datos.generacion == doc.colab_gen:
        doc.borrador = None
        doc.borrador_en = None
        doc.borrador_por = None
        return
    await _exigir_version_vigente(sesion, doc, datos)
    if doc.colaboracion:
        await svc_colab.reiniciar_documento(sesion, doc)


def _faltan_para(doc: Documento) -> list[str]:
    """Lo que le falta a un documento del sistema para pasar de fase (servicios/minimos.py), sobre lo guardado y,
    en vivo, el cuerpo que ya escribieron en el texto compartido. Los incorporados y heredados no se miden."""
    if doc.origen != "qillqa" or es_externo(doc.tipo):
        return []
    cuerpo = doc.cuerpo
    if svc_colab.documento_en_vivo(doc) and doc.borrador and doc.borrador.get("cuerpo"):
        cuerpo = doc.borrador["cuerpo"]
    return minimos.faltantes(doc.tipo, doc.campos, cuerpo)


def _contenido_cambia(doc: Documento, campos: dict, cuerpo: dict) -> bool:
    return (doc.campos or {}) != (campos or {}) or (doc.cuerpo or {}) != (cuerpo or {})


async def _agendar(sesion: AsyncSession, doc: Documento, usuario: Usuario) -> int:
    """Lo que el documento anuncia (reunión, sesión… con fecha y hora) queda en la agenda como
    PROPUESTO (servicios/agenda_detectada.py, 2026-10-08). Nunca hace fallar el guardado."""
    from qillqasqa.servicios.personal import opcional

    from qillqasqa.servicios.documentos_contrato import ficha_documento

    agenda = opcional("agenda.v1")   # Tareas y Agenda, por su contrato (fase 10.2b): ya se guardó, ella hace su commit
    if agenda is None:
        return 0
    try:
        nuevos = await agenda.sincronizar_documento(ficha_documento(doc), usuario.id if usuario else None)
        await sesion.commit()
        # Los mensajes del chat que muestran el documento, al día (antes lo hacía el detector al final): lo hace la
        # plataforma, con lo ya guardado, por «etiquetas.v1» (Qillqasqa Q4a).
        etiquetas = opcional("etiquetas.v1")
        if etiquetas is not None:
            await etiquetas.propagar(f"doc:{doc.id}")
        return nuevos
    except Exception:  # noqa: BLE001 — la agenda es un extra: el guardado ya está hecho
        logging.getLogger("qillqa.agenda_detectada").exception("No se pudo agendar lo del documento %s", doc.id)
        await sesion.rollback()
        return 0


async def _compilar_sin_perder(sesion: AsyncSession, doc: Documento, rapido: bool = False) -> dict:
    """Compila y devuelve {compilado, error_compilacion} en vez de lanzar.

    El contenido YA quedó guardado (compilar() hace commit antes de LaTeX);
    si LaTeX falla, el guardado sigue siendo un éxito y el error es solo de
    la vista previa. Antes un 500 de LaTeX hacía que el editor ENCOLARA el
    guardado como «sin conexión» y lo reenviara una y otra vez."""
    try:
        await compilacion.compilar(sesion, doc, rapido=rapido)
        return {
            "compilado": True, "error_compilacion": "",
            "ajuste_firma": getattr(doc, "ajuste_firma", ""),
            "ajuste_valores": getattr(doc, "ajuste_valores", {}) or {},
            "estado_compilacion": doc.estado_compilacion or {},
        }
    except HTTPException as error:
        await sesion.rollback()
        # Tras el rollback la instancia queda expirada y leer `doc.estado` en el llamador
        # lanzaba MissingGreenlet (500 sin cuerpo; auditoría 2026-10-10, GD-07): se recarga.
        await sesion.refresh(doc)
        detalle = error.detail if isinstance(error.detail, str) else str(error.detail)
        return {"compilado": False, "error_compilacion": detalle, "estado_compilacion": doc.estado_compilacion or {}}
    except Exception as error:  # noqa: BLE001 — el contenido ya está guardado: responder 500 lo dejaba a medias
        # Incidente del 2026-10-26: un campo-lista hizo fallar el generador con AttributeError
        # DESPUÉS del commit de compilar(); el PUT respondió 500 pero lo escrito quedó en la base.
        # Un fallo inesperado es, para quien guarda, lo mismo que uno de LaTeX: guardado y sin PDF.
        logging.getLogger("qillqa.compilacion").exception("Documento %s: la compilación falló de forma inesperada", doc.id)
        await sesion.rollback()
        await sesion.refresh(doc)
        return {"compilado": False, "error_compilacion": f"No se pudo generar el PDF ({type(error).__name__}).",
                "estado_compilacion": doc.estado_compilacion or {}}


def _instituciones(doc: Documento, idx: svc_inst.Indice | None = None) -> list[str]:
    """Institución / órgano de cada destinatario, para la columna «Institución
    destino» de la bandeja. No hay campo propio en oficios, así que se deriva:
    varios destinatarios → el cargo tras « — » (o la línea, si es un órgano sin
    cargo); uno solo → institución explícita (carta), si no el cargo. El
    frontend muestra las siglas «(XXX)» cuando las hay y el nombre completo en
    el tooltip."""
    campos = doc.campos or {}
    lineas = [
        l.strip()
        for l in (campos.get("destinatario_nombre") or "").splitlines()
        if l.strip()
    ]
    if len(lineas) > 1:
        crudas = [l.split(" — ", 1)[1].strip() if " — " in l else l for l in lineas]
    elif lineas and " — " in lineas[0]:
        crudas = [lineas[0].split(" — ", 1)[1].strip()]
    else:
        inst = (campos.get("destinatario_institucion") or "").strip() or (
            campos.get("destinatario_cargo") or ""
        ).strip()
        crudas = [inst] if inst else []
    if idx is None:
        return crudas
    # La institución elegida del Directorio (2026-11-12): con su nombre de hoy en el Directorio, sin adivinarla del texto.
    _, inst_id = destinatario_vinculo(campos)
    if inst_id is not None and inst_id in idx.por_id:
        return [svc_inst.mostrar_par(*idx.por_id[inst_id])]
    # Un solo formato (2026-10-08): la institución, no el cargo; el nombre del directorio;
    # nombre propio en vez de MAYÚSCULAS (servicios/instituciones_destino.py).
    vistas: list[str] = []
    for c in crudas:
        v = svc_inst.mostrar(c, idx)
        if v and v not in vistas:
            vistas.append(v)
    return vistas


def _automaticas(doc: Documento, idx: svc_inst.Indice, nombres: dict[int, str]) -> list[dict]:
    """Las etiquetas automáticas del documento (2026-10-29; servicios/etiquetado.py), cada una con `apagada` si el
    documento la apagó: la web las muestra o no, y el menú las vuelve a encender. Lo recibido no lleva: su destinatario
    es el despacho."""
    if es_externo(doc.tipo):
        return []
    ficha = getattr(idx, "ficha", None)
    destinos = [(t, ficha(t) if ficha else None) for t in _instituciones(doc)]
    manuales = [nombres[i] for i in (doc.etiquetas or []) if i in nombres]
    fuera = set(doc.etiquetas_apagadas or [])
    return [{**e, "apagada": e["clave"] in fuera} for e in svc_etiquetado.automaticas(destinos, doc.campos, manuales)]


def _leer_como_texto(docs: list[Documento]) -> list[Documento]:
    """Los campos guardados como lista se leen como texto (una línea por elemento), solo EN MEMORIA:
    `set_committed_value` no marca la fila como modificada, así que leer nunca escribe en la base.
    Un documento malo no apaga la bandeja ni el GET de todos (incidente del 2026-10-26); queda un
    aviso en el log para repararlo por la API. La entrada ya no deja pasar listas (`CamposTexto`)."""
    for d in docs:
        listas = sorted(k for k, v in (d.campos or {}).items() if isinstance(v, (list, tuple)))
        if listas:
            log.warning("Documento %s: campos guardados como lista (%s); se leen como texto", d.id, ", ".join(listas))
            set_committed_value(d, "campos", campos_en_texto(d.campos))
    return docs


async def _cargar(
    documento_id: int, sesion: AsyncSession, con_bloqueo: bool = False, usuario: Usuario | None = None
) -> Documento:
    """El documento, o 404. Con `usuario`, también 404 si esa cuenta no lo ve (oculto o privado de otro;
    servicios/visibilidad.py, 2026-10-29): la regla rige en la API, no solo en la bandeja."""
    doc = await sesion.get(Documento, documento_id, with_for_update=con_bloqueo)
    if doc is None or (usuario is not None and not svc_vis.visible_para(doc, usuario)):
        raise HTTPException(404, "El documento no existe.")
    _leer_como_texto([doc])
    return doc


def _exigir_equipo(usuario: Usuario) -> None:
    """403 al invitado antes de tocar nada: guardar y generar el oficial son del equipo (`flujo.puede_numerar`)."""
    if not puede_numerar(usuario):
        raise HTTPException(403, "El rol invitado solo puede leer.")


def _exigir_plataforma(doc: Documento) -> None:
    """Los heredados conservan su .tex original: el editor visual no los
    reescribe (perdería su personalización LaTeX). Los elaborados fuera del
    sistema no tienen nada que compilar: su PDF es la fuente."""
    if doc.origen == "manual":
        raise HTTPException(
            409,
            "Este documento se elaboró fuera del sistema (Word u otro editor) "
            "y se incorporó con su PDF: su contenido no se edita ni se "
            "compila aquí. Puede corregir sus datos, reemplazar el PDF y "
            "seguir el trámite (firma, cargos, STD).",
        )
    if doc.origen == "framework":
        raise HTTPException(
            409,
            "Este documento proviene del archivo de la entidad y conserva "
            "su formato original. Desde la plataforma puede consultarlo, "
            "descargarlo, cambiar su estado y recompilarlo, pero su "
            "contenido se edita con el sistema LaTeX.",
        )


# ------------------------------ CRUD ---------------------------------

def _con_etapas(doc: Documento, hitos: dict) -> dict:
    """Hitos del oficio + ruta completa del proceso, como los espera el
    frontend (mismo formato que `tramite.de_documento`)."""
    return {**hitos, "etapas": tramite.etapas(doc, hitos)}


async def _enriquecer(
    sesion: AsyncSession, docs: list[Documento], usuario: Usuario
) -> list[dict]:
    """Convierte documentos en filas de bandeja (MISMO formato para la lista y
    para la búsqueda avanzada): resumen + firmado/recepción + destinatarios +
    instituciones + anexos + procesado_por. Una consulta por dimensión (sin
    N+1)."""
    _leer_como_texto(docs)
    ids = [d.id for d in docs]
    cat = await svc_adjuntos.por_categoria(sesion, ids)
    # Interno o externo (decide si el trámite exige cargo de recepción). El
    # índice del Congreso se arma UNA vez por petición: la bandeja clasifica
    # decenas de filas y no puede pagar una consulta por documento.
    congreso = await svc_ambito.indice_congreso(sesion)
    idx_inst = await svc_inst.indice(sesion)
    nombres_etiquetas = {e.id: e.nombre for e in await svc_etiquetado.catalogo(sesion, solo_activas=False)}
    anexos_n = await svc_adjuntos.conteo_anexos(sesion, ids)
    # Comentarios abiertos por documento (observaciones e indicaciones sin
    # levantar): la bandeja los marca para que no se pierdan de vista.
    pendientes = await svc_com.conteo_pendientes(sesion, ids)
    # El plazo de respuesta de lo que pide (15 días hábiles; 7 la reiteración; servicios/plazos.py, 2026-10-22).
    plazos = await svc_plazos.de_documentos(sesion, docs, svc_adjuntos.primera_recepcion(cat))
    # `atendido` (2026-10-26): enviado y con un DOCUMENTO de respuesta; la fila dice «Respondido» en verde bajo el
    # asunto, aunque no lleve plazo. No es un estado del flujo: la columna Estado sigue en «Enviado» (Edison: «se ve
    # más bonito y ordenado así»).
    atendidos = await svc_plazos.con_respuesta_documental(sesion, [d.id for d in docs if d.estado == "ENVIADO"])
    # «Procesado por» es dato INTERNO (nunca aparece en el PDF oficial), pero
    # del EQUIPO: todos los roles de trabajo lo ven para saber quién hizo qué
    # y seguir el recorrido del expediente (Edison 2026-10-01; antes, solo el
    # administrador). Un mapa id->nombre en una consulta.
    nombres: dict[int, str] = {}
    if ve_autoria(usuario) and docs:
        nombres = await puertos.nombres_de({d.creado_por for d in docs})
    # El RESPONSABLE sí lo ven todos los roles: la columna existe justamente
    # para saber quién tiene el documento en mano (dato interno, nunca en PDF).
    responsables: dict[int, str] = {}
    ids_resp = {d.responsable_id for d in docs if d.responsable_id}
    if ids_resp:
        responsables = await puertos.nombres_de(ids_resp)

    def fila(d: Documento) -> dict:
        c = cat.get(d.id, {"firmado": None, "recepciones": []})
        # Destinatarios (para el seguimiento n/m de constancias en múltiples).
        lineas = [
            l.split(" — ", 1)[0].strip()
            for l in (d.campos.get("destinatario_nombre") or "").splitlines()
            if l.strip()
        ]
        return {
            **_resumen(d),
            # Las automáticas (2026-10-29): del destinatario, sus siglas, su provincia, la actividad.
            "etiquetas_auto": _automaticas(d, idx_inst, nombres_etiquetas),
            # Estados a los que el rol puede mover el documento (selector inline).
            "transiciones": transiciones_para(d.estado, usuario.rol),
            "atendido": d.id in atendidos,
            "firmado_id": c["firmado"],
            "recepciones": c["recepciones"],
            "destinatarios": lineas,
            "instituciones": _instituciones(d, idx_inst),
            "anexos": anexos_n.get(d.id, 0),
            # Vacío solo para el rol invitado (ver `ve_autoria`).
            "procesado_por": nombres.get(d.creado_por, ""),
            # Sin encargo, quien lo procesó es el encargado («A mi cargo», 2026-10-27).
            "procesado_por_id": d.creado_por,
            # ¿Puede esta cuenta volverlo privado? (2026-10-29): el interruptor de la bandeja y de «Mi área».
            "puede_privar": svc_vis.puede_privar(d, usuario)[0],
            # Ruta del oficio: generado → enviado → constancia → STD. El check
            # verde de la bandeja es `tramite.completo` (servicios/tramite.py).
            # `etapas` agrega la ruta COMPLETA (redactar → … → STD): de ahí sale
            # el «paso que toca ahora» que la bandeja muestra en cada fila.
            "tramite": _con_etapas(
                d,
                tramite.de_categoria(d, c, svc_ambito.clasificar(d, congreso)),
            ),
            "responsable": responsables.get(d.responsable_id or 0, ""),
            "comentarios_pendientes": pendientes.get(d.id, 0),
            "plazo": plazos.get(d.id),
        }

    filas = []
    for d in docs:
        # Un documento con un dato que nadie previó se salta con su aviso en el log: no apaga la
        # bandeja de todo el equipo (2026-10-26). Se abre y se corrige desde su enlace.
        try:
            filas.append(fila(d))
        except Exception:  # noqa: BLE001
            log.exception("Bandeja: el documento %s no se pudo mostrar y se omite", d.id)
    # Los que parecen el mismo documento hecho dos veces (2026-10-22): mismo destinatario o institución y asunto
    # parecido (servicios/duplicados.py). Un aviso en la fila; nunca un impedimento.
    parecidos = svc_duplicados.en_lista([f for f in filas if f["estado"] != "ARCHIVADO"])
    for f in filas:
        f["parecidos"] = parecidos.get(f["id"], [])
    # ¿De qué documentos sigue el aviso en el grupo de Telegram? (2026-12-07, tras el «Delete all from …» que borró
    # todos los del bot): UNA lectura para toda la bandeja. Si el chat no contesta, la clave no viaja y la fila no
    # pinta marca; un hueco mentiría, porque «no se sabe» no es «no salió».
    copias = await puertos.copias_telegram([f"doc:{f['id']}" for f in filas])
    if copias is not None:
        for f in filas:
            f["copias_telegram"] = copias.get(f"doc:{f['id']}", [])
    return filas


def _fila_para_comparar(doc: Documento, idx) -> dict:
    """Lo que el criterio de duplicados mira de un documento guardado."""
    return {**_resumen(doc), "destinatarios": [l.split(" — ", 1)[0].strip() for l in (doc.campos.get("destinatario_nombre") or "").splitlines() if l.strip()],
            "instituciones": _instituciones(doc, idx)}


class CamposEnPantalla(BaseModel):
    campos: CamposTexto = Field(default_factory=dict)


@router.post("/{documento_id}/parecidos")
async def parecidos(
    documento_id: int,
    datos: CamposEnPantalla,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Los documentos que parecen el mismo que se está redactando, con lo que hay en pantalla (sin guardar): el aviso
    del editor (2026-10-22, Edison: «a veces, sin darse cuenta, hacen el mismo oficio dos veces»)."""
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    idx = await svc_inst.indice(sesion)
    actual = _fila_para_comparar(doc, idx)
    if datos.campos:
        provisional = Documento(id=doc.id, tipo=doc.tipo, campos={**(doc.campos or {}), **datos.campos}, numero=doc.numero,
                                periodo=doc.periodo, serie=doc.serie, estado=doc.estado, origen=doc.origen,
                                actualizado_en=doc.actualizado_en)
        actual = _fila_para_comparar(provisional, idx)
    otros = _leer_como_texto(list((await sesion.execute(
        select(Documento).where(Documento.id != documento_id, Documento.estado != "ARCHIVADO"))).scalars().all()))
    otros = [o for o in otros if svc_vis.visible_para(o, usuario)]
    filas = [actual] + [_fila_para_comparar(o, idx) for o in otros]
    return svc_duplicados.en_lista(filas, maximo=5).get(doc.id, [])


@router.get("")
async def listar(
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    # Desde el emisor activo se ve lo suyo (2026-11-28, servicios/emisores.py): desde el despacho, todo, como siempre;
    # desde la bancada, los suyos. Lo personal no pasa por aquí: lo aparta el filtro en la raíz (servicios/personal.py).
    consulta = select(Documento).order_by(Documento.actualizado_en.desc())
    if (emisor_activo := svc_emisores.activo()):
        consulta = consulta.where(Documento.emisor_id == emisor_activo)
    docs = (await sesion.execute(consulta)).scalars().all()
    docs = await borradores.purgar_vacios(sesion, _leer_como_texto(list(docs)))
    # El borrador recién abierto y aún sin nada escrito no se lista (2026-10-26): aparece al tener contenido.
    docs = [d for d in docs if not borradores.sin_contenido(d)]
    # Documentos OCULTOS por el administrador: invisibles para los demás
    # roles (el admin sí los ve; su bandeja los relega al final).
    # Y los privados de otros (2026-10-29): servicios/visibilidad.py.
    docs = [d for d in docs if svc_vis.visible_para(d, usuario)]
    return await _enriquecer(sesion, docs, usuario)


@router.get("/mis-borradores")
async def mis_borradores(
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """«Mi área de trabajo» (2026-10-29, Edison: «un área propia donde cada usuario ve solo lo que está haciendo y
    desde ahí enciende o apaga la visibilidad de cada uno»): los documentos del sistema sin número que esta cuenta
    creó o tiene a su cargo, también los vacíos que la bandeja no lista, con `privado` y `oculto`. Declarado ANTES de
    /{documento_id}."""
    consulta = select(Documento).where(
        Documento.numero.is_(None), Documento.origen == "qillqa",
        Documento.estado.in_(("BORRADOR", "EN_REVISION", "OBSERVADO")),
        or_(Documento.creado_por == usuario.id, Documento.responsable_id == usuario.id),
    ).order_by(Documento.actualizado_en.desc())
    # Mi área también es la del emisor activo (2026-11-28).
    if (emisor_activo := svc_emisores.activo()):
        consulta = consulta.where(Documento.emisor_id == emisor_activo)
    docs = (await sesion.execute(consulta)).scalars().all()
    docs = [d for d in _leer_como_texto(list(docs)) if svc_vis.visible_para(d, usuario) or d.creado_por == usuario.id]
    filas = await _enriquecer(sesion, docs, usuario)
    por_id = {d.id: d for d in docs}
    for f in filas:
        d = por_id[f["id"]]
        f["vacio"] = borradores.sin_contenido(d)
        f["puede_privar"] = svc_vis.puede_privar(d, usuario)[0]
    return filas


@router.get("/buscar")
async def buscar(
    q: str = "",
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Autocompletado de REFERENCIAS: busca documentos ya NUMERADOS por
    número o por palabra del asunto y devuelve su número completo (para
    citarlos) y el asunto. Declarado ANTES de /{documento_id} para que la
    ruta de id no capture «buscar»."""
    q = (q or "").strip()
    if len(q) < 2:
        return []
    digitos = "".join(c for c in q if c.isdigit())
    filas = (
        await sesion.execute(
            text(
                f"SELECT id, numero, tipo, periodo, {SQL_ASUNTO} AS asunto, serie, emisor_id, numero_impreso "
                "FROM documentos "
                f"WHERE numero IS NOT NULL AND ({SQL_ASUNTO} ILIKE :kw "
                "  OR CAST(numero AS TEXT) ILIKE :num) "
                # SQL crudo: el filtro del ORM no llega aquí; lo personal, a mano (servicios/personal.py).
                "AND personal = :personal "
                "ORDER BY numero DESC LIMIT 15"
            ),
            {
                "personal": svc_personal.en_espacio(),
                "kw": f"%{q}%",
                # Sin dígitos, un centinela no numérico: CAST(numero AS TEXT)
                # es solo dígitos, así que nunca casa (evita int('') y no
                # arrastra todos los números en búsquedas por palabra).
                "num": f"%{int(digitos)}%" if digitos else "sin-numero",
            },
        )
    ).all()
    salida = []
    for id_, numero, tipo, periodo, asunto, serie, emisor_id, impreso in filas:
        salida.append(
            {
                # El id permite que una referencia a un documento del sistema
                # quede vinculada sola como «documento relacionado».
                "id": id_,
                "numero_completo": _numero_de_fila(tipo, periodo, numero, serie, emisor_id, impreso),
                "asunto": (asunto or "")[:120],
            }
        )
    return salida


@router.get("/papelera")
async def ver_papelera(
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Lo eliminado de los últimos 30 días (2026-10-22): el administrador ve todo; cada persona, lo que eliminó o había
    creado. Al mirarla se descarta lo que ya cumplió sus días. Declarado ANTES de /{documento_id}."""
    from qillqasqa.modelos import PapeleraDocumento
    from qillqasqa.servicios import papelera

    if await papelera.vaciar_viejos(sesion):
        await sesion.commit()
    # Lo ya descartado NO se lista (2026-12-07): de él solo queda el nombre, para que lo que lo cita siga diciendo qué
    # era. Enseñarlo prometería un «Restaurar» que no existe, y esta lista es justamente la de lo recuperable.
    filas = [f for f in (await sesion.execute(
        select(PapeleraDocumento).where(PapeleraDocumento.restaurado_en.is_(None))
        .order_by(PapeleraDocumento.eliminado_en.desc()))).scalars().all() if not papelera.solo_el_nombre(f)]
    if usuario.rol != "administrador":
        filas = [f for f in filas if usuario.id in (f.eliminado_por, f.creado_por)]
    nombres = await puertos.nombres_de({f.eliminado_por for f in filas if f.eliminado_por})
    return [papelera.ficha(f, nombres) for f in filas]


@router.post("/papelera/{pid}/restaurar")
async def restaurar_de_papelera(
    pid: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Vuelve como un borrador nuevo, sin número, con su contenido, sus versiones y sus adjuntos comunes."""
    from qillqasqa.modelos import PapeleraDocumento
    from qillqasqa.servicios import papelera

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite restaurar documentos.")
    f = await sesion.get(PapeleraDocumento, pid)
    if f is None or f.restaurado_en is not None:
        raise HTTPException(404, "Ya no está en la papelera.")
    if papelera.solo_el_nombre(f):
        # Se descartó al cumplir sus días: de él solo queda el nombre, para que lo que lo cita siga diciendo qué era.
        raise HTTPException(404, "Ese documento ya se descartó y no se puede restaurar.")
    if usuario.rol != "administrador" and usuario.id not in (f.eliminado_por, f.creado_por):
        raise HTTPException(403, "Solo quien lo eliminó, quien lo creó o el administrador lo restaura.")
    doc = await papelera.restaurar(sesion, f, usuario.id, config.periodo)
    bitacora.registrar(sesion, doc.id, usuario, "restaurado",
                       f"Restaurado de la papelera: era {f.etiqueta}, eliminado el {f.eliminado_en:%d/%m/%Y}")
    await sesion.commit()
    return {"documento_id": doc.id}


@router.get("/equipo")
async def equipo(_: Usuario = Depends(usuario_actual)) -> list[dict]:
    """Las cuentas ACTIVAS, para encargar un documento, una revisión o un pedido de la semana (2026-10-21): las da el
    anfitrión por «identidad.v1» (Qillqa o, sola, el anfitrión mínimo). Solo nombre, rol y cargo, como
    `/api/admin/equipo` de Qillqa. Declarado ANTES de /{documento_id}."""
    activas = sorted(await puertos.cuentas(solo_activas=True), key=lambda c: (c.nombre_completo or "").lower())
    return [{"id": c.id, "nombre_completo": c.nombre_completo, "rol": c.rol,
             "cargo": getattr(c, "cargo_vigente", "") or c.cargo or ""} for c in activas]


@router.get("/buscar-vinculo")
async def buscar_vinculo(
    q: str = "",
    excluir: int | None = None,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Autocompletado para VINCULAR documentos (respuestas / relacionados):
    busca por número o palabra del asunto entre TODOS los documentos (numerados
    o no) y devuelve su id además del número y asunto. Excluye el propio
    documento (`excluir`) y los ocultos si el rol no es admin. Declarado ANTES
    de /{documento_id} para que la ruta de id no lo capture."""
    q = (q or "").strip()
    if len(q) < 2:
        return []
    digitos = "".join(c for c in q if c.isdigit())
    filas = (
        await sesion.execute(
            text(
                "SELECT id, tipo, periodo, numero, estado, oculto, privado, privado_con, creado_por, responsable_id, "
                f"{SQL_ASUNTO} AS asunto, serie, emisor_id, numero_impreso FROM documentos "
                f"WHERE ({SQL_ASUNTO} ILIKE :kw OR CAST(numero AS TEXT) ILIKE :num) "
                # asyncpg no infiere el tipo de un parámetro que solo se compara
                # con NULL: hay que castearlo explícitamente a INTEGER.
                "AND (CAST(:excluir AS INTEGER) IS NULL OR id <> CAST(:excluir AS INTEGER)) "
                # SQL crudo: el filtro del ORM no llega aquí; lo personal, a mano (servicios/personal.py).
                "AND personal = :personal "
                "ORDER BY (numero IS NULL), numero DESC, actualizado_en DESC LIMIT 15"
            ),
            {
                "personal": svc_personal.en_espacio(),
                "kw": f"%{q}%",
                "num": f"%{int(digitos)}%" if digitos else "sin-numero",
                "excluir": excluir,
            },
        )
    ).all()
    salida = []
    for id_, tipo, periodo, numero, estado, oculto, privado, privado_con, creado_por, responsable_id, asunto, serie, emisor_id, impreso in filas:
        fila = Documento(oculto=oculto, privado=privado, privado_con=privado_con or [], numero=numero, estado=estado, creado_por=creado_por, responsable_id=responsable_id)
        if not svc_vis.visible_para(fila, usuario):
            continue
        cfg = tipo_config(tipo)
        numero_txt = (
            _numero_de_fila(tipo, periodo, numero, serie, emisor_id, impreso)
            if numero is not None
            else "S/N (borrador)"
        )
        salida.append(
            {
                "id": id_,
                "numero_completo": numero_txt,
                "tipo_nombre": cfg["nombre"],
                "estado": estado,
                "asunto": (asunto or "")[:120],
            }
        )
    return salida


def _texto_cuerpo(nodo) -> str:
    """Texto visible de un cuerpo TipTap (concatena los nodos «text»), para
    poder buscar por CONTENIDO. Ignora las claves estructurales del JSON."""
    trozos: list[str] = []

    def rec(n) -> None:
        if isinstance(n, dict):
            if n.get("type") == "text" and isinstance(n.get("text"), str):
                trozos.append(n["text"])
            elif n.get("type") == "referencia":
                trozos.append(str((n.get("attrs") or {}).get("texto") or ""))
            for v in n.values():
                rec(v)
        elif isinstance(n, list):
            for x in n:
                rec(x)

    rec(nodo)
    return " ".join(trozos)


def _plano(texto: str | None) -> str:
    """Texto para comparar en una búsqueda: sin tildes, sin mayúsculas y con los espacios juntos."""
    sin_marcas = "".join(c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn")
    return " ".join(sin_marcas.lower().split())


@router.get("/buscar-avanzado")
async def buscar_avanzado(
    q: str = "",
    tipo: str = "",
    estado: str = "",
    anio: str = "",
    desde: str = "",
    hasta: str = "",
    destinatario: str = "",
    firma: str = "",
    vinculo: str = "",
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Búsqueda AVANZADA de la bandeja: texto libre + filtros combinables, con
    filas del MISMO formato que la lista (para pintarlas en la misma tabla).
    Declarada ANTES de /{documento_id} para que la ruta de id no la capture.

    - ``q``: texto libre; deben casar TODOS sus términos (AND) contra número,
      asunto, sumilla, destinatario(s), institución, tipo, estado, fecha y el
      CONTENIDO del cuerpo.
    - ``tipo`` / ``estado``: igualdad.
    - ``anio``: año de la fecha oficial (``campos.fecha`` empieza por «AAAA»).
    - ``desde`` / ``hasta``: rango sobre la fecha oficial (ISO; comparación de
      texto, válida para AAAA-MM-DD).
    - ``destinatario``: todas sus palabras en nombre/cargo/institución del destinatario o en las copias.
    - ``firma``: «firmado» (tiene PDF firmado) | «pendiente» (numerado y sin
      firma).
    - ``vinculo``: «respondido» (tiene relación de respuesta) | «relacionado»
      (tiene cualquier documento relacionado).

    El corpus de la entidad es pequeño (decenas–cientos), así que filtra en
    memoria sobre una sola consulta: instantáneo y sin SQL frágil para los
    EXISTS de firma/vínculo. Si algún día son miles, conviene pasar los filtros
    a SQL con un índice pg_trgm."""
    docs = list(
        (
            await sesion.execute(
                select(Documento).order_by(Documento.actualizado_en.desc())
            )
        ).scalars().all()
    )
    _leer_como_texto(docs)
    # Y los privados de otros (2026-10-29): servicios/visibilidad.py.
    docs = [d for d in docs if svc_vis.visible_para(d, usuario)]

    # Firma: mapa doc -> {firmado, recepciones} en una consulta.
    cat = await svc_adjuntos.por_categoria(sesion, [d.id for d in docs])
    # Vínculos: ids con relación (cualquiera) y con relación de respuesta.
    con_relacion: set[int] = set()
    con_respuesta: set[int] = set()
    if vinculo:
        rels = (await sesion.execute(select(DocumentoRelacion))).scalars().all()
        for r in rels:
            for lado in (r.origen_id, r.destino_id):
                if lado is not None:
                    con_relacion.add(lado)
                    if r.tipo in ("responde", "respondido"):
                        con_respuesta.add(lado)

    # Sin tildes ni mayúsculas en los dos lados (2026-11-13, Edison: «no encontraba los documentos de una
    # persona»): «garcia» encuentra «García», «nahui» encuentra «Ñahui». Y desde el 2026-12-09 cada término vale
    # además por sus formas equivalentes —su sigla, su nombre entero, sus sinónimos, su raíz
    # (`servicios/busqueda.py`)— y se compara con el PRINCIPIO de una palabra, no por fragmento.
    terminos = [t for t in bsq.normalizar(q).split() if t]
    # «de», «del», «la»… no estrechan nada y, sobre todo, partirían el nombre de una sigla: la clave de
    # «ministerio de educacion» son sus palabras con peso. Se descartan mientras quede algo que buscar.
    grupos = bsq.grupos_de([t for t in terminos if t not in bsq.RELLENO] or terminos)
    dest_kw = _plano(destinatario)

    def pasa_filtros(d: Documento) -> bool:
        """Todo lo que no es el texto libre: tipo, estado, fechas, destinatario, firma y vínculo."""
        campos = d.campos or {}
        fecha = campos.get("fecha") or ""
        if tipo and d.tipo != tipo:
            return False
        if estado and d.estado != estado:
            return False
        if anio and not fecha.startswith(anio):
            return False
        if desde and fecha < desde:
            return False
        if hasta and fecha > hasta:
            return False
        if dest_kw:
            # La persona o la entidad, también entre las copias y con las palabras en cualquier orden (2026-11-14,
            # Edison: «encontrar un documento enviado a un funcionario, una entidad o un contacto»).
            dd = _plano(" ".join(
                [
                    campos.get("destinatario_nombre", ""),
                    campos.get("destinatario_cargo", ""),
                    campos.get("destinatario_institucion", ""),
                    campos.get("con_copia", ""),
                    " ".join(_instituciones(d)),
                ]
            ))
            if not all(p in dd for p in dest_kw.split()):
                return False
        firmado = cat.get(d.id, {}).get("firmado")
        if firma == "firmado" and firmado is None:
            return False
        if firma == "pendiente" and (d.numero is None or firmado is not None):
            return False
        if vinculo == "respondido" and d.id not in con_respuesta:
            return False
        if vinculo == "relacionado" and d.id not in con_relacion:
            return False
        return True

    candidatos = [d for d in docs if pasa_filtros(d)]
    if not grupos:
        return await _enriquecer(sesion, candidatos, usuario)

    # LA CASCADA DE ÁMBITOS (2026-12-09), del más preciso al más amplio, y se para en el primero que da algo:
    #   exacta      todos los términos en la FICHA (lo que alguien escribió para identificar el documento)
    #   texto       todos, dejando que alguno lo diga solo el TEXTO del documento
    #   aproximada  los que cada uno cumpla, con el que cumple más arriba
    #   parecida    nada decía eso y esto se le parece («Manrrique» por «Manrique»)
    # Es lo que más limpia el ruido: un documento que en su página 6 menciona «agua» no es un documento sobre el agua.
    medidos: list[list] = []
    for d in candidatos:
        campos = d.campos or {}
        fuerte, ficha = _fuerte_de(d, campos), _ficha_de(d, campos)
        puntos, en_ficha, en_todo = bsq.medir_en_ambitos(grupos, fuerte, ficha, bsq.normalizar(_texto_cuerpo(d.cuerpo)))
        medidos.append([d, puntos, en_ficha, en_todo, f"{fuerte} {ficha}"])
    exige = len(grupos)
    modo, elegidos = "exacta", [m for m in medidos if m[2] >= exige]
    if not elegidos:
        modo, elegidos = "texto", [m for m in medidos if m[3] >= exige]
    if not elegidos:
        modo, elegidos = "aproximada", [m for m in medidos if m[3]]
    if not elegidos:
        modo = "parecida"
        for m in medidos:
            mejor, suma = bsq.parecido_de_grupos(grupos, m[4])
            if mejor >= bsq.UMBRAL_PARECIDO:
                m[1] = int(suma * 10)
                elegidos.append(m)
    # Lo que más se acerca, primero; a igual puntaje, el que cumple más términos. El orden definitivo lo pone la
    # bandeja, que ordena por «Lo más parecido a lo buscado» mientras hay algo escrito (web/src/ordenBandeja.ts).
    elegidos.sort(key=lambda m: (-m[1], -m[3]))
    filas = await _enriquecer(sesion, [m[0] for m in elegidos], usuario)
    puntajes = {m[0].id: m[1] for m in elegidos}
    tambien = bsq.formas_que_decir(grupos)
    for fila in filas:
        fila["modo"] = modo
        fila["puntaje"] = puntajes.get(fila["id"], 0)
        if tambien:
            fila["tambien"] = tambien
    return filas


def _fuerte_de(d: Documento, campos: dict) -> str:
    """Lo que IDENTIFICA a un documento, normalizado: su número, su asunto y a quién va (2026-12-09). Es el ámbito
    donde una coincidencia vale de verdad, y por eso el que puntúa."""
    return bsq.normalizar(" ".join([
        str(d.numero or ""), numero_mostrado(d), asunto_de(d.tipo, campos),
        campos.get("destinatario_nombre", ""), campos.get("destinatario_cargo", ""),
        campos.get("destinatario_institucion", ""), " ".join(_instituciones(d)),
    ]))


def _ficha_de(d: Documento, campos: dict) -> str:
    """El RESTO de lo que alguien escribió o revisó en la ficha, normalizado: su fecha, su lugar, su tipo y su
    estado (2026-12-09). Lo fuerte no se repite aquí: `medir_en_ambitos` lo mira antes."""
    return bsq.normalizar(" ".join([
        str(campos.get("fecha") or ""), campos.get("lugar", ""),
        tipo_config(d.tipo)["nombre"], ETIQUETA_ESTADO.get(d.estado, d.estado),
    ]))


async def _nuevo_borrador(sesion: AsyncSession, usuario: Usuario, cfg: dict, campos_extra: dict | None = None,
                          cuerpo: dict | None = None, detalle: str = "") -> Documento:
    """El borrador nuevo de un tipo, con lo que el sistema siembra (lugar, fecha de hoy, formato
    predeterminado, copias por regla) y, encima, lo que trae quien lo crea (`campos_extra`, `cuerpo`:
    «Documentos desde un Word», 2026-10-18). Sin commit."""
    if cfg.get("externo"):
        # Un tipo externo (ISR, documento recibido) no se redacta aquí: su PDF se hace
        # fuera y entra por «incorporar» (o, el ISR, desde Semana de representación).
        raise HTTPException(422, f"«{cfg['nombre']}» no se redacta en el editor: se incorpora con su PDF.")
    # Dentro del espacio personal (2026-11-18, servicios/personal.py): solo sus tipos, su lugar y nada de la entidad.
    en_personal = svc_personal.en_espacio()
    if cfg.get("solo_personal") and not en_personal:
        raise HTTPException(422, "Ese tipo de documento no existe.")
    if en_personal and not svc_personal.admite(cfg["codigo"]):
        raise HTTPException(422, "En el espacio personal se redactan solicitudes, cartas y declaraciones juradas.")
    perfil_personal = svc_personal.datos_perfil() if en_personal else {}
    # La fecha viene con HOY por defecto (editable en el formulario).
    # Lo personal toma el lugar de «Mis datos»; nunca el de la entidad (a la vista si falta).
    lugar = (perfil_personal.get("lugar") or "[lugar]") if en_personal else config.lugar
    campos_iniciales = {"lugar": lugar, "fecha": date.today().isoformat()}
    # Formato PREDETERMINADO del tipo («convertir a predeterminado»).
    from qillqasqa.api.ajustes import formato_defecto

    campos_iniciales.update(await formato_defecto(sesion, cfg["codigo"]))
    if cfg["codigo"] == "oficio_multiple":
        campos_iniciales["destinatario_tratamiento"] = "Señores:"
    # Copias por defecto (Edison 2026-09-05: «por defecto, la primera copia
    # debe ser al presidente de la Cámara de Diputados»). Se siembran desde
    # las reglas de copia —con el cargo VIGENTE del directorio— en los tipos
    # que llevan c.c.; quien redacta las ve puestas desde el primer momento y
    # puede quitarlas. La verificación de /generar sigue exigiendo confirmar
    # cada una antes de numerar: sembrar no es confirmar.
    if not en_personal and any(c["clave"] == "con_copia" for c in cfg["campos"]):
        sugeridas = await svc_copias.sugeridas(sesion, cfg["codigo"])
        if sugeridas:
            campos_iniciales["con_copia"] = "\n".join(
                linea
                for c in sugeridas
                for linea in (c["tratamiento"] or "Señor:", c["nombre"], c["cargo"])
                if linea
            )
    permitidos = {c["clave"] for c in cfg["campos"]} | {"lugar", "fecha"}
    for k, v in (campos_extra or {}).items():
        if k in permitidos and v not in (None, ""):
            campos_iniciales[k] = v
    doc = Documento(
        despacho_id=1,
        periodo=config.periodo,
        tipo=cfg["codigo"],
        serie=cfg["serie"],
        campos=_campos_entrantes(cfg["codigo"], campos_iniciales),
        cuerpo=cuerpo or dict(CUERPO_VACIO),
        creado_por=usuario.id,
    )
    if en_personal:
        # Su serie propia (PSOL, PCARTA) por año, sin edición simultánea (el servidor de colaboración no entra al espacio
        # personal) y con el cuerpo de una solicitud de ciudadano.
        doc.personal = True
        doc.serie = svc_personal.serie_de(cfg["serie"])
        doc.periodo = svc_personal.periodo_de(campos_iniciales.get("fecha"))
        doc.colaboracion = False
        doc.cuerpo = cuerpo or svc_personal.cuerpo_inicial(cfg["codigo"]) or dict(CUERPO_VACIO)
    sesion.add(doc)
    await sesion.flush()
    bitacora.registrar(
        sesion, doc.id, usuario, "creado", detalle or f"Nuevo borrador de {cfg['nombre'].lower()}"
    )
    return doc


@router.post("")
async def crear(
    datos: NuevoDocumento | None = None,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    datos = datos or NuevoDocumento()
    cfg = tipo_config(datos.tipo)
    # Un documento personal no tiene emisor: es de su dueño (servicios/personal.py). Fuera de ahí, el que diga el
    # formulario y, si no dice nada, el emisor activo cuando el tipo lo admite (2026-11-28).
    emisor_id = (None if svc_personal.en_espacio()
                 else _emisor_permitido(cfg, datos.emisor_id) or svc_emisores.por_omision(cfg))
    doc = await _nuevo_borrador(sesion, usuario, cfg)
    if emisor_id:
        doc.emisor_id = emisor_id
        doc.serie = svc_emisores.serie_de(cfg["serie"], emisor_id)
    await sesion.commit()
    return {"id": doc.id}


class PedidoDuplicar(BaseModel):
    # Varias copias de una vez (Edison 2026-10-26: «mandar un oficio similar a varios: duplicar su avance para otra
    # entidad o destinatario, y así sucesivamente»).
    copias: int = Field(default=1, ge=1, le=20)
    # Las copias sin el destinatario (nombre, cargo, institución): cada una se completa para su entidad.
    sin_destinatario: bool = False


_CLAVES_DESTINATARIO = ("destinatario_nombre", "destinatario_cargo", "destinatario_institucion", "destinatario_lugar")


@router.post("/{documento_id}/duplicar")
async def duplicar(
    documento_id: int,
    datos: PedidoDuplicar | None = None,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Un borrador nuevo con todo lo de otro documento (Edison 2026-10-08: «duplicar todo y
    hacer los cambios a partir de lo que ya se había hecho»): mismo tipo, campos y cuerpo,
    sin número, con la fecha de hoy. Nada del trámite (firmado, cargos, STD) pasa a la copia.
    Con `copias` se hacen varias; con `sin_destinatario`, sin el bloque del destinatario (2026-10-26)."""
    datos = datos or PedidoDuplicar()
    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite crear documentos.")
    origen = await _cargar(documento_id, sesion, usuario=usuario)
    if not svc_vis.visible_para(origen, usuario):
        raise HTTPException(404, "El documento no existe.")
    cfg = tipo_config(origen.tipo)
    if cfg.get("externo") or origen.origen == "manual":
        raise HTTPException(
            409, "Este documento se elaboró fuera del sistema: no hay contenido que duplicar."
        )
    campos = dict(origen.campos or {})
    campos["fecha"] = date.today().isoformat()
    if datos.sin_destinatario:
        for clave in _CLAVES_DESTINATARIO:
            campos.pop(clave, None)
    ids: list[int] = []
    for _ in range(datos.copias):
        doc = Documento(
            despacho_id=origen.despacho_id,
            periodo=config.periodo,
            tipo=origen.tipo,
            serie=origen.serie,
            emisor_id=origen.emisor_id,
            campos=dict(campos),
            cuerpo=dict(origen.cuerpo or CUERPO_VACIO),
            creado_por=usuario.id,
        )
        sesion.add(doc)
        await sesion.flush()
        ids.append(doc.id)
        bitacora.registrar(
            sesion, doc.id, usuario, "creado", f"Duplicado de {numero_mostrado(origen)}"
        )
    bitacora.registrar(
        sesion, origen.id, usuario, "duplicado",
        f"Se duplicó como borrador (id {', '.join(map(str, ids))})" + (", sin destinatario" if datos.sin_destinatario else ""),
    )
    await sesion.commit()
    return {"id": ids[0], "ids": ids}


@router.get("/{documento_id}")
async def obtener(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    # Un documento oculto no existe para los roles no administradores.
    if not svc_vis.visible_para(doc, usuario):
        raise HTTPException(404, "El documento no existe.")
    cfg = tipo_config(doc.tipo)
    # (La puesta en revisión automática NO va aquí: es un POST /abrir. Este GET
    # se llama varias veces por documento —AbrirDocumento sondea el origen, el
    # editor refresca el estado— y un efecto colgado de él se dispararía donde
    # nadie lo espera. Ver api/seguimiento.py::abrir.)
    # Trámite (los 4 hitos + check verde) y responsable vigente: el editor y la
    # vista heredada los pintan sin tener que pedir otra ruta.
    est_tramite = await tramite.de_documento(sesion, doc)
    puede_std, motivo_std = tramite.puede_registrar_std(est_tramite)
    responsable = ""
    if doc.responsable_id:
        responsable = (await puertos.nombres_de([doc.responsable_id])).get(doc.responsable_id, "")
    return {
        **_resumen(doc),
        "campos": doc.campos,
        "cuerpo": doc.cuerpo,
        "esquema_campos": cfg["campos"],
        "personal": svc_personal.es_personal(doc),
        "cuerpo_con_secciones": cfg["cuerpo_con_secciones"],
        "transiciones": transiciones_para(doc.estado, usuario.rol),
        # ¿Puede generar el oficial? Todo el equipo menos el invitado (2026-11-14, `flujo.puede_numerar`).
        "puede_numerar": puede_numerar(usuario),
        # ¿Quién lo ve? (2026-10-29; servicios/visibilidad.py): privado y si esta cuenta puede volverlo privado.
        "puede_privar": svc_vis.puede_privar(doc, usuario)[0],
        "es_autor": doc.creado_por == usuario.id,
        # Lo que falta para enviar a revisión y para numerar (Edison 2026-10-29; servicios/minimos.py).
        "faltan": {fase: list(_faltan_para(doc)) for fase in minimos.FASES},
        "etiquetas_auto": _automaticas(doc, await svc_inst.indice(sesion),
                                       {e.id: e.nombre for e in await svc_etiquetado.catalogo(sesion, solo_activas=False)}),
        "ajuste_valores": compilacion.valores_ultimo_ajuste(doc.id, doc),
        "estado_compilacion": doc.estado_compilacion or {},
        "tramite": {
            **est_tramite,
            "std_nota": doc.std_nota or "",
            "plazo_legal": doc.plazo_legal or {},
            "puede_std": puede_std,
            "motivo_std": motivo_std,
        },
        "responsable": responsable,
        "comentarios_pendientes": len(await svc_com.pendientes(sesion, doc.id)),
        # «Última edición: X, hace N min» del editor (Edison 2026-10-05). El
        # nombre es dato interno del equipo (`ve_autoria`), nunca del PDF.
        "ultima_edicion": await _ultima_edicion(sesion, doc.id, usuario),
        # Edición simultánea (paso 5.6): si rige ahora, si se podría encender
        # y la generación del texto compartido (`doc:<id>:<generacion>`).
        "colaboracion": svc_colab.documento_en_vivo(doc),
        "compartible": svc_colab.documento_compartible(doc),
        "generacion": doc.colab_gen,
        "sin_versionar": svc_colab.documento_sin_versionar(doc),
        # Lo último escrito en compartido: si el servidor de colaboración no
        # responde, el editor sigue por turnos desde aquí y no desde lo guardado.
        "borrador": doc.borrador if svc_colab.documento_en_vivo(doc) else None,
        # ¿Hay una firma que un cambio de lo impreso anularía? (Edison
        # 2026-10-06: un documento ya firmado no debe invitar a guardar). El
        # editor abre así en solo lectura; la regla es la de vigencia.aplicar.
        "firma_en_curso": await vigencia.ciclo_activo(
            sesion, doc, await vigencia.firmado_vigente(sesion, doc)
        ),
    }


@router.put("/{documento_id}")
async def guardar(
    documento_id: int,
    datos: DatosDocumento,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    # El invitado solo lee (2026-11-14): antes nada se lo impedía aquí y su guardado pasaba.
    _exigir_equipo(usuario)
    # Bloqueo de fila: serializa guardados concurrentes del MISMO
    # documento para que el versionado numere sin colisiones.
    doc = await _cargar(documento_id, sesion, con_bloqueo=True, usuario=usuario)
    # Documento elaborado fuera del sistema: el MISMO PUT corrige sus DATOS
    # (destinatario, asunto, fecha… — lo que ve la bandeja), sin cuerpo, sin
    # compilar y sin tocar la firma: el PDF que se firmó no cambia.
    if svc_incorporacion.es_manual(doc):
        await svc_incorporacion.actualizar_datos(sesion, doc, usuario, datos.campos)
        return {"ok": True, "estado": doc.estado, "firmado_invalidado": False}
    _exigir_plataforma(doc)
    await _preparar_escritura(sesion, doc, datos)
    # Normalización de redacción administrativa (mayúsculas -> convenciones;
    # ver docs/redaccion-administrativa.md y app/latex/redaccion.py).
    campos_nuevos = _campos_entrantes(doc.tipo, datos.campos)
    # Las copias se ordenan SOLAS según el orden institucional de la entidad
    # (Oficialía → Mesa Directiva → comisión → grupo → enlace; Edison
    # 2026-09-05), sin que nadie tenga que acomodarlas a mano.
    if campos_nuevos.get("con_copia"):
        campos_nuevos["con_copia"] = svc_copias.ordenar_copias(campos_nuevos["con_copia"])
    # Vigencia de la firma (Edison 2026-09-01; regla única desde 2026-10-06 en
    # servicios/vigencia.py): si cambia LO IMPRESO y el documento ya estaba
    # firmado, se anula la firma y vuelve a «pendiente de firma» (APROBADO).
    # La huella previa se toma ANTES de pisar campos/cuerpo. El número no cambia.
    antes = await vigencia.huella_impresa(sesion, doc)
    # Un Guardar sin cambios no crea versión ni figura como edición
    # (2026-10-05): llenaba el historial de copias idénticas y hacía decir
    # «última edición de X» a quien solo abrió y guardó.
    # Un guardado AUTOMÁTICO nunca deja en blanco un documento con texto (2026-11-10): un editor que guardó antes de
    # recibir el texto compartido borró el borrador 479 (27 CUI y su cuadro). Se conserva el cuerpo; los datos se guardan.
    if datos.auto and svc_colab.cuerpo_vacio(datos.cuerpo) and not svc_colab.cuerpo_vacio(doc.cuerpo):
        log.warning("Documento %s: guardado automático con el cuerpo vacío sobre uno con texto; se conserva el cuerpo.", doc.id)
        datos.cuerpo = doc.cuerpo
    cambio = _contenido_cambia(doc, campos_nuevos, datos.cuerpo)
    doc.campos = campos_nuevos
    doc.cuerpo = datos.cuerpo
    # Las citas del cuerpo (nodos `referencia` del editor) son relaciones: se agregan las
    # nuevas y se quitan las que ya no están (servicios/relaciones.py, 2026-10-06).
    await svc_relaciones.sincronizar(sesion, f"doc:{doc.id}", "cuerpo", datos.cuerpo, usuario.id)
    # Un oficio que cita en su Referencia el n.º STD de un documento RECIBIDO queda vinculado
    # a él (bandeja de entrada, servicios/entradas.py, 2026-10-06).
    await conciliacion_recibidos.conciliar_seguro(sesion, doc, usuario.id)
    vig = await vigencia.aplicar(
        sesion, doc, usuario, antes, "modificación del documento", datos.confirmar_anulacion
    )
    doc.version_contenido = (doc.version_contenido or 0) + 1
    if cambio and not (datos.auto and await bitacora.automatico_reciente(sesion, doc.id, usuario)):
        await bitacora.versionar(sesion, doc, usuario, bitacora.NOTA_AUTOMATICO if datos.auto else "Guardado")
        bitacora.registrar(sesion, doc.id, usuario, "editado")
    # El PDF se regenera en el MISMO guardado, numerado o borrador, para que
    # datos guardados, PDF y pantalla SIEMPRE coincidan (Edison 2026-09-01
    # para los numerados; 2026-09-14 también para los borradores: «el visor
    # debe mostrar lo que está en el formulario» — guardar un borrador y ver
    # la vista previa vieja se leía como «no se guardó»). compilar() renombra
    # la carpeta si cambió fecha/sumilla, actualiza pdf_archivo + folios y
    # hace el commit; si LaTeX falla, el contenido ya quedó guardado y se
    # informa `compilado=false` en vez de un error.
    resultado = await _compilar_sin_perder(sesion, doc, rapido=bool(datos.auto))
    respuesta = {
        "ok": True,
        "estado": doc.estado,
        **vig.respuesta(),
        "version": doc.version_contenido,
        # Lo guardado tras fusionar y normalizar: la nueva base de la pantalla (2026-10-29).
        "campos": doc.campos,
        **resultado,
    }
    respuesta["agenda_propuesta"] = await _agendar(sesion, doc, usuario)
    return respuesta


@router.put("/{documento_id}/folios")
async def cambiar_folios(
    documento_id: int,
    cambio: CambioFolios,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Registra el número de folios del documento físico (metadato de la
    bandeja; no toca el contenido, así que vale también para heredados)."""
    if cambio.folios is not None and cambio.folios < 0:
        raise HTTPException(422, "El número de folios no puede ser negativo.")
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    doc.folios = cambio.folios
    bitacora.registrar(
        sesion, doc.id, usuario, "folios",
        f"Folios: {cambio.folios if cambio.folios is not None else '—'}",
    )
    await sesion.commit()
    return {"ok": True, "folios": doc.folios}


@router.put("/{documento_id}/emisor")
async def cambiar_emisor(
    documento_id: int,
    cambio: CambioEmisor,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Quién emite el documento (servicios/emisores.py, 2026-10-29). Solo en borrador: el emisor fija la serie y,
    numerado, el número ya es de esa serie. La carpeta se muda sola en la siguiente compilación."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite editar documentos.")
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    if doc.numero is not None or doc.origen != "qillqa":
        raise HTTPException(409, "El emisor se elige antes de numerar: este documento ya tiene número.")
    cfg = tipo_config(doc.tipo)
    if svc_personal.es_personal(doc):
        raise HTTPException(422, "Un documento personal no tiene emisor.")
    emisor_id = _emisor_permitido(cfg, cambio.emisor_id)
    if emisor_id != doc.emisor_id:
        doc.emisor_id = emisor_id
        doc.serie = svc_emisores.serie_de(cfg["serie"], emisor_id)
        nombre = (svc_emisores.de_id(emisor_id) or {}).get("nombre") or "el despacho"
        bitacora.registrar(sesion, doc.id, usuario, "emisor", f"Emite: {nombre.splitlines()[0]}")
        await sesion.commit()
    return {"ok": True, "emisor_id": doc.emisor_id, "serie": doc.serie}


@router.put("/{documento_id}/oculto")
async def cambiar_oculto(
    documento_id: int,
    cambio: CambioOculto,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Oculta/muestra un documento (SOLO administrador). Un documento oculto
    es invisible para los demás roles (bandeja, apertura y sincronización) y
    la bandeja del admin lo relega al final. No elimina nada."""
    if usuario.rol != "administrador":
        raise HTTPException(403, "Solo el administrador puede ocultar documentos.")
    doc = await _cargar(documento_id, sesion)
    doc.oculto = cambio.oculto
    bitacora.registrar(
        sesion, doc.id, usuario, "oculto",
        "Documento OCULTADO (invisible para los demás roles)"
        if cambio.oculto
        else "Documento visible de nuevo para todos los roles",
    )
    await sesion.commit()
    return {"ok": True, "oculto": doc.oculto}


class CambioEtiquetas(BaseModel):
    etiquetas: list[int] = Field(default_factory=list)
    # Las automáticas apagadas, por clave (2026-10-29); None = no cambian.
    apagadas: list[str] | None = None


@router.put("/{documento_id}/etiquetas")
async def cambiar_etiquetas(
    documento_id: int,
    cambio: CambioEtiquetas,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Las etiquetas del documento (2026-10-29): la lista entera, como queda. No toca el contenido ni la versión: no
    se imprimen. Cualquiera del equipo que lo ve; el invitado, no."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "El rol invitado solo puede leer.")
    doc = await _cargar(documento_id, sesion, con_bloqueo=True, usuario=usuario)
    cat = {e.id: e for e in await svc_etiquetado.catalogo(sesion, solo_activas=False)}
    nuevas = svc_etiquetado.limpiar(cambio.etiquetas, cat)
    # Las retiradas del catálogo que ya tenía se conservan (dejan de verse, no se pierden).
    nuevas += [i for i in (doc.etiquetas or []) if i in cat and not cat[i].activa]
    if cambio.apagadas is not None:
        apagadas = sorted({a for a in cambio.apagadas if isinstance(a, str) and a.startswith("auto:")})[:60]
        if apagadas != list(doc.etiquetas_apagadas or []):
            doc.etiquetas_apagadas = apagadas
            await sesion.commit()
    if nuevas != list(doc.etiquetas or []):
        doc.etiquetas = nuevas
        bitacora.registrar(sesion, doc.id, usuario, "etiquetas",
                           "Etiquetas: " + (", ".join(cat[i].nombre for i in nuevas if cat[i].activa) or "ninguna"))
        await sesion.commit()
    return {"ok": True, "etiquetas": list(doc.etiquetas or []), "apagadas": list(doc.etiquetas_apagadas or [])}


class CambioPrivado(BaseModel):
    privado: bool
    # Con quién se comparte el borrador privado (2026-12-11): ids de cuentas. Sin el campo, la lista no se toca.
    con: list[int] | None = None


@router.put("/{documento_id}/privado")
async def cambiar_privado(
    documento_id: int,
    cambio: CambioPrivado,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Borrador privado o visible para todos (2026-10-29, servicios/visibilidad.py): el interruptor del documento y
    de «Mi área de trabajo». Volverlo privado, solo su autor y solo un borrador sin número; volverlo visible, su
    autor, su responsable o el administrador. Un borrador que el administrador había OCULTADO y su autor vuelve
    privado deja de estar oculto: lo privado es la forma nueva de apartarlo de la bandeja de los demás."""
    doc = await _cargar(documento_id, sesion, con_bloqueo=True)
    if doc.creado_por != usuario.id and not svc_vis.visible_para(doc, usuario):
        raise HTTPException(404, "El documento no existe.")
    if cambio.privado:
        puede, motivo = svc_vis.puede_privar(doc, usuario)
        if not puede:
            raise HTTPException(409, motivo)
    elif not (svc_vis.es_suyo(doc, usuario) or usuario.rol == "administrador"):
        raise HTTPException(403, "Solo su autor puede cambiar quién lo ve.")
    antes = svc_vis.compartido_con(doc)
    # Con quién: solo lo decide su autor, y solo entre cuentas activas. Al mostrarlo a todos la lista se vacía.
    despues = antes
    if not cambio.privado:
        despues = []
    elif cambio.con is not None:
        if doc.creado_por != usuario.id:
            raise HTTPException(403, "Solo su autor elige con quién lo comparte.")
        activas = {c.id: c for c in await puertos.cuentas(solo_activas=True)}
        despues = [i for i in dict.fromkeys(cambio.con) if i in activas and i != doc.creado_por]
    cambia_marca = bool(doc.privado) != cambio.privado or (cambio.privado and doc.oculto)
    if cambia_marca or despues != antes:
        doc.privado = cambio.privado
        doc.privado_con = despues
        if cambio.privado and doc.oculto:
            doc.oculto = False
        if not cambio.privado:
            hecho = "Borrador visible para todos"
        elif despues:
            hecho = f"Borrador privado, compartido con {len(despues)} persona(s)"
        else:
            hecho = "Borrador privado: solo lo ven su autor y su responsable"
        bitacora.registrar(sesion, doc.id, usuario, "privado", hecho)
        # Cada persona nueva recibe su aviso con el enlace: sin él no sabría que el borrador existe.
        for nuevo in (i for i in despues if i not in antes):
            qillqasqa_eventos.avisar(
                sesion, nuevo,
                f"{usuario.nombre_completo} compartió con usted el borrador #{doc.id}: "
                f"{(asunto_de(doc.tipo, doc.campos) or 'sin asunto')[:160]}",
                tipo="compartido", documento_id=doc.id, evitar=usuario.id,
            )
        await sesion.commit()
    return {"ok": True, "privado": svc_vis.es_privado(doc), "oculto": doc.oculto,
            "privado_con": svc_vis.compartido_con(doc) if svc_vis.es_privado(doc) else []}


@router.delete("/{documento_id}")
async def eliminar_documento(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Elimina un documento. El administrador puede eliminar cualquiera;
    una secretaria, solo sus propios borradores aún sin número. Documentos
    numerados: solo el ÚLTIMO de su serie (el contador retrocede; un número
    intermedio se ARCHIVA, nunca se borra — sin saltos de numeración)."""
    doc = await _cargar(documento_id, sesion, con_bloqueo=True, usuario=usuario)
    if usuario.rol != "administrador":
        propio_borrador = (
            doc.creado_por == usuario.id
            and doc.numero is None
            and doc.origen == "qillqa"
        )
        if not propio_borrador:
            raise HTTPException(
                403,
                "No tiene permiso para eliminar este documento. "
                "Solo el administrador puede eliminar documentos oficiales.",
            )
    await eliminacion.eliminar(sesion, doc, usuario.id)
    return {"ok": True}


# ------------------------------ compilación --------------------------

@router.post("/{documento_id}/previsualizar")
async def previsualizar(
    documento_id: int,
    datos: DatosDocumento,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Guarda y compila SIN consumir número (S/N si es borrador)."""
    doc = await _cargar(documento_id, sesion, con_bloqueo=True, usuario=usuario)
    _exigir_plataforma(doc)
    await _preparar_escritura(sesion, doc, datos)
    campos_nuevos = _campos_entrantes(doc.tipo, datos.campos)
    # Las copias se ordenan SOLAS según el orden institucional de la entidad
    # (Oficialía → Mesa Directiva → comisión → grupo → enlace; Edison
    # 2026-09-05), sin que nadie tenga que acomodarlas a mano.
    if campos_nuevos.get("con_copia"):
        campos_nuevos["con_copia"] = svc_copias.ordenar_copias(campos_nuevos["con_copia"])
    antes = await vigencia.huella_impresa(sesion, doc)
    # La vista previa también GUARDA (siempre lo hizo), pero no dejaba rastro:
    # el 14-09 hubo que reconstruir a ciegas quién cambió qué. Ahora, si el
    # contenido cambia, queda el evento y una versión restaurable, igual que
    # Guardar (solo si cambia: la vista previa automática del formato se
    # dispara a cada ajuste).
    if _contenido_cambia(doc, campos_nuevos, datos.cuerpo):
        doc.campos = campos_nuevos
        doc.cuerpo = datos.cuerpo
        await svc_relaciones.sincronizar(sesion, f"doc:{doc.id}", "cuerpo", datos.cuerpo, usuario.id)
        doc.version_contenido = (doc.version_contenido or 0) + 1
        await bitacora.versionar(sesion, doc, usuario, "Vista previa")
        bitacora.registrar(sesion, doc.id, usuario, "editado", "vista previa")
    # Un ajuste de formato también cambia lo impreso: antes anulaba la firma
    # en silencio; ahora la web pregunta antes (409 `anula_firma`).
    vig = await vigencia.aplicar(
        sesion, doc, usuario, antes, "modificación del documento", datos.confirmar_anulacion
    )
    await compilacion.compilar(sesion, doc)
    respuesta = {
        "ok": True,
        "estado": doc.estado,
        **vig.respuesta(),
        "version": doc.version_contenido,
        "campos": doc.campos,
        "estado_compilacion": doc.estado_compilacion or {},
    }
    respuesta["agenda_propuesta"] = await _agendar(sesion, doc, usuario)
    return respuesta


async def _compilar_numerado(sesion: AsyncSession, doc: Documento, recien_numerado: bool) -> None:
    """Compila lo que /generar acaba de numerar (o regenera uno ya numerado).

    compilar() guarda (y con ello el número) ANTES de LaTeX: si el PDF falla, el número ya es del
    documento y no se devuelve (invariante de numeración). Por eso el fallo de un recién numerado se
    responde con el número (`numerado_sin_pdf`, con el estado del fallo), para que la web lo muestre y
    no parezca que no se numeró (2026-10-26). Regenerar uno ya numerado falla como antes."""
    fallo: HTTPException | None = None
    try:
        await compilacion.compilar(sesion, doc, permitir_perdida=False)
    except HTTPException as error:
        if not recien_numerado:
            raise
        fallo = error
    if recien_numerado:
        # Los adjuntos subidos al borrador llevaban «SN» en el archivo (ADJ-OF-SN-…) para siempre:
        # ya con número y carpeta definitiva, toman el del documento (Edison 2026-10-19, OF-0160).
        if await svc_adjuntos.renombrar_al_numerar(sesion, doc):
            await sesion.commit()
    if fallo is not None:
        motivo = fallo.detail if isinstance(fallo.detail, str) else str(fallo.detail)
        raise HTTPException(fallo.status_code, {
            "codigo": "numerado_sin_pdf",
            "mensaje": (f"Se asignó el número {numero_mostrado(doc)}, pero el PDF no se generó: {motivo} "
                        "El número queda en el documento: corrija y vuelva a generar."),
            "numero": doc.numero,
            "numero_completo": numero_mostrado(doc),
        }) from fallo


@router.post("/{documento_id}/generar")
async def generar_oficial(
    documento_id: int,
    datos: DatosDocumento,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Asigna número oficial (una única vez, transacción ACID) y compila.

    Antes de numerar —que es irreversible— EXIGE que se hayan verificado las
    copias (c.c.): un oficio con copia a quien ya no ocupa el cargo es un error
    con membrete, y el número ya no se devuelve. La guarda solo corre en la
    PRIMERA generación; regenerar el PDF de un documento ya numerado no vuelve
    a preguntar (Edison 2026-09-05).

    Lo pide cualquiera del equipo, sea cual sea su rol (`flujo.puede_numerar`, Edison 2026-11-14); el invitado, no.
    """
    _exigir_equipo(usuario)
    doc = await _cargar(documento_id, sesion, con_bloqueo=True, usuario=usuario)
    _exigir_plataforma(doc)
    await _preparar_escritura(sesion, doc, datos)
    campos_nuevos = _campos_entrantes(doc.tipo, datos.campos)
    # Las copias se ordenan SOLAS según el orden institucional de la entidad
    # (Oficialía → Mesa Directiva → comisión → grupo → enlace; Edison
    # 2026-09-05), sin que nadie tenga que acomodarlas a mano.
    if campos_nuevos.get("con_copia"):
        campos_nuevos["con_copia"] = svc_copias.ordenar_copias(campos_nuevos["con_copia"])
    # Numerar exige lo mínimo del tipo (Edison 2026-10-29), con lo que llega en esta misma petición.
    if doc.numero is None and doc.origen == "qillqa" and (faltan := minimos.faltantes(doc.tipo, campos_nuevos, datos.cuerpo)):
        raise HTTPException(422, minimos.detalle("APROBADO", faltan))
    if doc.numero is None and not datos.copias_verificadas:
        # Se revisa TODO lo que obliga a rehacer el documento con otro número
        # si está mal —destinatario, asunto, fecha y copias—, no solo las
        # copias (Edison 2026-09-05). Ver servicios/verificacion.py.
        sugerencias = await svc_copias.sugeridas(sesion, doc.tipo)
        # Lo que el directorio dice HOY del destinatario y de cada copia se ofrece al lado (nunca se
        # aplica solo; servicios/verificacion.segun_directorio, 2026-10-12).
        puntos_v, copias_v = await svc_verif.segun_directorio(
            sesion, campos_nuevos, svc_verif.puntos(doc, campos_nuevos),
            svc_copias.resumen(campos_nuevos.get("con_copia", "")))
        raise HTTPException(
            409,
            {
                "codigo": "verificacion_pendiente",
                "mensaje": (
                    "Revise los datos del documento antes de numerarlo: el "
                    "número no se puede deshacer."
                ),
                "puntos": puntos_v,
                "copias": copias_v,
                # Cómo saldrá y lo que pide atención (2026-10-26): no se marca, se lee.
                "resumen": await svc_verif.resumen(sesion, doc, campos_nuevos, datos.cuerpo),
                # La reunión que ya pidió alguien por Mesa de Partes y el destinatario que el Directorio no respalda
                # (2026-12-15): se leen y se marcan, no bloquean a ciegas.
                "alertas": await svc_verif.alertas(doc, campos_nuevos, datos.cuerpo),
                "sugeridas": svc_copias.faltantes(
                    campos_nuevos.get("con_copia", ""), sugerencias
                ),
            },
        )
    # Si ya estaba firmado y lo impreso cambia, se anula la firma (vuelve a
    # APROBADO). Al (re)generar un documento ya numerado, aplica igual. Se
    # evalúa ANTES de numerar: un borrador no tiene firma que anular.
    antes = await vigencia.huella_impresa(sesion, doc)
    doc.campos = campos_nuevos
    doc.cuerpo = datos.cuerpo
    # Las citas del cuerpo (nodos `referencia` del editor) son relaciones: se agregan las
    # nuevas y se quitan las que ya no están (servicios/relaciones.py, 2026-10-06).
    await svc_relaciones.sincronizar(sesion, f"doc:{doc.id}", "cuerpo", datos.cuerpo, usuario.id)
    # Un oficio que cita en su Referencia el n.º STD de un documento RECIBIDO queda vinculado
    # a él (bandeja de entrada, servicios/entradas.py, 2026-10-06).
    await conciliacion_recibidos.conciliar_seguro(sesion, doc, usuario.id)
    vig = await vigencia.aplicar(
        sesion, doc, usuario, antes, "modificación del documento", datos.confirmar_anulacion
    )
    doc.version_contenido = (doc.version_contenido or 0) + 1
    recien_numerado = doc.numero is None
    if doc.numero is None:
        doc.numero = await asignar_siguiente(sesion, doc)
        # Con número lo ven todos y ya no se oculta (2026-10-29, servicios/visibilidad.py).
        doc.privado = False
        doc.privado_con = []
        # Leídos ANTES del flush: tras un fallo el objeto no se puede consultar.
        numero, serie, periodo = doc.numero, doc.serie, doc.periodo
        try:
            await sesion.flush()
        except IntegrityError:
            # El contador de la serie va por detrás de un número ya usado (una base sembrada o
            # migrada a mano): antes salía un 500 en texto plano (auditoría 2026-10-10, GD-01).
            # No se toca `contadores` desde aquí (invariante de numeración): se informa.
            await sesion.rollback()
            raise HTTPException(
                409,
                f"El número {numero:04d} de la serie {serie} {periodo} ya existe: el contador va "
                "por detrás de los documentos registrados. Avise al administrador para reconciliarlo.",
            )
        doc.estado = "APROBADO"
        bitacora.registrar(
            sesion, doc.id, usuario, "numerado",
            f"Número oficial asignado: {doc.numero:04d}",
        )
        await qillqasqa_eventos.emitir(sesion, "documento.numerado", f"doc:{doc.id}", _datos_evento_doc(doc, usuario), usuario=usuario)
        # Qué se dio por bueno al numerar: si mañana aparece un dato mal, la
        # bitácora dice quién lo confirmó y con qué valor.
        confirmadas = svc_copias.resumen(campos_nuevos.get("con_copia", ""))
        revisados = [
            f"{p['etiqueta']}: {p['valor'][:80] or '(vacío)'}"
            for p in svc_verif.puntos(doc, campos_nuevos)
            if p["confirmar"]
        ]
        bitacora.registrar(
            sesion, doc.id, usuario, "datos_verificados",
            "Verificado al numerar — "
            + " · ".join(revisados)
            + " · Copias: "
            + ("; ".join(f"{c['nombre']} ({c['cargo']})" for c in confirmadas)
               if confirmadas else "sin copias"),
        )
    else:
        # Regenerar uno ya numerado también queda en el historial (2026-10-08: «toda acción
        # registrada: quién generó el documento y a qué hora»).
        bitacora.registrar(sesion, doc.id, usuario, "generado", f"Regeneró el PDF de {numero_mostrado(doc)}")
    await bitacora.versionar(
        sesion, doc, usuario,
        f"Generado {'N°%04d' % doc.numero if doc.numero else 'S/N'}",
    )
    # Lo numerado sale COMPLETO: aquí no se aceptan reparaciones que pierdan contenido (tablas,
    # imágenes); si hacen falta, el error se explica con el número ya asignado (2026-10-12, 2026-10-26).
    await _compilar_numerado(sesion, doc, recien_numerado)
    respuesta = {
        "ok": True,
        "numero": doc.numero,
        "numero_completo": numero_mostrado(doc),
        "estado": doc.estado,
        **vig.respuesta(),
        "version": doc.version_contenido,
    }
    respuesta["agenda_propuesta"] = await _agendar(sesion, doc, usuario)
    return respuesta


@router.get("/{documento_id}/pdf")
async def descargar_pdf(
    documento_id: int,
    peticion: Request,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    # Mientras se compila, el PDF de la carpeta es una prueba de la escalera: se espera el definitivo (2026-11-17). Antes
    # de tocar la base, para no retener una conexión durante la espera.
    await compilacion.esperar_compilacion(documento_id)
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    ruta = svc_pdf.principal(doc)
    if ruta is None:
        raise HTTPException(404, "Aún no se ha generado un PDF.")
    return enviar_archivo(ruta, ruta.name, peticion=peticion)


# ------------------------------ flujo de estados ---------------------

@router.post("/{documento_id}/aviso/vista-previa")
async def vista_previa_aviso(
    documento_id: int,
    datos: VistaAviso,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El aviso que el chat y Telegram publicarán al pasar el documento a `estado`, con el revisor que se está eligiendo
    (2026-11-17, el patrón de la Mesa de Partes). Lo compone el anfitrión por «redaccion.v1»; sin él (u otra versión),
    `disponible: False` y la ventana no muestra nada. No escribe nada."""
    from qillqasqa.servicios.personal import opcional

    await _cargar(documento_id, sesion, usuario=usuario)
    redaccion = opcional("redaccion.v1")
    if redaccion is None or not hasattr(redaccion, "vista_previa_documento"):
        return {"disponible": False, "texto": ""}
    try:
        try:   # quien lo envía es el responsable que el aviso nombra junto al revisor (2026-12-11)
            texto = await redaccion.vista_previa_documento(documento_id, datos.estado, datos.responsable_id, quien_id=usuario.id)
        except TypeError:   # un anfitrión anterior, sin `quien_id`
            texto = await redaccion.vista_previa_documento(documento_id, datos.estado, datos.responsable_id)
    except Exception:  # noqa: BLE001 — sin vista previa, el envío sigue igual
        logging.getLogger("qillqa.documentos").warning("No se pudo componer el aviso de %s.", documento_id, exc_info=True)
        return {"disponible": False, "texto": ""}
    return {"disponible": bool(texto), "texto": texto or ""}


@router.post("/{documento_id}/aviso/reenviar")
async def reenviar_aviso(
    documento_id: int,
    datos: ReenvioAviso,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """«Volver a enviar a Telegram» (2026-11-17, Edison): el aviso del estado ACTUAL otra vez, al tema del chat que le dan
    las reglas y, por el puente, a Telegram (con su imagen y sus archivos). `solo_chat`: las demás reglas (avisos en la
    campana, tareas) no se repiten. Con `aviso_texto`, el texto ajustado a mano."""
    import time

    from qillqasqa.servicios.documentos_contrato import datos_evento

    if usuario.rol == "invitado":
        raise HTTPException(403, "Un invitado no puede enviar avisos.")
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    if doc.estado == "BORRADOR":
        raise HTTPException(422, "Un borrador no se avisa en el chat: envíelo a revisión.")
    texto = datos.aviso_texto.strip()
    await qillqasqa_eventos.emitir(
        sesion, "documento.estado", f"doc:{doc.id}",
        {**datos_evento(doc, usuario), "estado": doc.estado, "estado_anterior": doc.estado, "reenvio": True, "solo_chat": True,
         **({"aviso_texto": texto} if texto else {})},
        clave=f"doc:{doc.id}:estado:{doc.estado}:reenvio:{time.time_ns()}", usuario=usuario,
    )
    await sesion.commit()
    return {"ok": True, "estado": doc.estado}


# --- lo que el documento dice en el grupo de Telegram (2026-12-07) ----------------------------
# Edison, el 2026-12-07, después de que un «Delete all from …» de Telegram Desktop borrara todos los mensajes del bot
# en el grupo: lo que Qillqa manda a Telegram se gobierna desde Qillqa, desde la ficha del registro, y no con botones
# dentro de los mensajes de Telegram. La ficha del documento hace lo mismo que la de la Mesa de Partes y la de una
# actividad, por «redaccion.v1» del anfitrión. Sin anfitrión (o con otra versión), `disponible: False` con su motivo y
# la ficha deja las acciones apagadas, nunca un error.
#
# No es lo mismo que `POST …/aviso/reenviar`, que es de «Compartir»: ese vuelve a contar el estado por TODAS las reglas
# que hoy se cumplen (su camino de siempre); este publica UN aviso, en un solo tema, citando el anterior.
SIN_REDACCION_TELEGRAM = "El chat no está disponible desde aquí."


def _redaccion_telegram(*funciones: str):
    """«redaccion.v1» si ofrece esas funciones; None si el anfitrión no está o es de otra versión."""
    from qillqasqa.servicios.personal import opcional

    r = opcional("redaccion.v1")
    return r if r is not None and all(hasattr(r, f) for f in funciones) else None


class QuitarCopia(BaseModel):
    mensaje_id: int


class ReenvioAlGrupo(BaseModel):
    """`tema`: la clave del tema del chat; vacío, el que le dan las reglas según el estado del documento. `texto`: el
    aviso ajustado a mano; vacío, el automático."""

    tema: str = Field("", max_length=60)
    texto: str = Field("", max_length=4000)
    responde_a_id: int | None = None


@router.get("/{documento_id}/telegram")
async def copias_en_telegram(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Qué dijo este documento en el grupo: `copias` (la copia viva en Telegram, con su tema y desde cuándo) y
    `avisos` (los mensajes del chat sobre él, para elegir cuál citar al volver a enviarlo). Solo lectura."""
    await _cargar(documento_id, sesion, usuario=usuario)
    redaccion = _redaccion_telegram("copias_telegram", "avisos_de")
    if redaccion is None:
        return {"disponible": False, "motivo": SIN_REDACCION_TELEGRAM, "copias": [], "avisos": []}
    entidad = f"doc:{documento_id}"
    return {"disponible": True, "motivo": "",
            "copias": list(await redaccion.copias_telegram([entidad])),
            "avisos": list(await redaccion.avisos_de(entidad))}


@router.get("/{documento_id}/telegram/vista-previa")
async def vista_previa_en_telegram(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El aviso de su estado de HOY tal como saldrá al volver a enviarlo, para verlo antes. No escribe nada."""
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    redaccion = _redaccion_telegram("vista_previa_documento")
    if redaccion is None or doc.estado == "BORRADOR":
        return {"disponible": False, "texto": ""}
    try:
        texto = await redaccion.vista_previa_documento(documento_id, doc.estado)
    except Exception:  # noqa: BLE001 — sin vista previa, la ficha lo dice y no ofrece enviar a ciegas
        logging.getLogger("qillqa.documentos").warning("No se pudo componer el aviso de %s.", documento_id, exc_info=True)
        return {"disponible": False, "texto": ""}
    return {"disponible": bool(texto), "texto": texto or ""}


@router.post("/{documento_id}/telegram/quitar")
async def quitar_de_telegram(
    documento_id: int,
    datos: QuitarCopia,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Saca del grupo de Telegram la copia de ese aviso. NO TOCA NADA en Qillqa: el documento, su estado y el mensaje
    del chat quedan como estaban. → {quitado, motivo}."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "Un invitado no puede quitar avisos del grupo.")
    await _cargar(documento_id, sesion, usuario=usuario)
    redaccion = _redaccion_telegram("quitar_de_telegram")
    if redaccion is None:
        return {"quitado": False, "motivo": SIN_REDACCION_TELEGRAM}
    return dict(await redaccion.quitar_de_telegram(datos.mensaje_id))


@router.post("/{documento_id}/telegram/reenviar")
async def reenviar_a_telegram(
    documento_id: int,
    datos: ReenvioAlGrupo,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Vuelve a enviar el aviso del documento al chat y, por el puente, al grupo: con los datos de HOY (o el texto que
    se escribió), en el tema que le toca por su estado (o el que se eligió) y citando un aviso anterior. No cambia el
    estado ni toca el documento. → {mensaje_id, canal}."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "Un invitado no puede enviar avisos.")
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    if doc.estado == "BORRADOR":
        raise HTTPException(422, "Un borrador no se avisa en el chat: envíelo a revisión.")
    redaccion = _redaccion_telegram("reenviar_documento")
    if redaccion is None:
        raise HTTPException(409, SIN_REDACCION_TELEGRAM)
    try:
        return dict(await redaccion.reenviar_documento(documento_id, datos.tema, datos.texto, datos.responde_a_id))
    except LookupError as e:
        raise HTTPException(409, str(e)) from e


@router.put("/{documento_id}/estado")
async def cambiar_estado(
    documento_id: int,
    cambio: CambioEstado,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Avanza el documento por el flujo (revisión, aprobación, firma,
    envío, archivo). Valida la transición y el permiso del rol. El paso
    a APROBADO se hace por /generar (asigna número)."""
    if cambio.estado not in ESTADOS_VALIDOS:
        raise HTTPException(422, f"Estado no válido: {cambio.estado}")
    if cambio.silenciar and usuario.rol != "administrador":
        raise HTTPException(403, "Solo el administrador puede enviar sin avisar en el chat ni en Telegram.")
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    anterior = doc.estado
    if anterior == cambio.estado:
        return {"ok": True, "estado": doc.estado}
    if not transicion_permitida(anterior, cambio.estado, usuario.rol):
        raise HTTPException(
            409,
            f"No se permite pasar de «{anterior}» a «{cambio.estado}» "
            f"con el rol «{usuario.rol}».",
        )
    # APROBADO exige número: se llega SOLO por /generar (evita oficiales
    # sin numeración al reactivar desde ARCHIVADO un borrador sin número).
    if cambio.estado == "APROBADO" and doc.numero is None:
        raise HTTPException(
            409,
            "Este documento aún no tiene número oficial. Use «Generar "
            "oficial» para aprobarlo y numerarlo.",
        )
    # --- Observar EXIGE decir qué corregir (§3, Edison 2026-09-04) --------
    # «Observado» sin explicación no le sirve a quien tiene que arreglarlo. La
    # guarda está aquí y no en flujo.py a propósito: la matriz de transiciones
    # responde QUIÉN puede, este endpoint responde BAJO QUÉ CONDICIONES.
    texto = (cambio.comentario or "").strip()
    if cambio.estado in ("OBSERVADO", "OBSERVADO_ENVIADO"):
        abiertas = await svc_com.pendientes(sesion, doc.id, tipo="observacion")
        if len(texto) < svc_com.LARGO_MINIMO and not abiertas:
            raise HTTPException(
                409,
                "Para observar el documento debe registrar primero la "
                "observación: escriba qué se debe corregir, para que quien lo "
                "redactó sepa exactamente qué cambiar.",
            )

    # --- Un mínimo para pasar de fase (Edison 2026-10-29) --------------------
    # «No puede ser que un oficio casi sin nada llegue hasta revisión.» Lo mínimo del tipo (servicios/minimos.py).
    if cambio.estado == "EN_REVISION" and (faltan := _faltan_para(doc)):
        raise HTTPException(422, minimos.detalle("EN_REVISION", faltan))

    # --- A revisión, siempre con revisor (Edison 2026-10-26) ---------------
    # «Sí o sí debe seleccionar un revisor; si no, no pasa; puede seleccionarse a él mismo.» Las
    # vueltas automáticas (abrir el borrador, levantar la última observación) no pasan por aquí.
    if cambio.estado == "EN_REVISION" and anterior == "BORRADOR" and cambio.responsable_id is None:
        raise HTTPException(422, "Elija quién revisa el documento (puede ser usted).")

    # --- Encargo al devolver a borrador (§4) ------------------------------
    # Devolver a BORRADOR puede venir con la indicación del trabajo a realizar
    # y con la persona a la que se le encarga (el diputado u otra).
    if cambio.responsable_id is not None:
        destino_u = await puertos.cuenta(cambio.responsable_id)
        if destino_u is None or not destino_u.activo:
            raise HTTPException(422, "La persona indicada no es una cuenta activa.")
        # Delegar la revisión a quien no puede revisar (prensa, secretaría, invitado) dejaba el
        # documento esperando a alguien que el flujo no autoriza (auditoría 2026-10-10, GD-06).
        if cambio.estado == "EN_REVISION" and not transicion_permitida("EN_REVISION", "OBSERVADO", destino_u.rol):
            raise HTTPException(
                422,
                f"{destino_u.nombre_completo} no puede revisar documentos (rol «{destino_u.rol}»): "
                "elija a un asesor, al titular o al administrador.",
            )
        # A quien se elige al enviar a revisión se le encarga COMO REVISOR (2026-12-11, Edison: «yo le puse revisor,
        # pero aquí sale como responsable»): el encargo lleva su función y se anota siempre, también si ya lo tenía
        # a cargo (quien se elige a sí mismo), para que la ficha lo nombre por lo que hace.
        como_revisor = cambio.estado == "EN_REVISION"
        if doc.responsable_id != destino_u.id or como_revisor:
            sesion.add(
                Asignacion(
                    documento_id=doc.id,
                    responsable_id=destino_u.id,
                    asignado_por=usuario.id,
                    funcion="revisor" if como_revisor else "",
                    nota=texto,
                )
            )
            doc.responsable_id = destino_u.id
            bitacora.registrar(
                sesion, doc.id, usuario, "responsable",
                f"{'Revisor' if como_revisor else 'Encargado a'}{':' if como_revisor else ''} {destino_u.nombre_completo}",
            )

    # El comentario acompaña al cambio en la MISMA transacción: si el cambio de
    # estado falla, no queda una observación huérfana.
    if len(texto) >= svc_com.LARGO_MINIMO:
        # La intención se deduce del destino: al observar es una observación
        # (pendiente de corregir); al devolver a borrador, la indicación del
        # encargo; en cualquier otro paso, una nota de contexto.
        tipo = (
            "observacion"
            if cambio.estado in ("OBSERVADO", "OBSERVADO_ENVIADO")
            else "indicacion" if cambio.estado == "BORRADOR" else "nota"
        )
        svc_com.crear(
            sesion, doc.id, usuario, texto, tipo=tipo,
            estado_destino=cambio.estado, dirigido_a=doc.responsable_id,
        )

    # --- Levantar observaciones al reenviar a revisión --------------------
    # Cierra el circuito del §3: Documento → observación → corrección →
    # reenvío. Al salir de OBSERVADO hacia revisión, lo observado se da por
    # atendido (con la respuesta de quien corrigió, si la escribió).
    levantadas = 0
    if anterior in ("OBSERVADO", "OBSERVADO_ENVIADO") and cambio.estado in (
        "EN_REVISION",
        "ENVIADO",
    ):
        for c in await svc_com.pendientes(sesion, doc.id, tipo="observacion"):
            svc_com.levantar(c, usuario, texto)
            levantadas += 1
        if levantadas:
            bitacora.registrar(
                sesion, doc.id, usuario, "comentario_levantado",
                f"{levantadas} observación(es) atendidas al reenviar a revisión",
            )

    estado_anterior = doc.estado
    doc.estado = cambio.estado
    # Fuera del borrador (a revisión, archivado) lo ven todos (2026-10-29, servicios/visibilidad.py).
    if doc.estado != "BORRADOR":
        doc.privado = False
        doc.privado_con = []
    # El evento `documento.estado` y, firmado o enviado, los recibidos que responde: lo
    # mismo que un cambio automático (servicios/envio.anunciar_estado).
    await envio.anunciar_estado(sesion, doc, usuario, estado_anterior, extra={
        **({"aviso_texto": cambio.aviso_texto.strip()} if cambio.aviso_texto.strip() else {}),
        **({"sin_aviso_chat": True} if cambio.silenciar else {}),
    })
    bitacora.registrar(
        sesion, doc.id, usuario, "estado",
        f"{anterior} → {cambio.estado}" + (f" · {texto[:200]}" if texto else ""),
    )
    # Reactivado desde ARCHIVADO con su firmado vigente: el paso manual se cumple tal cual y
    # la regla lo lleva a FIRMADO, como al subir el firmado (2026-10-19).
    if anterior == "ARCHIVADO" and doc.estado == "APROBADO":
        await envio.al_dia(sesion, doc, usuario, "reactivado con su documento firmado")
    await sesion.commit()
    return {
        "ok": True,
        "estado": doc.estado,
        "transiciones": transiciones_para(doc.estado, usuario.rol),
        "observaciones_levantadas": levantadas,
        "responsable_id": doc.responsable_id,
    }


# ------------------------------ la Mesa de revisión (2026-12-15) -----

@router.get("/{documento_id}/revision")
async def revision_del_documento(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lo que la Mesa de revisión muestra de un documento (servicios/cotejo.py): sus piezas (PDF, firmado, cargos,
    recibidos, eventos de la agenda) y la lista de cotejo. Solo lee."""
    from qillqasqa.servicios import cotejo

    doc = await _cargar(documento_id, sesion, usuario=usuario)
    return await cotejo.de_documento(sesion, doc)


# ------------------------------ historial y versiones ----------------

@router.get("/{documento_id}/historial")
async def historial(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Bitácora: qué pasó y cuándo (más reciente primero). QUIÉN lo hizo
    es dato interno del equipo (`ve_autoria`: todos menos el invitado);
    nunca sale en el documento oficial."""
    await _cargar(documento_id, sesion, usuario=usuario)
    eventos = (
        await sesion.execute(
            select(Evento).where(Evento.documento_id == documento_id).order_by(Evento.fecha.desc())
        )
    ).scalars().all()
    nombres = await puertos.nombres_de({ev.usuario_id for ev in eventos})
    filas = [(ev, nombres.get(ev.usuario_id, "")) for ev in eventos]
    autoria = ve_autoria(usuario)
    return [
        {
            "accion": ev.accion,
            "detalle": ev.detalle,
            "usuario": nombre if autoria else "",
            "fecha": ev.fecha.isoformat(),
        }
        for ev, nombre in filas
    ]


@router.get("/{documento_id}/versiones")
async def listar_versiones(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Versiones guardadas (metadatos), más reciente primero. El autor de
    cada versión es dato interno del equipo (ver `ve_autoria`)."""
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    versiones = (
        await sesion.execute(
            select(VersionDocumento)
            .where(VersionDocumento.documento_id == documento_id)
            .order_by(VersionDocumento.numero_version.desc())
        )
    ).scalars().all()
    nombres = await puertos.nombres_de({v.creado_por for v in versiones})
    filas = [(v, nombres.get(v.creado_por, "")) for v in versiones]
    autoria = ve_autoria(usuario)
    return [
        {
            "numero_version": v.numero_version,
            "nota": v.nota,
            "asunto": asunto_de(doc.tipo, v.campos),
            "usuario": nombre if autoria else "",
            "creado_en": v.creado_en.isoformat(),
        }
        for v, nombre in filas
    ]


class CambioColaboracion(BaseModel):
    activa: bool


@router.patch("/{documento_id}/colaboracion")
async def cambiar_colaboracion(
    documento_id: int,
    datos: CambioColaboracion,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Enciende o apaga la edición simultánea del documento (paso 5.6). Solo
    en borradores y numerados sin firmar; apagarla se niega si queda texto
    escrito en compartido sin guardar (el editor guarda antes). Encender o
    apagar sube la generación: el texto compartido nace de lo guardado."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "El rol invitado solo puede leer.")
    doc = await _cargar(documento_id, sesion, con_bloqueo=True, usuario=usuario)
    if datos.activa and not svc_colab.documento_compartible(doc):
        raise HTTPException(
            409,
            {"codigo": "no_compartible", "mensaje": "Solo se edita en simultáneo un documento hecho en el sistema que aún no está firmado ni enviado."},
        )
    if not datos.activa and svc_colab.documento_sin_versionar(doc):
        raise HTTPException(
            409,
            {"codigo": "sin_versionar", "mensaje": "Hay texto escrito en compartido sin guardar. Guarde antes de apagar la edición simultánea."},
        )
    if bool(doc.colaboracion) != datos.activa:
        doc.colaboracion = datos.activa
        await svc_colab.reiniciar_documento(sesion, doc)
        bitacora.registrar(
            sesion, doc.id, usuario, "estado",
            "Encendió la edición simultánea" if datos.activa else "Apagó la edición simultánea",
        )
        await sesion.commit()
    return {"colaboracion": svc_colab.documento_en_vivo(doc), "generacion": doc.colab_gen}


@router.get("/{documento_id}/versiones/{numero_version}")
async def obtener_version(
    documento_id: int,
    numero_version: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Contenido completo de una versión (campos + cuerpo), para que el
    editor muestre qué cambió entre dos versiones (2026-10-05). Leer no
    restaura nada."""
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    if not svc_vis.visible_para(doc, usuario):
        raise HTTPException(404, "El documento no existe.")
    v = (
        await sesion.execute(
            select(VersionDocumento).where(
                VersionDocumento.documento_id == documento_id,
                VersionDocumento.numero_version == numero_version,
            )
        )
    ).scalars().first()
    if v is None:
        raise HTTPException(404, "La versión no existe.")
    nombre = (await puertos.nombres_de([v.creado_por])).get(v.creado_por, "")
    return {
        "numero_version": v.numero_version,
        "nota": v.nota,
        "usuario": nombre if ve_autoria(usuario) else "",
        "creado_en": v.creado_en.isoformat(),
        "campos": v.campos,
        "cuerpo": v.cuerpo,
    }


@router.post("/{documento_id}/versiones/{numero_version}/restaurar")
async def restaurar_version(
    documento_id: int,
    numero_version: int,
    confirmar_anulacion: bool | None = None,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Restaura una versión anterior: NO borra nada, crea una versión
    nueva con ese contenido (queda todo en el historial)."""
    doc = await _cargar(documento_id, sesion, con_bloqueo=True, usuario=usuario)
    _exigir_plataforma(doc)
    version = (
        await sesion.execute(
            select(VersionDocumento).where(
                VersionDocumento.documento_id == documento_id,
                VersionDocumento.numero_version == numero_version,
            )
        )
    ).scalar_one_or_none()
    if version is None:
        raise HTTPException(404, "La versión no existe.")
    antes = await vigencia.huella_impresa(sesion, doc)
    doc.campos = dict(version.campos)
    doc.cuerpo = dict(version.cuerpo)
    await svc_relaciones.sincronizar(sesion, f"doc:{doc.id}", "cuerpo", doc.cuerpo, usuario.id)
    # Restaurar también cambia lo impreso: antes no anulaba la firma.
    vig = await vigencia.aplicar(
        sesion, doc, usuario, antes, f"restauración de la versión {numero_version}",
        confirmar_anulacion,
    )
    doc.version_contenido = (doc.version_contenido or 0) + 1
    if doc.colaboracion:
        # Reemplazo por fuera de Yjs: los que están en compartido recargan.
        await svc_colab.reiniciar_documento(sesion, doc)
    await bitacora.versionar(
        sesion, doc, usuario, f"Restaurada la versión {numero_version}"
    )
    bitacora.registrar(
        sesion, doc.id, usuario, "restaurado",
        f"Restaurada la versión {numero_version}",
    )
    await sesion.commit()
    return {"ok": True, "version": doc.version_contenido, "estado": doc.estado, **vig.respuesta()}


# --------------------------- documentos relacionados -----------------

class NuevaRelacion(BaseModel):
    destino_id: int
    tipo: str = "relacionado"  # 'relacionado' (simétrico) | 'responde' (dirigido)
    nota: str = ""


def _etiqueta_relacion(tipo: str, sale: bool) -> str:
    """Cómo se lee la relación DESDE el documento consultado. 'responde' es
    dirigido: el origen es la respuesta; 'relacionado' es simétrico."""
    if tipo == "responde":
        return "Responde a" if sale else "Respondido por"
    return "Relacionado con"


def _etiqueta_externa(tipo: str) -> str:
    """Etiqueta de un vínculo con documento EXTERNO, leída desde el interno."""
    return {"responde": "Responde a", "respondido": "Respondido por"}.get(
        tipo, "Relacionado con"
    )


@router.get("/{documento_id}/relaciones")
async def listar_relaciones(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Documentos vinculados a este (salientes y entrantes), con la etiqueta ya
    orientada y los datos del otro documento para enlazarlo."""
    await _cargar(documento_id, sesion, usuario=usuario)
    rels = list(
        (
            await sesion.execute(
                select(DocumentoRelacion).where(
                    or_(
                        DocumentoRelacion.origen_id == documento_id,
                        DocumentoRelacion.destino_id == documento_id,
                    )
                )
            )
        )
        .scalars()
        .all()
    )
    # Los recibidos de la Mesa de Partes vinculados a este documento (2026-11-12, un solo camino con ella).
    de_mesa = await svc_recibidos_doc.de_documento(sesion, documento_id)
    if not rels:
        return _ordenar_relaciones(de_mesa)
    # Cargar el otro documento SOLO de los vínculos internos (destino no nulo).
    otros_ids = {
        (r.destino_id if r.origen_id == documento_id else r.origen_id)
        for r in rels
        if r.destino_id is not None
    }
    otros = (
        {
            d.id: d
            for d in (
                await sesion.execute(
                    select(Documento).where(Documento.id.in_(otros_ids))
                )
            )
            .scalars()
            .all()
        }
        if otros_ids
        else {}
    )
    # Archivos (adjuntos categoría 'respuesta') de las relaciones externas.
    externas_ids = [r.id for r in rels if r.destino_id is None]
    adj_por_rel: dict[int, list] = {}
    if externas_ids:
        adjs = (
            await sesion.execute(
                select(Adjunto).where(Adjunto.relacion_id.in_(externas_ids))
            )
        ).scalars().all()
        for a in adjs:
            adj_por_rel.setdefault(a.relacion_id, []).append(
                {"id": a.id, "nombre": a.nombre_original}
            )
    salida = []
    for r in rels:
        if r.destino_id is None:
            # Documento EXTERNO: datos embebidos en la propia fila.
            salida.append(
                {
                    "relacion_id": r.id,
                    "tipo": r.tipo,
                    "sale": True,
                    "externo": True,
                    "etiqueta": _etiqueta_externa(r.tipo),
                    "nota": r.nota,
                    "tiene_archivo": len(adj_por_rel.get(r.id, [])) > 0,
                    "archivos": adj_por_rel.get(r.id, []),
                    "documento": {
                        "id": None,
                        "numero_completo": r.externo_numero or "(sin número)",
                        "tipo_nombre": r.externo_tipo or "Documento externo",
                        "estado": "externo",
                        "asunto": r.externo_asunto,
                        "institucion": r.externo_institucion,
                        "fecha": r.externo_fecha,
                    },
                }
            )
            continue
        sale = r.origen_id == documento_id
        otro = otros.get(r.destino_id if sale else r.origen_id)
        if otro is None or (not svc_vis.visible_para(otro, usuario)):
            continue
        salida.append(
            {
                "relacion_id": r.id,
                "tipo": r.tipo,
                "sale": sale,
                "externo": False,
                "etiqueta": _etiqueta_relacion(r.tipo, sale),
                "nota": r.nota,
                "tiene_archivo": False,
                "documento": {
                    "id": otro.id,
                    "numero_completo": numero_mostrado(otro),
                    "tipo_nombre": tipo_config(otro.tipo)["nombre"],
                    "estado": otro.estado,
                    "asunto": asunto_de(otro.tipo, otro.campos),
                },
            }
        )
    return _ordenar_relaciones([*de_mesa, *svc_recibidos_doc.sin_externos_repetidos(de_mesa, salida)])


def _ordenar_relaciones(salida: list[dict]) -> list[dict]:
    """Respuestas primero, luego relacionados; entrantes antes que salientes."""
    orden = {"responde": 0, "respondido": 0, "propuesto": 0, "relacionado": 1}
    return sorted(salida, key=lambda x: (orden.get(x["tipo"], 9), x["sale"]))


@router.post("/{documento_id}/relaciones")
async def crear_relacion(
    documento_id: int,
    datos: NuevaRelacion,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    if datos.tipo not in ("relacionado", "responde"):
        raise HTTPException(422, "Tipo de relación no válido.")
    if datos.destino_id == documento_id:
        raise HTTPException(422, "Un documento no se vincula consigo mismo.")
    await _cargar(documento_id, sesion, usuario=usuario)
    destino = await _cargar(datos.destino_id, sesion, usuario=usuario)  # 404 si no existe
    # ¿Ya existe el mismo vínculo? Para 'relacionado' (simétrico) también en
    # sentido inverso (A-B == B-A).
    condiciones = [
        (DocumentoRelacion.origen_id == documento_id)
        & (DocumentoRelacion.destino_id == datos.destino_id)
    ]
    if datos.tipo == "relacionado":
        condiciones.append(
            (DocumentoRelacion.origen_id == datos.destino_id)
            & (DocumentoRelacion.destino_id == documento_id)
        )
    existe = (
        await sesion.execute(
            select(DocumentoRelacion).where(
                DocumentoRelacion.tipo == datos.tipo, or_(*condiciones)
            )
        )
    ).scalar_one_or_none()
    if existe is not None:
        raise HTTPException(409, "Ese vínculo ya existe.")
    rel = DocumentoRelacion(
        origen_id=documento_id,
        destino_id=datos.destino_id,
        tipo=datos.tipo,
        nota=datos.nota or "",
        creado_por=usuario.id,
    )
    sesion.add(rel)
    verbo = "responde a" if datos.tipo == "responde" else "relacionado con"
    bitacora.registrar(
        sesion, documento_id, usuario, "vinculado",
        f"Vinculado ({verbo}) {numero_mostrado(destino)}",
    )
    await sesion.commit()
    return {"relacion_id": rel.id}


@router.post("/{documento_id}/relaciones-externas")
async def crear_relacion_externa(
    documento_id: int,
    tipo: str = Form("respondido"),
    numero: str = Form(""),
    doc_tipo: str = Form(""),
    institucion: str = Form(""),
    fecha: str = Form(""),
    asunto: str = Form(""),
    nota: str = Form(""),
    archivos: list[UploadFile] = File(default=[]),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Registra y vincula un documento EXTERNO (una respuesta que no está en el
    sistema): datos manuales + 0..N archivos digitales (multipart/form-data).
    Una respuesta puede llegar en VARIOS documentos (p. ej. el oficio del
    ministro + sus anexos)."""
    if tipo not in ("responde", "respondido", "relacionado"):
        raise HTTPException(422, "Tipo de relación no válido.")
    if not (numero.strip() or asunto.strip()):
        raise HTTPException(
            422, "Indique al menos el número o el asunto del documento externo."
        )
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    validos = [a for a in (archivos or []) if a is not None and a.filename]
    # Lo recibido entra por la Mesa de Partes (2026-11-12): una respuesta o el documento al que este responde se
    # registran allí, con su número, su ficha y su aviso, ya vinculados; aquí no queda un registro aparte.
    if tipo in svc_recibidos_doc.VINCULOS and svc_recibidos_doc.recibidos() is not None:
        if not validos:
            raise HTTPException(
                422, "Lo recibido entra por la Mesa de Partes con su archivo: adjunte el documento "
                "o, si ya está registrado, búsquelo y vincúlelo."
            )
        return await _registrar_en_mesa(doc, tipo, validos, numero, doc_tipo, institucion, fecha, asunto, nota, usuario, sesion)
    rel = DocumentoRelacion(
        origen_id=documento_id,
        destino_id=None,
        tipo=tipo,
        externo_numero=numero.strip(),
        externo_tipo=doc_tipo.strip(),
        externo_institucion=institucion.strip(),
        externo_fecha=fecha.strip(),
        externo_asunto=asunto.strip(),
        nota=nota.strip(),
        creado_por=usuario.id,
    )
    sesion.add(rel)
    await sesion.flush()  # rel.id para ligar los archivos
    # Cada archivo (0..N) se guarda como Adjunto categoría 'respuesta' ligado a
    # la relación (relacion_id): se ven en el visor derecho como el firmado/las
    # constancias. svc_adjuntos.guardar valida extensión/tamaño y renombra.
    base_etq = numero.strip() or asunto.strip()[:60] or "documento externo"
    for i, archivo in enumerate(validos):
        # Si vienen varios, numerarlos para distinguirlos (p. ej. el oficio del
        # ministro y, aparte, el paquete de anexos).
        etq = base_etq if len(validos) == 1 else f"{base_etq} ({i + 1})"
        adj = await svc_adjuntos.guardar(
            sesion, doc, archivo, usuario, categoria="respuesta", etiqueta=etq,
        )
        adj.relacion_id = rel.id
    n_archivos = len(validos)
    bitacora.registrar(
        sesion, documento_id, usuario, "vinculado",
        "Registró respuesta externa: "
        + (numero.strip() or asunto.strip()[:40] or "documento externo")
        + (f" ({n_archivos} archivo{'s' if n_archivos != 1 else ''})" if n_archivos else ""),
    )
    await sesion.commit()
    return {"relacion_id": rel.id, "archivos": n_archivos}


async def _registrar_en_mesa(doc, tipo, archivos, numero, doc_tipo, institucion, fecha, asunto, nota, usuario, sesion) -> dict:
    """Los archivos de la ventana, a la Mesa de Partes por «recibidos.v1».registrar_para_documento (el primero, principal;
    los demás, sus anexos). Si el archivo ya estaba registrado, nada se crea: vuelve `duplicado` con su ficha para que la
    ventana ofrezca vincularlo."""
    import shutil
    import tempfile

    tmp = Path(tempfile.mkdtemp(prefix=".recibido-"))
    try:
        rutas = []
        for i, archivo in enumerate(archivos):
            ext, contenido = await svc_adjuntos._leer_subida(archivo)  # extensión y tamaño, como un adjunto
            nombre = Path(archivo.filename or f"documento{ext}").name
            ruta = tmp / f"{i:02d}{ext}"
            ruta.write_bytes(contenido)
            rutas.append((ruta, nombre))
        try:
            r = await svc_recibidos_doc.recibidos().registrar_para_documento(
                rutas, doc.id, tipo, usuario.id,
                svc_recibidos_doc.campos_de_externo(numero, doc_tipo, institucion, fecha, asunto), nota.strip())
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if r.get("id"):
        bitacora.registrar(sesion, doc.id, usuario, "vinculado", f"Registró en Mesa de Partes: {r['texto']}")
        await sesion.commit()
    elif not r.get("duplicado"):
        raise HTTPException(422, r.get("texto") or "La Mesa de Partes no pudo registrarlo.")
    duplicado = (r.get("duplicado") or {}).get("ficha")
    return {"relacion_id": None, "entrada_id": r.get("id"), "texto": r.get("texto") or "",
            "duplicado": svc_recibidos_doc.fila_de_recibido(duplicado) if duplicado else None,
            "rechazos": r.get("rechazos") or []}


class VinculoRecibido(BaseModel):
    entrada_id: int
    tipo: str = "respondido"  # 'respondido' (el recibido responde a este documento) | 'responde' (este lo atiende)


def _mesa():
    r = svc_recibidos_doc.recibidos()
    if r is None:
        raise HTTPException(503, "La Mesa de Partes no está disponible.")
    return r


@router.get("/{documento_id}/recibidos/buscar")
async def buscar_recibidos(
    documento_id: int,
    q: str = "",
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    """Lo que ya está en la Mesa de Partes (por su registro, su n.º STD, su número, su asunto o su remitente), para
    vincularlo en vez de registrarlo otra vez."""
    await _cargar(documento_id, sesion, usuario=usuario)
    return [svc_recibidos_doc.fila_de_recibido(f) for f in await _mesa().buscar_para_vincular(q, documento_id)]


@router.post("/{documento_id}/recibidos")
async def vincular_recibido(
    documento_id: int,
    datos: VinculoRecibido,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Vincula un recibido de la Mesa de Partes con este documento, por el mismo servicio que su ficha (o confirma la
    respuesta que ella propuso)."""
    if datos.tipo not in svc_recibidos_doc.VINCULOS:
        raise HTTPException(422, "El vínculo es «respondido» o «responde».")
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    try:
        f = await _mesa().vincular_documento(datos.entrada_id, doc.id, datos.tipo, usuario.id)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    fila = svc_recibidos_doc.fila_de_recibido(f)
    bitacora.registrar(sesion, doc.id, usuario, "vinculado",
                       f"Vinculado ({fila['etiqueta'].lower()}) {fila['documento']['numero_completo']}")
    await sesion.commit()
    return fila


@router.delete("/{documento_id}/recibidos/{entrada_id}")
async def desvincular_recibido(
    documento_id: int,
    entrada_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Quita el vínculo con el recibido; el recibido sigue en la Mesa de Partes."""
    doc = await _cargar(documento_id, sesion, usuario=usuario)
    try:
        r = await _mesa().desvincular_documento(entrada_id, doc.id, usuario.id)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    bitacora.registrar(sesion, doc.id, usuario, "desvinculado", f"Se quitó el vínculo con el recibido n.º {entrada_id}")
    await sesion.commit()
    return r


@router.post("/relaciones-externas/a-mesa-de-partes")
async def externos_a_mesa(
    aplicar: bool = False,
    documento_id: int | None = None,
    usuario: Usuario = Depends(solo_administrador),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Los registros externos de antes (respuestas y documentos a los que se responde, guardados aquí antes de que lo
    recibido entrara por la Mesa de Partes) pasan a ella. Simula por defecto: qué se registraría, qué se vincularía
    (ya está allí, por la huella de su archivo) y qué queda como está (sin archivo, un «relacionado»). Con `aplicar`,
    lo hace (solo la administración)."""
    plan = await svc_recibidos_doc.plan_externos(sesion, documento_id)
    if aplicar:
        plan = await svc_recibidos_doc.aplicar_externos(sesion, usuario, plan)
    cuenta: dict[str, int] = {}
    for item in plan:
        cuenta[item["accion"]] = cuenta.get(item["accion"], 0) + 1
    return {"aplicado": aplicar, "cuenta": cuenta, "registros": plan}


@router.delete("/{documento_id}/relaciones/{relacion_id}")
async def eliminar_relacion(
    documento_id: int,
    relacion_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    rel = await sesion.get(DocumentoRelacion, relacion_id)
    if rel is None or documento_id not in (rel.origen_id, rel.destino_id):
        raise HTTPException(404, "El vínculo no existe.")
    # Borrar los archivos (Adjuntos categoría 'respuesta') de la respuesta
    # externa, si los hay.
    adjs = (
        await sesion.execute(
            select(Adjunto).where(Adjunto.relacion_id == relacion_id)
        )
    ).scalars().all()
    if adjs:
        doc = await _cargar(rel.origen_id, sesion, usuario=usuario)
        for adj in adjs:
            ruta = svc_adjuntos.ruta_en_disco(doc, adj)
            if ruta and ruta.is_file():
                ruta.unlink()
            await sesion.delete(adj)
    await sesion.execute(
        delete(DocumentoRelacion).where(DocumentoRelacion.id == relacion_id)
    )
    bitacora.registrar(
        sesion, documento_id, usuario, "desvinculado", "Se quitó un documento vinculado"
    )
    await sesion.commit()
    return {"ok": True}


# --- Documentos desde un Word (2026-10-18; fase 0 de docs/plataforma/formato-word.md) --------------


@router.post("/importar-word")
async def importar_word_documentos(
    archivo: UploadFile | None = File(None),
    token: str = Form(""),
    aplicar: bool = Form(False),
    indices: str = Form(""),
    tipos: str = Form(""),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Un `.docx` con uno o varios oficios → vista previa (qué documentos trae, con sus campos leídos y
    sus avisos) y, con `aplicar`, un borrador por cada índice elegido (`indices`: «1,3»; `tipos`:
    «1=oficio,3=carta» corrige el tipo detectado). El archivo espera una hora con su `token`; los
    documentos nacen `origen='qillqa'` y siguen el trámite de siempre. Nunca se numera aquí."""
    from qillqasqa.servicios import importar_word_documentos as svc_word

    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite crear documentos.")
    if archivo is not None:
        nombre = (archivo.filename or "").lower()
        if not nombre.endswith(".docx"):
            raise HTTPException(422, "Suba un archivo .docx (Word).")
        contenido = await archivo.read()
        if len(contenido) > 30 * 1024 * 1024:
            raise HTTPException(413, "El Word pesa más de 30 MB.")
        token = svc_word.guardar_temporal(contenido)
    ruta = svc_word.ruta_temporal(token)
    if ruta is None:
        raise HTTPException(410, "El Word ya no está a la espera (pasó una hora): vuelva a subirlo.")
    try:
        leidos = await asyncio.to_thread(svc_word.analizar, ruta)
    except Exception as e:  # noqa: BLE001 — un Word roto no es un 500
        logging.getLogger("qillqa.documentos").exception("No se pudo leer el Word de documentos")
        raise HTTPException(422, f"No se pudo leer el Word: {e}") from e
    if not aplicar:
        return {"token": token, "documentos": [d.como_dict() for d in leidos]}
    elegidos = {int(x) for x in indices.split(",") if x.strip().isdigit()} or {d.indice for d in leidos}
    correcciones = dict(par.split("=", 1) for par in tipos.split(",") if "=" in par)
    creados: list[dict] = []
    for d in leidos:
        if d.indice not in elegidos:
            continue
        cfg = tipo_config(correcciones.get(str(d.indice)) or d.tipo)
        doc = await _nuevo_borrador(sesion, usuario, cfg, d.campos, d.cuerpo,
                                    detalle=f"Nuevo borrador de {cfg['nombre'].lower()} desde un Word ({ruta.name})")
        creados.append({"id": doc.id, "indice": d.indice, "tipo": cfg["codigo"], "asunto": d.campos.get("asunto", "")})
    await sesion.commit()
    return {"creados": creados}


# --- Notas al pie de sustento normativo (2026-10-18) -------------------------------------------------


@router.get("/{documento_id}/notas-sugeridas")
async def notas_sugeridas(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Las notas de sustento que corresponden al documento según su tipo y su contenido
    (`servicios/notas_normativas.py`), con su fuente verificada en la biblioteca. Solo se OFRECEN:
    insertarlas es decisión de quien redacta, y se editan como cualquier nota."""
    from qillqasqa.servicios import notas_normativas

    doc = await _cargar(documento_id, sesion, usuario=usuario)
    if doc.origen != "qillqa":
        return {"notas": []}
    tipos = await notas_normativas.tipos_vigentes(sesion)
    notas = await asyncio.to_thread(notas_normativas.sugerir, doc.tipo, doc.campos or {}, doc.cuerpo or {}, None, tipos)
    return {"notas": notas}


# --- Exportar a Word (2026-10-19) ---------------------------------------------------------------------


@router.get("/{documento_id}/docx")
async def exportar_docx(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    """El documento como .docx (copia de trabajo: el PDF oficial sigue siendo el de LuaLaTeX). Se genera
    al momento desde lo guardado (`servicios/exportar_docx.py`); no se guarda ni se cachea."""
    from fastapi import Response as _Response
    from urllib.parse import quote

    from qillqasqa.servicios import exportar_docx as svc_docx

    doc = await _cargar(documento_id, sesion, usuario=usuario)
    if doc.origen != "qillqa":
        raise HTTPException(409, "Este documento no tiene contenido en el editor: descargue su PDF.")
    cfg = tipo_config(doc.tipo)
    datos = await asyncio.to_thread(
        svc_docx.documento_a_docx, doc.campos or {}, doc.cuerpo or {},
        titulo=asunto_de(doc.tipo, doc.campos) or "", tipo_nombre=cfg["nombre"],
        numero_completo=numero_mostrado(doc) if doc.numero is not None else "",
    )
    nombre = svc_docx.nombre_docx(numero_mostrado(doc) if doc.numero is not None else "", asunto_de(doc.tipo, doc.campos) or "", cfg["nombre"])
    return _Response(datos, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                     headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}", "Cache-Control": "no-store"})


@router.get("/{documento_id}/md")
async def exportar_md(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    """El documento como Markdown (para un prompt, el chat o una nota); `servicios/exportar_md.py`."""
    from fastapi import Response as _Response
    from urllib.parse import quote

    from qillqasqa.servicios import exportar_docx as svc_docx
    from qillqasqa.servicios import exportar_md as svc_md

    doc = await _cargar(documento_id, sesion, usuario=usuario)
    if doc.origen != "qillqa":
        raise HTTPException(409, "Este documento no tiene contenido en el editor: descargue su PDF.")
    numero = numero_mostrado(doc) if doc.numero is not None else ""
    texto = svc_md.documento_a_md(doc.campos or {}, doc.cuerpo or {}, titulo=asunto_de(doc.tipo, doc.campos) or "", numero_completo=numero)
    nombre = svc_docx.nombre_docx(numero, asunto_de(doc.tipo, doc.campos) or "", tipo_config(doc.tipo)["nombre"]).replace(".docx", ".md")
    return _Response(texto, media_type="text/markdown; charset=utf-8", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}", "Cache-Control": "no-store"})
