"""Lo recibido en «Documentos recibidos y relacionados» de un documento propio (2026-11-12).

Edison: «las respuestas ingresan por nuestra mesa de partes… otra forma de subir documentos relacionados o recibidos
sería por gestión documental, pero esa opción sería una extensión o complemento de la misma mesa de partes; debería
cumplir la misma función; integrémoslo». Un solo camino:

- la lista del documento muestra los recibidos de la Mesa de Partes vinculados a él (los que le responden, los que él
  atiende, las propuestas por confirmar y los que el grafo `relaciones` une con él), además de los vínculos internos y
  de los registros externos de antes;
- «Agregar documento → respuesta de una entidad / documento al que responde» registra el recibido EN la Mesa de Partes
  (su ficha automática, su número REC, su aviso), ya vinculado; un archivo que ya está allí no se crea otra vez: se
  ofrece vincularlo;
- los registros externos de antes (`documento_relaciones` sin destino) pasan a la Mesa de Partes con `plan_externos`
  (simulación) y `aplicar_externos`.

Todo por «recibidos.v1» (Punku): Qillqasqa no importa a Punku ni a Qillqa. Sin la Mesa de Partes montada, la sección
sigue como antes (vínculos internos y externos).
"""
from __future__ import annotations

import logging
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from qillqasqa.servicios.personal import opcional

from qillqasqa.modelos import Adjunto, Documento, DocumentoRelacion, Relacion

log = logging.getLogger("qillqa.documentos")

# Cómo se lee cada vínculo con un recibido DESDE el documento propio.
ETIQUETAS = {"respondido": "Respondido por", "responde": "Responde a", "propuesto": "Posible respuesta, por confirmar",
             "relacionado": "Relacionado con"}
VINCULOS = ("respondido", "responde")


def recibidos():
    """«recibidos.v1» si la Mesa de Partes está montada; si no, None."""
    return opcional("recibidos.v1")


def tipo_en_el_grafo(origen: str, destino: str, tipo: str, doc: str) -> tuple[int, str] | None:
    """(id del recibido, vínculo leído desde `doc`) de una relación del grafo entre `doc` y un recibido, o None (pura).
    `entrada:M → doc:N «responde»`: el recibido responde al documento («respondido»); `doc:N → entrada:M «responde»`: el
    documento lo atiende («responde»); lo demás (una cita en el texto, una mención) es «relacionado»."""
    if origen == doc and destino.startswith("entrada:"):
        otro, sale = destino, True
    elif destino == doc and origen.startswith("entrada:"):
        otro, sale = origen, False
    else:
        return None
    eid = otro.split(":", 1)[1]
    if not eid.isdigit():
        return None
    if tipo == "responde":
        return int(eid), ("responde" if sale else "respondido")
    return int(eid), "relacionado"


async def del_grafo(sesion: AsyncSession, doc_id: int) -> dict[int, str]:
    """{recibido: vínculo} de lo que el grafo une con el documento (el vínculo que más dice gana: «responde» y
    «respondido» sobre «relacionado»)."""
    doc = f"doc:{int(doc_id)}"
    filas = (await sesion.execute(select(Relacion.origen, Relacion.destino, Relacion.tipo).where(or_(
        (Relacion.origen == doc) & Relacion.destino.like("entrada:%"),
        (Relacion.destino == doc) & Relacion.origen.like("entrada:%"))))).all()
    salida: dict[int, str] = {}
    for origen, destino, tipo in filas:
        r = tipo_en_el_grafo(origen, destino, tipo, doc)
        if r is not None and salida.get(r[0]) in (None, "relacionado"):
            salida[r[0]] = r[1]
    return salida


def fila_de_recibido(f: dict, grafo: str = "") -> dict:
    """La fila de la lista del documento para un recibido de la Mesa de Partes (`f`, la ficha de
    `recibidos.v1.de_documento`), con la misma forma que las demás (pura). La Mesa de Partes manda en el vínculo; sin
    él, el del grafo."""
    tipo = f.get("vinculo") or grafo or "relacionado"
    numero = f.get("registro") or f"n.º {f['id']}"
    return {
        "relacion_id": None,
        "clave": f"entrada:{f['id']}",
        "tipo": tipo,
        "sale": tipo == "responde",
        "externo": True,
        "etiqueta": ETIQUETAS.get(tipo, "Relacionado con"),
        "nota": "",
        "tiene_archivo": bool(f.get("pdf")),
        "archivos": [],
        # Lo que la Mesa de Partes sabe de él: su número, su visor, sus anexos y su ficha.
        "recibido": {
            "id": f["id"], "registro": f.get("registro") or "", "documento": f.get("documento") or "",
            "remitente": f.get("remitente") or "", "fecha": f.get("fecha_documento") or f.get("fecha") or "",
            "estado": f.get("estado") or "", "pdf": f.get("pdf") or "", "enlace": f.get("enlace") or "",
            "anexos": [{"id": a["id"], "titulo": a.get("titulo") or a.get("nombre") or "", "ruta": a["ruta"]}
                       for a in f.get("anexos") or []],
            "propuesto": tipo == "propuesto", "rol": f.get("rol") or "",
            # Quitarlo desde aquí solo deshace lo que la Mesa de Partes sabe (un vínculo del grafo por una cita se
            # quita del texto que la cita).
            "quitable": bool(f.get("vinculo")),
        },
        "documento": {
            "id": None, "numero_completo": numero, "tipo_nombre": f.get("documento") or "Documento recibido",
            "estado": f.get("estado") or "", "asunto": f.get("asunto") or "", "institucion": f.get("remitente") or "",
            "fecha": f.get("fecha_documento") or f.get("fecha") or "",
        },
    }


async def de_documento(sesion: AsyncSession, doc_id: int) -> list[dict]:
    """Las filas de los recibidos vinculados al documento (vacío sin la Mesa de Partes; un fallo de ella se anota y no
    tumba la sección)."""
    r = recibidos()
    if r is None:
        return []
    grafo = await del_grafo(sesion, doc_id)
    try:
        fichas = await r.de_documento(int(doc_id), list(grafo))
    except Exception:  # noqa: BLE001
        log.exception("La Mesa de Partes no dio los recibidos del documento %s", doc_id)
        return []
    return [fila_de_recibido(f, grafo.get(f["id"], "")) for f in fichas]


def campos_de_externo(numero: str, doc_tipo: str, institucion: str, fecha: str, asunto: str) -> dict:
    """Lo que la persona escribió en la ventana, como campos de la ficha de la Mesa de Partes (pura): pisan lo que la
    ficha automática lee; lo vacío no pisa nada. El tipo va delante del número si el número no lo nombra ya."""
    numero, doc_tipo = " ".join((numero or "").split()), " ".join((doc_tipo or "").split())
    if numero and doc_tipo and doc_tipo.lower() not in numero.lower():
        numero = f"{doc_tipo} {numero}"
    return {k: v for k, v in {"documento": numero[:300], "remitente": (institucion or "").strip()[:300],
                              "fecha_documento": (fecha or "").strip()[:10], "asunto": (asunto or "").strip()}.items() if v}


# --- el mismo documento, por su número -------------------------------------------------------------------------

_NUMERO = re.compile(r"0*(\d+)-(\d{4})-([A-Z0-9][A-Z0-9/\-.]*)")


def clave_numero(texto: str) -> tuple | None:
    """La clave de un número de documento para reconocer el mismo documento escrito de dos maneras (pura): sin el tipo,
    los espacios, los ceros a la izquierda ni la puntuación de las siglas. «OFICIO N° 1716-2026-GRA/DREA-UGELHTA-DIR» y
    «Oficio N° 001716-2026-GRA/DREA-UGELHTA-DIR» dan la misma; sin número-año-siglas, None (2026-11-12: la simulación
    del paso de los externos quería registrar otra vez cinco respuestas que ya estaban en la Mesa de Partes, porque solo
    comparaba la huella del archivo y allí entraron desde otra descarga)."""
    m = _NUMERO.search(re.sub(r"\s+", "", (texto or "").upper()))
    if m is None:
        return None
    numero, anio, siglas = m.groups()
    return int(numero), anio, re.sub(r"[^A-Z0-9]", "", siglas)


def sin_externos_repetidos(de_mesa: list[dict], otras: list[dict]) -> list[dict]:
    """`otras` sin los registros externos de antes que son el MISMO documento que un recibido de la Mesa de Partes ya
    vinculado (`de_mesa`), por su número (pura): la respuesta se ve una vez, con su número de registro."""
    claves = {clave_numero(f["recibido"]["documento"]) for f in de_mesa} - {None}
    if not claves:
        return otras
    return [r for r in otras
            if not (r.get("externo") and r.get("relacion_id") and clave_numero(r["documento"]["numero_completo"]) in claves)]


# --- el paso de los registros externos de antes a la Mesa de Partes ---------------------------------------------

def accion_de(tipo: str, archivos: list[dict], ya: dict | None, vinculado: dict | None = None) -> tuple[str, str]:
    """(acción, por qué) para un registro externo de antes (pura). `archivos`: los suyos, con `existe`; `vinculado`: el
    recibido de la Mesa de Partes ya vinculado a ese documento que es el mismo (por su número); `ya`: el que ya está en
    la Mesa de Partes (por la huella de un archivo o por su número) sin vincular. «retirar» (ya está y vinculado: solo
    sale el externo), «vincular» (ya está: se vincula), «registrar» (entra por la Mesa de Partes con sus archivos) o
    «conservar» (queda como está, y por qué)."""
    if vinculado is not None:
        return "retirar", (f"ya está vinculado como {vinculado.get('registro') or 'n.º ' + str(vinculado['id'])}: "
                           "solo sale el registro externo")
    if tipo not in VINCULOS:
        return "conservar", "es un «relacionado», no una respuesta ni un documento al que responde"
    if ya is not None:
        return "vincular", f"ya está en la Mesa de Partes como {ya.get('registro') or 'n.º ' + str(ya['id'])}"
    en_disco = [a for a in archivos if a["existe"]]
    if not archivos:
        return "conservar", "no tiene archivo: la Mesa de Partes registra un documento con su archivo"
    if not en_disco:
        return "conservar", "sus archivos no están en disco"
    return "registrar", f"entra por la Mesa de Partes con {len(en_disco)} archivo{'s' if len(en_disco) != 1 else ''}"


async def plan_externos(sesion: AsyncSession, documento_id: int | None = None) -> list[dict]:
    """La simulación: cada registro externo de `documento_relaciones` (de un documento o de todos), con sus archivos y
    lo que se haría con él. No escribe nada (ni aquí ni en la Mesa de Partes)."""
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios.numeracion import numero_mostrado

    q = select(DocumentoRelacion).where(DocumentoRelacion.destino_id.is_(None)).order_by(DocumentoRelacion.id)
    if documento_id is not None:
        q = q.where(DocumentoRelacion.origen_id == int(documento_id))
    rels = (await sesion.execute(q)).scalars().all()
    if not rels:
        return []
    docs = {d.id: d for d in (await sesion.execute(
        select(Documento).where(Documento.id.in_({r.origen_id for r in rels})))).scalars()}
    adjs: dict[int, list[Adjunto]] = {}
    for a in (await sesion.execute(select(Adjunto).where(Adjunto.relacion_id.in_([r.id for r in rels]))
                                   .order_by(Adjunto.id))).scalars():
        adjs.setdefault(a.relacion_id, []).append(a)
    r = recibidos()
    huellas = {a.sha256 for lista in adjs.values() for a in lista if a.sha256}
    ya_por_huella = await r.por_huellas(huellas) if r is not None and huellas else {}
    # Lo ya vinculado a cada documento (el mismo documento por su número).
    vinculados: dict[int, list[dict]] = {}
    if r is not None:
        for did in {x.origen_id for x in rels}:
            vinculados[did] = await r.de_documento(did, [])
    plan = []
    for rel in rels:
        doc = docs.get(rel.origen_id)
        archivos = []
        for a in adjs.get(rel.id, []):
            ruta = svc_adjuntos.ruta_en_disco(doc, a) if doc is not None else None
            archivos.append({"id": a.id, "nombre": a.nombre_original, "huella": a.sha256 or "",
                             "ruta": str(ruta) if ruta else "", "existe": bool(ruta and ruta.is_file())})
        clave = clave_numero(rel.externo_numero)
        vinculado = next((f for f in vinculados.get(rel.origen_id, [])
                          if clave is not None and clave_numero(f.get("documento") or "") == clave), None)
        ya = next((ya_por_huella[a["huella"]] for a in archivos if a["huella"] in ya_por_huella), None)
        if ya is None and vinculado is None and clave is not None and r is not None:
            # Registrado desde otra descarga u otro escaneo: el mismo número.
            q = f"{clave[0]}-{clave[1]}"
            ya = next((f for f in await r.buscar_para_vincular(q, rel.origen_id, 20)
                       if clave_numero(f.get("documento") or "") == clave), None)
        accion, motivo = (("conservar", "la Mesa de Partes no está montada") if r is None
                          else accion_de(rel.tipo, archivos, ya, vinculado))
        plan.append({
            "relacion_id": rel.id, "documento_id": rel.origen_id,
            "documento": numero_mostrado(doc) if doc is not None else f"(documento {rel.origen_id})",
            "tipo": rel.tipo, "externo": {"numero": rel.externo_numero, "tipo": rel.externo_tipo,
                                          "institucion": rel.externo_institucion, "fecha": rel.externo_fecha,
                                          "asunto": rel.externo_asunto, "nota": rel.nota},
            "archivos": archivos, "accion": accion, "motivo": motivo,
            "recibido": ({"id": (vinculado or ya)["id"], "registro": (vinculado or ya).get("registro") or ""}
                         if (vinculado or ya) else None),
        })
    return plan


async def aplicar_externos(sesion: AsyncSession, usuario, plan: list[dict]) -> list[dict]:
    """Aplica el `plan` de `plan_externos`: «vincular» y «registrar» por «recibidos.v1» (el mismo camino que la ventana
    del documento); hecho eso, el registro externo sale de `documento_relaciones` y sus archivos se apartan en la papelera
    del archivo documental (`.papelera/externos/<documento>/`; no se borran: la Mesa de Partes ya tiene su copia). Lo que
    falla queda como estaba y se dice por qué. → el plan con `resultado` en cada fila. Un commit por registro."""
    from qillqasqa.servicios import bitacora
    from qillqasqa.servicios import papelera

    r = recibidos()
    salida = []
    for item in plan:
        item = dict(item)
        if r is None or item["accion"] not in ("retirar", "vincular", "registrar"):
            item["resultado"] = "sin cambios"
            salida.append(item)
            continue
        try:
            if item["accion"] == "retirar":
                eid = item["recibido"]["id"]
            elif item["accion"] == "vincular":
                await r.vincular_documento(item["recibido"]["id"], item["documento_id"], item["tipo"], usuario.id)
                eid = item["recibido"]["id"]
            else:
                ex = item["externo"]
                hecho = await r.registrar_para_documento(
                    [(a["ruta"], a["nombre"]) for a in item["archivos"] if a["existe"]], item["documento_id"], item["tipo"],
                    usuario.id, campos_de_externo(ex["numero"], ex["tipo"], ex["institucion"], ex["fecha"], ex["asunto"]),
                    ex.get("nota") or "")
                if (hecho.get("duplicado") or {}).get("id"):
                    eid = hecho["duplicado"]["id"]
                    await r.vincular_documento(eid, item["documento_id"], item["tipo"], usuario.id)
                elif not hecho.get("id"):
                    raise ValueError(hecho.get("texto") or "La Mesa de Partes no lo registró.")
                else:
                    eid = hecho["id"]
        except Exception as error:  # noqa: BLE001
            item["resultado"] = f"no se pasó: {error}"
            salida.append(item)
            continue
        # Lo de antes, apartado (no borrado).
        rel = await sesion.get(DocumentoRelacion, item["relacion_id"])
        if rel is not None:
            for a in item["archivos"]:
                adj = await sesion.get(Adjunto, a["id"])
                if adj is not None:
                    await sesion.delete(adj)
            await sesion.delete(rel)
            bitacora.registrar(sesion, item["documento_id"], usuario, "vinculado",
                               f"El registro externo «{item['externo']['numero'] or item['externo']['asunto'][:40]}» pasó "
                               f"a la Mesa de Partes (recibido n.º {eid})")
            await sesion.commit()
            # Los archivos, después del commit: un fallo de la base no deja archivos movidos de filas que siguen.
            destino = papelera.raiz() / "externos" / str(item["documento_id"])
            for a in item["archivos"]:
                if a["existe"] and Path(a["ruta"]).is_file():
                    destino.mkdir(parents=True, exist_ok=True)
                    shutil.move(a["ruta"], destino / f"{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{Path(a['ruta']).name}")
        item["resultado"] = f"en la Mesa de Partes (recibido n.º {eid})"
        salida.append(item)
    return salida
