"""EMISORES: quién emite un documento con las plantillas de la entidad (2026-10-29).

Pedido de Edison: «a partir de las plantillas de la entidad, un oficio simple y múltiple para la bancada; solo cambia el
nombre», y «crear para más organizaciones desde Administración: el nombre, el logo y algunos ajustes, para todo tipo
de documentos». La bancada se hizo con dos tipos aparte (`oficio_bancada`) y por eso no recibía las mejoras
de la entidad: el formato predeterminado se guarda por tipo (`fmt_defecto_<tipo>`) y varias reglas preguntan por
`oficio`. Aquí el emisor es un ATRIBUTO del documento: un oficio de la bancada sigue siendo un `oficio` y hereda su
formato, sus reglas y su plantilla; solo cambian el membrete, la numeración y lo que el emisor declare.

Herencia, en tres niveles: el perfil LaTeX de la entidad (MDD_PERFIL) → la fila PRINCIPAL (el despacho; vacía, el PDF
sale idéntico al de siempre) → cada emisor. Lo que un emisor no llena, lo toma del principal; `linea` no se hereda (una
organización sin segunda línea lleva una caja de una línea).

Claves de `datos` (todas opcionales):
    linea                      segunda línea de la caja del membrete
    siglas, numero_prefijo,    cómo se imprime el número («N°0001-2026-2027-SIGLAS»); vacías: las de la entidad
    numero_digitos, sep_siglas
    membrete                   'congreso' | 'despacho' (el papel membretado del marco)
    logo, escudo, sello, marca archivos subidos (nombre dentro de su carpeta, `carpeta_archivos`)
    sin_escudo, sin_sello,     apagan esa pieza
    sin_marca
    firmante, cargo_firmante   quién firma; vacío: el titular del perfil
    lema                       el lema del año
    pie                        '' (el de la entidad) | 'propio' (direccion, correo, celular, telefono) | 'folio'
    direccion, correo, celular, telefono

Numeración (regla aprobada por Edison el 2026-10-29): cada emisor numera aparte en cada tipo, con la serie
`<código><serie del tipo>` (JPOF, JPOM) y su contador desde 1; el despacho conserva OF, OM… Las siglas del número son
las de la entidad salvo que el emisor declare otras.
"""

from __future__ import annotations

import contextvars
import re
import shutil
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.config import raiz_documentos
from qillqasqa.latex.serializador import escapar
from qillqasqa.modelos import Emisor

# Lo que hereda un emisor del principal cuando no lo llena (`linea` no: ver arriba).
HEREDABLES = ("siglas", "numero_prefijo", "numero_digitos", "sep_siglas", "membrete", "logo", "escudo", "sello",
              "marca", "sin_escudo", "sin_sello", "sin_marca", "firmante", "cargo_firmante", "lema", "pie",
              "direccion", "correo", "celular", "telefono")
CLAVES = ("linea", *HEREDABLES)
# Las piezas gráficas que se suben, con el nombre que llevan en la carpeta del documento.
ARCHIVOS = {"logo": "emisor-logo.png", "escudo": "emisor-escudo.png", "sello": "emisor-sello.png",
            "marca": "emisor-marca.png"}
MEMBRETES = ("congreso", "despacho")
PIES = ("", "propio", "folio")
_IDENTIDAD_NUMERO = ("siglas", "numero_prefijo", "numero_digitos", "sep_siglas")
_CODIGO = re.compile(r"^[A-Z]{2,4}$")

# Caché del proceso (la API corre en uno solo): `numero_mostrado` y el nombre de los archivos son síncronos y se
# llaman en cada listado. Se recarga al arrancar y tras cada cambio en Administración.
_EMISORES: dict[int, dict] = {}
_PRINCIPAL: dict = {}


def _vista(e: Emisor) -> dict:
    return {"id": e.id, "codigo": e.codigo or "", "nombre": e.nombre or "", "principal": bool(e.principal),
            "activo": bool(e.activo), "datos": {k: v for k, v in (e.datos or {}).items() if k in CLAVES}}


async def recargar(sesion: AsyncSession, crear_principal: bool = False) -> None:
    """Llena la caché desde la base; con `crear_principal`, crea la fila de la entidad si falta (vacía)."""
    filas = (await sesion.execute(select(Emisor).order_by(Emisor.id))).scalars().all()
    if crear_principal and not any(e.principal for e in filas):
        principal = Emisor(codigo="", nombre="", principal=True, activo=True, datos={})
        sesion.add(principal)
        await sesion.commit()
        filas = (await sesion.execute(select(Emisor).order_by(Emisor.id))).scalars().all()
    _EMISORES.clear()
    _PRINCIPAL.clear()
    for e in filas:
        v = _vista(e)
        if e.principal:
            _PRINCIPAL.update(v)
        else:
            _EMISORES[e.id] = v


# --- EL EMISOR ACTIVO: desde quién se está trabajando (2026-11-28) -------------------------------------------------
# Edison pidió cambiar de emisor desde el menú de la cuenta, «como la de Google que permite cambiar de cuenta». El
# emisor dejó de ser solo un campo del documento y es también el CONTEXTO de la sesión: la web lo manda en cada
# petición (`X-Qillqa-Emisor`) y el anfitrión lo enciende aquí (documentos_contrato.contexto_emisor).
#
#   sin cabecera, o «despacho»   la casa: se ve todo, como siempre (ningún filtro)
#   <id de un emisor>            la bancada u otra organización: la bandeja muestra lo suyo y lo nuevo nace con él
#   «personal»                   el espacio personal, que no es una fila sino otra cosa (servicios/personal.py)
#
# Un emisor que no existe o está apagado no enciende nada: se trabaja desde el despacho, sin avisar (la web ya se
# encarga de no ofrecerlo).

ACTIVO: contextvars.ContextVar[int | None] = contextvars.ContextVar("qillqa_emisor_activo", default=None)


def activo() -> int | None:
    """El emisor desde el que se trabaja en esta petición; None = el despacho (todo)."""
    return ACTIVO.get()


def entrar(emisor_id: int | None) -> bool:
    """Enciende el contexto si ese emisor existe y está activo. Devuelve si quedó encendido."""
    if emisor_id and (de_id(emisor_id) or {}).get("activo"):
        ACTIVO.set(emisor_id)
        return True
    return False


def por_omision(tipo_cfg: dict) -> int | None:
    """El emisor con que nace un documento nuevo cuando el formulario no dice otro: el activo, si el tipo lo admite."""
    actual = ACTIVO.get()
    return actual if actual and admite_emisor(tipo_cfg) else None


def lista() -> list[dict]:
    """El principal primero y luego los demás, como los guarda la caché."""
    return ([dict(_PRINCIPAL)] if _PRINCIPAL else []) + [dict(v) for v in _EMISORES.values()]


def de_id(emisor_id: int | None) -> dict | None:
    """El emisor (no principal) por su id; None = el despacho."""
    return _EMISORES.get(emisor_id) if emisor_id else None


def efectivo(emisor_id: int | None) -> dict:
    """Los `datos` con que se compone un documento de ese emisor: los suyos sobre los del principal. Puro sobre la
    caché."""
    base = dict(_PRINCIPAL.get("datos") or {})
    propio = de_id(emisor_id)
    if propio is None:
        return base
    datos = {k: v for k, v in base.items() if k in HEREDABLES}
    datos.update({k: v for k, v in (propio.get("datos") or {}).items() if v not in (None, "")})
    return datos


def admite_emisor(tipo_cfg: dict) -> bool:
    """¿Puede emitirlo otro? Todo tipo que Qillqa compila, salvo la moción (la presenta el parlamentario) y los que
    traen identidad propia (los de la bancada, `siglas` en tipos.py)."""
    return not (tipo_cfg.get("externo") or tipo_cfg.get("siglas") or tipo_cfg.get("solo_personal")
                or tipo_cfg.get("codigo") == "mocion")


def serie_de(serie_tipo: str, emisor_id: int | None) -> str:
    """«OF» para el despacho; «JPOF» para el emisor de código JP."""
    propio = de_id(emisor_id)
    return f"{propio['codigo']}{serie_tipo}" if propio else serie_tipo


def identidad_numero(emisor_id: int | None) -> dict:
    """Las claves que cambian cómo se imprime el número (siglas, prefijo, dígitos, separador); solo las llenas."""
    datos = efectivo(emisor_id)
    salida = {k: datos[k] for k in _IDENTIDAD_NUMERO if datos.get(k) not in (None, "")}
    if "numero_digitos" in salida:
        try:
            salida["numero_digitos"] = max(1, min(6, int(salida["numero_digitos"])))
        except (TypeError, ValueError):
            salida.pop("numero_digitos")
    return salida


def cfg_documento(tipo_cfg: dict, emisor_id: int | None, serie: str | None = None) -> dict:
    """La configuración del tipo con la identidad del emisor encima: lo que consumen `numero_completo`,
    `generar_metadata` y el nombre de los archivos. Un tipo con identidad propia (los de la bancada) la conserva
    con el despacho."""
    cfg = dict(tipo_cfg)
    identidad = identidad_numero(emisor_id)
    if emisor_id or not tipo_cfg.get("siglas"):
        cfg.update(identidad)
    cfg["serie"] = serie or serie_de(tipo_cfg.get("serie") or "", emisor_id)
    cfg["emisor_id"] = emisor_id if de_id(emisor_id) else None
    return cfg


def carpeta_archivos(emisor_id: int | None) -> Path:
    """Donde viven los archivos subidos de un emisor: fuera del repo, junto al archivo documental (como la fototeca).
    El principal usa `despacho`."""
    return raiz_documentos().parent / "emisores" / (str(emisor_id) if de_id(emisor_id) else "despacho")


def carpeta_documentos(emisor_id: int | None) -> str | None:
    """Subcarpeta de `documentos/` para los documentos de un emisor (`emisores/<código>`); None = la del tipo."""
    propio = de_id(emisor_id)
    return f"emisores/{propio['codigo'].lower()}" if propio else None


def _origen_archivo(emisor_id: int | None, nombre: str) -> Path | None:
    """El archivo subido: primero en la carpeta del emisor; si lo heredó, en la del principal."""
    for eid in ((emisor_id, None) if de_id(emisor_id) else (None,)):
        ruta = carpeta_archivos(eid) / nombre
        if nombre and ruta.is_file():
            return ruta
    return None


def _linea(texto: str) -> str:
    """Un nombre en una o más líneas: cada salto de línea escrito en Administración es un corte en la caja."""
    return r"\\".join(escapar(p.strip()) for p in str(texto).splitlines() if p.strip())


def metadata(emisor_id: int | None, perfil: dict | None = None) -> list[str]:
    """Las líneas de metadata.tex que pone el emisor, o [] si no hay nada que cambiar (el despacho tal cual). `perfil`
    = los \\setmeta del perfil LaTeX (para completar la caja del principal si solo se llenó una de sus líneas)."""
    datos = efectivo(emisor_id)
    propio = de_id(emisor_id)
    lineas: list[str] = []
    nombre = (propio or _PRINCIPAL).get("nombre") or ""
    if propio:
        lineas.append(f"\\setmeta{{emisor}}{{{_linea(nombre)}}}")
        if (propio.get("datos") or {}).get("linea"):
            lineas.append(f"\\setmeta{{emisorlinea}}{{{_linea(propio['datos']['linea'])}}}")
    elif nombre or datos.get("linea"):
        pf = perfil or {}
        lineas.append(f"\\setmeta{{emisor}}{{{_linea(nombre or pf.get('autor', ''))}}}")
        linea = datos.get("linea") or pf.get("cargo", "")
        if linea:
            lineas.append(f"\\setmeta{{emisorlinea}}{{{_linea(linea)}}}")
    if datos.get("membrete") in MEMBRETES:
        lineas.append(f"\\usarmembrete{{{datos['membrete']}}}")
    if datos.get("lema"):
        lineas.append(f"\\setmeta{{lema}}{{{escapar(datos['lema'])}}}")
    for clave, meta in (("firmante", "firmante"), ("cargo_firmante", "cargofirmante")):
        if datos.get(clave):
            lineas.append(f"\\setmeta{{{meta}}}{{{_linea(datos[clave])}}}")
    if datos.get("sin_escudo"):
        lineas.append("\\setmeta{sinescudo}{si}")
    elif _origen_archivo(emisor_id, datos.get("escudo") or ""):
        lineas.append(f"\\setmeta{{escudoemisor}}{{{ARCHIVOS['escudo']}}}")
    if _origen_archivo(emisor_id, datos.get("logo") or ""):
        lineas.append(f"\\setmeta{{logoemisor}}{{{ARCHIVOS['logo']}}}")
    if datos.get("sin_sello"):
        lineas.append("\\setmeta{sello}{no}")
    elif _origen_archivo(emisor_id, datos.get("sello") or ""):
        lineas.append(f"\\setselloimagen{{{ARCHIVOS['sello']}}}")
    if datos.get("sin_marca"):
        lineas.append("\\sinmarcaagua")
    elif _origen_archivo(emisor_id, datos.get("marca") or ""):
        lineas.append(f"\\setmarcaagua{{{ARCHIVOS['marca']}}}")
    if datos.get("pie") == "propio":
        # Los cuatro se escriben aunque estén vacíos: un dato vacío borra el de la entidad en el pie.
        for clave in ("direccion", "correo", "celular", "telefono"):
            lineas.append(f"\\setmeta{{{clave}}}{{{escapar(datos.get(clave) or '')}}}")
    elif datos.get("pie") == "folio":
        lineas.append("\\solofoliopie")
    if lineas:
        lineas.insert(0, "%% Emisor (Administración → Emisores; servicios/emisores.py)")
    return lineas


def copiar_archivos(emisor_id: int | None, carpeta: Path) -> None:
    """Deja en la carpeta del documento las piezas gráficas que su metadata nombra: así la carpeta compila sola,
    también a mano con build.sh. Las que ya no aplican se quitan."""
    datos = efectivo(emisor_id)
    for clave, destino in ARCHIVOS.items():
        origen = _origen_archivo(emisor_id, datos.get(clave) or "")
        objetivo = carpeta / destino
        if origen is not None:
            shutil.copyfile(origen, objetivo)
        elif objetivo.exists():
            objetivo.unlink()


def validar(codigo: str, nombre: str, datos: dict, principal: bool) -> dict:
    """Limpia lo que llega de Administración; lanza ValueError con el motivo para la persona."""
    if not principal:
        if not _CODIGO.match(codigo or ""):
            raise ValueError("El código del emisor son de 2 a 4 letras mayúsculas, sin tildes (p. ej. JP).")
        if not (nombre or "").strip():
            raise ValueError("Escriba el nombre del emisor tal como va en el membrete.")
    limpio: dict = {}
    for clave in CLAVES:
        valor = datos.get(clave)
        if isinstance(valor, bool):
            if valor:
                limpio[clave] = True
            continue
        texto = str(valor if valor is not None else "").strip()
        if texto:
            # El prefijo conserva su espacio final: «N.° 001», no «N.°001».
            limpio[clave] = str(valor).lstrip() if clave == "numero_prefijo" else texto
    if limpio.get("membrete") and limpio["membrete"] not in MEMBRETES:
        raise ValueError("El membrete es «congreso» o «despacho».")
    if limpio.get("pie", "") not in PIES:
        raise ValueError("El pie es el de la entidad, uno propio o solo el folio.")
    if limpio.get("numero_digitos"):
        try:
            n = int(limpio["numero_digitos"])
        except ValueError:
            raise ValueError("Los dígitos del número son un número de 1 a 6.") from None
        if not 1 <= n <= 6:
            raise ValueError("Los dígitos del número son un número de 1 a 6.")
        limpio["numero_digitos"] = n
    if limpio.get("sep_siglas", "-") not in ("-", "/"):
        raise ValueError("Entre el periodo y las siglas va «-» o «/».")
    return limpio


def cambia_numero(antes: dict, despues: dict) -> bool:
    """¿El cambio altera cómo se imprime el número? (entonces se congela antes el de los documentos ya numerados)."""
    return any((antes or {}).get(k) != (despues or {}).get(k) for k in _IDENTIDAD_NUMERO)
