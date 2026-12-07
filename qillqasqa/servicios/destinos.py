"""LOS DESTINOS DE UN DOCUMENTO: cada destinatario y cada copia, con su propio seguimiento (2026-11-12, Edison: «se envió
a un destinatario y con copia a otro; el seguimiento debe ser por los dos de manera independiente»; «puede haber más con
copias y cada con copia responde a su manera»).

Un destino es {clave, rol, cargo, entidad, devuelve_cargo}: `clave` es el nombre tal como lo escribe el documento y es la
misma etiqueta que lleva su cargo de recepción (`adjuntos.etiqueta`) y el `destino` de sus actuaciones; `rol` es
'destinatario' o 'copia'. Los principales salen de `destinatario_nombre` (líneas «Nombre — Cargo», lo anterior a « — »:
el criterio de siempre de la bandeja, el envío automático y el trámite, que ahora leen esta lista); las copias, de
`con_copia` (servicios/copias.py).

Aquí también, sin base de datos: a qué destino parece corresponder el texto de un cargo (`sugerir`; el 2026-11-12 la
constancia de la copia a la DREA se subió como cargo del Gobernador) y en qué está cada destino después del envío
(`situacion`: su cargo, su expediente, su último movimiento, su enlace de consulta). Pruebas: tests/test_destinos.py.
"""
from __future__ import annotations

import re

from qillqasqa.latex.redaccion import linea_por_elemento
from qillqasqa.servicios import copias as svc_copias
from qillqasqa.servicios.lectura_documental import normalizar

ROLES = ("destinatario", "copia")
CARGO = {"destinatario": "recepcion", "copia": svc_copias.CARGO_COPIA}


def principales(campos: dict | None) -> list[str]:
    """Las claves de los destinatarios principales: las líneas de `destinatario_nombre`, lo anterior a « — ». Tolera un
    valor que no es texto (una lista guardada por un script tumbó el GET de cada documento el 2026-10-26). Pura."""
    valor = linea_por_elemento((campos or {}).get("destinatario_nombre")) or ""
    return [linea.split(" — ", 1)[0].strip() for linea in str(valor).splitlines() if linea.strip()]


def de_campos(campos: dict | None) -> list[dict]:
    """Todos los destinos del documento, los principales primero y después las copias en su orden. Pura."""
    campos = campos or {}
    lineas = [ln.strip() for ln in str(linea_por_elemento(campos.get("destinatario_nombre")) or "").splitlines() if ln.strip()]
    entidad = str(campos.get("destinatario_institucion") or "").strip()
    salida: list[dict] = []
    if len(lineas) == 1:
        salida.append({"clave": lineas[0].split(" — ", 1)[0].strip(), "rol": "destinatario",
                       "cargo": str(campos.get("destinatario_cargo") or "").strip(), "entidad": entidad, "devuelve_cargo": True})
    else:
        for ln in lineas:
            nombre, _, cargo = ln.partition(" — ")
            salida.append({"clave": nombre.strip(), "rol": "destinatario", "cargo": cargo.strip(), "entidad": entidad,
                           "devuelve_cargo": True})
    for c in svc_copias.con_cargo(str(campos.get("con_copia") or "")):
        salida.append({"clave": c["clave"], "rol": "copia", "cargo": c["cargo"] if c["nombre"] else "", "entidad": "",
                       "devuelve_cargo": c["devuelve_cargo"]})
    return [d for d in salida if d["clave"]]


def misma_clave(a: str, b: str) -> bool:
    """¿La etiqueta de un cargo o el destino de una actuación es este destino? Sin tildes, mayúsculas ni espacios de
    más; con 12 letras o más, uno puede contener al otro (una etiqueta recortada a 160 letras). Pura."""
    na, nb = normalizar(a or ""), normalizar(b or "")
    return bool(na) and bool(nb) and (na == nb or (min(len(na), len(nb)) >= 12 and (na in nb or nb in na)))


# --- a qué destino parece corresponder un cargo ------------------------------------------------------------------------

# Palabras que no distinguen una entidad de otra (casi todo membrete o cargo las trae).
_COMUNES = {"senor", "senora", "senores", "presente", "atentamente", "documento", "oficio", "mesa", "partes", "tramite",
            "para", "como", "desde", "sobre", "region", "nacional", "republica", "peru", "general", "oficina", "unidad"}
_SIGLAS = re.compile(r"\(([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ\-]{1,14})\)")


def _palabras(texto: str) -> set[str]:
    return {p for p in normalizar(texto).split() if len(p) >= 4 and p not in _COMUNES}


def sugerir(texto_cargo: str, lista: list[dict]) -> dict | None:
    """El destino que nombra el texto del cargo, si uno destaca: {clave, rol, motivo}; None si no se puede decir o hay un
    solo destino. Solo cuentan las palabras PROPIAS de cada destino (de su entidad, su cargo y su nombre, que ningún otro
    destino trae: «regional» y «ayacucho» no distinguen al Gobierno Regional de su Dirección de Educación), y sus siglas
    entre paréntesis («(DREA)») si el texto las trae; gana el que tiene más, con uno de ventaja. Así, un membrete que dice
    las dos («Gobierno Regional de Ayacucho · Dirección Regional de Educación») es de la más específica. Pura."""
    if len(lista) < 2 or not (texto_cargo or "").strip():
        return None
    palabras_texto = _palabras(texto_cargo)
    siglas_texto = {s.lower() for s in re.findall(r"[A-ZÁÉÍÓÚÑ]{2,15}", texto_cargo)}
    descripciones = [" ".join(x for x in (d.get("entidad"), d.get("cargo"), d["clave"]) if x) for d in lista]
    palabras = [_palabras(x) for x in descripciones]
    puntajes = []
    for i, propias in enumerate(palabras):
        ajenas = set().union(*(p for j, p in enumerate(palabras) if j != i))
        unicas = propias - ajenas
        siglas = {s.lower() for s in _SIGLAS.findall(descripciones[i])} - unicas
        puntajes.append(len(unicas & palabras_texto) + len(siglas & siglas_texto))
    orden = sorted(range(len(lista)), key=lambda i: puntajes[i], reverse=True)
    mejor, segundo = orden[0], orden[1]
    if puntajes[mejor] < 1 or puntajes[mejor] - puntajes[segundo] < 1:
        return None
    d = lista[mejor]
    return {"clave": d["clave"], "rol": d["rol"], "motivo": "el cargo nombra su entidad"}


def texto_para_sugerir(texto: str, agregado: str) -> str:
    """Qué texto del cargo mirar para saber de quién es. Un cargo que es el oficio con un sello encima se lee por lo que
    agrega (el oficio nombra a todos sus destinos); una constancia aparte (la página de la mesa de partes virtual, el
    acuse de SIDWARI) se lee entera, porque quitarle las líneas que repiten el oficio le quita justo el nombre de la
    entidad («Dirección Regional de Educación de Ayacucho» también está en la línea de la copia; 2026-11-12). Pura."""
    lineas = [ln for ln in (texto or "").splitlines() if ln.strip()]
    nuevas = [ln for ln in (agregado or "").splitlines() if ln.strip()]
    return texto if lineas and len(nuevas) >= 0.6 * len(lineas) else agregado


# --- en qué está cada destino después del envío ------------------------------------------------------------------------

def _de_destino(clave: str, valor: str, solo_uno: bool) -> bool:
    """¿Un cargo o una actuación con esta etiqueta es de `clave`? Vacía cuenta para el único principal. Pura."""
    return misma_clave(valor, clave) or (solo_uno and not (valor or "").strip())


def situacion(lista: list[dict], cargos: list[dict], actuaciones: list[dict], expediente_doc: str = "", hoy: str = "") -> list[dict]:
    """Cada destino con su seguimiento propio: su cargo de recepción (el último vivo de su categoría y etiqueta), su
    expediente (el del cargo; si no, el código de su última actuación; el único principal hereda el del documento), su
    último movimiento, su enlace de consulta y una `etapa` (sin_cargo, recibido, en_tramite, respondido, no_devuelve).
    `cargos`: [{id, categoria, etiqueta, fecha_recepcion, medio, expediente, nombre}]; `actuaciones`: las de
    `servicios/actuaciones.como_dict`. Una actuación sin destino (anterior al 2026-11-12) cuenta para el único principal
    cuando no hay más de uno. Con `hoy`, la RUTA de cada destino para el laboratorio de seguimiento (2026-11-12;
    `actuaciones.ruta` con sus movimientos confirmados; el cargo cuenta como su recepción si ningún movimiento la dice),
    sus movimientos y cuántos esperan confirmación. Pura."""
    from qillqasqa.servicios import actuaciones as svc_act

    principales_ = [d for d in lista if d["rol"] == "destinatario"]
    solo_uno = len(principales_) == 1
    vivas = sorted((a for a in actuaciones if not a.get("retirada")), key=lambda a: (a.get("fecha") or "", a.get("id") or 0))
    salida = []
    for d in lista:
        unico = solo_uno and d["rol"] == "destinatario"
        suyos = [c for c in cargos if c.get("categoria") == CARGO[d["rol"]] and _de_destino(d["clave"], c.get("etiqueta") or "", unico)]
        cargo = suyos[-1] if suyos else None
        movs = [a for a in vivas if _de_destino(d["clave"], a.get("destino") or "", unico)]
        ultimo = movs[-1] if movs else None
        codigos = [a.get("codigo") for a in movs if a.get("codigo")]
        enlaces = [a.get("enlace") for a in movs if a.get("enlace")]
        expediente = (cargo or {}).get("expediente") or (codigos[-1] if codigos else "") or (expediente_doc if unico else "")
        if any(a.get("clase") == "respuesta" for a in movs):
            etapa = "respondido"
        elif any(a.get("clase") in ("derivacion", "atencion") for a in movs):
            etapa = "en_tramite"
        elif cargo or any(a.get("clase") in ("recepcion", "registro") for a in movs):
            etapa = "recibido"
        elif not d.get("devuelve_cargo", True):
            etapa = "no_devuelve"
        else:
            etapa = "sin_cargo"
        extra: dict = {}
        if hoy:
            pasos = list(movs)
            if cargo and not any(a.get("clase") in ("recepcion", "registro") for a in movs) and cargo.get("fecha_recepcion"):
                pasos.append({"id": 0, "fecha": cargo["fecha_recepcion"], "clase": "recepcion", "texto": "Cargo de recepción",
                              "codigo": cargo.get("expediente") or "", "confirmada": True, "fuente": "cargo"})
            extra = {"ruta": svc_act.ruta(pasos, hoy),
                     "lista": [{k: a.get(k) for k in ("id", "fecha", "clase", "clase_texto", "texto", "oficina", "funcionario",
                                                       "codigo", "enlace", "fuente", "confirmada")} for a in reversed(movs)],
                     "por_confirmar": sum(1 for a in movs if a.get("confirmada") is False)}
        salida.append({
            **d, **extra, "etapa": etapa, "expediente": expediente, "enlace": enlaces[-1] if enlaces else "",
            "cargo_recepcion": {k: cargo.get(k) for k in ("id", "nombre", "fecha_recepcion", "medio", "expediente")} if cargo else None,
            "ultimo": {k: ultimo.get(k) for k in ("fecha", "clase", "clase_texto", "texto", "oficina", "funcionario", "confirmada")} if ultimo else None,
            "movimientos": len(movs),
        })
    return salida


# --- a quién ya se entregó (el aviso de Enviados) -----------------------------------------------------------------------

_COMO = {"mesa_partes": "en mesa de partes", "correo": "por correo", "whatsapp": "por WhatsApp", "presencial": "en persona"}


def entrega(lista: list[dict], cargos: list[dict], envios: list[dict]) -> list[dict]:
    """A quién del documento ya se entregó (2026-11-12, Edison: «cada envío a un destinatario debe enviar un mensaje y
    actualizarlo a medida que se va enviando a los demás, de manera que diga que se envió a todos cuando se termine»):
    [{quien, rol, entregado, como, fecha}] por destino que devuelve cargo. Entregado = su cargo de recepción (de su
    categoría y etiqueta; el único destinatario, cualquiera) o un envío declarado (enviado o confirmado) con su clave.
    `cargos`: [{categoria, etiqueta, fecha_recepcion|fecha, medio}]; `envios`: [{clave, estado, via, fecha}]. Pura."""
    solo_uno = sum(d["rol"] == "destinatario" for d in lista) == 1
    salida = []
    for d in lista:
        if not d.get("devuelve_cargo", True):
            continue
        unico = solo_uno and d["rol"] == "destinatario"
        cargo = next((c for c in reversed(cargos) if c.get("categoria") == CARGO[d["rol"]]
                      and _de_destino(d["clave"], c.get("etiqueta") or "", unico)), None)
        envio = next((e for e in reversed(envios) if e.get("estado") in ("enviado", "confirmado")
                      and misma_clave(e.get("clave") or "", d["clave"])), None)
        if cargo is not None:
            como, fecha = _COMO.get(cargo.get("medio") or "", "con su cargo"), cargo.get("fecha_recepcion") or cargo.get("fecha") or ""
        elif envio is not None:
            como, fecha = _COMO.get(envio.get("via") or "", envio.get("via") or ""), envio.get("fecha") or ""
        else:
            como, fecha = "", ""
        salida.append({"quien": d["clave"], "rol": d["rol"], "entregado": cargo is not None or envio is not None,
                       "como": como, "fecha": fecha})
    return salida
