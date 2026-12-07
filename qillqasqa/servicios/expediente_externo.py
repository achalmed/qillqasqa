"""N.º de expediente que la entidad destinataria dio a un documento (Edison 2026-10-08:
«identificar el número de expediente para hacer seguimiento al documento y agregarlo al
sistema de forma automática»).

Cada mesa de partes lo llama distinto —expediente, registro, hoja de ruta, CUT, trámite— y lo
imprime en el cargo o la constancia de recepción que devuelve. Aquí se lee de ese texto
(`pdftotext` del cargo) y se guarda en `documentos.expediente_entidad`; quien sigue el trámite
lo ve y lo corrige a mano si hiciera falta.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

# «Expediente N.° 2026-0012345», «EXP. N° 12345-2026», «N.° de registro: 000123», «Hoja de
# ruta: HR-2026-00045», «CUT N° 123456-2026», «Trámite N.° …», «Código de seguimiento: AB12CD».
_ROTULO = (
    r"(?:n(?:[.°º]+|ro\.?|úmero)\s*(?:de\s+)?)?"
    r"(?:expediente|exp\.?|registro|reg\.?|hoja\s+de\s+ruta|h\.?\s*r\.?|c\.?u\.?t\.?|tr[aá]mite|"
    r"documento\s+de\s+tr[aá]mite|c[oó]digo\s+de\s+(?:seguimiento|consulta|tr[aá]mite)|"
    r"n[uú]mero\s+de\s+(?:expediente|registro|tr[aá]mite))"
)
_NUMERO = r"([A-Z]{0,6}[-\s]?\d[\dA-Z]*(?:[-/.]\d[\dA-Z]*){0,3})"
_PATRON = re.compile(
    _ROTULO + r"\s*(?:n(?:[.°º]+|ro\.?)\s*)?[:#]?\s*" + _NUMERO,
    re.I,
)


def _plano(t: str) -> str:
    return re.sub(r"\s+", "", t or "").lower()


def detectar(texto: str, propio: str = "") -> str:
    """El primer número de expediente que aparece en el texto del cargo, o ''. Se salta el que ya figura en
    `propio` —el texto del documento y de sus adjuntos—: ese es de una referencia, no el que dio la entidad."""
    ya = _plano(propio)
    for m in _PATRON.finditer(texto or ""):
        numero = re.sub(r"\s+", "", m.group(1)).strip(".-/")
        if ya and numero.lower() in ya:
            continue
        # Un año suelto, una fecha o un número de una cifra no son expedientes.
        if len(re.sub(r"\D", "", numero)) < 4 or re.fullmatch(r"(19|20)\d{2}", numero):
            continue
        if re.fullmatch(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}", numero):
            continue
        return numero[:120]
    return ""


_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "se(?:p)?tiembre", "octubre",
          "noviembre", "diciembre")
_FECHA_NUM = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](20\d{2})\b")
_FECHA_LARGA = re.compile(r"\b(\d{1,2})\s+de\s+(" + "|".join(_MESES) + r")\s+(?:de|del)\s+(20\d{2})\b", re.I)


def detectar_fecha(texto: str) -> str:
    """La fecha (ISO) en que la entidad recibió el documento, del texto del cargo, o ''. Primero la que sigue a
    «recibido / recepción / fecha»; si no, la primera fecha válida (2026-10-26: el plazo corre desde ahí)."""
    from datetime import date

    def iso(d: str, m: str, a: str) -> str:
        try:
            return date(int(a), int(m), int(d)).isoformat()
        except ValueError:
            return ""

    def fechas(t: str) -> list[tuple[int, str]]:
        out = [(f.start(), iso(f.group(1), f.group(2), f.group(3))) for f in _FECHA_NUM.finditer(t)]
        for f in _FECHA_LARGA.finditer(t):
            mes = next(i for i, m in enumerate(_MESES, 1) if re.fullmatch(m, f.group(2), re.I))
            out.append((f.start(), iso(f.group(1), str(mes), f.group(3))))
        return sorted((p, v) for p, v in out if v)

    texto = texto or ""
    for r in re.finditer(r"recib|recepci|fecha", texto, re.I):
        cerca = fechas(texto[r.start():r.start() + 120])
        if cerca:
            return cerca[0][1]
    todas = fechas(texto)
    return todas[0][1] if todas else ""


def texto_de(ruta: Path, paginas: int = 3) -> str:
    """El texto de las primeras páginas de un PDF con capa de texto (0 = todas); '' si no lo es o no se puede leer."""
    if ruta.suffix.lower() != ".pdf" or not ruta.exists():
        return ""
    try:
        return subprocess.run(
            ["pdftotext", "-layout", *(["-l", str(paginas)] if paginas else []), str(ruta), "-"],
            capture_output=True, text=True, timeout=20, check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def lo_agregado(texto: str, propio: str) -> str:
    """Las líneas del cargo que NO están en el documento: el sello, la firma de recibido, la hora. Un cargo con capa de
    texto suele ser el mismo oficio más el sello; leer el oficio entero confundía su fecha y los expedientes que cita
    en la referencia con los de la recepción (2026-10-26: «05HHN2-93127… y era un oficio de prueba, no un cargo»)."""
    if not propio:
        return texto or ""
    ya = {_plano(l) for l in propio.splitlines() if _plano(l)}
    return "\n".join(l for l in (texto or "").splitlines() if _plano(l) not in ya)


def leer_cargo(ruta: Path, propio: str = "") -> dict:
    """Lo que un cargo dice de sí (2026-10-26, la ventanita al subirlo): {expediente, fecha_recepcion}. `propio` es el
    texto del documento y de sus adjuntos: lo que ya estaba ahí no es del sello."""
    texto = lo_agregado(texto_de(ruta), propio)
    return {"expediente": detectar(texto, propio), "fecha_recepcion": detectar_fecha(texto)}


def de_archivo(ruta: Path, propio: str = "") -> str:
    """Lee el número de un PDF (con capa de texto). Una imagen o un escaneo sin texto no dan
    nada: queda para escribirlo a mano."""
    return detectar(lo_agregado(texto_de(ruta), propio), propio)
