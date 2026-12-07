"""EL DOCUMENTO PARA LA IA: lo que Qillqa pega debajo de un prompt al copiarlo (2026-10-26, Edison: «que sea fácil
copiar la información del documento junto con el prompt, pegarlo en la IA de su preferencia y pegar el resultado;
el seguimiento también, con sus anexos y adjuntos para mayor contexto y precisión»).

Dos usos, un mismo texto con lo que cada uno necesita:

  revision     — antes de firmar (prompt_20): la identificación, el BLOQUE ACTUAL `documento-administrativo` con las
                 mismas claves que la IA devuelve corregidas, el cuerpo tal como el editor lo tiene (sin guardar
                 incluido: lo manda la web) y el texto de los adjuntos y referencias para cotejar nombres y números.
  seguimiento  — el trámite (prompt_15): la identificación, el documento en Markdown, los DESTINOS (cada destinatario y
                 cada copia con el nombre que la IA debe poner en `destino`, y su cargo si llegó), el firmado, los cargos
                 con su fecha y medio, el expediente en la entidad, las ACTUACIONES YA REGISTRADAS (para no repetirlas),
                 los recibidos y relacionados y el texto de los adjuntos.

Solo lee. El texto de un PDF sale de `pdftotext` (expediente_externo.texto_de), con tope por archivo y en total para
que el prompt no se vuelva inmanejable; una imagen o un Word no aportan texto y se dicen por su nombre.
"""
from __future__ import annotations

import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import Adjunto, Documento, DocumentoRelacion
from qillqasqa.servicios import actuaciones as svc_act
from qillqasqa.servicios import adjuntos as svc_adjuntos
from qillqasqa.servicios import destinos as svc_destinos
from qillqasqa.servicios import expediente_externo
from qillqasqa.servicios import exportar_md

POR_ARCHIVO = 6000
EN_TOTAL = 24000

# Las claves del formato `documento-administrativo` (qillqa/backend/app/esquemas/pegado/documento-administrativo.yml),
# en su orden; las listas se guardan «una por línea» en el formulario.
CLAVES = (
    "destinatario_tratamiento", "destinatario_nombre", "destinatario_cargo", "destinatario_institucion",
    "destinatario_lugar", "para", "de", "asunto", "sumilla_solicito", "referencia", "fecha", "cuerpo", "anexo",
    "con_copia", "organo", "clase_sesion",
)
LISTAS = {"destinatario_nombre", "referencia", "anexo", "con_copia"}
TIPOS_DOCUMENTALES = {"oficio", "oficio_multiple", "carta", "memorando", "informe", "solicitud", "acta"}

_MEDIO = {"mesa_partes": "en mesa de partes", "correo": "por correo", "whatsapp": "por WhatsApp", "presencial": "en persona"}


def tipo_documental(tipo: str) -> str:
    """El tipo del documento en el vocabulario del formato (un tipo propio cae en su familia). Pura."""
    if tipo in TIPOS_DOCUMENTALES:
        return tipo
    if tipo.startswith("oficio_multiple"):
        return "oficio_multiple"
    for t in ("oficio", "memorando", "informe", "solicitud", "carta", "acta"):
        if tipo.startswith(t):
            return t
    return "oficio"


class _Literal(str):
    """Un texto que se vuelca en bloque (`cuerpo: |`), como lo pide el prompt."""


def _literal(dumper: yaml.SafeDumper, valor: _Literal):
    return dumper.represent_scalar("tag:yaml.org,2002:str", str(valor), style="|")


class _Volcador(yaml.SafeDumper):
    pass


_Volcador.add_representer(_Literal, _literal)


def bloque_actual(tipo: str, campos: dict, cuerpo_texto: str) -> str:
    """El bloque `documento-administrativo` con los valores de hoy: la IA lo devuelve con las mismas claves. Pura."""
    datos: dict = {"tipo": "documento-administrativo", "version": 1, "tipo_documental": tipo_documental(tipo)}
    for clave in CLAVES:
        if clave == "cuerpo":
            datos["cuerpo"] = _Literal((cuerpo_texto or "").strip() + "\n")
            continue
        valor = str((campos or {}).get(clave) or "").strip()
        if not valor and clave != "asunto":
            continue
        datos[clave] = [l.strip() for l in valor.splitlines() if l.strip()] if clave in LISTAS else valor
    return yaml.dump(datos, Dumper=_Volcador, allow_unicode=True, sort_keys=False, width=1000)


def destinos(campos: dict) -> list[dict]:
    """Los destinos del documento para el seguimiento (servicios/destinos.py). Pura."""
    return svc_destinos.de_campos(campos)


def lineas_destinos(lista: list[dict], cargos: list[Adjunto]) -> list[str]:
    """Una línea por destino, con su cargo de recepción si llegó (se empareja por la etiqueta). Pura."""
    salida = []
    for d in lista:
        rol = "Destinatario" if d["rol"] == "destinatario" else "Con copia"
        cargo = next((a for a in cargos if svc_destinos.misma_clave(a.etiqueta, d["clave"])
                      and (a.categoria == "recepcion_copia") == (d["rol"] == "copia")), None)
        if cargo is None and d["rol"] == "destinatario" and sum(x["rol"] == "destinatario" for x in lista) == 1:
            cargo = next((a for a in cargos if a.categoria == "recepcion"), None)
        detalle = " · ".join(x for x in (d.get("cargo"), d.get("entidad")) if x)
        if cargo is not None:
            recibido = f"cargo del {_fecha(cargo.fecha_recepcion) or 'día sin fecha'} {_MEDIO.get(cargo.medio, '')}".rstrip()
        elif d.get("devuelve_cargo") is False:
            recibido = "no devuelve cargo"
        else:
            recibido = "sin cargo todavía"
        salida.append(f"- {rol}: destino «{d['clave']}»{f' ({detalle})' if detalle else ''}: {recibido}")
    return salida


def lineas_actuaciones(actuaciones: list[dict]) -> list[str]:
    """Las actuaciones vivas, la más antigua primero, con lo que sirve para no repetirlas. Pura."""
    salida = []
    for a in sorted((x for x in actuaciones if not x.get("retirada")), key=lambda x: (x.get("fecha") or "", x.get("id") or 0)):
        extra = " · ".join(x for x in (
            f"destino «{a['destino']}»" if a.get("destino") else "", a.get("oficina") or "",
            f"código {a['codigo']}" if a.get("codigo") else "", "por confirmar" if not a.get("confirmada", True) else "") if x)
        salida.append(f"- {a.get('fecha') or ''} · {a.get('clase') or 'nota'} · {a.get('texto') or ''}{f' ({extra})' if extra else ''}")
    return salida


def linea_plazo(p: dict) -> str:
    """El plazo que el despacho registró, en una línea y solo con lo que tiene (2026-11-12: activado a mano, sin norma ni
    fechas, salía «-  :  días desde , vence»); '' si no hay plazo. Pura."""
    from qillqasqa.servicios.plazos import PLAZO_PEDIDO

    if not p or p.get("activo") is False:
        return "- desactivado a mano: no proponga plazo" if p and p.get("activo") is False else ""
    norma = " ".join(x for x in (str(p.get("norma") or ""), str(p.get("articulo") or "")) if x)
    dias = p.get("dias") or (PLAZO_PEDIDO if p.get("activo") else None)
    partes = [f"{norma}:" if norma else ("activado a mano:" if p.get("activo") else ""),
              f"{dias} días hábiles" if dias else "",
              f"desde {p['desde']}" if p.get("desde") else "desde la recepción (la fecha del cargo)",
              f"vence {p['vence']}" if p.get("vence") else ""]
    return "- " + " ".join(x for x in partes if x)


def _fecha(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if len(iso or "") >= 10 else ""


async def _adjuntos(sesion: AsyncSession, doc: Documento, categorias: tuple[str, ...]) -> list[Adjunto]:
    return list((await sesion.execute(
        select(Adjunto).where(Adjunto.documento_id == doc.id, Adjunto.categoria.in_(categorias)).order_by(Adjunto.id)
    )).scalars().all())


def _textos(doc: Documento, adjuntos: list[Adjunto]) -> list[str]:
    """Cada adjunto con su texto (PDF) o solo su nombre, con los topes de largo."""
    partes, usado = [], 0
    titulo = {"": "Adjunto", "respuesta": "Respuesta recibida", "recepcion": "Cargo de recepción",
              "recepcion_copia": "Cargo de recepción de una copia"}
    for a in adjuntos:
        nombre = a.etiqueta or a.nombre_original
        cabeza = f"### {titulo.get(a.categoria, 'Archivo')}: {nombre}"
        ruta = svc_adjuntos.ruta_en_disco(doc, a)
        texto = expediente_externo.texto_de(ruta, 5).strip() if ruta else ""
        if not texto:
            partes.append(f"{cabeza}\n(sin texto legible: imagen, escaneo o archivo que no es PDF)")
            continue
        resto = EN_TOTAL - usado
        if resto <= 0:
            partes.append(f"{cabeza}\n(se omite su texto: el prompt ya es largo)")
            continue
        corte = texto[:min(POR_ARCHIVO, resto)]
        usado += len(corte)
        aviso = "\n[…texto recortado]" if len(corte) < len(texto) else ""
        partes.append(f"{cabeza}\n{corte}{aviso}")
    return partes


async def _relacionados(sesion: AsyncSession, doc: Documento) -> list[str]:
    filas = (await sesion.execute(
        select(DocumentoRelacion).where(DocumentoRelacion.origen_id == doc.id).order_by(DocumentoRelacion.id)
    )).scalars().all()
    lineas = []
    for r in filas:
        if r.destino_id:
            destino = await sesion.get(Documento, r.destino_id)
            asunto = str((destino.campos or {}).get("asunto") or "") if destino else ""
            lineas.append(f"- {r.tipo}: documento de la entidad {r.destino_id}{f' — {asunto}' if asunto else ''}")
        else:
            datos = " · ".join(x for x in (r.externo_tipo, r.externo_numero, r.externo_institucion,
                                           _fecha(r.externo_fecha), r.externo_asunto) if x)
            lineas.append(f"- {'nos respondió' if r.tipo == 'respondido' else r.tipo}: {datos}")
    return lineas


async def contexto(
    sesion: AsyncSession,
    doc: Documento,
    *,
    para: str,
    numero: str,
    tipo_nombre: str,
    campos: dict | None = None,
    cuerpo_texto: str | None = None,
) -> str:
    """El texto que va debajo del prompt. `campos` y `cuerpo_texto` son los del editor (lo no guardado cuenta); sin
    ellos, lo guardado."""
    campos = dict(campos if campos is not None else (doc.campos or {}))
    partes = [
        "---",
        "# Documento copiado desde Qillqa",
        "",
        f"- Tipo: {tipo_nombre}",
        f"- Número: {numero or 'borrador, todavía sin número (lo pone el sistema al generar)'}",
        f"- Estado: {doc.estado}",
    ]
    if doc.expediente_entidad:
        partes.append(f"- Expediente en la entidad: {doc.expediente_entidad}")

    if para == "revision":
        texto = cuerpo_texto if cuerpo_texto is not None else exportar_md.cuerpo_a_md(doc.cuerpo)
        partes += [
            "",
            "## Bloque actual (devuélvalo corregido, con estas mismas claves)",
            "",
            "```yaml",
            bloque_actual(doc.tipo, campos, texto).rstrip(),
            "```",
        ]
        adjuntos = await _adjuntos(sesion, doc, ("",))
    else:
        partes += ["", "## El documento", "", exportar_md.documento_a_md(campos, doc.cuerpo, numero_completo=numero).strip()]
        entrega = await _adjuntos(sesion, doc, ("firmado", "recepcion", "recepcion_copia"))
        lista = destinos(campos)
        if lista:
            partes += ["", "## Destinos (el seguimiento de cada uno es independiente; use este nombre en `destino`)", "",
                       *lineas_destinos(lista, [a for a in entrega if a.categoria != "firmado"])]
        partes += ["", "## Entrega", "", f"- Firmado: {'sí' if any(a.categoria == 'firmado' for a in entrega) else 'todavía no'}"]
        for a in (x for x in entrega if x.categoria in ("recepcion", "recepcion_copia")):
            cuando = _fecha(a.fecha_recepcion) or (a.subido_en.strftime("%d/%m/%Y") + " (fecha de subida)" if a.subido_en else "")
            quien = f" — {a.etiqueta}" if a.etiqueta else ""
            de = " de la copia" if a.categoria == "recepcion_copia" else ""
            partes.append(f"- Cargo{de}{quien}: recibido el {cuando} {_MEDIO.get(a.medio, '')}".rstrip())
        registradas = lineas_actuaciones(await svc_act.listar(sesion, f"doc:{doc.id}"))
        partes += ["", "## Actuaciones ya registradas (no las repita; lo que la fuente cuente de nuevo va a `descartados`)", "",
                   *(registradas or ["- ninguna"])]
        plazo = linea_plazo(doc.plazo_legal or {})
        if plazo:
            partes += ["", "## Plazo legal registrado", "", plazo]
        relacionados = await _relacionados(sesion, doc)
        if relacionados:
            partes += ["", "## Documentos recibidos y relacionados", "", *relacionados]
        adjuntos = await _adjuntos(sesion, doc, ("", "respuesta", "recepcion"))

    textos = _textos(doc, adjuntos)
    if textos:
        partes += ["", "## Adjuntos y referencias (su texto, para cotejar)", "", "\n\n".join(textos)]
    return "\n".join(partes).rstrip() + "\n"
