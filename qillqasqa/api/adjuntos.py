"""Router de adjuntos: subir, listar, descargar y eliminar archivos de
un documento. Solo orquesta HTTP; el almacenamiento vive en
app/servicios/adjuntos.py."""

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi.web import CACHE_ARCHIVOS, coincide_etag, enviar_archivo
from qillqasqa.config import config, raiz_cache_imagenes
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import Adjunto, Documento
from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.servicios import adjuntos as svc
from qillqasqa.servicios import bitacora, compilacion, envio
from qillqasqa.servicios import copias as svc_copias
from qillqasqa.servicios import destinos as svc_destinos
from qillqasqa.servicios import expediente as svc_expediente
from qillqasqa.servicios import vigencia, validar_firmado, expediente_externo
from qillqasqa.servicios.carpetas import carpeta as carpeta_de
from qillqasqa.servicios import imagen as svc_imagen
from qillqasqa.servicios import pdf as svc_pdf
from qillqasqa.servicios.pdf import contar_paginas
from qillqasqa.tipos import tipo_config
from qillqasqa.servicios import visibilidad as svc_vis

router = APIRouter(prefix="/api/documentos", tags=["adjuntos"])
# Fuera de /api/documentos: ahí «/expedientes» lo tomaría la ruta /{documento_id}.
router_lote = APIRouter(prefix="/api/expedientes", tags=["adjuntos"])


async def _doc(documento_id: int, sesion: AsyncSession) -> Documento:
    doc = await sesion.get(Documento, documento_id)
    if doc is None:
        raise HTTPException(404, "El documento no existe.")
    return doc


@router.get("/{documento_id}/adjuntos")
async def listar(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> list[dict]:
    await _doc(documento_id, sesion)
    filas = (
        await sesion.execute(
            select(Adjunto)
            .where(Adjunto.documento_id == documento_id)
            .order_by(Adjunto.subido_en.desc())
        )
    ).scalars().all()
    citas = svc.citas_de(filas)
    return [{**svc.resumen(a), "cita": citas.get(a.id, "")} for a in filas]


async def _regenerar_pdf(sesion: AsyncSession, doc: Documento, antes: str | None) -> dict:
    """La línea «Adj.» y las imágenes incrustadas se arman al COMPILAR: subir, quitar o renombrar
    un adjunto dejaba el PDF con la lista vieja hasta el siguiente guardado (OF-0164,
    2026-10-22). Si cambió lo impreso, se recompila aquí; si LaTeX falla, el cambio del adjunto
    ya está hecho y el error solo se informa. Va después del commit del cambio."""
    if doc.origen != "qillqa" or tipo_config(doc.tipo).get("externo") or not doc.pdf_archivo:
        return {}
    if await vigencia.huella_impresa(sesion, doc) == antes:
        return {}
    # Con la firma en curso, el PDF generado es el que se firmó: no se toca nunca (Edison
    # 2026-10-22: «no vaya a ser que haya firmado y se elimine»). Si lo impreso cambió, la regla
    # de vigencia ya anuló la firma antes de llegar aquí y esto no se cumple.
    if await vigencia.ciclo_activo(sesion, doc, await vigencia.firmado_vigente(sesion, doc)):
        return {}
    try:
        await compilacion.compilar(sesion, doc, rapido=True)
        return {"pdf_regenerado": True}
    except HTTPException as error:
        await sesion.rollback()
        await sesion.refresh(doc)
        detalle = error.detail if isinstance(error.detail, str) else str(error.detail)
        return {"pdf_regenerado": False, "error_compilacion": detalle}


def _confirmacion(valor: str | None) -> bool | None:
    """«confirmar_anulacion» de un formulario: None si no vino (cliente que no
    conoce el aviso previo), True/False si vino."""
    if valor is None or valor == "":
        return None
    return valor.strip().lower() in ("1", "true", "si", "sí")


async def _exigir_firmado_valido(
    sesion: AsyncSession, doc: Documento, archivo: UploadFile, forzar: str | None, usuario: Usuario
) -> None:
    """Solo entra como firmado el PDF firmado de ESTE documento (servicios/validar_firmado.py).
    Si no cumple: 422 `firmado_invalido` con los motivos; el administrador puede forzarlo y
    queda en la bitácora."""
    contenido = await archivo.read()
    await archivo.seek(0)
    base = carpeta_de(doc)
    generado = base / doc.pdf_archivo if base and doc.pdf_archivo else None
    motivos = validar_firmado.motivos(contenido, archivo.filename or "", generado)
    if not motivos:
        return
    admin = usuario.rol == "administrador"
    if admin and _confirmacion(forzar):
        bitacora.registrar(
            sesion, doc.id, usuario, "firmado_forzado",
            "Firmado aceptado sin validar por el administrador: " + " ".join(motivos),
        )
        return
    raise HTTPException(
        422,
        {
            "codigo": "firmado_invalido",
            "mensaje": "No se aceptó como firmado: " + " ".join(motivos),
            "motivos": motivos,
            "puede_forzar": admin,
        },
    )


async def _texto_propio(sesion: AsyncSession, doc: Documento) -> str:
    """El texto del documento, de su firmado y de sus adjuntos (las referencias suben como adjunto), más sus campos:
    lo que un cargo repite de ahí no es del sello de la entidad (expediente_externo.lo_agregado)."""
    partes = [" ".join(str(v) for v in (doc.campos or {}).values() if v)]
    principal = svc_pdf.principal(doc)
    if principal:
        partes.append(expediente_externo.texto_de(principal, 0))
    filas = (await sesion.execute(
        select(Adjunto).where(Adjunto.documento_id == doc.id, Adjunto.categoria.in_(["", "firmado"]))
    )).scalars().all()
    for a in filas:
        ruta = svc.ruta_en_disco(doc, a)
        if ruta:
            partes.append(expediente_externo.texto_de(ruta, 10))
    return "\n".join(p for p in partes if p)


async def _hay_firmado(sesion: AsyncSession, doc: Documento) -> bool:
    return (await sesion.execute(
        select(Adjunto.id).where(Adjunto.documento_id == doc.id, Adjunto.categoria == "firmado").limit(1)
    )).first() is not None


FALTA_FIRMADO = "Primero suba el documento firmado: el cargo acredita que se entregó ese documento."
SIN_NUMERO = "Sin número oficial no hay firmado: genere el oficial y firme ese PDF."


@router.post("/{documento_id}/adjuntos/leer-cargo")
async def leer_cargo(
    documento_id: int,
    archivo: UploadFile,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lo que dice un cargo ANTES de subirlo (2026-10-26, la ventanita del cargo): {expediente, fecha_recepcion}, del
    texto del PDF. No guarda nada; un escaneo sin texto devuelve vacío y se escribe a mano."""
    import tempfile
    from pathlib import Path

    doc = await _doc(documento_id, sesion)
    if not (archivo.filename or "").lower().endswith(".pdf"):
        return {"expediente": "", "fecha_recepcion": "", "destino": None}
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "cargo.pdf"
        ruta.write_bytes(await archivo.read())
        propio = await _texto_propio(sesion, doc)
        leido = expediente_externo.leer_cargo(ruta, propio)
        # De quién parece el cargo (2026-11-12): la constancia de la copia a la DREA se subió como la del Gobernador.
        texto = expediente_externo.texto_de(ruta)
        mirar = svc_destinos.texto_para_sugerir(texto, expediente_externo.lo_agregado(texto, propio))
        return {**leido, "destino": svc_destinos.sugerir(mirar, svc_destinos.de_campos(doc.campos))}


def _fecha_iso(v: str) -> str:
    from datetime import date

    try:
        return date.fromisoformat((v or "").strip()[:10]).isoformat()
    except ValueError:
        return ""


@router.post("/{documento_id}/adjuntos")
async def subir(
    documento_id: int,
    archivo: UploadFile,
    categoria: str = Form(""),
    etiqueta: str = Form(""),
    confirmar_anulacion: str | None = Form(None),
    forzar: str | None = Form(None),
    # Del cargo (2026-10-26, su ventanita): cuándo lo recibió la entidad y su n.º de expediente, ya revisados.
    fecha_recepcion: str = Form(""),
    expediente: str | None = Form(None),
    # Por dónde se entregó (svc.MEDIOS): por correo, WhatsApp o en persona no hay n.º de expediente.
    medio: str = Form(""),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    doc = await _doc(documento_id, sesion)
    # El orden del trámite lo impone el servidor (auditoría GD-02, 2026-11-14): sin número oficial no hay firmado, y
    # sin firmado no hay cargo (abajo). Ni el administrador lo fuerza: lo que se firma es el PDF numerado.
    if categoria == "firmado" and doc.numero is None:
        raise HTTPException(409, SIN_NUMERO)
    if categoria == "firmado":
        await _exigir_firmado_valido(sesion, doc, archivo, forzar, usuario)
    # Sin firmado no hay cargo (Edison 2026-10-26): el cargo es la constancia de que se entregó lo firmado.
    if categoria in ("recepcion", svc_copias.CARGO_COPIA) and not await _hay_firmado(sesion, doc):
        raise HTTPException(409, FALTA_FIRMADO)
    # El cargo de una persona con copia (2026-11-08) dice de quién es: su etiqueta es el nombre de la copia.
    if categoria == svc_copias.CARGO_COPIA and not etiqueta.strip():
        raise HTTPException(422, "Diga de qué copia es el cargo.")
    antes = await vigencia.huella_impresa(sesion, doc)
    adj = await svc.guardar(
        sesion, doc, archivo, usuario, categoria=categoria, etiqueta=etiqueta
    )
    if adj.categoria in ("recepcion", svc_copias.CARGO_COPIA):
        adj.fecha_recepcion = _fecha_iso(fecha_recepcion)
        adj.medio = medio if medio in svc.MEDIOS else ""
    nombres = {"firmado": "documento firmado", "recepcion": "constancia de recepción",
               svc_copias.CARGO_COPIA: f"el cargo de recepción de la copia a {adj.etiqueta}"}
    detalle = f"Adjuntó {nombres.get(adj.categoria, 'el archivo')} «{adj.nombre_original}»"
    bitacora.registrar(sesion, doc.id, usuario, "adjunto", detalle)
    resultado = vigencia.Resultado()
    if adj.categoria == "":
        # Un adjunto nuevo agrega su nombre a la línea «Adj.»: si el documento
        # ya estaba firmado, lo firmado no lo menciona (vigencia.py).
        resultado = await vigencia.aplicar(
            sesion, doc, usuario, antes, f"se agregó el adjunto «{adj.etiqueta or adj.nombre_original}»",
            _confirmacion(confirmar_anulacion),
        )
    # Envío automático: si con este firmado/constancia se completan las
    # condiciones (firmado + recepciones completas) y el estado lo permite, el
    # documento pasa solo a ENVIADO. Complementa el cambio manual de /estado.
    envio_automatico = False
    if adj.categoria == "firmado":
        # Subirlo a mano es pedirlo: si ESTE mismo archivo estaba retirado (se quitó antes, por error o porque se
        # decidió volver a él), deja de estarlo y la sincronización vuelve a admitirlo (2026-12-03).
        await vigencia.levantar_retiro(sesion, doc, await vigencia.asegurar_sha(doc, adj))
        # El firmado certifica lo impreso AHORA: queda anotado para saber,
        # después, si un cambio lo deja sin valor.
        await vigencia.sellar_firmado(sesion, doc, adj)
        await envio.marcar_firmado(sesion, doc, usuario)
    if adj.categoria in ("firmado", "recepcion"):
        envio_automatico = await envio.verificar(sesion, doc, usuario)
    # El cargo trae el n.º de expediente que le dio la entidad: queda para el seguimiento. Si vino de la ventanita
    # (`expediente`, revisado por quien sube), manda ese; si no, se lee del archivo como siempre.
    # Por correo, WhatsApp o en persona la entidad no da expediente: nada que leer ni guardar.
    # Cada cargo guarda el suyo (2026-11-12): el del destinatario y el de cada copia; el del documento
    # (`expediente_entidad`, el que se ve y se consulta) sigue siendo el del destinatario principal: el de una copia o el
    # de un segundo destinatario no lo pisa.
    leido = ""
    por_mesa = adj.categoria in ("recepcion", svc_copias.CARGO_COPIA) and adj.medio in ("", "mesa_partes")
    if por_mesa and expediente is not None:
        leido = expediente.strip()[:120]
    elif por_mesa:
        ruta = svc.ruta_en_disco(doc, adj)
        leido = expediente_externo.de_archivo(ruta, await _texto_propio(sesion, doc)) if ruta else ""
    if leido:
        adj.expediente = leido
    principal = adj.categoria == "recepcion" and (
        len(svc_destinos.principales(doc.campos)) <= 1 or not doc.expediente_entidad)
    if leido and principal and leido != (doc.expediente_entidad or ""):
        doc.expediente_entidad = leido
        bitacora.registrar(sesion, doc.id, usuario, "expediente_externo", f"Del cargo de recepción: {leido}")
    elif leido and adj.categoria == svc_copias.CARGO_COPIA:
        bitacora.registrar(sesion, doc.id, usuario, "expediente_externo", f"Del cargo de la copia a {adj.etiqueta}: {leido}")
    # El cargo que llega con el documento ya enviado: el aviso de Enviados se publica otra vez, con él (2026-11-10).
    # Y el que llega antes de completar el envío (2026-11-12): el aviso de Enviados dice a quién ya llegó.
    if envio.cargo_tardio(adj.categoria, doc.estado, envio_automatico) or envio.entrega_parcial(adj.categoria, doc.estado, envio_automatico):
        await envio.anunciar_cargo(sesion, doc, adj, usuario)
    await sesion.commit()
    pdf = await _regenerar_pdf(sesion, doc, antes)
    return {
        **svc.resumen(adj),
        "documento_estado": doc.estado,
        "envio_automatico": envio_automatico,
        "expediente_entidad": leido,
        **resultado.respuesta(),
        **pdf,
    }


@router.get("/{documento_id}/copias/cargos")
async def cargos_de_copias(
    documento_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Las copias (c.c.) del documento con su cargo de recepción (2026-11-08): {copias: [{clave, tratamiento, nombre,
    cargo, devuelve_cargo, pendiente, cargo_recepcion}], sueltos, pendientes}. El Oficial Mayor y el Presidente de la
    Mesa Directiva no devuelven cargo (servicios/copias.py::devuelve_cargo). Lo leen la sección «Archivos del trámite»
    y la pestaña «Cargos» del visor."""
    doc = await _doc(documento_id, sesion)
    cargos = (await svc.por_categoria(sesion, [doc.id])).get(doc.id, {}).get("copias", [])
    texto = svc_copias.del_documento(doc.campos)   # sin c.c., ninguna copia espera cargo; los ya subidos, en `sueltos`
    copias = svc_copias.estado_cargos(texto, cargos)
    return {"copias": copias, "sueltos": svc_copias.cargos_sueltos(texto, cargos),
            "pendientes": sum(1 for c in copias if c["pendiente"])}


async def _cargos(sesion: AsyncSession, doc: Documento) -> list[dict]:
    filas = (await sesion.execute(
        select(Adjunto).where(Adjunto.documento_id == doc.id, Adjunto.categoria.in_(("recepcion", svc_copias.CARGO_COPIA)))
        .order_by(Adjunto.id)
    )).scalars().all()
    return [{"id": a.id, "categoria": a.categoria, "etiqueta": a.etiqueta or "", "fecha_recepcion": a.fecha_recepcion or "",
             "medio": a.medio or "", "expediente": a.expediente or "", "nombre": a.nombre_original} for a in filas]


@router.get("/{documento_id}/destinos")
async def destinos_del_documento(
    documento_id: int,
    _: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Cada destinatario y cada copia con su seguimiento propio (2026-11-12, servicios/destinos.py::situacion): su cargo,
    su expediente, su enlace de consulta, su último movimiento y su etapa. Lo leen la ventana del cargo (de quién es) y
    las tarjetas «Después del envío» del seguimiento."""
    from qillqasqa.servicios import actuaciones as svc_act

    doc = await _doc(documento_id, sesion)
    lista = svc_destinos.de_campos(doc.campos)
    acts = await svc_act.listar(sesion, f"doc:{doc.id}")
    from datetime import datetime
    from zoneinfo import ZoneInfo

    hoy = datetime.now(ZoneInfo("America/Lima")).date().isoformat()
    return {"destinos": svc_destinos.situacion(lista, await _cargos(sesion, doc), acts, doc.expediente_entidad or "", hoy=hoy),
            "hoy": hoy, "sin_destino": sum(1 for a in acts if not (a.get("destino") or "").strip())}


class ExpedienteDestino(BaseModel):
    clave: str = Field(max_length=300)
    rol: str = Field(pattern="^(destinatario|copia)$")
    expediente: str = Field("", max_length=120)


@router.put("/{documento_id}/destinos/expediente")
async def expediente_de_destino(
    documento_id: int,
    datos: ExpedienteDestino,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Corrige el n.º de expediente de UN destino (2026-11-12): el de su cargo; el del único destinatario principal es
    también el del documento. Sin cargo de ese destino, solo el principal único puede tenerlo (en el documento)."""
    if usuario.rol == "invitado":
        raise HTTPException(403, "Su rol no permite cambiar el seguimiento.")
    doc = await _doc(documento_id, sesion)
    lista = svc_destinos.de_campos(doc.campos)
    destino = next((d for d in lista if d["rol"] == datos.rol and svc_destinos.misma_clave(d["clave"], datos.clave)), None)
    if destino is None:
        raise HTTPException(404, "Ese destinatario o copia no está en el documento.")
    unico = datos.rol == "destinatario" and sum(d["rol"] == "destinatario" for d in lista) == 1
    nuevo = datos.expediente.strip()
    categoria = svc_destinos.CARGO[datos.rol]
    cargos = [c for c in await _cargos(sesion, doc) if c["categoria"] == categoria
              and (svc_destinos.misma_clave(c["etiqueta"], destino["clave"]) or (unico and not c["etiqueta"]))]
    if cargos:
        adj = await sesion.get(Adjunto, cargos[-1]["id"])
        adj.expediente = nuevo
    elif not unico:
        raise HTTPException(409, "Primero suba el cargo de este destino: el número va con su cargo.")
    if unico:
        doc.expediente_entidad = nuevo
    bitacora.registrar(sesion, doc.id, usuario, "expediente_externo", f"N.º de expediente de {destino['clave']}: {nuevo or '(sin número)'}")
    await sesion.commit()
    return {"clave": destino["clave"], "rol": datos.rol, "expediente": nuevo}


@router.put("/{documento_id}/adjuntos/{adjunto_id}/archivo")
async def reemplazar_archivo(
    documento_id: int,
    adjunto_id: int,
    archivo: UploadFile,
    confirmar_anulacion: str | None = Form(None),
    forzar: str | None = Form(None),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Reemplaza el ARCHIVO de un adjunto (otra versión del mismo informe, un
    escaneo mejor del firmado o del cargo) conservando su id, su nombre y su
    categoría. El anterior queda en ``adjuntos/anteriores/``.

    Vigencia (Edison 2026-10-06): reemplazar el PDF de un adjunto NO anula la
    firma —su nombre en la línea «Adj.» no cambia—, pero deja el expediente
    desactualizado. Una imagen incrustada como página sí es parte de lo
    impreso: reemplazarla anula la firma."""
    doc = await _doc(documento_id, sesion)
    adj = await svc.cargar(documento_id, adjunto_id, sesion)
    if adj.categoria == vigencia.CARGO_ANULADO:
        raise HTTPException(409, "Ese cargo es de una versión anulada: suba el cargo nuevo como constancia.")
    if adj.categoria == "firmado":
        await _exigir_firmado_valido(sesion, doc, archivo, forzar, usuario)
    antes = await vigencia.huella_impresa(sesion, doc)
    anterior = await svc.reemplazar_archivo(sesion, doc, adj, archivo)
    if adj.categoria == "firmado":   # lo eligió una persona: si estaba retirado, deja de estarlo (2026-12-03)
        await vigencia.levantar_retiro(sesion, doc, await vigencia.asegurar_sha(doc, adj))
    nombre = adj.etiqueta or adj.nombre_original
    bitacora.registrar(
        sesion, doc.id, usuario, "adjunto_reemplazado",
        f"Reemplazó el archivo de «{nombre}»"
        + (f"; el anterior quedó en adjuntos/{vigencia.CARPETA_ANTERIORES}/{anterior}" if anterior else ""),
    )
    resultado = await vigencia.aplicar(
        sesion, doc, usuario, antes, f"se reemplazó la imagen incrustada «{nombre}»",
        _confirmacion(confirmar_anulacion),
    )
    await sesion.commit()
    pdf = await _regenerar_pdf(sesion, doc, antes)
    return {**svc.resumen(adj), "documento_estado": doc.estado, **resultado.respuesta(), **pdf}


@router.get("/{documento_id}/vigencia")
async def ver_vigencia(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """¿La firma corresponde a lo impreso? ¿El expediente está al día y, si
    no, por qué? (servicios/vigencia.py). También dice qué se perdería si se
    anulara la firma ahora."""
    doc = await _doc(documento_id, sesion)
    respuesta = {
        "firma": await vigencia.estado_firma(sesion, doc),
        "expediente": await vigencia.estado_expediente(sesion, doc),
        "consecuencias_anulacion": await vigencia.consecuencias(sesion, doc),
    }
    await sesion.commit()  # las huellas calculadas por primera vez quedan guardadas
    return respuesta


class PiezasExpediente(BaseModel):
    # Los ids de las piezas elegidas (adjuntos, cargos de recepción, respuestas); sin ella, los adjuntos.
    piezas: list[int] | None = None


@router.post("/{documento_id}/expediente")
async def generar_expediente(
    documento_id: int,
    datos: PiezasExpediente | None = None,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Fusiona A DEMANDA el documento firmado (o su PDF) + las piezas PDF
    elegidas en un solo expediente. Devuelve el nombre, páginas y lo NO-PDF
    omitido. Se descarga con el GET de abajo."""
    doc = await _doc(documento_id, sesion)
    salida, omitidos, con_firma = await svc_expediente.generar(sesion, doc, datos.piezas if datos else None)
    bitacora.registrar(
        sesion, doc.id, usuario, "expediente",
        f"Generó el expediente ({'firmado' if con_firma else 'sin firma'})"
        + (f"; omitidos (no PDF): {', '.join(omitidos)}" if omitidos else ""),
    )
    await sesion.commit()
    return {
        "ok": True,
        "nombre": salida.name,
        "paginas": contar_paginas(salida),
        "con_firma": con_firma,
        "omitidos": omitidos,
    }


@router.get("/{documento_id}/expediente/estado")
async def estado_expediente(
    documento_id: int,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """¿Hay expediente generado, con qué base y sigue al día? Alimenta el
    selector del visor y la pieza «Expediente» del panel de archivos."""
    doc = await _doc(documento_id, sesion)
    respuesta = await svc_expediente.estado(sesion, doc)
    await sesion.commit()  # las huellas calculadas por primera vez quedan guardadas
    return respuesta


@router.get("/{documento_id}/expediente")
async def descargar_expediente(
    documento_id: int,
    peticion: Request,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    doc = await _doc(documento_id, sesion)
    # Hay UN solo expediente por documento; se busca con el mismo criterio que
    # su estado (nombre nuevo «EXP-…» o anterior «EXPEDIENTE …»). Antes aquí
    # solo se buscaba el anterior y el expediente nuevo daba 404 (2026-10-01).
    salida = svc_expediente.existente(doc)
    if salida is None or not salida.is_file():
        raise HTTPException(404, "Genere el expediente primero.")
    return enviar_archivo(salida, salida.name, peticion=peticion)


@router.get("/{documento_id}/imagen")
async def imagen_de_pagina(
    documento_id: int,
    peticion: Request,
    pagina: int = 1,
    archivo: str = "documento",
    # Miniatura (2026-10-19, la tira del visor rápido): la página reducida a este ancho en píxeles.
    ancho: int = 0,
    # «png» (por omisión: el portapapeles solo admite PNG) o «jpeg» (el visor rápido: la mitad de peso).
    formato: str = "png",
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    """Una página del PDF como imagen, para COPIARLA al portapapeles desde la web
    (Edison 2026-09-08: «solo copia y pega, para no estar descargando») y para
    VERLA en el visor rápido de la bandeja (2026-10-19).

    `archivo` dice cuál de los PDF del documento se rasteriza: «documento» (el
    oficial), «expediente» o el id de un adjunto —firmado, cargo, recibido…—,
    los mismos que ofrece el selector del visor.

    Siempre sale la versión vigente del PDF de la carpeta, pero sin rasterizarla
    de más: el ETag se calcula ANTES de llamar a pdftocairo con la fecha y el
    tamaño del PDF (`servicios/imagen.py::clave_de`); si el navegador manda ese
    mismo ETag recibe 304 y nada se genera, y si el PDF se recompiló la clave
    cambia. Con `Cache-Control: private, no-cache` el navegador guarda la imagen
    pero pregunta siempre, así que nunca ve una página vieja. La misma clave
    nombra la copia en el caché en disco (`config.raiz_cache_imagenes`), que
    ahorra la rasterización a la segunda persona que abre el oficio.

    La cuenta de páginas viaja en `X-Total-Paginas` (también en el 304) para que
    la web pueda ofrecer las demás sin pedir otra cosa.
    """
    doc = await _doc(documento_id, sesion)
    if archivo == "expediente":
        ruta = svc_expediente.existente(doc)
    elif archivo.isdigit():
        adj = await svc.cargar(documento_id, int(archivo), sesion)
        ruta = svc.ruta_en_disco(doc, adj)
    else:
        ruta = svc_pdf.principal(doc)
    if ruta is None or not ruta.is_file():
        raise HTTPException(404, "No se encontró el archivo para convertir a imagen.")
    if ruta.suffix.lower() != ".pdf":
        raise HTTPException(422, "Solo se puede copiar como imagen un archivo PDF.")

    total = svc_imagen.paginas(ruta)
    if pagina < 1 or (total and pagina > total):
        raise HTTPException(422, f"El documento tiene {total} página(s).")
    formato = svc_imagen.formato_valido(formato)
    clave = svc_imagen.clave_de(ruta, pagina, ancho or None, formato)
    etag = f'"{clave}"'
    cabeceras = {
        "Cache-Control": CACHE_ARCHIVOS,
        "ETag": etag,
        "X-Total-Paginas": str(total or 1),
        # El navegador lee la cabecera solo si se le permite (CORS mismo
        # origen no la expone por omisión en respuestas opacas).
        "Access-Control-Expose-Headers": "X-Total-Paginas, ETag",
    }
    if coincide_etag(peticion.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=cabeceras)
    cache = raiz_cache_imagenes()
    datos = svc_imagen.leer_cache(cache, clave, formato)
    if datos is None:
        try:
            datos = svc_imagen.imagen_de_pagina(ruta, pagina, ancho or None, formato)
        except svc_imagen.ErrorImagen as e:
            raise HTTPException(500, str(e)) from e
        svc_imagen.guardar_cache(cache, clave, formato, datos)
        svc_imagen.podar_si_toca(cache, config.imagenes_cache_mb, config.imagenes_cache_dias)
    return Response(content=datos, media_type=svc_imagen.FORMATOS[formato], headers=cabeceras)


@router.get("/{documento_id}/adjuntos/{adjunto_id}")
async def descargar(
    documento_id: int,
    adjunto_id: int,
    peticion: Request,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> Response:
    doc = await _doc(documento_id, sesion)
    adj = await svc.cargar(documento_id, adjunto_id, sesion)
    ruta = svc.ruta_en_disco(doc, adj)
    if ruta is None or not ruta.is_file():
        raise HTTPException(404, "No se encontró el archivo adjunto.")
    return enviar_archivo(
        ruta,
        adj.nombre_original,
        adj.tipo_mime or "application/octet-stream",
        peticion=peticion,
    )


class CambioAdjunto(BaseModel):
    # Cada campo es opcional: el PATCH cambia solo lo que trae.
    es_anexo: bool | None = None
    # El nombre del adjunto (sale en la línea «Adj.») o el destinatario de un cargo.
    etiqueta: str | None = None
    # None = cliente sin aviso previo; False = responder 409 `anula_firma` si el
    # cambio anularía la firma; True = confirmado.
    confirmar_anulacion: bool | None = None


@router.patch("/{documento_id}/adjuntos/{adjunto_id}")
async def cambiar_adjunto(
    documento_id: int,
    adjunto_id: int,
    cambio: CambioAdjunto,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Marca/desmarca una imagen para incrustarla como página del PDF y/o
    cambia el nombre del adjunto. Las dos cosas son parte de lo impreso (la
    página y la línea «Adj.»): si el documento ya estaba firmado, la regla de
    vigencia anula la firma (servicios/vigencia.py)."""
    doc = await _doc(documento_id, sesion)
    adj = await svc.cargar(documento_id, adjunto_id, sesion)
    antes = await vigencia.huella_impresa(sesion, doc)
    motivos = []
    if cambio.es_anexo is not None and cambio.es_anexo != adj.es_anexo:
        adj = await svc.marcar_anexo(sesion, adj, cambio.es_anexo)
        bitacora.registrar(
            sesion, adj.documento_id, usuario, "anexo",
            f"{'Marcó' if cambio.es_anexo else 'Quitó'} «{adj.nombre_original}» "
            f"como página de anexo",
        )
        motivos.append(f"{'se incrustó' if cambio.es_anexo else 'se quitó'} la imagen «{adj.etiqueta or adj.nombre_original}»")
    if cambio.etiqueta is not None and " ".join(cambio.etiqueta.split()) != (adj.etiqueta or ""):
        previo = adj.etiqueta or adj.nombre_original
        svc.renombrar(sesion, doc, adj, cambio.etiqueta)
        bitacora.registrar(
            sesion, doc.id, usuario, "adjunto_renombrado",
            f"Cambió el nombre «{previo}» → «{adj.etiqueta}»",
        )
        motivos.append(f"cambió el nombre del adjunto «{previo}» a «{adj.etiqueta}»")
    resultado = vigencia.Resultado()
    if motivos:
        resultado = await vigencia.aplicar(
            sesion, doc, usuario, antes, "; ".join(motivos), cambio.confirmar_anulacion
        )
    await sesion.commit()
    pdf = await _regenerar_pdf(sesion, doc, antes)
    return {**svc.resumen(adj), "documento_estado": doc.estado, **resultado.respuesta(), **pdf}


@router.delete("/{documento_id}/adjuntos/{adjunto_id}")
async def eliminar(
    documento_id: int,
    adjunto_id: int,
    confirmar_anulacion: bool | None = None,
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Quita un adjunto. El archivo no se borra: pasa a ``adjuntos/anulados/``
    (recuperable) y, si la transacción no llega al commit, vuelve a su lugar.

    Vigencia: quitar un adjunto cambia la línea «Adj.» (anula la firma si ya
    estaba firmado) y deja el expediente desactualizado; quitar el FIRMADO
    retira el expediente firmado, devuelve FIRMADO → APROBADO y anota su huella
    como retirada (``vigencia.retirar_firmado``), para que la sincronización no
    lo vuelva a meter desde la carpeta donde ese archivo siga estando."""
    doc = await _doc(documento_id, sesion)
    adj = await svc.cargar(documento_id, adjunto_id, sesion)
    antes = await vigencia.huella_impresa(sesion, doc)
    # Quitar el FIRMADO es el paso normal para corregir el documento y volver a firmarlo. Su huella queda anotada,
    # antes de mover el archivo, que es de donde se calcula, para que la importación automática no lo reincorpore
    # desde la carpeta sincronizada de nadie (2026-12-03: el oficio 0263 volvió cuatro veces).
    if (adj.categoria or "") == "firmado":
        await vigencia.retirar_firmado(sesion, doc, adj, usuario)
    ruta = svc.ruta_en_disco(doc, adj)
    if ruta and ruta.is_file():
        vigencia.mover(sesion, ruta, ruta.parent / vigencia.CARPETA_ANULADOS / ruta.name)
    nombre = adj.nombre_original
    categoria = adj.categoria or ""
    era_firmado = categoria == "firmado"
    await sesion.delete(adj)
    await sesion.flush()
    bitacora.registrar(
        sesion, doc.id, usuario, "adjunto_eliminado", f"Eliminó «{nombre}»"
    )
    resultado = vigencia.Resultado()
    expediente_retirado = ""
    if categoria == "":
        resultado = await vigencia.aplicar(
            sesion, doc, usuario, antes, f"se quitó el adjunto «{adj.etiqueta or nombre}»",
            confirmar_anulacion,
        )
    if era_firmado and await vigencia.firmado_vigente(sesion, doc) is None:
        # Sin firmado, el expediente firmado ya no corresponde a nada.
        expediente_retirado = vigencia.retirar_expediente(sesion, doc) or ""
        if expediente_retirado:
            bitacora.registrar(
                sesion, doc.id, usuario, "expediente",
                f"Expediente firmado retirado a expediente/anulados/ ({expediente_retirado}): se quitó el firmado",
            )
        await envio.desmarcar_firmado(sesion, doc, usuario)
    await sesion.commit()
    pdf = await _regenerar_pdf(sesion, doc, antes)
    return {"ok": True, "documento_estado": doc.estado, "expediente_retirado": expediente_retirado,
            **resultado.respuesta(), **pdf}


@router_lote.get("/vigencia")
async def vigencia_en_lote(
    ids: str = "",
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """El indicador del expediente de varios documentos a la vez (la bandeja, vista
    «Seguimiento»): `?ids=1,2,3` (hasta 1000) → {"12": {vigencia, motivos, con_firma}}.
    vigente | desactualizado | sin_armar; un borrador sin número no figura. Cálculo
    ligero (servicios/vigencia.expedientes_en_lote): una consulta para todos."""
    numeros = [int(x) for x in ids.split(",") if x.strip().isdigit()][:1000]
    if not numeros:
        return {}
    docs = (await sesion.execute(select(Documento).where(Documento.id.in_(numeros)))).scalars().all()
    docs = [d for d in docs if svc_vis.visible_para(d, usuario)]
    estados = await vigencia.expedientes_en_lote(sesion, docs)
    await sesion.commit()  # los SHA-256 calculados por primera vez quedan guardados
    return {str(k): v for k, v in estados.items()}
