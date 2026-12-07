"""LO ENVIADO A UN CONTACTO O A UNA INSTITUCIÓN DEL DIRECTORIO (2026-11-14, Edison: «busqué en Contactos y la ficha del
contacto no mostraba documentos»). La ficha de una persona y la de una institución listan los documentos propios cuyo
destinatario o cuya copia es ella, también en un oficio a varios destinos. Puro: la consulta, en
`documentos_contrato.de_destinatario` («documentos.v1»).

El documento guarda a quién va como TEXTO (`destinatario_nombre`, `destinatario_cargo`, `destinatario_institucion`,
`con_copia`); el número de la ficha del Directorio solo cuando se eligió de él. Por eso, en este orden:

1. **Por número** (`por = "ficha"`): `destinatario_persona_id` / `destinatario_institucion_id` que siguen valiendo
   (`destinatario_vinculo.vinculo`: el texto no cambió desde que se eligió).
2. **Por vínculo a mano** (`por = "vinculo"`, solo personas): `documentos.vinculos` de la matriz de seguimiento
   ({clave del destinatario: [ids de contactos]}).
3. **Por el nombre** (`por = "nombre"`, el respaldo): sin tildes, mayúsculas ni tratamiento («Sr.», «Ing.», «Dra.»…).
   Una persona: el mismo nombre entero o, si no, su primer nombre y su primer apellido como palabras enteras del nombre
   escrito («Ana» no casa con «Mariana»; «Juan Pérez» casa con «Juan Carlos Pérez García»: la regla que la ficha usaba
   en la web desde el 2026-11-13). Una institución: el mismo nombre o las mismas siglas que da `instituciones_destino.
   normalizar` (que vuelve institución el cargo: «Alcalde de la Municipalidad…» → «Municipalidad…»), o su nombre entero
   dentro del texto si es largo (≥ 15 letras).

Lo que el número ya asignó a OTRA ficha no se reconoce por el nombre (un homónimo), ni lo vinculado a mano a otros.
"""
from __future__ import annotations

import re

from qillqasqa.latex.redaccion import campos_en_texto
from qillqasqa.servicios import destinos as svc_destinos
from qillqasqa.servicios import matriz as svc_matriz
from qillqasqa.servicios.destinatario_vinculo import vinculo
from qillqasqa.servicios.instituciones_destino import Indice, normalizar, plano

ROLES = ("destinatario", "copia")
LARGO_PARA_CONTENER = 15


def _palabras(texto: str) -> list[str]:
    return [p for p in re.split(r"[^\w]+", plano(texto)) if p]


def claves_de_nombre(nombre: str) -> list[str]:
    """Las palabras con que se reconoce a una persona: su primer nombre y su primer apellido (con tres palabras o más, la
    primera y la penúltima: «Juan Carlos Pérez García» → juan, perez); con dos, las dos. Sin tratamiento. Pura."""
    p = _palabras(svc_matriz.clave_persona(nombre))
    return [p[0], p[-2]] if len(p) >= 3 else p


def misma_persona(escrito: str, nombre: str) -> bool:
    """¿El nombre escrito en el documento es esta persona del Directorio? Pura."""
    a, b = svc_matriz.clave_persona(escrito), svc_matriz.clave_persona(nombre)
    if not a or not b:
        return False
    claves = claves_de_nombre(nombre)
    if len(claves) < 2:
        return False   # una sola palabra («Ana», «Director») no basta para decir quién es
    if a == b:
        return True
    palabras = set(_palabras(a))
    return all(k in palabras for k in claves)


def misma_institucion(texto: str, nombre: str, siglas: str = "", idx: Indice | None = None) -> bool:
    """¿El texto (una entidad, un cargo o una copia escritos en el documento) es esta institución? Pura."""
    t = (texto or "").strip()
    if not t or not (nombre or siglas):
        return False
    n_inst, s_inst = plano(nombre), plano(siglas)
    escrito_nombre, escrito_siglas = (plano(x) for x in normalizar(t, idx))
    if n_inst and escrito_nombre == n_inst:
        return True
    if s_inst and (escrito_siglas == s_inst or plano(t) == s_inst or escrito_nombre == s_inst):
        return True
    return len(n_inst) >= LARGO_PARA_CONTENER and n_inst in plano(t)


def _mejor(actual: tuple[str, str] | None, nuevo: tuple[str, str]) -> tuple[str, str]:
    """Destinatario antes que copia; a igual rol, lo que vino antes (la ficha, el vínculo, el nombre)."""
    if actual is None or (actual[0] == "copia" and nuevo[0] == "destinatario"):
        return nuevo
    return actual


def de_persona(campos: dict | None, vinculos: dict | None, persona_id: int, nombre: str) -> tuple[str, str] | None:
    """(rol, por) si el documento va a esta persona (como destinataria o con copia); None si no. Pura."""
    campos = campos_en_texto(campos)
    lista = svc_destinos.de_campos(campos)
    copias = {d["clave"] for d in lista if d["rol"] == "copia"}
    persona_doc, _ = vinculo(campos)
    hallado: tuple[str, str] | None = None
    if persona_doc == persona_id:
        hallado = ("destinatario", "ficha")
    a_mano = {str(k): {int(x) for x in (v or []) if str(x).isdigit()} for k, v in (vinculos or {}).items()}
    for clave, ids in a_mano.items():
        if persona_id in ids:
            hallado = _mejor(hallado, ("copia" if clave in copias else "destinatario", "vinculo"))
    principales = [d for d in lista if d["rol"] == "destinatario"]
    for d in lista:
        if d["clave"] in a_mano and persona_id not in a_mano[d["clave"]]:
            continue   # vinculado a mano a otros contactos
        if d["rol"] == "destinatario" and len(principales) == 1 and persona_doc is not None and persona_doc != persona_id:
            continue   # el número dice que es otra persona (un homónimo)
        if misma_persona(d["clave"], nombre):
            hallado = _mejor(hallado, (d["rol"], "nombre"))
    return hallado


def de_institucion(campos: dict | None, institucion_id: int, nombre: str, siglas: str = "",
                   idx: Indice | None = None) -> tuple[str, str] | None:
    """(rol, por) si el documento va a esta institución (su entidad, el cargo de un destinatario o una copia); None si
    no. Pura."""
    campos = campos_en_texto(campos)
    _, inst_doc = vinculo(campos)
    hallado: tuple[str, str] | None = None
    if inst_doc == institucion_id:
        hallado = ("destinatario", "ficha")
    # Los principales como los lee la matriz (la entidad, el cargo o lo que sigue a « — » en cada línea); el número ya
    # dice a qué institución va el destinatario, así que con otro número no se miran.
    if inst_doc is None:
        for d in svc_matriz.destinos(campos):
            if any(misma_institucion(t, nombre, siglas, idx) for t in (d.institucion, d.cargo, d.clave)):
                hallado = ("destinatario", "nombre")
                break
    if hallado is None:
        for d in svc_destinos.de_campos(campos):
            if d["rol"] == "copia" and any(misma_institucion(t, nombre, siglas, idx) for t in (d["clave"], d["cargo"])):
                hallado = ("copia", "nombre")
                break
    return hallado


# --- el relleno del número de la ficha en lo ya escrito (2026-11-14) --------------------------------------------------
# Desde el 2026-11-12 el formulario guarda el número de la ficha al elegir el destinatario del Directorio; lo anterior
# solo tiene el texto. El relleno pone esos cuatro campos ocultos (destinatario_vinculo.CLAVES) donde el texto dice sin
# duda a quién va: un solo destinatario, ningún número puesto, y una sola persona (nombre entero, sin tildes ni
# tratamiento) o una sola institución (nombre o siglas) del Directorio que coincide. No toca el texto, el cuerpo, la
# versión del contenido ni la fecha de actualización: el .tex y el PDF no cambian. Se simula por omisión.


def indice_de_personas(personas: list[dict]) -> dict[str, list[int]]:
    """{nombre comparable: [ids]} de las personas del Directorio ({id, nombre}). Pura."""
    m: dict[str, list[int]] = {}
    for p in personas or []:
        k = svc_matriz.clave_persona(str(p.get("nombre") or ""))
        if k and len(k.split()) >= 2:
            m.setdefault(k, []).append(int(p["id"]))
    return m


def indice_de_instituciones(instituciones: list[dict]) -> dict[str, list[int]]:
    """{nombre o siglas comparables: [ids]} de las instituciones del Directorio ({id, nombre, siglas}). Pura."""
    m: dict[str, list[int]] = {}
    for i in instituciones or []:
        for k in {plano(str(i.get("nombre") or "")), plano(str(i.get("siglas") or ""))} - {""}:
            if int(i["id"]) not in m.setdefault(k, []):
                m[k].append(int(i["id"]))
    return m


def relleno(campos: dict | None, personas: dict[str, list[int]], instituciones: dict[str, list[int]],
            idx: Indice | None = None) -> dict:
    """Los campos ocultos que le faltan a este documento y que su texto da sin duda ({} si ninguno). Pura."""
    from qillqasqa.servicios.destinatario_vinculo import CLAVES

    campos = campos_en_texto(campos)
    if any(str(campos.get(k) or "").strip() for k in CLAVES):
        return {}   # ya se eligió del Directorio (o se intentó): manda lo que hay
    nombre = str(campos.get("destinatario_nombre") or "").strip()
    if "\n" in nombre:
        return {}   # con varios destinatarios no hay número (destinatario_vinculo)
    salida: dict = {}
    ids = personas.get(svc_matriz.clave_persona(nombre), []) if nombre else []
    if len(ids) == 1:
        salida.update(destinatario_persona_id=str(ids[0]), destinatario_persona_texto=nombre)
    entidad = str(campos.get("destinatario_institucion") or "").strip()
    texto = entidad or (nombre if nombre and svc_matriz.parece_organizacion(nombre) else "")
    if texto:
        n, s = normalizar(texto, idx)
        candidatos = {i for k in {plano(n), plano(s), plano(texto)} - {""} for i in instituciones.get(k, [])}
        if len(candidatos) == 1:
            salida.update(destinatario_institucion_id=str(candidatos.pop()), destinatario_institucion_texto=texto)
    # Lo que se pone debe valer al leerlo (el mismo criterio que la ficha y la bandeja).
    persona, institucion = vinculo({**campos, **salida})
    if persona is None:
        salida.pop("destinatario_persona_id", None), salida.pop("destinatario_persona_texto", None)
    if institucion is None:
        salida.pop("destinatario_institucion_id", None), salida.pop("destinatario_institucion_texto", None)
    return salida
