"""Actuaciones del seguimiento (2026-10-12; `docs/plataforma/propuesta-automatizacion.md` §3.6):
lo que pasa entre los hitos fijos del trámite de un documento propio (`doc:N`) o en la
atención de un recibido (`entrada:M`): una llamada, una reiteración, un compromiso de la
entidad, una respuesta, una derivación. Tabla `actuaciones` (`backend/app/modelos.py`).

`origen` dice quién la trajo: 'persona' (escrita a mano), 'pegado' (del resultado de un
prompt; no cuenta hasta que alguien la confirma) o 'sistema'. Nada se borra: `retirada_en`.
Las reglas puras (deduplicar, ordenar) se prueban en `backend/tests/test_actuaciones.py`.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import Actuacion
from tiqsi.puertos import Usuario
from qillqasqa.servicios.lectura_documental import normalizar, similitud

# La ruta del documento (2026-11-07): además de lo de siempre, que la entidad lo RECIBIÓ (su cargo), que lo REGISTRÓ en su
# mesa de partes (con su código), que está EN ATENCIÓN en una oficina y que se CONSULTÓ su estado. `respuesta` es que la
# entidad respondió; que la respuesta llegó a la entidad lo dice la Mesa de Partes.
CLASES = ("envio", "recepcion", "registro", "derivacion", "atencion", "consulta", "reiteracion", "llamada", "reunion",
          "respuesta", "compromiso", "nota")
ETIQUETA_CLASE = {
    "envio": "Envío", "recepcion": "Recibido por la entidad", "registro": "Registrado en su mesa de partes",
    "derivacion": "Derivación", "atencion": "En atención", "consulta": "Consulta del estado", "reiteracion": "Reiteración",
    "llamada": "Llamada", "reunion": "Reunión", "respuesta": "Respuesta", "compromiso": "Compromiso", "nota": "Nota",
}
# Las clases que mueven el documento por la ruta (las demás se anotan pero no cambian dónde está).
ETAPAS = ("envio", "recepcion", "registro", "derivacion", "atencion", "respuesta")
ORIGENES = ("persona", "pegado", "sistema")


def mismo_destino(a: str, b: str) -> bool:
    """¿Las dos actuaciones son del mismo destinatario o copia? Si una no lo dice (anterior al 2026-11-12 o del documento
    entero), no las separa; si las dos lo dicen, uno debe contener al otro sin tildes ni mayúsculas. Pura."""
    na, nb = normalizar(a or ""), normalizar(b or "")
    return not na or not nb or na in nb or nb in na


def parecida(a: dict, b: dict) -> bool:
    """Dos actuaciones son la misma si son del mismo destino, coinciden en fecha y clase y su texto se parece
    (Jaccard ≥ 0,4: ya coinciden fecha y clase) o uno contiene al otro. Con el mismo código de la entidad y del mismo
    destino, misma fecha y clase bastan (dos avisos del mismo hecho, redactados distinto). Pura."""
    if (a.get("fecha") or "") != (b.get("fecha") or "") or (a.get("clase") or "nota") != (b.get("clase") or "nota"):
        return False
    if not mismo_destino(a.get("destino") or "", b.get("destino") or ""):
        return False
    ca, cb = normalizar(a.get("codigo") or "").replace(" ", ""), normalizar(b.get("codigo") or "").replace(" ", "")
    oa, ob = normalizar(a.get("oficina") or ""), normalizar(b.get("oficina") or "")
    if ca and ca == cb and (not oa or not ob or oa == ob):
        return True
    ta, tb = normalizar(a.get("texto") or ""), normalizar(b.get("texto") or "")
    if not ta or not tb:
        return ta == tb
    return ta in tb or tb in ta or similitud(ta, tb) >= 0.4


def deduplicar(propuestas: list[dict], existentes: list[dict]) -> list[dict]:
    """Cada propuesta con `estado`: 'nuevo', 'igual' (ya está registrada) o 'retirada' (alguien ya la apartó: se
    propone sin marcar) y, si no es nueva, `existente_id`. Entre las propuestas mismas también se quita lo
    repetido. `existentes` puede traer las retiradas (`retirada: True`). Pura."""
    salida: list[dict] = []
    vistas: list[dict] = []
    vivas = [e for e in existentes if not e.get("retirada")]
    retiradas = [e for e in existentes if e.get("retirada")]
    for p in propuestas:
        igual = next((e for e in vivas if parecida(p, e)), None)
        apartada = None if igual else next((e for e in retiradas if parecida(p, e)), None)
        if igual is None and any(parecida(p, v) for v in vistas):
            continue
        vistas.append(p)
        previa = igual or apartada
        salida.append({**p, "estado": "igual" if igual else ("retirada" if apartada else "nuevo"),
                       "existente_id": previa.get("id") if previa else None})
    return salida


def como_dict(a: Actuacion, nombres: dict[int, str] | None = None) -> dict:
    nombres = nombres or {}
    return {
        "id": a.id, "entidad": a.entidad, "fecha": a.fecha, "clase": a.clase, "clase_texto": ETIQUETA_CLASE.get(a.clase, a.clase),
        "texto": a.texto, "fuente": a.fuente, "origen": a.origen,
        "confirmada": a.confirmada_por is not None or a.origen != "pegado",
        "confirmada_por": nombres.get(a.confirmada_por or 0, ""), "creado_por": nombres.get(a.creado_por or 0, ""),
        "creado_en": a.creado_en.isoformat() if a.creado_en else None, "pegado_id": a.pegado_id,
        "oficina": getattr(a, "oficina", "") or "", "funcionario": getattr(a, "funcionario", "") or "",
        "codigo": getattr(a, "codigo", "") or "", "enlace": getattr(a, "enlace", "") or "",
        "destino": getattr(a, "destino", "") or "", "retirada": a.retirada_en is not None,
    }


async def listar(sesion: AsyncSession, entidad: str, *, con_retiradas: bool = False) -> list[dict]:
    """Las actuaciones de `entidad`, la más reciente primero; las retiradas solo si se piden (para no volver a
    proponer como nueva una que alguien ya apartó)."""
    consulta = select(Actuacion).where(Actuacion.entidad == entidad)
    if not con_retiradas:
        consulta = consulta.where(Actuacion.retirada_en.is_(None))
    filas = (await sesion.execute(consulta.order_by(Actuacion.fecha.desc(), Actuacion.id.desc()))).scalars().all()
    ids = {a.creado_por for a in filas} | {a.confirmada_por for a in filas}
    ids.discard(None)
    from qillqasqa import puertos

    nombres = await puertos.nombres_de(ids) if ids else {}   # las cuentas, por «identidad.v1» (Q4c)
    return [como_dict(a, nombres) for a in filas]


def crear(sesion: AsyncSession, *, entidad: str, fecha: str, clase: str, texto: str, fuente: str = "",
          origen: str = "persona", usuario: Usuario | None = None, pegado_id: int | None = None,
          oficina: str = "", funcionario: str = "", codigo: str = "", enlace: str = "", destino: str = "") -> Actuacion:
    """Añade la actuación (sin commit). Una de origen 'persona' nace confirmada por quien la escribe."""
    a = Actuacion(
        entidad=entidad, fecha=(fecha or "")[:10], clase=clase if clase in CLASES else "nota", texto=(texto or "").strip(),
        fuente=(fuente or "").strip()[:200], origen=origen if origen in ORIGENES else "persona",
        creado_por=usuario.id if usuario else None, pegado_id=pegado_id,
        oficina=(oficina or "").strip()[:300], funcionario=(funcionario or "").strip()[:300], codigo=(codigo or "").strip()[:120],
        enlace=enlace_valido(enlace), destino=(destino or "").strip()[:300],
    )
    if origen == "persona" and usuario:
        a.confirmada_por, a.confirmada_en = usuario.id, datetime.now(timezone.utc)
    sesion.add(a)
    return a


def confirmar(a: Actuacion, usuario: Usuario) -> None:
    a.confirmada_por, a.confirmada_en = usuario.id, datetime.now(timezone.utc)


def retirar(a: Actuacion) -> None:
    a.retirada_en = datetime.now(timezone.utc)


def fecha_movimiento(actuaciones: list[dict]) -> str:
    """La fecha desde la que el documento está donde está: la última derivación o envío; si no hay,
    la última actuación (antes en servicios/redaccion_chat.py; Qillqasqa Q4a)."""
    fechas = sorted((a.get("fecha") or "" for a in actuaciones if a.get("clase") in ("derivacion", "envio")), reverse=True)
    fechas = fechas or sorted((a.get("fecha") or "" for a in actuaciones), reverse=True)
    return next((f for f in fechas if f), "")


def enlace_valido(enlace: str) -> str:
    """Solo un enlace http(s) se guarda (el de la mesa de partes de la entidad para consultar el trámite); lo demás, vacío."""
    e = (enlace or "").strip()[:500]
    return e if e.lower().startswith(("https://", "http://")) and " " not in e else ""


def ruta(actuaciones: list[dict], hoy: str) -> dict:
    """La RUTA del documento a partir de sus actuaciones confirmadas (pura; 2026-11-07): las etapas en orden de fecha, con
    los días que duró cada una (hasta la siguiente o hasta hoy), dónde está ahora (la última etapa), los códigos y enlaces
    que dio la entidad y cuánto lleva sin novedades. Nada se supone: sin actuaciones, `sin_informacion`."""
    from datetime import date

    def dia(s: str):
        try:
            return date.fromisoformat((s or "")[:10])
        except ValueError:
            return None

    pasos = sorted((a for a in actuaciones if a.get("confirmada", True) and a.get("clase") in ETAPAS and dia(a.get("fecha", ""))),
                   key=lambda a: (a["fecha"], ETAPAS.index(a["clase"]), a.get("id") or 0))
    h = dia(hoy)
    etapas = []
    for i, a in enumerate(pasos):
        fin = dia(pasos[i + 1]["fecha"]) if i + 1 < len(pasos) else h
        inicio = dia(a["fecha"])
        etapas.append({"clase": a["clase"], "etiqueta": ETIQUETA_CLASE.get(a["clase"], a["clase"]), "fecha": a["fecha"],
                       "oficina": a.get("oficina", ""), "funcionario": a.get("funcionario", ""), "codigo": a.get("codigo", ""),
                       "texto": a.get("texto", ""), "fuente": a.get("fuente", ""),
                       "dias": (fin - inicio).days if fin and inicio else None, "actual": i == len(pasos) - 1})
    ultima_novedad = max((a.get("fecha", "") for a in actuaciones if a.get("confirmada", True)), default="")
    return {
        "etapas": etapas,
        "actual": etapas[-1] if etapas else None,
        "respondido": any(e["clase"] == "respuesta" for e in etapas),
        "codigos": sorted({a.get("codigo") for a in actuaciones if a.get("codigo")}),
        "enlaces": sorted({a.get("enlace") for a in actuaciones if a.get("enlace")}),
        "dias_total": (h - dia(etapas[0]["fecha"])).days if etapas and h and dia(etapas[0]["fecha"]) else None,
        "dias_sin_novedad": (h - dia(ultima_novedad)).days if ultima_novedad and h and dia(ultima_novedad) else None,
        "sin_informacion": not etapas,
    }
