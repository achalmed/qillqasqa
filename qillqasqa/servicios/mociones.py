"""MOCIONES DE ORDEN DEL DÍA (2026-10-26): las doce clases que ofrece el campo «Tipo Moción» del STD de la Cámara
de Diputados (v4.1.0), con lo que cada una exige.

Datos PÚBLICOS (Reglamento de la Cámara de Diputados, RL 005-2025-2026-CR, Calibre 10090; Constitución reformada por
la Ley 31988), no de la entidad (D13). Cada entrada dice:

- `nombre`: el texto de la opción del STD (la extensión elige la opción que coincide sin tildes ni mayúsculas);
- `base`: lo que el proemio cita («de conformidad con …»), verificado sobre el texto del Reglamento;
- `minimo`: firmas mínimas para presentarla (porcentaje del número legal de 130 diputados, art. 1; redondeo hacia
  arriba), o None si el Reglamento no fija porcentaje;
- `titulo`: el rótulo del PDF; `pliego`: si va acompañada del pliego interpelatorio (art. 154.a).

Las fuentes de cada clase, con ejemplos reales del 2026, están en `marco_documental/templates/mocion/README.md`.
"""

from __future__ import annotations

import re
import unicodedata

NUMERO_LEGAL = 130   # RCD art. 1: «un número mínimo de ciento treinta diputados»

_RCD = "del Reglamento de la Cámara de Diputados"
_CPP = "de la Constitución Política del Perú"

TIPOS_MOCION: list[dict] = [
    {"nombre": "Conformación de comisiones de investigación", "literal": "a",
     "base": f"el artículo 97 {_CPP}, el literal a) del artículo 99 y los artículos 100 y 161 {_RCD}",
     "minimo": None, "nota": "La presenta un grupo parlamentario; admisión con el 35 % y aprobación con el 45 % (art. 161)."},
    {"nombre": "Comisiones ordinarias con facultades de investigación", "literal": "a",
     "base": f"el artículo 97 {_CPP}, el literal a) del artículo 99 y los artículos 100 y 166 {_RCD}",
     "minimo": None, "nota": "El encargo del Pleno es para un asunto específico y por un plazo determinado (art. 166)."},
    {"nombre": "Conformación de comisiones especiales", "literal": "b",
     "base": f"el literal b) del artículo 99 y los artículos 50 y 100 {_RCD}",
     "minimo": None, "nota": "A propuesta de dos o más voceros de grupos parlamentarios (art. 50)."},
    {"nombre": "Pedidos de interpelación al Consejo de Ministros o ministros", "literal": "c",
     "base": f"los artículos 102-B y 131 {_CPP}, el literal c) del artículo 99 y el artículo 154 {_RCD}",
     "minimo": 15, "pliego": True,
     "nota": "Con el pliego interpelatorio; admisión con un tercio de los hábiles en la sesión siguiente (art. 154)."},
    {"nombre": "Pedidos de invitación a Consejo de Ministros o ministros para informar ante Pleno o comisiones",
     "literal": "c", "base": f"el literal c) del artículo 99 y los artículos 100 y 155 {_RCD}", "minimo": None,
     "nota": "Se hace efectiva con oficio de invitación y la transcripción de la parte resolutiva (art. 155)."},
    {"nombre": "Pedidos de invitación a gobernadores regionales para exponer ante el Pleno o comisiones",
     "literal": "c", "base": f"el artículo 191 {_CPP}, el literal c) del artículo 99 y los artículos 100 y 160 {_RCD}",
     "minimo": None, "nota": "La concurrencia del gobernador invitado es obligatoria (art. 160)."},
    {"nombre": "Censura al Consejo de Ministros o a ministros", "literal": "d",
     "base": f"los artículos 102-B y 132 {_CPP}, el literal d) del artículo 99 y el artículo 157 {_RCD}",
     "minimo": 25, "nota": "Se debate y vota entre el cuarto y el décimo día calendario; aprueba más de la mitad del número legal (art. 157)."},
    {"nombre": "Censura a la Mesa Directiva", "literal": "e",
     "base": f"el literal e) del artículo 99 y el artículo 100 {_RCD}",
     "minimo": 15, "nota": "Su admisión se consulta de inmediato en la sesión del Pleno (art. 100)."},
    {"nombre": "Pedidos para que el Pleno se pronuncie sobre interés nacional", "literal": "f",
     "base": f"el literal f) del artículo 99 y el artículo 100 {_RCD}", "minimo": None, "nota": ""},
    {"nombre": "Pedido de vacancia presidencial", "literal": "g",
     "base": f"el artículo 113 {_CPP}, el literal g) del artículo 99 y el artículo 193 {_RCD}",
     "minimo": 30, "nota": "Por incapacidad moral: 30 % (art. 193); por salir del territorio sin permiso: 20 % (art. 196). "
                           "La Cámara propone y el Senado declara (Reglamento del Senado, art. 194)."},
    {"nombre": "Pedidos de declaración de necesidad pública o interés nacional", "literal": "h",
     "base": f"el literal h) del artículo 99 y el artículo 100 {_RCD}", "minimo": None,
     "nota": "Por intermedio del grupo parlamentario; si la declaración necesita ley, va por proyecto de ley (art. 99.h)."},
    {"nombre": "Mociones de saludo", "literal": "",
     "base": f"los artículos 99 y 100 {_RCD}", "minimo": None, "titulo": "Moción de saludo",
     "nota": "Se tramita directamente ante la Junta de Portavoces (art. 100)."},
]

NOMBRES_MOCION = [t["nombre"] for t in TIPOS_MOCION]

# Las tres formas reales de la fórmula resolutiva (mociones 186, 754 y 424 del 2026). La primera es la de defecto.
# «El Congreso de la República» se retiró el 2026-11-25 (Edison, sobre una moción de saludo: «esto ya no aplica,
# debe decir La Cámara de Diputados»): con la bicameralidad, quien resuelve la moción es la Cámara.
FORMULAS = [
    "La Cámara de Diputados del Congreso de la República",
    "El Pleno de la Cámara de Diputados",
    "La Cámara de Diputados",
]

_ORDINALES = ["primero", "segundo", "tercero", "cuarto", "quinto", "sexto", "séptimo", "octavo", "noveno",
              "décimo", "decimoprimero", "decimosegundo", "decimotercero", "decimocuarto", "decimoquinto"]


def _plano(texto: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()).strip()


def tipo_mocion(nombre: str) -> dict:
    """La clase de moción por su nombre (sin tildes ni mayúsculas, como la escribe el STD); la de saludo si no casa."""
    p = _plano(nombre)
    for t in TIPOS_MOCION:
        if _plano(t["nombre"]) == p:
            return t
    for t in TIPOS_MOCION:
        if p and (p in _plano(t["nombre"]) or _plano(t["nombre"]) in p):
            return t
    return {"nombre": nombre or "", "literal": "", "base": f"los artículos 99 y 100 {_RCD}", "minimo": None, "nota": ""}


def firmas_minimas(nombre: str) -> int:
    """Cuántas firmas exige presentarla (0 si el Reglamento no fija porcentaje)."""
    pct = tipo_mocion(nombre).get("minimo")
    return -(-NUMERO_LEGAL * pct // 100) if pct else 0


def personas(valor: str | None) -> list[str]:
    """Autores o adherentes guardados uno por línea (o separados por «;»), sin vacíos ni repetidos."""
    vistos: list[str] = []
    for x in re.split(r"[\n;]+", valor or ""):
        x = " ".join(x.split())
        if x and x.lower() not in (v.lower() for v in vistos):
            vistos.append(x)
    return vistos


def firmantes(campos: dict) -> list[str]:
    """Autores y adherentes, en ese orden y sin repetir a nadie."""
    autores = personas(campos.get("autores"))
    return autores + [a for a in personas(campos.get("adherentes")) if a.lower() not in (x.lower() for x in autores)]


def aviso_firmas(campos: dict) -> str:
    """El aviso si faltan firmas para presentarla; vacío si alcanzan o si no se exige un mínimo. Pura."""
    minimo = firmas_minimas(str(campos.get("tipo_mocion") or ""))
    n = len(firmantes(campos))
    if minimo and n < minimo:
        return (f"La moción «{tipo_mocion(str(campos.get('tipo_mocion') or ''))['nombre']}» exige al menos {minimo} firmas "
                f"y tiene {n} entre autores y adherentes.")
    return ""


def paquete_std(campos: dict, fecha: str, autor_defecto: str = "") -> dict:
    """Lo que la extensión llena en el STD para una moción (pantalla «Registro Documento Enviado»): Tipo Doc. MOCION,
    Tipo Moción, Título, Fecha Doc. (DD-MM-AAAA), Autor(es), Adherentes y Firmantes. «Dirigido a» es fijo en el STD
    (Área de Trámite Documentario): no se toca. Sin autores, el titular del perfil. Pura."""
    autores = personas(campos.get("autores")) or ([autor_defecto] if autor_defecto else [])
    adherentes = [a for a in personas(campos.get("adherentes")) if a.lower() not in (x.lower() for x in autores)]
    return {
        "tipo": "MOCION",
        "numero": "",          # el número lo da la Cámara (Registro Único): el MOC de Qillqa no va al STD
        "tipo_mocion": tipo_mocion(str(campos.get("tipo_mocion") or ""))["nombre"].upper(),
        "titulo": " ".join(str(campos.get("asunto") or "").split()),
        "fecha": fecha,
        "autores": autores,
        "adherentes": adherentes,
        "firmantes": str(len(autores) + len(adherentes)),
        "mocion": True,
        "externo": False,
        "dirigido": "Área de Trámite Documentario (fijo en el STD para las mociones)",
    }


def acuerdos(texto: str | None) -> list[str]:
    """La parte resolutiva, un acuerdo por párrafo o por línea, sin el ordinal que la persona o la IA hayan puesto
    («PRIMERO.-», «Segundo.», «1.»): el ordinal lo pone el marco."""
    marca = re.compile(r"^(?:" + "|".join(_ORDINALES + ["único", "unico"]) + r"|\d+)\s*(?:\.\s*-|\.|-|\)|:)\s*",
                       flags=re.IGNORECASE)
    salida = []
    for linea in re.split(r"\n+", texto or ""):
        linea = marca.sub("", linea.strip(), count=1)
        if linea:
            salida.append(linea)
    return salida


def ordinal(i: int, total: int) -> str:
    """«PRIMERO», «SEGUNDO»…; con un solo acuerdo, ninguno (así lo presentan las mociones reales)."""
    if total <= 1:
        return ""
    return (_ORDINALES[i] if i < len(_ORDINALES) else str(i + 1)).upper()


def pliego(texto: str | None) -> list[tuple[str, str]]:
    """El pliego interpelatorio: («eje», título) para las líneas «I. …» o «Eje …», y («pregunta», texto) para las
    demás, sin su número (el marco las numera de corrido)."""
    salida: list[tuple[str, str]] = []
    for linea in (texto or "").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        if re.match(r"^(?:[IVXLC]+\.|eje\b)", linea, flags=re.IGNORECASE):
            salida.append(("eje", linea))
        else:
            salida.append(("pregunta", re.sub(r"^(?:\d+\s*[.)-]|[-•*])\s*", "", linea)))
    return salida


# --- la ruta de una moción (T5 del Taller, 2026-11-29) ------------------------------------------------------------
# Una moción es producción legislativa como un proyecto de ley, pero vive en Gestión documental: tiene tipo, clase,
# firmas mínimas y trámite propio. Aquí se dicen sus pasos, cada uno con la ETAPA del catálogo común a la que
# pertenece («rutas.v1» de Yachay), para que el Taller la muestre junto a lo demás sin que nadie conozca a nadie.
# Puro: recibe lo que el documento guarda y devuelve pasos; la regla del Reglamento no sale de aquí.

#: Estados del documento que ya pasaron de la mesa de trabajo (flujo.py).
_REVISADOS = ("EN_REVISION", "OBSERVADO", "APROBADO", "FIRMADO", "ENVIADO", "ARCHIVADO")
_NUMERADOS = ("APROBADO", "FIRMADO", "ENVIADO", "ARCHIVADO")


def _paso(clave: str, nombre: str, etapa: str, hecho: bool, descripcion: str, falta: str = "", fuente: str = "",
          opcional: bool = False) -> dict:
    """Un paso con la forma que `rutas.desde_fases` entiende: su requisito dice qué falta y de dónde sale."""
    return {"clave": clave, "nombre": nombre, "etapa": etapa, "ambito": "interna",
            "estado": "hecha" if hecho else ("omitida" if opcional and not falta else "pendiente"),
            "descripcion": descripcion,
            "requisitos": [{"texto": falta or descripcion, "fuente": fuente,
                            "naturaleza": "oficial" if fuente else "despacho", "hecho": hecho}]}


def pasos_de_ruta(campos: dict, *, estado: str, numerada: bool, con_cuerpo: bool) -> list[dict]:
    """Los pasos de una moción, en orden, a partir de lo que el documento guarda. Pura.

    `campos`: los del documento (tipo_mocion, acuerdo, pliego, autores, adherentes); `estado`: el del flujo;
    `numerada`: si ya tiene número; `con_cuerpo`: si los considerandos tienen texto.
    """
    clase = str(campos.get("tipo_mocion") or "")
    datos = tipo_mocion(clase) if clase else {}
    base = str(datos.get("base") or "")
    minimo = firmas_minimas(clase)
    firmas = len(firmantes(campos))
    quiere_pliego = bool(datos.get("pliego"))
    enviada = estado in ("ENVIADO", "ARCHIVADO")

    pasos = [
        _paso("clase", "La clase de moción", "encargo", bool(clase),
              "Cuál de las doce clases del Reglamento es: de ella salen el proemio, las firmas y el pliego.",
              "" if clase else "Elija el tipo de moción: sin él no se sabe qué exige.",
              "Reglamento de la Cámara de Diputados, arts. 99 y 100" if not clase else base),
        _paso("considerandos", "Los considerandos", "redaccion", con_cuerpo,
              "Los hechos y el derecho que sostienen lo que se pide, cada uno con su fuente.",
              "" if con_cuerpo else "Escriba los considerandos en el cuerpo del documento."),
        _paso("acuerdos", "Los acuerdos", "redaccion", bool(str(campos.get("acuerdo") or "").strip()),
              "La parte resolutiva: un acuerdo por línea, que Qillqa numera.",
              "" if str(campos.get("acuerdo") or "").strip() else "Escriba al menos un acuerdo."),
    ]
    if quiere_pliego:
        tiene = bool(str(campos.get("pliego") or "").strip())
        pasos.append(_paso("pliego", "El pliego interpelatorio", "redaccion", tiene,
                           "Las preguntas que el ministro responde: son parte de la moción.",
                           "" if tiene else "Esta clase va con pliego interpelatorio.",
                           "Reglamento de la Cámara de Diputados, art. 154.a"))
    pasos.append(_paso("revision", "Revisión", "revision", estado in _REVISADOS,
                       "Alguien más la lee antes de que salga.",
                       "" if estado in _REVISADOS else "Mándela a revisión cuando esté lista."))
    if minimo:
        pasos.append(_paso("firmas", "Las firmas que exige su clase", "entrega", firmas >= minimo,
                           f"Esta clase exige al menos {minimo} firmas entre autores y adherentes.",
                           "" if firmas >= minimo else f"Tiene {firmas} de las {minimo} firmas que exige.", base))
    else:
        pasos.append(_paso("firmas", "Autores y adherentes", "entrega", firmas > 0,
                           "Su clase no exige un porcentaje; de todos modos la firma quien la presenta.",
                           "" if firmas else "Sin autores: nadie la presenta.", base))
    pasos.append(_paso("numero", "Número del documento", "entrega", numerada,
                       "El número con que el despacho la archiva; el oficial lo da la Cámara al recibirla.",
                       "" if numerada else "Genere el documento para numerarlo."))
    pasos.append(_paso("presentacion", "Presentación en la Cámara", "entrega", enviada,
                       "Se presenta por el Área de Trámite Documentario y la extensión la registra en el STD.",
                       "" if enviada else "Marque el envío cuando se haya presentado."))
    pasos.append(_paso("seguimiento", "Qué pasó con ella", "observacion", False,
                       "Si se puso en la agenda del Pleno, si se votó y qué se acordó.",
                       "El seguimiento de una moción presentada todavía se lleva fuera de Qillqa."))
    return pasos
