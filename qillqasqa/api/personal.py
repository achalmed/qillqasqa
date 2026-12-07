"""La API del ESPACIO PERSONAL (2026-11-18; servicios/personal.py): lo que no es un documento.

Los documentos personales se redactan, numeran y compilan con las rutas de siempre (`/api/documentos…`): dentro del
espacio personal el filtro en la raíz deja ver solo lo personal. Aquí va lo demás, todo solo para su dueño:

    GET  /api/personal/visible             ¿esta cuenta ve el espacio personal? (para el menú; nunca dice de quién es)
    GET  /api/personal/estado              el archivo personal, el perfil y lo que falta llenar
    GET  /api/personal/perfil              los datos con que se firma (nombre, DNI, domicilio, lugar, contacto)
    PUT  /api/personal/perfil              guardarlos (escribe el perfil en el archivo personal, nunca en la base)
    GET  /api/personal/archivo             «Mi archivo»: las categorías, o lo que hay en una carpeta (`ruta`)
    GET  /api/personal/archivo/buscar      archivos y carpetas por su NOMBRE (el contenido no se lee)
    GET  /api/personal/archivo/abrir       un archivo del archivo personal
    POST /api/personal/archivo/subir       guardar un archivo en una carpeta (Drive, 2026-11-28)
    POST /api/personal/archivo/carpeta     una carpeta nueva
    PUT  /api/personal/archivo/renombrar   cambiarle el nombre a un archivo o una carpeta
    DEL  /api/personal/archivo             apartarlo a la papelera de su archivo (nada se borra de verdad)
    GET  /api/personal/archivo/papelera    lo apartado, y POST …/papelera/restaurar lo devuelve a su sitio
    GET  /api/personal/anexos              los anexos de siempre (la copia del DNI…), con el nombre con que se citan
    PUT  /api/personal/anexos              guardarlos (en el archivo personal, junto al perfil)

Para cualquier otra cuenta todo responde 404: «no existe», nunca «no puede». En la web esto es el módulo DRIVE
(frontend/src/paginas/Drive.tsx), que solo tiene su dueño; el prefijo sigue diciendo «personal» porque es el mismo
archivo personal de siempre.
"""
from __future__ import annotations

import mimetypes
import shutil
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from tiqsi.puertos import Usuario, usuario_actual
from tiqsi.web import enviar_archivo

from qillqasqa.latex.serializador import escapar
from qillqasqa.servicios import personal

router = APIRouter(prefix="/api/personal", tags=["personal"])

# Lo que lleva el perfil, en el orden del formulario. `cargo` es la línea bajo la firma («DNI N.° …» si se deja vacía).
CAMPOS_PERFIL = (
    ("autor", "Nombres y apellidos"),
    ("dni", "DNI"),
    ("direccion", "Domicilio"),
    ("lugar", "Lugar desde donde escribe (Ayacucho, Huamanga…)"),
    ("celular", "Celular"),
    ("correo", "Correo electrónico"),
    ("cargo", "Línea bajo la firma (vacía: «DNI N.° …»)"),
)
OBLIGATORIOS = ("autor", "dni", "direccion", "lugar")


def _no_existe() -> HTTPException:
    return HTTPException(404, "No encontrado.")


def _dentro(usuario: Usuario = Depends(usuario_actual)) -> Usuario:
    """Solo su dueño; para cualquier otra cuenta, 404 («no existe», nunca «no puede»).

    Hasta el 2026-11-28 pedía además estar DENTRO del espacio personal (la cabecera de la ruta /personal). Desde que
    esto es el módulo Drive, se abre desde cualquier emisor —también desde el despacho—, así que la única llave es la
    cuenta. Los DOCUMENTOS personales no cambian: los sigue apartando el filtro en la raíz, que solo se enciende con
    el emisor personal (servicios/personal.py)."""
    if not personal.es_dueno(usuario):
        raise _no_existe()
    return usuario


@router.get("/visible")
async def visible(usuario: Usuario = Depends(usuario_actual)) -> dict:
    return {"visible": personal.es_dueno(usuario) and personal.raiz_personal() is not None}


@router.get("/estado")
async def estado(_: Usuario = Depends(_dentro)) -> dict:
    datos = personal.datos_perfil()
    return {
        "archivo": personal.raiz_personal() is not None,
        "perfil": bool(datos),
        "faltan": [etiqueta for clave, etiqueta in CAMPOS_PERFIL if clave in OBLIGATORIOS and not datos.get(clave)],
        "tipos": list(personal.TIPOS),
        "carpeta": personal.CATEGORIA,
    }


@router.get("/perfil")
async def leer_perfil(_: Usuario = Depends(_dentro)) -> dict:
    datos = personal.datos_perfil()
    return {"campos": [{"clave": c, "etiqueta": e, "valor": datos.get(c, ""), "obligatorio": c in OBLIGATORIOS}
                       for c, e in CAMPOS_PERFIL]}


class Perfil(BaseModel):
    valores: dict[str, str] = Field(default_factory=dict)


@router.put("/perfil")
async def guardar_perfil(datos: Perfil, _: Usuario = Depends(_dentro)) -> dict:
    """Escribe el perfil personal (un `perfil-despacho.tex` en el archivo personal; el nombre es el que pide el marco).
    La copia anterior queda al lado, con su fecha: nada se pisa sin respaldo."""
    ruta = personal.ruta_perfil()
    if ruta is None:
        raise HTTPException(409, "El archivo personal no está configurado.")
    valores = {c: " ".join(str(datos.valores.get(c, "")).split())[:300] for c, _e in CAMPOS_PERFIL}
    if not valores["cargo"] and valores["dni"]:
        valores["cargo"] = f"DNI N.° {valores['dni']}"
    lineas = [
        "%% Perfil del ESPACIO PERSONAL de Qillqa (qillqasqa/servicios/personal.py): los datos con que se firman las",
        "%% solicitudes y cartas personales. Se edita desde Qillqa (Personal → Mis datos); no sale del archivo personal.",
        *(f"\\setmeta{{{c}}}{{{escapar(v)}}}" for c, v in valores.items()),
        # El papel personal no lleva nada de la entidad: sin retratos, consigna ni sello propios.
        "\\setmeta{autorbanda}{}",
        "\\setmeta{siglas}{}",
        "\\setmeta{consigna}{}",
        "\\setmeta{lema}{}",
        "\\setmeta{distrito}{}",
        "\\setmeta{telefono}{}",
    ]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.exists():
        shutil.copy2(ruta, ruta.with_name(f"{ruta.stem}.{datetime.now():%Y%m%d-%H%M%S}.anterior.tex"))
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return {"ok": True}


@router.get("/archivo")
async def archivo(ruta: str = Query("", max_length=1000), _: Usuario = Depends(_dentro)) -> dict:
    if not ruta:
        return {"ruta": "", "categorias": personal.resumen(), "entradas": []}
    try:
        return personal.listar(ruta)
    except personal.FueraDelArchivo:
        raise _no_existe() from None


@router.get("/archivo/buscar")
async def buscar(q: str = Query("", max_length=120), _: Usuario = Depends(_dentro)) -> list[dict]:
    return personal.buscar(q) if len(q.strip()) >= 2 else []


@router.get("/archivo/abrir")
async def abrir(peticion: Request, ruta: str = Query(..., max_length=1000), _: Usuario = Depends(_dentro)) -> Response:
    try:
        archivo = personal.resolver(ruta)
    except personal.FueraDelArchivo:
        raise _no_existe() from None
    if not archivo.is_file():
        raise _no_existe()
    tipo = mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
    respuesta = enviar_archivo(archivo, archivo.name, media_type=tipo, peticion=peticion)
    # Nada de lo personal se guarda en un caché intermedio ni en el del navegador.
    respuesta.headers["Cache-Control"] = "no-store, private"
    return respuesta


class Anexo(BaseModel):
    etiqueta: str = Field(default="", max_length=160)
    ruta: str = Field(..., max_length=1000)


class Anexos(BaseModel):
    anexos: list[Anexo] = Field(default_factory=list, max_length=30)


@router.get("/anexos")
async def anexos(dentro: bool = Query(default=False), _: Usuario = Depends(_dentro)) -> dict:
    """Con `dentro=1` solo responde desde el emisor personal: así el editor de un documento del DESPACHO no ofrece
    adjuntar la copia del DNI de nadie (2026-11-28). El Drive los pide sin la bandera, para poder ordenarlos siempre."""
    return {"anexos": [] if dentro and not personal.en_espacio() else personal.leer_anexos()}


@router.put("/anexos")
async def guardar_anexos(datos: Anexos, _: Usuario = Depends(_dentro)) -> dict:
    try:
        return {"anexos": personal.guardar_anexos([a.model_dump() for a in datos.anexos])}
    except personal.FueraDelArchivo:
        raise HTTPException(422, "Uno de los anexos no es un archivo de su archivo personal.") from None


# --- Drive: escribir en el archivo personal (2026-11-28; servicios/personal.py) --------------------------------------


class NombreEn(BaseModel):
    ruta: str = Field(default="", max_length=1000)
    nombre: str = Field(..., max_length=200)


def _mal(e: personal.FueraDelArchivo) -> HTTPException:
    return HTTPException(422, "Ese nombre no se puede usar." if "nombre" in str(e) else "No se pudo: esa ruta ya no está en su archivo.")


@router.post("/archivo/subir")
async def subir(ruta: str = Form(default="", max_length=1000), archivo: UploadFile = File(...),
                _: Usuario = Depends(_dentro)) -> dict:
    """Guarda un archivo en esa carpeta. Nunca pisa lo que hay: un nombre repetido sale con « (2)»."""
    datos = await archivo.read()
    if len(datos) > personal.MAX_BYTES:
        raise HTTPException(413, f"El archivo pasa de {personal.MAX_BYTES // (1024 * 1024)} MB.")
    try:
        return personal.subir(ruta, archivo.filename or "archivo", datos)
    except personal.FueraDelArchivo as e:
        raise _mal(e) from None


@router.post("/archivo/carpeta")
async def carpeta(datos: NombreEn, _: Usuario = Depends(_dentro)) -> dict:
    try:
        return personal.crear_carpeta(datos.ruta, datos.nombre)
    except personal.FueraDelArchivo as e:
        raise _mal(e) from None


@router.put("/archivo/renombrar")
async def renombrar(datos: NombreEn, _: Usuario = Depends(_dentro)) -> dict:
    try:
        return personal.renombrar(datos.ruta, datos.nombre)
    except personal.FueraDelArchivo as e:
        raise _mal(e) from None


@router.delete("/archivo")
async def apartar(ruta: str = Query(..., max_length=1000), _: Usuario = Depends(_dentro)) -> dict:
    """A la papelera de su archivo personal, de donde se restaura. Nada se borra de verdad."""
    try:
        return {"llave": personal.a_papelera(ruta)}
    except personal.FueraDelArchivo as e:
        raise _mal(e) from None


@router.get("/archivo/papelera")
async def ver_papelera(_: Usuario = Depends(_dentro)) -> dict:
    return {"entradas": personal.papelera()}


@router.post("/archivo/papelera/restaurar")
async def restaurar(datos: NombreEn, _: Usuario = Depends(_dentro)) -> dict:
    """`nombre` es la llave que dio la papelera; vuelve a la carpeta de donde salió."""
    try:
        return personal.restaurar(datos.nombre)
    except personal.FueraDelArchivo as e:
        raise _mal(e) from None
