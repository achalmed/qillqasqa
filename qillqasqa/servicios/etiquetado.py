"""ETIQUETAS de los documentos (2026-10-29). Edison: «agregar etiquetas a los oficios, como las de la matriz de
Eisenhower, por actividad u otras, con colores diferenciados, que se vean en el modo Word y se filtren combinando,
p. ej. Semana de representación y Urgente; y para los sindicatos, si es de obreros, de CAS, de administrativos u otro».

El catálogo (`qillqasqa_etiquetas`) nace con lo que pidió, por grupos; cualquiera del equipo agrega etiquetas nuevas.
La matriz de Eisenhower son dos etiquetas que se combinan: Urgente e Importante (las dos = hacer ya; solo Importante =
planificar; solo Urgente = delegar; ninguna = después). El documento guarda los ids en `documentos.etiquetas`.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import EtiquetaDocumento

# (grupo, nombre, color): lo que pidió Edison el 2026-10-29. Los colores, distinguibles entre sí y legibles con letra
# blanca; el orden es el de los grupos en los menús.
POR_OMISION: tuple[tuple[str, str, str], ...] = (
    ("Prioridad", "Urgente", "#C5221F"),
    ("Prioridad", "Importante", "#E37400"),
    ("Actividad", "Semana de representación", "#1967D2"),
    ("Tipo de sindicato", "Obreros", "#188038"),
    ("Tipo de sindicato", "CAS", "#8430CE"),
    ("Tipo de sindicato", "Administrativos", "#00796B"),
    ("Tipo de sindicato", "Otro sindicato", "#5F6368"),
)

_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def color_valido(color: str) -> str:
    """El color tal cual si es #RRGGBB; si no, el gris de siempre."""
    return color if _COLOR.match(color or "") else "#5F6368"


def limpiar(pedidas: list, catalogo: dict[int, EtiquetaDocumento]) -> list[int]:
    """Los ids pedidos que existen y están activos, sin repetir, en el orden del catálogo. Pura."""
    vistos = {int(x) for x in pedidas if isinstance(x, int) or (isinstance(x, str) and x.isdigit())}
    validos = [catalogo[i] for i in vistos if i in catalogo and catalogo[i].activa]
    return [e.id for e in sorted(validos, key=lambda e: (e.orden, e.id))]


async def catalogo(sesion: AsyncSession, solo_activas: bool = True) -> list[EtiquetaDocumento]:
    consulta = select(EtiquetaDocumento).order_by(EtiquetaDocumento.orden, EtiquetaDocumento.id)
    if solo_activas:
        consulta = consulta.where(EtiquetaDocumento.activa.is_(True))
    return list((await sesion.execute(consulta)).scalars())


async def sembrar(sesion: AsyncSession) -> None:
    """El catálogo inicial, una vez: si ya hay etiquetas (aunque las hayan cambiado), no se toca."""
    if (await sesion.execute(select(EtiquetaDocumento.id).limit(1))).first():
        return
    for i, (grupo, nombre, color) in enumerate(POR_OMISION):
        sesion.add(EtiquetaDocumento(grupo=grupo, nombre=nombre, color=color, orden=(i + 1) * 10))
    await sesion.commit()


def ficha(e: EtiquetaDocumento) -> dict:
    return {"id": e.id, "nombre": e.nombre, "grupo": e.grupo, "color": e.color, "orden": e.orden, "activa": e.activa}


# --- Etiquetas AUTOMÁTICAS (2026-10-29) ------------------------------------------------------------------------------
# Edison: «esa etiqueta de municipalidades y entidades deben ser automáticas: no el nombre sino tal vez “Municipalidad”;
# las siglas de las entidades como etiquetas, y así busca más datos que podemos usar como etiquetas automáticas».
# Se calculan al vuelo con los datos del documento y la ficha del Directorio (no se guardan): cambian solas si cambia
# el destinatario o el asunto. Cada documento puede apagar las suyas (`documentos.etiquetas_apagadas`, por clave);
# nunca tocan las puestas a mano. Clave = «auto:<grupo>:<valor>».

GRUPOS_AUTO = {"destinatario": ("Destinatario", "#3949AB"), "siglas": ("Siglas", "#546E7A"),
               "provincia": ("Provincia", "#8D6E63"), "actividad": ("Actividad", "#1967D2")}

# El tipo del Directorio → cómo se lee en la etiqueta. Con nivel de gobierno, los organismos se dicen nacionales.
_TIPO = {"municipalidad": "Municipalidad", "region": "Gobierno Regional", "universidad": "Universidad",
         "ministerio": "Ministerio", "empresa": "Empresa", "poder": "Poder del Estado", "autonomo": "Organismo autónomo",
         "regulador": "Organismo regulador", "organismo": "Organismo público", "oficina": "Oficina"}
# Sin ficha (el destinatario no está en el Directorio), por el nombre; el sindicato primero: «Sindicato de Obreros de
# la Municipalidad…» es un sindicato, no una municipalidad.
_POR_NOMBRE = (
    (re.compile(r"\b(sindicato|federaci[oó]n|confederaci[oó]n)\b", re.I), "Sindicato"),
    (re.compile(r"\bmunicipalidad\b", re.I), "Municipalidad"),
    (re.compile(r"\bgobierno regional\b", re.I), "Gobierno Regional"),
    (re.compile(r"\bdirecci[oó]n regional\b", re.I), "Dirección regional"),
    (re.compile(r"\buniversidad\b", re.I), "Universidad"),
    (re.compile(r"\bministerio\b", re.I), "Ministerio"),
    (re.compile(r"\b(congreso|c[aá]mara de diputados|senado)\b", re.I), "Congreso"),
    (re.compile(r"\b(colegio|instituci[oó]n educativa|i\.\s?e\.)\b", re.I), "Institución educativa"),
    (re.compile(r"\b(hospital|centro de salud|red de salud)\b", re.I), "Salud"),
)
_SR = re.compile(r"semana\s+de\s+representaci", re.I)
# Sin ficha del Directorio, las siglas que trae el texto al final, entre paréntesis («… San Juan Bautista (SOMUN)»).
_SIGLAS_TEXTO = re.compile(r"\(\s*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ0-9\-]{1,11})\s*\)\s*$")


# Las dependencias internas (gerencias, órganos, unidades, oficinas) se dicen por su nivel de gobierno: una «Gerencia
# Regional de Desarrollo Social» es el Gobierno Regional para quien lee la bandeja.
_POR_NIVEL = {"regional": "Gobierno Regional", "local": "Municipalidad", "nacional": "Entidad nacional"}
_DEPENDENCIAS = ("dependencia", "organo", "unidad", "oficina", "gerencia", "subgerencia", "programa", "proyecto")


def tipo_destinatario(texto: str, ficha) -> str:
    """Cómo se etiqueta el destinatario: por la ficha del Directorio o, sin ella, por el nombre. Pura."""
    nombre = f"{getattr(ficha, 'nombre', '') or ''} {texto or ''}"
    if _POR_NOMBRE[0][0].search(nombre):
        return "Sindicato"
    if ficha is not None:
        tipo = (getattr(ficha, "tipo", "") or "").lower()
        nivel = (getattr(ficha, "nivel_gobierno", "") or "").lower()
        if "sindicato" in tipo:
            return "Sindicato"
        if tipo.startswith("municipalidad"):
            return "Municipalidad"
        if tipo in ("region", "gobierno_regional"):
            return "Gobierno Regional"
        if tipo == "direccion":
            return "Dirección regional" if nivel == "regional" else "Dirección"
        if tipo in ("organismo", "regulador", "autonomo") and nivel == "nacional":
            return "Organismo nacional"
        if tipo in _TIPO and tipo != "oficina":
            return _TIPO[tipo]
        if tipo.startswith(_DEPENDENCIAS) and nivel in _POR_NIVEL:
            return _POR_NIVEL[nivel]
    for patron, etiqueta in _POR_NOMBRE[1:]:
        if patron.search(texto or ""):
            return etiqueta
    return ""


def _auto(grupo: str, valor: str) -> dict:
    nombre_grupo, color = GRUPOS_AUTO[grupo]
    return {"clave": f"auto:{grupo}:{valor}", "nombre": valor, "grupo": nombre_grupo, "color": color, "auto": True}


def automaticas(destinos: list[tuple[str, object]], campos: dict | None, manuales: list[str]) -> list[dict]:
    """Las etiquetas automáticas de un documento. `destinos`: (texto de la institución destino, su ficha del Directorio
    o None) por destinatario; `manuales`: los nombres de las etiquetas que ya tiene puestas a mano. Pura."""
    campos = campos or {}
    salida: list[dict] = []
    vistos: set[str] = set()

    def poner(e: dict) -> None:
        if e["clave"] not in vistos and e["nombre"].lower() not in {m.lower() for m in manuales}:
            vistos.add(e["clave"])
            salida.append(e)

    for texto, ficha in destinos[:6]:
        tipo = tipo_destinatario(texto, ficha)
        if tipo:
            poner(_auto("destinatario", tipo))
    for texto, ficha in destinos[:6]:
        siglas = (getattr(ficha, "siglas", "") or "").strip() if ficha is not None else ""
        if not siglas and (m := _SIGLAS_TEXTO.search(texto or "")):
            siglas = m.group(1)
        if siglas:
            poner(_auto("siglas", siglas))
    provincias = {(getattr(f, "provincia", "") or "").strip() for _, f in destinos if f is not None} - {""}
    for p in sorted(provincias)[:3]:
        poner(_auto("provincia", p))
    texto_doc = " ".join(str(campos.get(k) or "") for k in ("asunto", "referencia", "sumilla", "sumilla_solicito"))
    if _SR.search(texto_doc):
        poner(_auto("actividad", "Semana de representación"))
    return salida


def visibles(auto: list[dict], apagadas: list | None) -> list[dict]:
    """Sin las que el documento apagó."""
    fuera = set(apagadas or [])
    return [e for e in auto if e["clave"] not in fuera]
