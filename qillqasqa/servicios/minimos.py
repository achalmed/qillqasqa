"""Lo mínimo para pasar de una fase a otra (Edison 2026-10-29).

«No puede ser que un oficio casi sin nada llegue hasta revisión; los usuarios deben llenar al menos un mínimo de
información para pasar de una fase a otra.» El caso: un «Oficio S/N (sin asunto)», sin destinatario ni institución,
quedó en «En revisión» como residuo de la bandeja. Hasta hoy, pasar a revisión solo exigía elegir revisor, y la
revisión automática (`revision.al_abrir`) movía un borrador con solo abrirlo.

Lo mínimo sale del registro de tipos, así cada tipo trae el suyo sin otra tabla: los datos que su esquema no marca
como opcionales (salvo los ocultos, que llevan valor por omisión, como el tratamiento) y el cuerpo con texto. Para un
oficio: destinatario, asunto, fecha y cuerpo; para un memorando: para, de, asunto, fecha y cuerpo; para una moción, su
acuerdo en vez del cuerpo. Rige en las dos fases que alguien decide:

    EN_REVISION   enviar a revisión (a mano, al volver de observado y en la revisión automática al abrir)
    APROBADO      numerar (la primera vez de /generar)

Puro: no lee la base ni escribe. La web hace la misma cuenta para avisar antes (web/src/minimos.ts).
"""

from qillqasqa.servicios.borradores import _cuerpo_tiene_texto
from qillqasqa.tipos import tipo_config

# Qué decide cada fase, para el mensaje.
FASES = {"EN_REVISION": "enviar a revisión", "APROBADO": "numerar"}

# Los tipos cuyo texto no va en el cuerpo: la moción dice lo suyo en el acuerdo (obligatorio en su esquema).
_SIN_CUERPO_OBLIGATORIO = frozenset({"mocion"})

# Cómo se nombra cada dato en el aviso: corto y en minúscula («Falta: destinatario, asunto y cuerpo»).
_NOMBRE_CORTO = {
    "destinatario_nombre": "destinatario",
    "para": "destinatario (Para)",
    "de": "remitente (De)",
    "asunto": "asunto",
    "sumilla_solicito": "sumilla",
    "destinatario_cargo": "cargo del destinatario",
    "fecha": "fecha",
    "tipo_mocion": "tipo de moción",
    "autores": "autores",
    "acuerdo": "acuerdo",
    "clase_sesion": "clase de sesión",
    "organo": "órgano",
    "presidente_nombre": "presidente",
    "secretario_nombre": "secretario",
}


def requeridos(tipo: str) -> list[tuple[str, str]]:
    """(clave, nombre corto) de los datos obligatorios del tipo, en el orden del formulario."""
    salida = []
    for c in tipo_config(tipo).get("campos", []):
        if c.get("opcional") or c.get("tipo") == "oculto":
            continue
        salida.append((c["clave"], _NOMBRE_CORTO.get(c["clave"], str(c.get("etiqueta", c["clave"])).lower())))
    return salida


# Un dato que se cumple con OTRO (2026-10-29, Edison: «no sé el nombre pero sí el cargo y la organización, y me debe
# dejar pasar»): un oficio a «Secretario General del Sindicato…» es válido sin nombre. El destinatario queda con su
# nombre, su cargo o su institución; el cuerpo sigue siendo obligatorio.
_BASTA_CON = {"destinatario_nombre": ("destinatario_cargo", "destinatario_institucion")}


def _lleno(campos: dict, clave: str) -> bool:
    return bool(str(campos.get(clave) or "").strip())


def faltantes(tipo: str, campos: dict | None, cuerpo: dict | None) -> list[str]:
    """Lo que falta para pasar de fase, con su nombre corto. Vacío = puede pasar."""
    campos = campos or {}
    faltan = [nombre for clave, nombre in requeridos(tipo)
              if not _lleno(campos, clave) and not any(_lleno(campos, otra) for otra in _BASTA_CON.get(clave, ()))]
    if tipo not in _SIN_CUERPO_OBLIGATORIO and not _cuerpo_tiene_texto(cuerpo or {}):
        faltan.append("cuerpo")
    return faltan


def enumerar(nombres: list[str]) -> str:
    """«asunto», «asunto y cuerpo», «destinatario, asunto y cuerpo»."""
    if len(nombres) <= 1:
        return "".join(nombres)
    return f"{', '.join(nombres[:-1])} y {nombres[-1]}"


def mensaje(fase: str, faltan: list[str]) -> str:
    return f"Para {FASES.get(fase, 'avanzar')} falta: {enumerar(faltan)}."


def detalle(fase: str, faltan: list[str]) -> dict:
    """El cuerpo del 422 `faltan_datos`: el mensaje y la lista, para que la web señale qué llenar."""
    return {"codigo": "faltan_datos", "fase": fase, "mensaje": mensaje(fase, faltan), "faltan": faltan}


def por_fase(tipo: str, campos: dict | None, cuerpo: dict | None) -> dict[str, list[str]]:
    """Lo que falta en cada fase (hoy las dos piden lo mismo); lo devuelve el GET del documento."""
    faltan = faltantes(tipo, campos, cuerpo)
    return {fase: list(faltan) for fase in FASES}
