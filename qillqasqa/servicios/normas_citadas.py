"""Las normas que cita el documento que se redacta, con lo que Inteligencia Legislativa sabe de cada una (2026-11-14,
Edison: al redactar sobre una norma, «la Ley de Presupuesto, la Ley Universitaria u otra», ofrecer ir a ver sus
estudios, análisis, cuadernos y vigencia).

Qillqasqa no detecta normas por su cuenta: junta el texto de los campos y el del cuerpo (`referencias.texto_plano`) y
las normas que el editor ya enlazó (sus nodos «referencia» de tipo norma, con la clave del Mapa de `clave_norma`), y se
los pasa a «normas.v1».citadas, que las halla con la detección del análisis de Yachay y responde con la vigencia, la
alerta y las cuentas, con el rol de la cuenta. Sin Inteligencia Legislativa (Qillqasqa sola), `disponible` es False y la
web no muestra el panel. Solo lee.
"""
from __future__ import annotations

import logging

from qillqasqa.servicios import referencias as ref

log = logging.getLogger(__name__)

MAX_TEXTO = 200_000


def _textos(valor, salida: list[str]) -> None:
    """Las cadenas de un campo, también dentro de listas y tablas (los destinatarios, las filas de un cuadro)."""
    if isinstance(valor, str):
        if valor.strip():
            salida.append(valor)
    elif isinstance(valor, dict):
        for v in valor.values():
            _textos(v, salida)
    elif isinstance(valor, (list, tuple)):
        for v in valor:
            _textos(v, salida)


def texto_y_claves(campos: dict | None, cuerpo) -> tuple[str, list[str]]:
    """(el texto de los campos y del cuerpo, las claves del Mapa de las normas enlazadas en el cuerpo). Puro."""
    trozos: list[str] = []
    _textos(campos or {}, trozos)
    if isinstance(cuerpo, str):
        trozos.append(cuerpo)
    elif cuerpo:
        trozos.append(ref.texto_plano(cuerpo))
    claves = [r["id"] for r in ref.extraer(cuerpo) if r.get("tipo") == "norma"] if isinstance(cuerpo, (dict, list)) else []
    return "\n".join(trozos)[:MAX_TEXTO], claves


async def de_documento(campos: dict | None, cuerpo, usuario_id: int) -> dict:
    """{disponible, normas: [...]} (las filas como las da «normas.v1».citadas)."""
    from qillqasqa.servicios.personal import opcional

    normas = opcional("normas.v1")
    citadas = getattr(normas, "citadas", None) if normas is not None else None
    if citadas is None:
        return {"disponible": False, "normas": []}
    texto, claves = texto_y_claves(campos, cuerpo)
    if not texto.strip() and not claves:
        return {"disponible": True, "normas": []}
    try:
        r = await citadas(texto, claves, usuario_id=usuario_id)
    except ValueError as e:   # un rechazo del contrato, con su mensaje para la persona
        return {"disponible": True, "normas": [], "error": str(e)}
    except Exception:  # noqa: BLE001: Inteligencia Legislativa caída no deja sin editor al documento
        log.warning("No se pudo consultar las normas citadas en Yachay.", exc_info=True)
        return {"disponible": True, "normas": [], "error": "Yachay no respondió."}
    return {"disponible": True, "normas": list((r or {}).get("normas") or [])}
