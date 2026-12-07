"""qillqasqa/servicios/destinatario_vinculo.py — a qué ficha del Directorio se dirige un documento (auditoría de
integraciones, pendiente 2; 2026-11-12; qillqa docs/decisiones.md §Integraciones entre módulos).

El destinatario se escribe como texto (`destinatario_nombre`, `destinatario_institucion`) y antes cada pantalla lo
reconocía a su manera. Ahora, al elegirlo del Directorio en el formulario, se guardan además cuatro campos ocultos:

- `destinatario_persona_id` y `destinatario_persona_texto` (el nombre tal como quedó escrito al elegirla);
- `destinatario_institucion_id` y `destinatario_institucion_texto` (la entidad tal como quedó escrita).

Un número vale solo mientras el texto del documento siga diciendo lo que decía al elegirlo (sin mayúsculas, tildes ni
espacios de sobra): cualquier camino que cambie el nombre (escribir a mano, el modo Word, pegar, la API) deja el número
sin efecto sin tener que borrarlo, y entonces se vuelve a reconocer por el texto. Con varios destinatarios no hay número.
Puro.
"""
from __future__ import annotations

import unicodedata

CLAVES = ("destinatario_persona_id", "destinatario_persona_texto", "destinatario_institucion_id",
          "destinatario_institucion_texto")


def plano(texto) -> str:
    t = unicodedata.normalize("NFKD", str(texto or ""))
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).lower().split())


def _numero(valor) -> int | None:
    v = str(valor or "").strip()
    return int(v) if v.isdigit() and int(v) > 0 else None


def vinculo(campos: dict | None) -> tuple[int | None, int | None]:
    """(persona_id, institucion_id) que siguen valiendo para el destinatario del documento; None donde no hay."""
    c = campos or {}
    nombre = str(c.get("destinatario_nombre") or "").strip()
    if "\n" in nombre:
        return None, None
    persona = _numero(c.get("destinatario_persona_id"))
    if persona is not None and not (nombre and plano(nombre) == plano(c.get("destinatario_persona_texto"))):
        persona = None
    institucion = _numero(c.get("destinatario_institucion_id"))
    texto = plano(c.get("destinatario_institucion_texto"))
    # La entidad va en su campo o, si el destinatario es la institución misma, en el nombre.
    if institucion is not None and not (texto and texto in (plano(c.get("destinatario_institucion")), plano(nombre))):
        institucion = None
    return persona, institucion
