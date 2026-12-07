"""NOMBRES DE ARCHIVO: una sola convención para todo el sistema.

Pedido de Edison (2026-09-08). Antes había dos motores de nombres —el
framework en Bash (`scripts/lib/nombrado.sh`) para el PDF oficial y este
backend para adjuntos y expediente— y salían cosas como
`0173-OFICIO-N0060-2026-2027---Solicito-la-inmediata-instalacion-de-cielo…`:
un id interno al principio empujando lo importante, el tipo escrito entero y
separadores repetidos. Al compartirlo por WhatsApp o verlo en un USB, no se
identifica de un vistazo.

La convención, igual para TODOS los tipos:

    SERIE-NÚMERO-PERIODO_Asunto-breve.pdf
    OF-0061-2026-2027_Uso-del-auditorio-para-reuniones-estudiantiles.pdf
    OM-0016-2026-2027_Reunion-con-estudiantes-de-institutos.pdf

y los archivos DERIVADOS anteponen qué son, conservando la referencia al
documento del que cuelgan (así siguen juntos al ordenar por nombre):

    FIRM-OF-0060-2026-2027_Cielo-raso-en-aulas.pdf     documento firmado
    CR-OM-0014-2026-2027_Director-de-la-UGEL-Huanta.pdf cargo de recepción
    ADJ-OF-0060-2026-2027_Relacion-de-dirigentes.pdf    adjunto que acompaña
    RESP-OF-0057-2026-2027_MINEDU.pdf                   documento recibido
    EXP-OF-0060-2026-2027_Cielo-raso_firmado.pdf        expediente completo

Reglas que aplica `sanear`: sin tildes ni ñ, sin caracteres que Windows
prohíbe, un solo guion como separador, sin puntos ni guiones colgando. El
resultado es válido en Windows, Linux, Android, WhatsApp, Telegram y correo.

El id interno del adjunto NO va en el nombre: la trazabilidad la da la base de
datos (`adjuntos.id`, `documentos.pdf_archivo`), no el nombre que ve la gente.
Las colisiones en una misma carpeta se resuelven con un sufijo `-2`, `-3`.
"""

import re
from pathlib import Path

# Largo máximo del nombre COMPLETO (con extensión), `LIMITE` (100, de Tiqsi; abajo). Windows admite 255, pero
# un nombre corto es el objetivo: cabe en la pantalla de un teléfono y no se
# recorta al adjuntarlo en un correo. El nombre de un documento RECIBIDO («ENT-…») es de la Mesa de Partes
# (servicios/entradas.py, `nombre_archivo`; Punku P1c).

# Qué es cada archivo derivado. Cortos y sin palabras vacías («DOCUMENTO»,
# «ARCHIVO»): el prefijo ya dice todo lo que hay que saber.
PREFIJO = {
    "firmado": "FIRM",
    "recepcion": "CR",
    "recepcion_copia": "CR",  # el cargo de una persona con copia: el nombre lleva a la persona
    "respuesta": "RESP",
    "": "ADJ",  # adjunto que acompaña al documento
}
PREFIJO_EXPEDIENTE = "EXP"


# `sanear` (texto libre → trozo de nombre de archivo) es la convención de TODA la plataforma: vive en Tiqsi
# (`tiqsi.nombres`, fase 10.2b) para que los módulos aislados la usen sin importar Qillqa. Un solo lugar.
from tiqsi.nombres import sanear  # noqa: E402,F401
# El largo máximo y `unico_en` también (Punku P1c, 2026-10-20): la Mesa de Partes los usa sin importar Qillqa.
from tiqsi.nombres import LIMITE, unico_en  # noqa: E402,F401


def numero_texto(doc) -> str:
    """«0061» del documento, o «SN» mientras es borrador (el «S/N» oficial
    lleva una barra, que en un nombre de archivo abriría una subcarpeta)."""
    return f"{doc.numero:04d}" if doc.numero else "SN"


def base(doc) -> str:
    """«OF-0061-2026-2027»: la parte que identifica al documento. Es lo
    primero del nombre porque es lo que se busca con la vista."""
    from qillqasqa.tipos import tipo_config

    # Con otro emisor, la serie del documento (JPOF); del espacio personal, la suya (PSOL, 2026-11-18); de la entidad,
    # la del tipo, como siempre.
    propia = doc.serie if (getattr(doc, "emisor_id", None) or getattr(doc, "personal", False)) else None
    serie = (propia or tipo_config(doc.tipo).get("serie") or "DOC").upper()
    return base_de(serie, doc.numero, doc.periodo)


def base_de(serie: str, numero: int | None, periodo: str) -> str:
    """La misma base a partir de datos sueltos (para quien no tiene el
    documento cargado, p. ej. una migración o el framework)."""
    parte = f"{numero:04d}" if numero else "SN"
    return f"{(serie or 'DOC').upper()}-{parte}-{periodo}"


# Lo inverso de `base_de` con su prefijo de derivado: «FIRM-OF-0152-2026-2027_Asunto» →
# («FIRM», «OF», 152, «2026-2027»). Tolera el prefijo «ADJ-<serie>-<n>-<periodo>_» que el
# sistema antepone al subir un archivo como adjunto de otro documento (2026-10-19).
_RE_PROPIO = re.compile(
    r"^(?:ADJ-[A-Z]+-(?:\d{1,5}|SN)-\d{4}(?:-\d{4})?[_-])?"
    r"(?:(?P<prefijo>FIRM|CR|RESP|ADJ)-)?(?P<serie>[A-Z]{2,10})-(?P<numero>\d{1,5})-(?P<periodo>\d{4}(?:-\d{4})?)(?:[_\s-]|$)"
)


def leer(nombre: str) -> tuple[str, str, int, str] | None:
    """(prefijo, serie, número, periodo) de un nombre de la convención, o None si no lo es.
    Pura."""
    m = _RE_PROPIO.match(Path(nombre or "").stem if "." in (nombre or "")[-6:] else (nombre or "").strip())
    if not m:
        return None
    return m["prefijo"] or "", m["serie"], int(m["numero"]), m["periodo"]


# El encabezado del propio documento («OFICIO S/N 2026-2027-ABC-CD/CRP», «CARTA N.° 0012-…») y el saludo que le
# sigue no son un asunto: pegados en el campo, daban «FIRM-OF-SN-2026-2027_OFICIO-S-N-2026-2027-ABC-CD-CRP-Senor»
# (Edison 2026-10-26). Se quitan; si no queda nada, el archivo lleva solo su identificador.
_ENCABEZADO = re.compile(
    r"^\s*(?:oficio|carta|memor[aá]ndum|informe|nota|solicitud|constancia|esquela)(?:\s+(?:m[uú]ltiple|circular))?\s+"
    r"(?:n(?:[.°º]+|ro\.?)\s*\S*\d\S*|s/n)(?:\s+\S*\d\S*)?\s*",
    re.I,
)
_SALUDO = re.compile(r"^\s*(?:señor(?:a|es|as)?|sr(?:a|es)?\.|presente)\b", re.I)


def sin_encabezado(texto: str) -> str:
    """El asunto sin el encabezado del documento; '' si lo que sigue es el saludo al destinatario. Pura."""
    resto = _ENCABEZADO.sub("", texto or "", count=1)
    if resto != (texto or "") and _SALUDO.match(resto):
        return ""
    return resto.strip()


def asunto_breve(doc, maximo: int) -> str:
    """El texto que hace reconocible al documento. Se prefiere la SUMILLA
    —existe justo para esto: corta y distintiva— y, si no hay, el asunto."""
    campos = doc.campos or {}
    crudo = (campos.get("sumilla") or "").strip() or (campos.get("asunto") or "").strip()
    return sanear(sin_encabezado(crudo), maximo)


def _componer(prefijo: str, doc, descripcion: str, ext: str, extra: str = "") -> str:
    """Arma «[PREFIJO-]BASE_Descripcion[_extra].ext» respetando el límite: lo
    que se recorta es SIEMPRE la descripción, nunca el identificador."""
    ext = ext if ext.startswith(".") else f".{ext}" if ext else ""
    cabeza = f"{prefijo}-{base(doc)}" if prefijo else base(doc)
    cola = f"_{sanear(extra, 24)}" if extra else ""
    disponible = LIMITE - len(cabeza) - len(cola) - len(ext) - 1  # 1 = «_»
    cuerpo = sanear(descripcion, max(disponible, 0)) if disponible > 8 else ""
    return f"{cabeza}{'_' + cuerpo if cuerpo else ''}{cola}{ext}"


def documento(doc, ext: str = ".pdf") -> str:
    """Nombre del PDF oficial del documento."""
    return _componer("", doc, asunto_breve(doc, LIMITE), ext)


def derivado(doc, categoria: str, etiqueta: str = "", ext: str = ".pdf") -> str:
    """Nombre de un archivo que cuelga del documento (ver PREFIJO).

    En un CARGO de recepción manda el destinatario —es lo que distingue un
    cargo de otro dentro del mismo oficio múltiple—; en un adjunto o una
    respuesta, la descripción que escribió quien lo subió. Sin etiqueta se
    cae al asunto del documento, para que el archivo siga siendo reconocible.
    """
    prefijo = PREFIJO.get(categoria, PREFIJO[""])
    texto = (etiqueta or "").strip()
    if not texto or categoria == "firmado":
        # El firmado es el MISMO documento: lleva su asunto, no una etiqueta.
        texto = asunto_breve(doc, LIMITE)
    return _componer(prefijo, doc, texto, ext)


def expediente(doc, con_firma: bool, ext: str = ".pdf") -> str:
    """Expediente fusionado. El sufijo dice si incluye el documento FIRMADO o
    solo el PDF sin firma: se ha entregado por error más de una vez la versión
    sin firmar, y el nombre es la última barrera antes de mandarlo."""
    return _componer(
        PREFIJO_EXPEDIENTE,
        doc,
        asunto_breve(doc, LIMITE),
        ext,
        extra="firmado" if con_firma else "sin-firma",
    )
