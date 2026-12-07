"""Apoyo para la Mesa de Partes (2026-10-08, Edison): todo lo que un formulario de mesa de
partes pide, listo para copiar o autocompletar desde la ventana de apoyo de la web.

- `GET  /api/mesa/documentos/{id}` — los datos del documento (tipo, número, asunto, fecha,
  folios, destinatario…), los del titular, la mesa de partes de cada destinatario y sus
  credenciales (sin la clave) y el PDF firmado.
- `GET|PUT /api/mesa/titular` — datos personales del titular, ESTRUCTURADOS (apellido paterno,
  materno, nombres, DNI…), porque cada formulario los pide distinto. Viven en la BD (tabla
  `ajustes`, clave `titular`), nunca en el repo (D13); los edita solo el administrador.
- Las cuentas (usuario y clave) viven en el módulo Contraseñas (`api/contrasenas.py`); aquí
  solo se juntan las de la mesa del documento.
- `POST /api/mesa/documentos/{id}/abrir-ubicacion` — abre la carpeta del firmado en el
  explorador de archivos DE LA COMPUTADORA QUE CORRE EL SISTEMA.

Permisos (decisión de Edison 2026-10-08): todo el equipo menos el invitado ve y copia; solo el
administrador edita.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tiqsi.web import enviar_archivo
from qillqasqa.db import obtener_sesion_qillqasqa
from qillqasqa.modelos import Adjunto, AjusteQillqasqa, Documento
from tiqsi.puertos import Usuario, usuario_actual
from qillqasqa.servicios.adjuntos import ruta_en_disco
from qillqasqa.servicios.carpetas import carpeta
from qillqasqa.servicios import envios as svc_envios
from qillqasqa.servicios.numeracion import numero_mostrado
from qillqasqa.tipos import tipo_config
from tiqsi.modulo import Perezosa, hay
from qillqasqa.servicios.personal import opcional

directorio = Perezosa("directorio.v1")

router = APIRouter(prefix="/api/mesa", tags=["mesa de partes"])

CLAVE_TITULAR = "titular"
# Campos del titular, en el orden en que se muestran. Lista blanca: nada más se guarda.
CAMPOS_TITULAR = (
    "apellido_paterno", "apellido_materno", "nombres", "tipo_documento", "dni", "digito_verificador",
    "fecha_emision", "fecha_caducidad", "fecha_nacimiento", "ubigeo", "sexo", "cargo", "entidad",
    "ruc_entidad", "direccion", "distrito", "provincia", "departamento", "correo", "celular", "telefono",
)


def _no_invitado(usuario: Usuario) -> None:
    if usuario.rol == "invitado":
        raise HTTPException(403, "Esta información no está disponible para invitados.")


def _solo_admin(usuario: Usuario) -> None:
    if usuario.rol != "administrador":
        raise HTTPException(403, "Solo el administrador puede cambiar estos datos.")


async def _titular(sesion: AsyncSession) -> dict:
    fila = await sesion.get(AjusteQillqasqa, CLAVE_TITULAR)
    datos = dict(fila.valor) if fila else {}
    return {k: str(datos.get(k) or "") for k in CAMPOS_TITULAR}


def _fecha(iso: str) -> str:
    try:
        return date.fromisoformat(iso[:10]).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return iso or ""


# --- titular -------------------------------------------------------------------------------

@router.get("/titular")
async def ver_titular(usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    _no_invitado(usuario)
    return {"campos": list(CAMPOS_TITULAR), "datos": await _titular(sesion)}


class DatosTitular(BaseModel):
    datos: dict = Field(default_factory=dict)


@router.put("/titular")
async def guardar_titular(
    entrada: DatosTitular, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)
) -> dict:
    _solo_admin(usuario)
    limpio = {k: unicodedata.normalize("NFC", str(entrada.datos.get(k) or "").strip())[:300] for k in CAMPOS_TITULAR}
    fila = await sesion.get(AjusteQillqasqa, CLAVE_TITULAR)
    if fila is None:
        sesion.add(AjusteQillqasqa(clave=CLAVE_TITULAR, valor=limpio))
    else:
        fila.valor = limpio
    await sesion.commit()
    return {"ok": True, "datos": limpio}


# --- el documento ---------------------------------------------------------------------------

async def _firmado(sesion: AsyncSession, doc: Documento) -> Adjunto | None:
    return (await sesion.execute(
        select(Adjunto).where(Adjunto.documento_id == doc.id, Adjunto.categoria == "firmado").order_by(Adjunto.id.desc()).limit(1)
    )).scalar_one_or_none()


def _nfc(valor):
    """Todo el texto del paquete en NFC (2026-10-22, Edison: «el autocompletado no está enviando bien las tildes»):
    lo pegado de Word o de la web trae la «é» en dos piezas («e» + tilde suelta), que las mesas en ISO-8859-1 mandan
    como «e?» y que los filtros de letras de sus formularios borran."""
    if isinstance(valor, str):
        return unicodedata.normalize("NFC", valor)
    if isinstance(valor, dict):
        return {k: _nfc(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_nfc(v) for v in valor]
    return valor


# El «Motivo» del STD del Congreso (Documentos enviados), deducido del asunto; la persona lo revisa. Las opciones son
# las de su lista («PARA ATENDER», «PARA CONOCIMIENTO», «INVITACIÓN»…): la extensión elige la que coincide.
_MOTIVOS_STD = (
    (("agradec",), "AGRADECIMIENTO"),
    (("felicit", "saludo"), "FELICITACIÓN"),
    (("invitaci", "invito", "invita ", "convoca"), "INVITACIÓN"),
    (("audiencia",), "AUDIENCIA"),
    (("licencia",), "LICENCIA"),
    (("reitero", "reiter", "insist"), "INSISTENCIAS"),
    (("urgente",), "PARA ATENDER URGENTE"),
    (("remito", "remite", "informe", "comunico", "hago de su conocimiento", "pongo en conocimiento"), "PARA CONOCIMIENTO"),
    (("solicit", "requier", "pido", "pedido"), "PARA ATENDER"),
)


def motivo_std(asunto: str) -> str:
    a = unicodedata.normalize("NFKD", asunto or "").encode("ascii", "ignore").decode().lower()
    for claves, motivo in _MOTIVOS_STD:
        if any(c in a for c in claves):
            return motivo
    return ""


@router.get("/documentos/{documento_id}")
async def paquete(
    documento_id: int,
    modo: str = Query("mesa", pattern="^(mesa|std|seguimiento)$"),
    usuario: Usuario = Depends(usuario_actual),
    sesion: AsyncSession = Depends(obtener_sesion_qillqasqa),
) -> dict:
    """Lo que piden los formularios de mesa de partes, listo para copiar. `modo` (2026-10-22): «mesa» presenta el
    documento en la entidad; «std» lo registra en el STD del Congreso; «seguimiento» consulta su trámite."""
    from qillqasqa.servicios import visibilidad as svc_vis

    _no_invitado(usuario)
    doc = await sesion.get(Documento, documento_id)
    # Un borrador privado de otro (o uno oculto) no se ve tampoco por aquí (2026-10-31).
    if doc is None or not svc_vis.visible_para(doc, usuario):
        raise HTTPException(404, "El documento no existe.")
    campos = doc.campos or {}
    cfg = tipo_config(doc.tipo)
    titular = await _titular(sesion)
    # La institución y la mesa de partes de cada destinatario son del Directorio: por «directorio.v1» (Qillqasqa Q3b).
    destinos = await directorio.destinos(campos) if hay("directorio.v1") else []
    # Y las de las copias, después de los destinatarios (2026-11-12): sus mesas, cuentas y lo aprendido también cuentan.
    copias = svc_envios.copias_como_destinos(campos)
    if copias and hay("directorio.v1"):
        try:
            destinos = list(destinos) + list(await directorio.destinos({}, [
                {"nombre": c.nombre, "cargo": c.cargo, "institucion": c.institucion, "rol": "copia", "clave": c.clave}
                for c in copias]))
        except TypeError:   # un Directorio sin `lista` (otra versión): solo los destinatarios
            pass
    # Las cuentas del módulo Contraseñas para esta mesa: por la institución del destino o por el
    # SITIO de su mesa (mismo dominio, aunque sea la de la entidad superior).
    ids = [d["institucion"]["id"] for d in destinos if d.get("institucion")]
    creds: list[dict] = []
    contrasenas = opcional("credenciales.v1")   # el módulo Contraseñas, por su contrato (Qillqasqa Q4c)
    for url in ([d["mesa_partes"] for d in destinos if d.get("mesa_partes")] or [""]) if contrasenas is not None else ():
        for c in await contrasenas.para_sitio(url, ids):
            if all(c["id"] != x["id"] for x in creds):
                creds.append(c)
    firmado = await _firmado(sesion, doc)
    nombre_completo = " ".join(x for x in (titular["nombres"], titular["apellido_paterno"], titular["apellido_materno"]) if x)
    asunto = str(campos.get("asunto") or "")
    institucion = str(campos.get("destinatario_institucion") or "")
    fecha = _fecha(str(campos.get("fecha") or ""))
    std = None
    if modo == "std" and doc.tipo == "mocion":
        # La moción (2026-10-26) va al Área de Trámite con su Tipo Moción, título, autores y adherentes.
        from qillqasqa.servicios import mociones
        from qillqasqa.servicios.catalogos_legislativos import perfil
        std = mociones.paquete_std(campos, fecha.replace("/", "-"), perfil().get("autor", "") or nombre_completo)
    elif modo == "std":
        tipo_std = str(cfg.get("nombre", doc.tipo)).upper()
        externo = bool(institucion) and "diputados" not in institucion.lower() and "congreso" not in institucion.lower()
        std = {
            "tipo": tipo_std,
            "numero": f"{doc.numero:04d}" if doc.numero else "",
            "fecha": fecha.replace("/", "-"),
            "motivo": motivo_std(asunto),
            "externo": externo,
            "dirigido": f"{'Externo · Entidad' if externo else 'Interno · Dependencia'}: {institucion or str(campos.get('destinatario_nombre') or '')}",
        }
    return _nfc({
        "modo": modo,
        "std": std,
        "documento": {
            "id": str(doc.id),
            "tipo": cfg.get("nombre", doc.tipo),
            "numero": numero_mostrado(doc),
            "numero_simple": f"{doc.numero:04d}" if doc.numero else "",
            "asunto": asunto,
            "fecha": fecha,
            "folios": str(doc.folios or ""),
            "destinatario": str(campos.get("destinatario_nombre") or ""),
            "cargo_destinatario": str(campos.get("destinatario_cargo") or ""),
            "institucion_destino": institucion,
            "referencia": str(campos.get("referencia") or ""),
            "remitente": nombre_completo,
            "cargo_remitente": titular["cargo"],
            # El código que dio la entidad (se lee del cargo) y el del STD: la extensión los muestra arriba.
            "seguimiento": str(doc.expediente_entidad or ""),
            "std_numero": str(doc.std_numero or ""),
        },
        "titular": {**titular, "nombre_completo": nombre_completo},
        "destinos": destinos,
        "credenciales": creds,
        "firmado": {"id": firmado.id, "nombre": firmado.nombre_archivo} if firmado else None,
        # Lo que la extensión aprendió de formularios anteriores de esas mesas (etiqueta → valor).
        "aprendido": await _aprendido_de(sesion, [d["mesa_partes"] for d in destinos if d.get("mesa_partes")]),
    })


def _entorno_escritorio() -> dict:
    """La API puede correr sin el entorno gráfico (arranque automático): se completa con el de
    la sesión del usuario para que el explorador de archivos se abra en su pantalla."""
    env = dict(os.environ)
    run = f"/run/user/{os.getuid()}"
    env.setdefault("XDG_RUNTIME_DIR", run)
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={run}/bus")
    env.setdefault("DISPLAY", ":0")
    if "WAYLAND_DISPLAY" not in env and Path(run, "wayland-0").exists():
        env["WAYLAND_DISPLAY"] = "wayland-0"
    return env


@router.post("/documentos/{documento_id}/abrir-ubicacion")
async def abrir_ubicacion(
    documento_id: int, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)
) -> dict:
    """Abre el explorador de archivos con el firmado SELECCIONADO (o el PDF generado si aún no
    hay firmado), en la computadora donde corre el sistema."""
    _no_invitado(usuario)
    doc = await sesion.get(Documento, documento_id)
    if doc is None:
        raise HTTPException(404, "El documento no existe.")
    firmado = await _firmado(sesion, doc)
    ruta = ruta_en_disco(doc, firmado) if firmado else None
    if ruta is None or not ruta.exists():
        base = carpeta(doc)
        ruta = base / doc.pdf_archivo if base and doc.pdf_archivo else base
    if ruta is None or not ruta.exists():
        raise HTTPException(404, "El documento todavía no tiene archivo en disco.")
    env = _entorno_escritorio()
    # FileManager1.ShowItems abre la carpeta con el archivo seleccionado (Nautilus, Dolphin,
    # Nemo…); si no hay quien lo atienda, se abre la carpeta con gio/xdg-open.
    ordenes = []
    if shutil.which("gdbus") and ruta.is_file():
        ordenes.append(["gdbus", "call", "--session", "--dest", "org.freedesktop.FileManager1",
                        "--object-path", "/org/freedesktop/FileManager1",
                        "--method", "org.freedesktop.FileManager1.ShowItems", f"['{ruta.as_uri()}']", ""])
    carpeta_abrir = ruta.parent if ruta.is_file() else ruta
    for programa in ("gio", "xdg-open"):
        if shutil.which(programa):
            ordenes.append([programa, "open", str(carpeta_abrir)] if programa == "gio" else [programa, str(carpeta_abrir)])
    for orden in ordenes:
        try:
            r = subprocess.run(orden, env=env, capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0:
            return {"ok": True, "ruta": str(ruta)}
    raise HTTPException(500, "No se pudo abrir el explorador de archivos en la computadora del sistema.")


# --- la extensión del navegador ------------------------------------------------------------

EXTENSION = Path(__file__).resolve().parents[2] / "extension"


def _manifiesto_extension() -> dict:
    if not (EXTENSION / "manifest.json").exists():
        raise HTTPException(404, "La extensión no está disponible en esta instalación.")
    return json.loads((EXTENSION / "manifest.json").read_text(encoding="utf-8"))


@router.get("/extension")
async def version_extension(usuario: Usuario = Depends(usuario_actual)) -> dict:
    """La versión vigente de la extensión (2026-10-28, Edison: «siempre debería estar presente para descargar y
    actualizar en cualquier momento»): la web la compara con la instalada (`data-qillqa-extension`) y avisa si
    hay una nueva. Sale del manifiesto, así que un cambio de versión no pide subir nada a mano."""
    m = _manifiesto_extension()
    return {"nombre": m.get("name", ""), "version": m.get("version", "")}


@router.get("/extension.zip")
async def descargar_extension(
    peticion: Request, navegador: str = "chrome", usuario: Usuario = Depends(usuario_actual)
) -> Response:
    """La extensión «Qillqa · Mesa de partes» (carpeta extension/ del repo), para instalarla una vez
    por computadora (Directorio → Mesas de partes). `navegador=firefox` (también Zen, que es
    Firefox) la entrega como .xpi con el manifiesto que Firefox pide: el proceso de fondo como
    script (no admite service_worker) y un identificador propio."""
    _no_invitado(usuario)
    firefox = navegador.lower() in ("firefox", "zen")
    manifiesto = _manifiesto_extension()
    if firefox:
        manifiesto["background"] = {"scripts": ["fondo.js"]}
        manifiesto["browser_specific_settings"] = {"gecko": {
            # El id de Firefox es FIJO (2026-10-22): con otro, la extensión instalada no se actualiza y quedan dos.
            "id": "sgdp-mesa-de-partes@sgdp.local", "strict_min_version": "128.0",
            # Mozilla pide declararlo (web-ext lint, 2026-10): la extensión no recoge datos para nadie
            # más que el propio Qillqa de la entidad.
            "data_collection_permissions": {"required": ["none"]},
        }}
    nombre = "qillqa-mesa-de-partes.xpi" if firefox else "qillqa-mesa-de-partes.zip"
    destino = Path(tempfile.gettempdir()) / nombre
    # Chrome carga una CARPETA (se descomprime); Firefox instala el .xpi, con el manifiesto en la raíz.
    base = Path("") if firefox else Path("qillqa-mesa-de-partes")
    # Se arma aparte y se cambia de un golpe (2026-10-28): dos descargas a la vez ya no se pisan el archivo.
    with tempfile.NamedTemporaryFile(dir=destino.parent, prefix=f".{nombre}.", delete=False) as tmp:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(str(base / "manifest.json"), json.dumps(manifiesto, ensure_ascii=False, indent=2))
            for f in sorted(EXTENSION.rglob("*")):
                if f.is_file() and f.suffix != ".md" and f.name != "manifest.json":
                    z.write(f, str(base / f.relative_to(EXTENSION)))
    os.replace(tmp.name, destino)
    return enviar_archivo(destino, nombre, "application/x-xpinstall" if firefox else "application/zip", peticion)


# --- Lo aprendido de los formularios (2026-10-10) --------------------------------------------
# Edison: «captar información nueva para que el siguiente autocompletado sea más completo». Al
# enviar un formulario en una mesa, la extensión manda (etiqueta, valor) de los campos llenos
# que NO llenó Qillqa; se guardan por sitio en ajustes.mesa_aprendido y la próxima vez
# se ofrecen para los campos vacíos con la misma etiqueta.
from urllib.parse import urlparse as _urlparse

_CLAVE_APRENDIDO = "mesa_aprendido"


class Aprendido(BaseModel):
    host: str = Field(max_length=200)
    campos: list[dict] = Field(default_factory=list, max_length=80)


def _host(u: str) -> str:
    try:
        return (_urlparse(u if "://" in u else f"https://{u}").hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


async def _aprendido_de(sesion: AsyncSession, urls: list[str]) -> dict:
    fila = await sesion.get(AjusteQillqasqa, _CLAVE_APRENDIDO)
    todo = (fila.valor or {}) if fila else {}
    salida: dict = {}
    for u in urls:
        salida.update(todo.get(_host(u), {}))
    return salida


@router.post("/aprendido")
async def aprender(d: Aprendido, usuario: Usuario = Depends(usuario_actual), sesion: AsyncSession = Depends(obtener_sesion_qillqasqa)) -> dict:
    _no_invitado(usuario)
    host = _host(d.host)
    if not host:
        return {"guardados": 0}
    fila = await sesion.get(AjusteQillqasqa, _CLAVE_APRENDIDO)
    if fila is None:
        fila = AjusteQillqasqa(clave=_CLAVE_APRENDIDO, valor={})
        sesion.add(fila)
    todo = dict(fila.valor or {})
    del_sitio = dict(todo.get(host) or {})
    n = 0
    for c in d.campos:
        etiqueta = str(c.get("etiqueta") or "").strip()[:120]
        valor = str(c.get("valor") or "").strip()[:200]
        if not etiqueta or not valor or len(etiqueta) < 3:
            continue
        if del_sitio.get(etiqueta) != valor:
            del_sitio[etiqueta] = valor
            n += 1
    # Sin crecer sin fin: las últimas 60 etiquetas por sitio.
    if len(del_sitio) > 60:
        del_sitio = dict(list(del_sitio.items())[-60:])
    todo[host] = del_sitio
    fila.valor = todo
    await sesion.commit()
    return {"guardados": n}
