"""¿Este PDF es de verdad el documento firmado? (Edison 2026-10-08: «no se debe permitir subir
cualquier PDF a la sección de documentos firmados… validar que correspondan realmente al
documento generado y firmado»).

Cuatro comprobaciones, todas sin dependencias nuevas (bytes del PDF + poppler):

1. Es un PDF (empieza por ``%PDF-``), no una foto ni un Word.
2. El nombre es el del firmador: Firma Perú / ReFirma devuelven ``<nombre>[R].pdf``; y el
   nombre lleva el código del documento (``OF-0127-2026-2027``), que es como Qillqa lo
   descarga. Un ``FIRM-…`` (el nombre que Qillqa ya le dio) también vale.
3. Trae una firma digital incrustada (diccionario ``/Sig`` con ``/ByteRange``: PAdES). No se
   verifica la cadena de certificados, solo que la firma exista.
4. Corresponde al PDF generado: mismas páginas y el texto del generado presente en el firmado
   (la firma añade un sello visible, así que se mide cuánto del generado aparece, no al revés).
5. Es la versión VIGENTE (2026-12-11, el oficio múltiple 0019): se corrigieron los destinatarios de un
   documento ya firmado, la secretaria volvió a firmar el PDF de antes, que seguía en su carpeta, y entró:
   quitar un destinatario no baja la coincidencia del 85 %. El firmador no reescribe el PDF, añade la firma
   al final, así que lo que va hasta el primer ``%%EOF`` es byte por byte el archivo que se firmó; su texto
   se compara, palabra por palabra y sin el sello, con el del PDF vigente (`version_anterior`).

Si algo falla, el endpoint rechaza con los motivos; el administrador puede forzarlo (un
escaneo firmado a mano, por ejemplo) y queda en la bitácora.
"""

import re
import subprocess
import tempfile
from pathlib import Path

from qillqasqa.servicios.pdf import contar_paginas

# Proporción mínima de las palabras del PDF generado que deben aparecer en el firmado.
COINCIDENCIA_MINIMA = 0.85
_RE_R = re.compile(r"\[\s*R\s*\]$", re.I)
_RE_FIRMA = re.compile(rb"/ByteRange\s*\[")
_RE_SIG = re.compile(rb"/Type\s*/Sig\b|/FT\s*/Sig\b|/SubFilter\s*/(?:ETSI|adbe)", re.I)


def es_pdf(contenido: bytes) -> bool:
    return contenido[:1024].lstrip().startswith(b"%PDF-")


def tiene_firma_digital(contenido: bytes) -> bool:
    return bool(_RE_FIRMA.search(contenido) and _RE_SIG.search(contenido))


def codigo_del_nombre(nombre_generado: str) -> str:
    """«OF-0127-2026-2027_Asunto.pdf» → «OF-0127-2026-2027» (lo que va antes del asunto)."""
    return Path(nombre_generado).stem.split("_", 1)[0]


def nombre_valido(nombre: str, nombre_generado: str | None) -> str:
    """'' si el nombre es el de un firmado de ESTE documento; si no, el motivo."""
    stem = Path(nombre or "").stem.strip()
    if stem.upper().startswith("FIRM-"):
        return ""
    if not _RE_R.search(stem):
        return "El nombre no termina en «[R]»: no es el archivo que devuelve el firmador."
    codigo = codigo_del_nombre(nombre_generado) if nombre_generado else ""
    if codigo and not stem.upper().startswith(codigo.upper()):
        return f"El nombre no corresponde a este documento: debería empezar por «{codigo}»."
    return ""


def _palabras(ruta: Path) -> list[str]:
    try:
        salida = subprocess.run(["pdftotext", str(ruta), "-"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return []
    texto = salida.stdout.decode("utf-8", "replace").lower() if salida.returncode == 0 else ""
    return re.findall(r"\w{3,}", texto)


def coincidencia(generado: list[str], firmado: list[str]) -> float:
    """Qué parte de las palabras del generado aparece en el firmado (multiconjunto). Pura."""
    if not generado:
        return 1.0
    disponibles: dict[str, int] = {}
    for p in firmado:
        disponibles[p] = disponibles.get(p, 0) + 1
    halladas = 0
    for p in generado:
        if disponibles.get(p, 0) > 0:
            disponibles[p] -= 1
            halladas += 1
    return halladas / len(generado)


# --- ¿Se firmó la versión vigente? (2026-12-11) ------------------------------------------------
_FIN_PDF = b"%%EOF"
_RE_CREADO = re.compile(rb"/CreationDate\s*\(D:(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})")


def antes_de_firmar(contenido: bytes) -> bytes | None:
    """El PDF tal como estaba ANTES de la primera firma, o None si no se puede saber.

    Una firma digital se añade como actualización incremental: el archivo original queda intacto al principio
    y lo nuevo (el campo de firma, el sello visible) va después de su ``%%EOF``. None cuando no hay nada después
    del primer ``%%EOF`` (no hay tramo añadido) o cuando la firma ya está en el primer tramo (un firmador que
    reescribe el archivo): ahí no hay un «antes» que comparar. Pura."""
    fin = contenido.find(_FIN_PDF)
    if fin < 0:
        return None
    fin += len(_FIN_PDF)
    if contenido[fin:fin + 2] == b"\r\n":
        fin += 2
    elif contenido[fin:fin + 1] in (b"\n", b"\r"):
        fin += 1
    antes = contenido[:fin]
    if not contenido[fin:].strip() or _RE_FIRMA.search(antes):
        return None
    return antes


def generado_el(contenido: bytes) -> str:
    """« del 11/12/2026 a las 12:37»: cuándo se generó un PDF, según su propia fecha de creación (la hora es la
    del servidor que lo compiló). Vacío si no la trae a la vista. Pura."""
    m = _RE_CREADO.search(contenido)
    if not m:
        return ""
    a, mes, d, h, mi = (x.decode() for x in m.groups())
    return f" del {d}/{mes}/{a} a las {h}:{mi}"


_RE_CORTE = re.compile(r"-\s*\n\s*")


def _palabras_en_orden(ruta: Path) -> list[str] | None:
    """Las palabras del PDF en el orden en que pdftotext las lee, sin cortes de guion; None si no se pudo leer."""
    try:
        salida = subprocess.run(["pdftotext", str(ruta), "-"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if salida.returncode != 0:
        return None
    return _RE_CORTE.sub("", salida.stdout.decode("utf-8", "replace")).replace("-", "").split()


def _contar(palabras: list[str] | None) -> dict[str, int] | None:
    if palabras is None:
        return None
    cuenta: dict[str, int] = {}
    for palabra in palabras:
        cuenta[palabra] = cuenta.get(palabra, 0) + 1
    return cuenta


def _palabras_contadas(ruta: Path) -> dict[str, int] | None:
    """Cuántas veces sale cada palabra del PDF; None si no se pudo leer.

    Sin orden y sin guiones, a propósito: recompilar lo mismo puede partir un renglón en otra sílaba o hacer que el
    pie de página se lea antes o después (el oficio 93 del archivo, mismas 1 096 palabras en otro orden), y eso no es
    otra versión. Una palabra de más o de menos, sí."""
    return _contar(_palabras_en_orden(ruta))


def version_anterior(contenido: bytes, generado: Path | None) -> str:
    """'' si lo que se firmó es el PDF vigente (o no se puede saber); si no, el motivo, listo para la persona.

    Es el vigente si es el mismo archivo o si dice lo mismo (guardar sin cambios recompila: cambia la fecha del
    PDF, no el texto). Una palabra de más o de menos es otra versión (`_palabras_contadas`)."""
    if generado is None or not generado.exists():
        return ""
    antes = antes_de_firmar(contenido)
    if antes is None:
        return ""
    vigente = generado.read_bytes()
    if antes.rstrip(b"\r\n") == vigente.rstrip(b"\r\n"):
        return ""
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "antes.pdf"
        ruta.write_bytes(antes)
        firmado, actual = _palabras_contadas(ruta), _palabras_contadas(generado)
    if not firmado or not actual or firmado == actual:
        return ""
    de_antes, de_ahora = generado_el(antes), generado_el(vigente)
    if de_antes == de_ahora:   # dos compilaciones del mismo minuto: las horas no distinguen nada
        de_antes = de_ahora = ""
    return (
        "Se firmó una versión anterior del documento"
        + (f" (el PDF{de_antes})" if de_antes else "")
        + "; después cambió"
        + (f" y el vigente es el{de_ahora}" if de_ahora else "")
        + ". Descargue o sincronice el PDF vigente y fírmelo de nuevo."
    )


def motivos(contenido: bytes, nombre: str, generado: Path | None, exigir_nombre: bool = True) -> list[str]:
    """Lo que impide aceptar el archivo como firmado ([] = válido). `exigir_nombre=False` para
    los proyectos de ley, que no se descargan con el nombre del documento."""
    if not es_pdf(contenido):
        return ["No es un PDF: el firmado se sube en PDF, tal como lo devuelve el firmador."]
    salida: list[str] = []
    if not tiene_firma_digital(contenido):
        salida.append("El PDF no tiene firma digital.")
    # Una versión anterior se dice con sus palabras y sola: «85 % igual» no le explica nada a quien firmó.
    anterior = version_anterior(contenido, generado)
    if anterior:
        salida.append(anterior)
    elif generado is not None and generado.exists():
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "firmado.pdf"
            ruta.write_bytes(contenido)
            pg, pf = contar_paginas(generado), contar_paginas(ruta)
            if pg and pf and pg != pf:
                salida.append(f"Tiene {pf} página(s) y el documento generado {pg}.")
            parte = coincidencia(_palabras(generado), _palabras(ruta))
            if parte < COINCIDENCIA_MINIMA:
                salida.append(
                    f"El texto no coincide con el documento generado (solo {parte:.0%} igual): "
                    "¿es la última versión?"
                )
    # El NOMBRE solo decide cuando el contenido no se pudo cotejar (2026-10-10, Edison: «al
    # volver a subir un firmado descargado desde otra computadora debe reconocerlo aunque el
    # nombre sea un código»): si el PDF tiene firma y es el mismo texto, el nombre da igual.
    motivo = nombre_valido(nombre, generado.name if generado else None) if exigir_nombre else ""
    if motivo and (salida or generado is None or not generado.exists()):
        salida.insert(0, motivo)
    return salida


# --- La Mesa de revisión (2026-12-15): qué palabras separan el firmado del vigente ---------------------------------------
def palabras_distintas(firmado: list[str], vigente: list[str], tope: int = 40) -> tuple[list[str], list[str]]:
    """(las que el vigente tiene y el firmado no, las que el firmado tiene y el vigente no), en el orden en que se leen
    en cada PDF y hasta `tope`: así se reconoce la frase que cambió. Cuenta repeticiones, no posiciones (ver
    `_palabras_contadas`). Pura."""
    def sobrantes(de: list[str], frente: list[str]) -> list[str]:
        quedan = _contar(frente) or {}
        fuera = []
        for p in de:
            if quedan.get(p, 0) > 0:
                quedan[p] -= 1
            else:
                fuera.append(p)
        return fuera[:tope]
    return sobrantes(vigente, firmado), sobrantes(firmado, vigente)


def cotejar_con_vigente(contenido: bytes, generado: Path | None) -> dict:
    """¿El firmado dice lo mismo que el PDF vigente? {estado, motivo, faltan, sobran, tramo}.

    `estado`: «igual» (mismo archivo o mismas palabras), «distinto» (se firmó otra versión: `motivo` lo dice como
    `version_anterior`, y `faltan`/`sobran` son las palabras que cambian) o «sin_cotejo» (no hay vigente, o el firmador
    reescribió el archivo y no queda el tramo de antes de firmar: entonces se compara el texto entero y el sello del
    firmador suma palabras, así que solo cuentan las que FALTAN). `tramo`: si se comparó lo que va antes de la firma."""
    if generado is None or not generado.exists():
        return {"estado": "sin_cotejo", "motivo": "No hay PDF vigente con qué compararlo.", "faltan": [], "sobran": [], "tramo": False}
    antes = antes_de_firmar(contenido)
    vigente_bytes = generado.read_bytes()
    if antes is not None and antes.rstrip(b"\r\n") == vigente_bytes.rstrip(b"\r\n"):
        return {"estado": "igual", "motivo": "", "faltan": [], "sobran": [], "tramo": True}
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "firmado.pdf"
        ruta.write_bytes(antes if antes is not None else contenido)
        firmado, vigente = _palabras_en_orden(ruta), _palabras_en_orden(generado)
    if not firmado or not vigente:
        return {"estado": "sin_cotejo", "motivo": "No se pudo leer el texto de uno de los PDF.", "faltan": [], "sobran": [],
                "tramo": antes is not None}
    faltan, sobran = palabras_distintas(firmado, vigente)
    if antes is None:
        sobran = []   # el sello visible del firmador va dentro del texto: lo que sobra no dice nada
    if not faltan and not sobran:
        return {"estado": "igual", "motivo": "", "faltan": [], "sobran": [], "tramo": antes is not None}
    motivo = version_anterior(contenido, generado) if antes is not None else ""
    return {"estado": "distinto",
            "motivo": motivo or "El firmado no dice lo mismo que el PDF vigente: se firmó otra versión.",
            "faltan": faltan, "sobran": sobran, "tramo": antes is not None}
