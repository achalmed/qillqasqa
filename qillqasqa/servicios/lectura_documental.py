"""Lo que Gestión documental lee de un texto (Qillqasqa Q4c, 2026-10-21): normalizar y comparar textos, la fecha, el
asunto y la referencia rotulados, y el día de hoy en la zona de la entidad. Lo usan la importación de un Word, las
actuaciones, la Semana de representación y las Estadísticas.

Es una copia de lo que usa de servicios/lectura.py (de la plataforma), como la de la Mesa de Partes
(servicios/entradas.py): tests/test_fronteras.py comprueba que cada definición sea IDÉNTICA (un cambio va a las tres).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime


def hoy_local() -> str:
    """AAAA-MM-DD de hoy en la zona de la entidad (ZONA_HORARIA); la del servidor si la zona no se conoce."""
    from zoneinfo import ZoneInfo

    from qillqasqa.config import config

    try:
        return datetime.now(ZoneInfo(config.zona_horaria)).date().isoformat()
    except Exception:  # zona desconocida: la del servidor
        return date.today().isoformat()


def normalizar(texto: str) -> str:
    """minúsculas, sin tildes ni signos, espacios simples."""
    t = unicodedata.normalize("NFKD", (texto or "").replace("º", "°")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def _espacios(texto: str) -> str:
    return re.sub(r"\s+", " ", texto or "").strip()


MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "setiembre": 9, "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}


_RE_FECHA_LARGA = re.compile(
    r"\b(\d{1,2})\s*(?:de\s+)?(" + "|".join(MESES) + r")\s+(?:de[l]?\s+)?(\d{4})\b", re.I
)


_RE_FECHA_CORTA = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")


_RE_FECHA_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


def _fecha_valida(a: int, m: int, d: int) -> str:
    try:
        f = date(a, m, d)
    except ValueError:
        return ""
    return f.isoformat() if 2000 <= a <= 2100 else ""


def extraer_fecha(texto: str) -> str:
    """Fecha del documento (AAAA-MM-DD): la escrita «3 de octubre de 2026» (la del
    encabezado, «Lima, 3 de octubre de 2026») antes que la numérica «03/10/2026», que
    suele ser un sello de recepción. Solo se mira el principio del documento."""
    cabeza = unicodedata.normalize("NFC", (texto or "")[:4000])
    for m in _RE_FECHA_LARGA.finditer(cabeza):
        f = _fecha_valida(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1)))
        if f:
            return f
    for m in _RE_FECHA_CORTA.finditer(cabeza):
        f = _fecha_valida(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if f:
            return f
    for m in _RE_FECHA_ISO.finditer(cabeza):
        f = _fecha_valida(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if f:
            return f
    return ""


# Rótulos que cortan un campo de varias líneas (el asunto acaba donde empieza la referencia).
_RE_ROTULO = re.compile(
    r"^\s*(asunto|referencia|ref\b|ref\.|se[nñ]or|se[nñ]ora|se[nñ]ores|de\s*:|para\s*:|fecha\s*:|anexo|adj|"
    r"presente|me\s+dirijo|tengo\s+el\s+agrado|es\s+grato|por\s+medio|mediante\s+el\s+presente|de\s+mi\s+consideraci)",
    re.I,
)


def _campo_rotulado(texto: str, rotulo: str, maximo: int = 600) -> str:
    """El valor de un rótulo «ASUNTO : …» y sus líneas de continuación (hasta una línea
    en blanco, otro rótulo o tres líneas)."""
    lineas = (texto or "").splitlines()
    # El rótulo puede no abrir la línea: pdftotext pega «Presente.- ASUNTO: …» en una sola
    # («Presente.ASUNTO: Solicito…»); se admite tras un signo de cierre (auditoría 2026-10-10, RC-01).
    patron = re.compile(rf"^(?:\s*|.*?[.\-–:;]\s*)(?:{rotulo})\s*[:.\-–]?\s*(.*)$", re.I)
    for i, linea in enumerate(lineas):
        m = patron.match(linea)
        if not m:
            continue
        partes = [m.group(1).strip()]
        for sig in lineas[i + 1:i + 4]:
            if not sig.strip() or _RE_ROTULO.match(sig):
                break
            partes.append(sig.strip())
        valor = _espacios(" ".join(p for p in partes if p)).strip(" :.-–")
        if valor:
            return valor[:maximo]
    return ""


def extraer_asunto(texto: str) -> str:
    return _campo_rotulado(texto, r"asunto")


def extraer_referencia(texto: str) -> str:
    return _campo_rotulado(texto, r"referencia|ref\.?", maximo=400)


def similitud(a: str, b: str) -> float:
    """Jaccard de palabras significativas (≥ 4 letras): 1 = mismo asunto."""
    pa = {p for p in normalizar(a).split() if len(p) >= 4}
    pb = {p for p in normalizar(b).split() if len(p) >= 4}
    if not pa or not pb:
        return 0.0
    return len(pa & pb) / len(pa | pb)
