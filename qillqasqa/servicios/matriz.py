"""MATRIZ DE SEGUIMIENTO (2026-10-30). Edison: «en la parte inferior de mi área de trabajo, una matriz con el número de
documento, el tipo, la sigla de la organización, el tipo de organización, el distrito, si el documento fue enviado y el
nombre del destinatario, que me permita hacer seguimiento de qué documentos he enviado y cuáles faltan, porque en la
bandeja me pierdo»; «estoy viendo mis destacados de la provincia de Huamanga y no sé a quiénes ya envié; una
organización tiene varios integrantes y no sé a quién le envié; un oficio se envió a una organización sin destinatario y
en contactos no sale a quién se envió»; «que me relacione documentos, personas, instituciones, lugares, etiquetas,
siglas, tipos de obreros».

Una FILA por destinatario de cada documento (un oficio múltiple a cinco sindicatos son cinco filas), con su contacto del
Directorio cuando se reconoce por el nombre o se vinculó a mano (`documentos.vinculos`), su organización (la del contacto:
el sindicato, el frente; o la institución destino), su lugar y en qué va su envío. Todo se calcula al vuelo: no se
guarda nada más que los vínculos hechos a mano. Lo de aquí es puro; la consulta, en `api/matriz.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from qillqasqa.servicios import etiquetado
from qillqasqa.servicios.instituciones_destino import Indice, normalizar, plano

# La clave del destinatario «sin nombre»: el documento va a la organización (o al cargo) y nadie lo firma por ella.
SIN_NOMBRE = "*"

# El tratamiento antes del nombre no es parte de él («Señor Juan Pérez», «Lic. Ana Rojas»).
_TRATAMIENTO = re.compile(
    r"^(?:(?:se[ñn]or(?:a|ita)?|sr(?:a|ta)?\.?|don|do[ñn]a|dr(?:a)?\.?|doctor(?:a)?|ing\.?|ingenier[oa]|lic\.?|"
    r"licenciad[oa]|mg\.?|m\.\s?sc\.?|mag\.?|magister|abog\.?|abogad[oa]|prof\.?|profesor(?:a)?|c\.p\.c\.?|cpc|"
    r"arq\.?|econ\.?|ec\.?|tec\.?|bach\.?)\s+)+",
    re.I,
)
# Lo que es una organización y no una persona, cuando la línea no trae « — ».
_ORGANIZACION = re.compile(
    r"\b(sindicato|federaci[oó]n|confederaci[oó]n|asociaci[oó]n|frente|junta|comit[eé]|consejo|colegio|comunidad|"
    r"cooperativa|gremio|municipalidad|gobierno|ministerio|direcci[oó]n|gerencia|universidad|instituto|hospital|"
    r"red de salud|unidad|oficina|programa|organismo|superintendencia|autoridad|empresa|centro|club|ronda|"
    r"mesa|coordinadora|plataforma|central|liga|corte|fiscal[ií]a|defensor[ií]a|congreso|comisi[oó]n)\b",
    re.I,
)
_SIGLAS_SOLAS = re.compile(r"^[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ0-9\-]{1,11}$")

# En qué va el envío de cada destinatario, en el orden en que se avanza.
ENVIO = {
    "redaccion": "En redacción",
    "por_enviar": "Por enviar",
    "enviado": "Enviado",
    "recibido": "Con cargo",
    "respondido": "Respondido",
}
_EN_REDACCION = {"BORRADOR", "EN_REVISION", "OBSERVADO"}
_LISTO = {"APROBADO", "FIRMADO"}
_SALIO = {"ENVIADO", "OBSERVADO_ENVIADO", "ARCHIVADO"}

# El grupo de etiquetas que dice el tipo de sindicato (servicios/etiquetado.py::POR_OMISION).
GRUPO_SINDICATO = "Tipo de sindicato"


def sin_tratamiento(nombre: str) -> str:
    return _TRATAMIENTO.sub("", (nombre or "").strip()).strip(" ,;.")


def clave_persona(nombre: str) -> str:
    """Cómo se compara el nombre de una persona: sin tratamiento, tildes ni mayúsculas."""
    return plano(sin_tratamiento(nombre))


def parece_organizacion(texto: str) -> bool:
    t = (texto or "").strip()
    return bool(t) and (bool(_ORGANIZACION.search(t)) or bool(_SIGLAS_SOLAS.match(t)))


@dataclass
class Destino:
    """Un destinatario escrito en el documento."""

    clave: str           # el nombre tal como lo usan los cargos de recepción (`adjuntos.etiqueta`), o «*»
    nombre: str          # la persona («» si va a la organización)
    cargo: str = ""
    institucion: str = ""  # la organización o institución escrita


def destinos(campos: dict | None) -> list[Destino]:
    """Los destinatarios de un documento, como la bandeja los lee (`api/documentos.py::_instituciones`): varias líneas
    «Nombre — Cargo o institución», o un solo destinatario con su cargo y su institución en campos aparte. Una línea
    que es una organización sin nadie a su nombre es un destinatario sin nombre. Pura."""
    campos = campos or {}
    lineas = [l.strip() for l in str(campos.get("destinatario_nombre") or "").splitlines() if l.strip()]
    cargo = str(campos.get("destinatario_cargo") or "").strip()
    institucion = str(campos.get("destinatario_institucion") or "").strip()
    salida: list[Destino] = []
    if len(lineas) > 1:
        for l in lineas:
            nombre, _, resto = (p.strip() for p in l.partition(" — "))
            if not resto and parece_organizacion(nombre):
                salida.append(Destino(clave=nombre, nombre="", institucion=nombre))
            else:
                salida.append(Destino(clave=nombre, nombre=sin_tratamiento(nombre), cargo=resto, institucion=resto))
        return salida
    if lineas:
        nombre, _, resto = (p.strip() for p in lineas[0].partition(" — "))
        if not resto and not cargo and not institucion and parece_organizacion(nombre):
            return [Destino(clave=nombre, nombre="", institucion=nombre)]
        return [Destino(clave=nombre, nombre=sin_tratamiento(nombre), cargo=cargo or resto, institucion=institucion or resto or cargo)]
    if institucion or cargo:
        return [Destino(clave=SIN_NOMBRE, nombre="", cargo=cargo, institucion=institucion or cargo)]
    return []


@dataclass
class Contactos:
    """Los contactos del Directorio por nombre y las organizaciones que tienen (el sindicato, el frente)."""

    por_id: dict[int, dict] = field(default_factory=dict)
    por_nombre: dict[str, list[int]] = field(default_factory=dict)
    # clave plana de la organización (siglas o nombre) → (nombre, siglas)
    organizaciones: dict[str, tuple[str, str]] = field(default_factory=dict)
    # clave plana de la organización → el lugar de sus integrantes ({provincia, distrito}), para lo enviado a ella sin
    # destinatario (los sindicatos no tienen ficha de institución con su lugar).
    lugares: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def de(cls, contactos: list[dict]) -> "Contactos":
        c = cls()
        for p in contactos:
            c.por_id[int(p["id"])] = p
            if k := clave_persona(p.get("nombre", "")):
                c.por_nombre.setdefault(k, []).append(int(p["id"]))
            org, sig = (p.get("organizacion") or "").strip(), (p.get("organizacion_siglas") or "").strip()
            if org or sig:
                par = (org or sig, sig)
                for k in {plano(org), plano(sig)} - {""}:
                    c.organizaciones.setdefault(k, par)
                    if p.get("distrito") or p.get("provincia"):
                        c.lugares.setdefault(k, {"provincia": p.get("provincia") or "", "distrito": p.get("distrito") or ""})
        return c


def organizacion_de_contacto(p: dict, inst: Indice | None, fichas_inst: dict[int, object]) -> tuple[str, str, object]:
    """(nombre, siglas, ficha de institución o None) de la organización de un contacto: la suya propia (el sindicato)
    manda sobre la institución donde trabaja. Pura."""
    org, sig = (p.get("organizacion") or "").strip(), (p.get("organizacion_siglas") or "").strip()
    ficha = fichas_inst.get(p.get("institucion_id") or 0)
    if org or sig:
        return org or sig, sig, None
    if ficha is not None:
        return getattr(ficha, "nombre", "") or "", getattr(ficha, "siglas", "") or "", ficha
    return "", "", None


def organizacion_de_texto(texto: str, contactos: Contactos, inst: Indice | None) -> tuple[str, str, object]:
    """(nombre, siglas, ficha) de la organización escrita en el documento: primero las organizaciones de los contactos
    (los sindicatos no están en el directorio de instituciones), después el directorio de instituciones. Pura."""
    nombre, siglas = normalizar(texto, inst)
    for k in (plano(siglas), plano(nombre), plano(texto)):
        if k and k in contactos.organizaciones:
            n, s = contactos.organizaciones[k]
            return n, s or siglas, None
    ficha = inst.ficha(texto) if inst is not None else None
    return nombre, siglas, ficha


def misma_organizacion(escrita: tuple[str, str], del_contacto: tuple[str, str]) -> bool:
    """¿La organización escrita en el documento es la del contacto? Sin organización escrita, sí (el contacto la
    completa); por siglas o por nombre, sin tildes ni mayúsculas, y una contenida en la otra. Pura."""
    nombre, siglas = (plano(x) for x in escrita)
    n2, s2 = (plano(x) for x in del_contacto)
    if not nombre and not siglas:
        return True
    if not n2 and not s2:
        return False
    if siglas and s2 and siglas == s2:
        return True
    claves = {x for x in (nombre, siglas) if x}
    otras = {x for x in (n2, s2) if x}
    return bool(claves & otras) or any(len(a) > 8 and len(b) > 8 and (a in b or b in a) for a in claves for b in otras)


def elegir_contacto(d: Destino, contactos: Contactos, org_plana: str) -> tuple[list[int], list[int]]:
    """(vinculados, candidatos) por el nombre: uno solo con ese nombre es él; varios, el que es de la organización
    escrita; si aún quedan varios, ninguno (se ofrecen como candidatos para vincular a mano). Pura."""
    ids = contactos.por_nombre.get(clave_persona(d.nombre), []) if d.nombre else []
    if len(ids) <= 1:
        return list(ids), []
    if org_plana:
        de_org = [i for i in ids if org_plana in {plano(contactos.por_id[i].get("organizacion", "")),
                                                   plano(contactos.por_id[i].get("organizacion_siglas", ""))}]
        if len(de_org) == 1:
            return de_org, []
    return [], list(ids)


def estado_envio(estado: str, numerado: bool, con_cargo: bool, respondido: bool, declarado: bool = False) -> str:
    """En qué va el envío a un destinatario. `declarado`: alguien marcó enviado su envío por WhatsApp, correo o en
    físico (2026-10-31): ese destinatario ya lo tiene aunque el documento no haya pasado a ENVIADO. Pura."""
    if (estado in _SALIO and (numerado or estado != "ARCHIVADO")) or (declarado and numerado):
        if respondido:
            return "respondido"
        return "recibido" if con_cargo else "enviado"
    if estado in _LISTO:
        return "por_enviar"
    return "redaccion"


def envios_de(d: Destino, envios: list[dict], total_destinos: int) -> list[dict]:
    """Los envíos declarados (`adjuntos.por_categoria`) que son de ESE destinatario. Pura."""
    return [e for e in envios if total_destinos <= 1 or (e.get("clave") or "") == d.clave]


def tiene_cargo(d: Destino, recepciones: list[dict], total_destinos: int) -> bool:
    """¿Hay cargo de recepción de ESE destinatario? Un documento de un solo destinatario: cualquier cargo vale."""
    if total_destinos <= 1:
        return bool(recepciones)
    return any((r.get("etiqueta") or "").strip() == d.clave for r in recepciones)


def tipo_organizacion(texto: str, ficha, sindicato: list[str]) -> str:
    """El tipo de la organización destino, con el tipo de sindicato si el documento lo lleva como etiqueta. Pura."""
    tipo = etiquetado.tipo_destinatario(texto, ficha)
    if sindicato and (tipo in ("", "Sindicato")):
        return "Sindicato · " + ", ".join(sindicato)
    return tipo or ("Organización" if parece_organizacion(texto) else "")
