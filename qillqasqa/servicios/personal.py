"""EL ESPACIO PERSONAL: los documentos de UNA sola persona, aparte de los de la entidad (2026-11-18).

Pedido de Edison: «quiero que Qillqa tome el control de todos mis documentos personales… pero solo yo debo tener
acceso a ello; hay que diferenciar temas personales con el del trabajo, no mezclar; esa capacidad solo debo tener yo y
nadie más, y los demás no deben por qué enterarse». Decidió además (2026-11-18): los archivos viven en su archivo
personal (`PERSONAL_DIR`, el de `core/env.sh`), nunca en el de la entidad; la serie es propia (un contador aparte,
`P<serie del tipo>`, por año calendario); y sus expedientes laborales de antes también son personales. El mismo día:
la categoría es «06-documentos-y-tramites» (no solo habrá solicitudes) y dentro se ordena por tipo y año.

Las reglas, todas aquí para que ningún otro lugar las repita:

    es_dueno(usuario)        la única cuenta que ve lo personal: QILLQA_DUENO_PERSONAL o, si falta, el dueño de los
                             trabajos personales de Yachay (la misma persona). Sin ninguna, NADIE: cerrado por defecto.
    es_personal(doc)         el documento es del espacio personal (`documentos.personal`).
    TIPOS                    lo que se redacta en el espacio personal (solicitud, carta y declaración jurada).
    serie_de / periodo_de    la serie propia («PSOL», «PCARTA»…) y su periodo, el año del documento.
    raiz_documentos()        dónde viven: <PERSONAL_DIR>/06-documentos-y-tramites/<tipo>/<año>/<carpeta>.
    metadata(...)            lo que el documento pone en metadata.tex: sin membrete, escudo, sello ni marca de la entidad.
    copiar_perfil(carpeta)   deja en la carpeta del documento el perfil personal (gana al de la entidad en TEXINPUTS).

Para cualquier otra cuenta un documento personal NO EXISTE: 404, nunca 403 (un 403 diría que hay algo).

EN LA RAÍZ, NO LUGAR POR LUGAR. Un inventario del 2026-11-18 halló decenas de caminos que leen documentos sin pasar por
`servicios/visibilidad.py` (adjuntos, actuaciones, estadísticas, los contratos con otros módulos, los avisos a
Telegram…). Parcharlos uno por uno dejaría la puerta abierta al próximo. Por eso:

    MODO                     la petición está DENTRO del espacio personal: la web lo pide con la cabecera
                             `X-Qillqa-Espacio: personal` y el anfitrión lo enciende solo si la cuenta es la del dueño
                             (`entrar`, desde el `usuario_actual` que da a los módulos). Fuera de eso, apagado.
    instalar()               un filtro en TODA consulta del ORM a las tablas marcadas (`documentos` y lo que cuelga de
                             ellos): fuera del espacio personal, lo personal no existe; dentro, solo existe lo personal
                             (no se mezcla, ni para el dueño). Y toda fila que nace dentro del espacio personal nace
                             marcada (bitácora, adjuntos, versiones, comentarios, papelera…).
    silencio()               dentro del espacio personal nada sale: ni eventos, ni avisos de campana, ni conciliaciones
                             (eventos.py), ni escrituras en otros módulos (`opcional`: solo se leen el Directorio, la
                             biblioteca y las normas).
"""

from __future__ import annotations

import contextvars
import os
import re
import shutil
import unicodedata
from datetime import date, datetime
from pathlib import Path

# El nombre del archivo del perfil: el mismo que el de la entidad (core/despacho.cls lo pide por ese nombre); como la
# carpeta del documento va PRIMERO en TEXINPUTS, la copia de la carpeta gana al perfil de la entidad.
PERFIL = "perfil-despacho.tex"
# Dónde se guarda el perfil personal dentro del archivo personal, y su modelo.
# La categoría del archivo personal donde viven los documentos que se escriben y presentan (personal/CLAUDE.md); antes
# del 2026-11-18 se llamaba «06-solicitudes-y-declaraciones».
CATEGORIA = "06-documentos-y-tramites"
PERFIL_RELATIVO = Path(CATEGORIA) / "qillqa" / PERFIL
# La serie propia: «P» delante de la del tipo (PSOL, PCARTA, PDJ), con su contador aparte por año.
PREFIJO_SERIE = "P"

# Lo que se redacta en el espacio personal. Reusan los tipos de la entidad (su clase LaTeX, su esquema y su editor); la
# declaración jurada vendrá como tipo propio cuando haga falta.
TIPOS = ("solicitud", "carta", "declaracion_jurada")

# Lo que «Mi archivo» nunca muestra: la bóveda del segundo factor no se abre (personal/CLAUDE.md) y las guías del
# asistente no son documentos.
OCULTOS_ARCHIVO = frozenset({"09-2fa-vault", "CLAUDE.md", "AGENTS.md"})


def _dueno() -> str:
    return (os.environ.get("QILLQA_DUENO_PERSONAL") or os.environ.get("YACHAY_DUENO_TRABAJOS_PERSONALES") or "").strip().lower()


def hay_dueno() -> bool:
    return bool(_dueno())


def es_dueno(usuario) -> bool:
    """¿Es la cuenta del dueño del espacio personal? Por su `nombre_usuario`, sin distinguir mayúsculas ni espacios."""
    dueno = _dueno()
    nombre = str(getattr(usuario, "nombre_usuario", "") or "").strip().lower()
    return bool(dueno) and nombre == dueno


def es_personal(doc) -> bool:
    return bool(getattr(doc, "personal", False))


def admite(tipo: str) -> bool:
    return tipo in TIPOS


def serie_de(serie_tipo: str) -> str:
    """«SOL» → «PSOL»: la serie propia, que nunca coincide con una de la entidad ni de un emisor (2 a 4 letras + serie)."""
    return f"{PREFIJO_SERIE}{serie_tipo}"


def periodo_de(fecha_iso: str | None = None) -> str:
    """El periodo de la serie personal: el año del documento (no el periodo legislativo de la entidad)."""
    try:
        return str(date.fromisoformat(str(fecha_iso)[:10]).year) if fecha_iso else str(date.today().year)
    except ValueError:
        return str(date.today().year)


def identidad_numero() -> dict:
    """Cómo se imprime el número personal: «Solicitud N.° 0001-2026», sin siglas de nadie."""
    return {"numero_prefijo": "N.° ", "numero_digitos": 4, "siglas": "", "sep_siglas": ""}


def raiz_personal() -> Path | None:
    """El archivo personal (`PERSONAL_DIR` de core/env.sh); None si no está configurado o no existe."""
    ruta = (os.environ.get("QILLQA_PERSONAL_DIR") or os.environ.get("PERSONAL_DIR") or "").strip()
    if not ruta:
        return None
    raiz = Path(ruta).expanduser()
    return raiz if raiz.is_dir() else None


def raiz_documentos(fecha_iso: str | None = None, subcarpeta: str = "otros") -> Path:
    """Donde vive un documento personal: <archivo personal>/06-documentos-y-tramites/<tipo>/<año>, con la subcarpeta
    del tipo (la de tipos.py: «solicitudes», «cartas»…). Sin archivo personal no hay dónde guardarlo: RuntimeError
    (nunca lo deja caer en el archivo de la entidad)."""
    raiz = raiz_personal()
    if raiz is None:
        raise RuntimeError("El archivo personal no está configurado (PERSONAL_DIR).")
    return raiz / CATEGORIA / (subcarpeta or "otros") / periodo_de(fecha_iso)


def reanclar(ruta: Path, fecha_iso: str | None, subcarpeta: str) -> Path:
    """Una carpeta guardada que ya no existe (se renombró la categoría o se movió el archivo personal) se busca con su
    mismo nombre donde le toca hoy; si tampoco está, la ruta queda como estaba (será una carpeta por crear)."""
    if ruta.exists():
        return ruta
    try:
        candidata = raiz_documentos(fecha_iso, subcarpeta) / ruta.name
    except RuntimeError:
        return ruta
    return candidata if candidata.exists() else ruta


def snake(texto: str, maximo: int = 60) -> str:
    """'Solicito: examen de quechua' → 'solicito_examen_de_quechua' (la convención de nombres del archivo personal)."""
    base = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii").lower()
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return base[:maximo].rstrip("_") or "documento"


def nombre_base(serie: str, numero: int | None, fecha_iso: str | None, asunto: str, doc_id: int) -> str:
    """`AAAAMMDD_psol_0001_asunto`: la fecha del documento delante, como manda el archivo personal; sin número,
    `AAAAMMDD_psol_borrador0007_asunto` (estable por id para que dos borradores no choquen)."""
    try:
        dia = date.fromisoformat(str(fecha_iso)[:10]) if fecha_iso else date.today()
    except ValueError:
        dia = date.today()
    numero_txt = f"{numero:04d}" if numero is not None else f"borrador{doc_id:04d}"
    asunto_txt = re.sub(r"^solicito_", "", snake(asunto, 50))
    return f"{dia:%Y%m%d}_{serie.lower()}_{numero_txt}_{asunto_txt}"


def ruta_perfil() -> Path | None:
    raiz = raiz_personal()
    return raiz / PERFIL_RELATIVO if raiz else None


_META = re.compile(r"\\setmeta\{(\w+)\}\{((?:[^{}]|\{[^{}]*\})*)\}")


def datos_perfil() -> dict[str, str]:
    """Los `\\setmeta` del perfil personal (autor, dni, cargo, direccion, lugar, celular, correo), en texto llano; vacío si
    aún no existe. Solo lo lee quien está dentro del espacio personal."""
    from qillqasqa.servicios.catalogos_legislativos import _limpiar_tex

    ruta = ruta_perfil()
    try:
        texto = ruta.read_text(encoding="utf-8") if ruta else ""
    except OSError:
        return {}
    return {k: _limpiar_tex(v) for k, v in _META.findall(texto)}


def exordio(datos: dict[str, str]) -> str:
    """La primera línea de una solicitud de ciudadano, con los datos del perfil (o su hueco a la vista)."""
    nombre = datos.get("autor") or "[nombres y apellidos]"
    dni = datos.get("dni") or "[DNI]"
    domicilio = datos.get("direccion") or "[domicilio]"
    return (f"Yo, {nombre}, identificado con DNI N.° {dni}, con domicilio en {domicilio}, ante usted con el debido "
            "respeto me presento y expongo:")


def cuerpo_inicial(tipo: str) -> dict | None:
    """El cuerpo con que nace un documento personal: la solicitud, con el exordio, la exposición por escribir y el
    petitorio de rigor (TUO de la Ley 27444, como la plantilla del marco); la declaración jurada, con la identificación,
    lo declarado por escribir y la advertencia del artículo 438 del Código Penal. Una carta nace vacía."""
    if tipo not in ("solicitud", "declaracion_jurada"):
        return None

    def parrafo(texto: str, negrita: bool = False) -> dict:
        nodo = {"type": "text", "text": texto}
        if negrita:
            nodo["marks"] = [{"type": "bold"}]
        return {"type": "paragraph", "content": [nodo]}

    if tipo == "declaracion_jurada":
        d = datos_perfil()
        return {"type": "doc", "content": [
            parrafo(f"Yo, {d.get('autor') or '[nombres y apellidos]'}, identificado con DNI N.° {d.get('dni') or '[DNI]'}, "
                    f"con domicilio en {d.get('direccion') or '[domicilio]'}, declaro bajo juramento lo siguiente:"),
            parrafo("Que, [escriba aquí lo que declara]."),
            parrafo("Manifiesto que lo declarado corresponde a la verdad y que, si fuera falso, me sujeto a lo establecido "
                    "en el artículo 438 del Código Penal."),
        ]}
    return {"type": "doc", "content": [
        parrafo(exordio(datos_perfil())),
        parrafo("Que, [exponga aquí los hechos y el motivo de la solicitud]."),
        parrafo("POR LO EXPUESTO:", negrita=True),
        parrafo("Ruego a usted acceder a mi solicitud por ser de justicia."),
    ]}


# El perfil con que sale un documento personal si su dueño aún no llenó «Mis datos»: huecos a la vista. NUNCA el perfil
# de la entidad (2026-11-18: sin esta copia, el marco caía en MDD_PERFIL y la declaración salía firmada por el titular).
PERFIL_VACIO = "\n".join([
    "%% Perfil PERSONAL sin llenar (qillqasqa/servicios/personal.py): complete Qillqa → Personal → Mis datos.",
    "\\setmeta{autor}{[nombres y apellidos]}",
    "\\setmeta{cargo}{DNI N.° [DNI]}",
    "\\setmeta{lugar}{[lugar]}",
    *(f"\\setmeta{{{c}}}{{}}" for c in ("autorbanda", "siglas", "consigna", "lema", "distrito", "correo", "direccion",
                                         "celular", "telefono")),
]) + "\n"


def copiar_perfil(carpeta: Path) -> bool:
    """Deja en la carpeta del documento el perfil personal: el documento compila solo y a nombre de su dueño, también
    a mano con build.sh (la carpeta va primera en TEXINPUTS y su copia gana al perfil de la entidad). Sin perfil, deja
    uno con los huecos a la vista (`PERFIL_VACIO`) y devuelve False: nunca sale con el de la entidad."""
    origen = ruta_perfil()
    destino = carpeta / PERFIL
    if origen is not None and origen.is_file():
        shutil.copyfile(origen, destino)
        return True
    destino.write_text(PERFIL_VACIO, encoding="utf-8")
    return False


def metadata() -> list[str]:
    """Las líneas que pone en metadata.tex un documento personal: nada de la entidad en el papel (ni membrete, ni pie
    institucional, ni escudo, ni sello, ni marca de agua). Van después de las del tipo, así que ganan."""
    return [
        "%% Espacio personal (servicios/personal.py): sin membrete, sello ni marca de la entidad",
        "\\sinmembrete",
        "\\sinpieinstitucional",
        "\\sinmarcaagua",
        "\\setmeta{sinescudo}{si}",
        "\\setmeta{sello}{no}",
    ]


# --- Los anexos de siempre (2026-11-18, Edison: «mi copia de DNI debe estar lista para adjuntar en cualquier
# documento») -------------------------------------------------------------------------------------------------------
# Una lista de archivos del archivo personal con el nombre con que se citan («Copia del DNI»), guardada junto al perfil
# (`06-…/qillqa/anexos.json`), nunca en la base. La web los sube como adjuntos con la ruta de siempre de los adjuntos.

ANEXOS_RELATIVO = Path(CATEGORIA) / "qillqa" / "anexos.json"


def leer_anexos() -> list[dict]:
    import json

    raiz = raiz_personal()
    if raiz is None or not (raiz / ANEXOS_RELATIVO).is_file():
        return []
    try:
        filas = json.loads((raiz / ANEXOS_RELATIVO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    salida = []
    for f in filas if isinstance(filas, list) else []:
        ruta, etiqueta = str(f.get("ruta") or ""), " ".join(str(f.get("etiqueta") or "").split())[:160]
        try:
            existe = resolver(ruta).is_file()
        except FueraDelArchivo:
            existe = False
        salida.append({"etiqueta": etiqueta or Path(ruta).stem, "ruta": ruta, "existe": existe})
    return salida


def guardar_anexos(filas: list[dict]) -> list[dict]:
    """Valida cada ruta (dentro del archivo personal, un archivo, nunca la bóveda) y escribe la lista. Lanza
    FueraDelArchivo con la primera que no vale."""
    import json

    raiz = raiz_personal()
    if raiz is None:
        raise FueraDelArchivo("sin archivo personal")
    limpias = []
    for f in filas[:30]:
        ruta = str(f.get("ruta") or "")
        if not resolver(ruta).is_file():
            raise FueraDelArchivo(ruta)
        etiqueta = " ".join(str(f.get("etiqueta") or "").split())[:160] or Path(ruta).stem
        limpias.append({"etiqueta": etiqueta, "ruta": ruta})
    destino = raiz / ANEXOS_RELATIVO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(limpias, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return leer_anexos()


# --- Mi archivo: el archivo personal leído en vivo (nada se copia a la base) ---------------------------------------


class FueraDelArchivo(Exception):
    """La ruta pedida no está dentro del archivo personal (o es una de las que nunca se muestran)."""


def resolver(relativa: str) -> Path:
    """La ruta pedida dentro del archivo personal, comprobada: sin `..`, sin enlaces que salgan del archivo y nunca la
    bóveda del segundo factor. Lanza FueraDelArchivo; la API responde 404."""
    raiz = raiz_personal()
    if raiz is None:
        raise FueraDelArchivo("sin archivo personal")
    partes = [p for p in Path(relativa or "").parts if p not in ("", ".", "/")]
    if any(p == ".." or p.startswith(".") for p in partes) or (partes and partes[0] in OCULTOS_ARCHIVO):
        raise FueraDelArchivo(relativa)
    ruta = (raiz / Path(*partes)) if partes else raiz
    real, raiz_real = ruta.resolve(), raiz.resolve()
    if real != raiz_real and raiz_real not in real.parents:
        raise FueraDelArchivo(relativa)
    if not ruta.exists():
        raise FueraDelArchivo(relativa)
    return ruta


def _visible(p: Path, raiz: Path) -> bool:
    if p.name.startswith("."):
        return False
    rel = p.relative_to(raiz).parts
    return not (rel and rel[0] in OCULTOS_ARCHIVO)


def _entrada(p: Path, raiz: Path) -> dict:
    st = p.stat()
    carpeta = p.is_dir()
    return {"nombre": p.name, "ruta": str(p.relative_to(raiz)), "carpeta": carpeta,
            "tamano": None if carpeta else st.st_size, "modificado": int(st.st_mtime),
            "extension": "" if carpeta else p.suffix.lower().lstrip(".")}


def listar(relativa: str = "") -> dict:
    """Lo que hay en una carpeta del archivo personal: carpetas primero y luego archivos, por nombre."""
    raiz = raiz_personal()
    carpeta = resolver(relativa)
    if not carpeta.is_dir():
        raise FueraDelArchivo(relativa)
    hijos = [p for p in carpeta.iterdir() if _visible(p, raiz)]
    hijos.sort(key=lambda p: (not p.is_dir(), p.name.lower()))
    return {"ruta": "" if carpeta == raiz else str(carpeta.relative_to(raiz)),
            "entradas": [_entrada(p, raiz) for p in hijos]}


def buscar(texto: str, limite: int = 200) -> list[dict]:
    """Archivos y carpetas cuyo NOMBRE contiene todas las palabras de `texto` (sin tildes ni mayúsculas). Solo nombres:
    el contenido no se lee."""
    raiz = raiz_personal()
    palabras = [w for w in snake(texto, 200).split("_") if w]
    if raiz is None or not palabras:
        return []
    salida: list[dict] = []
    for actual, carpetas, archivos in os.walk(raiz):
        base = Path(actual)
        carpetas[:] = sorted(c for c in carpetas if _visible(base / c, raiz))
        for nombre in sorted(carpetas) + sorted(archivos):
            p = base / nombre
            if not _visible(p, raiz):
                continue
            if all(w in snake(nombre, 300) for w in palabras):
                salida.append(_entrada(p, raiz))
                if len(salida) >= limite:
                    return salida
    return salida


def resumen() -> list[dict]:
    """Las categorías del archivo personal con cuántos archivos tiene cada una (para la portada de «Mi archivo»)."""
    raiz = raiz_personal()
    if raiz is None:
        return []
    salida = []
    for p in sorted(raiz.iterdir()):
        if p.is_dir() and _visible(p, raiz):
            total = sum(len([f for f in fs if not f.startswith(".")]) for _, _, fs in os.walk(p))
            salida.append({"nombre": p.name, "ruta": p.name, "archivos": total})
    return salida


# --- Drive: escribir en el archivo personal (2026-11-28) ------------------------------------------------------------
# Edison: «crear un nuevo módulo solo para mí que sea mi drive». Un explorador que solo mira se queda corto, así que
# aquí están las cuatro escrituras, todas dentro del archivo personal y todas reversibles:
#
#   subir(carpeta, nombre, datos)   guarda un archivo; si el nombre ya está, le pone « (2)» (nunca pisa nada)
#   crear_carpeta(carpeta, nombre)  una carpeta nueva
#   renombrar(ruta, nombre)         cambia el nombre de un archivo o una carpeta (en su mismo sitio)
#   a_papelera(ruta)                lo aparta a `.papelera/<cuándo>/`, que empieza con punto y por eso no se lista ni
#                                   se puede pedir por ruta (`resolver`); de ahí lo saca `restaurar`
#
# Nada se borra de verdad: vaciar la papelera es cosa del dueño en su equipo, no de una pantalla web.

PAPELERA = ".papelera"
# Lo más grande que se acepta de una subida, como en los adjuntos de la entidad.
MAX_BYTES = 60 * 1024 * 1024
# Lo que nunca se escribe en un nombre (y lo que el sistema de archivos no admite).
_NOMBRE_MALO = re.compile(r'[/\\\x00-\x1f]')


def nombre_limpio(nombre: str) -> str:
    """El nombre tal como se guarda: sin barras, sin control, sin puntos al principio y de 180 letras como mucho."""
    limpio = _NOMBRE_MALO.sub("", " ".join(str(nombre or "").split())).strip(" .")
    if not limpio:
        raise FueraDelArchivo("nombre vacío")
    return limpio[:180]


def _libre(carpeta: Path, nombre: str) -> Path:
    """`informe.pdf` → `informe (2).pdf` si ya está (hasta 99; después, con la hora)."""
    destino = carpeta / nombre
    if not destino.exists():
        return destino
    tronco, sufijo = destino.stem, destino.suffix
    for n in range(2, 100):
        candidato = carpeta / f"{tronco} ({n}){sufijo}"
        if not candidato.exists():
            return candidato
    return carpeta / f"{tronco} ({datetime.now():%Y%m%d-%H%M%S}){sufijo}"


def subir(relativa: str, nombre: str, datos: bytes) -> dict:
    """Guarda un archivo en esa carpeta del archivo personal y devuelve su entrada."""
    carpeta = resolver(relativa)
    if not carpeta.is_dir():
        raise FueraDelArchivo(relativa)
    if len(datos) > MAX_BYTES:
        raise FueraDelArchivo("demasiado grande")
    destino = _libre(carpeta, nombre_limpio(nombre))
    destino.write_bytes(datos)
    return _entrada(destino, raiz_personal())


def crear_carpeta(relativa: str, nombre: str) -> dict:
    """Una carpeta nueva dentro de otra; si el nombre ya está, devuelve la que hay (no falla por eso)."""
    padre = resolver(relativa)
    if not padre.is_dir():
        raise FueraDelArchivo(relativa)
    destino = padre / nombre_limpio(nombre)
    destino.mkdir(exist_ok=True)
    if not destino.is_dir():
        raise FueraDelArchivo(nombre)
    return _entrada(destino, raiz_personal())


def renombrar(relativa: str, nombre: str) -> dict:
    """Cambia el nombre sin moverlo de sitio. La raíz del archivo personal no se renombra."""
    actual = resolver(relativa)
    raiz = raiz_personal()
    if raiz is None or actual == raiz.resolve() or actual == raiz:
        raise FueraDelArchivo(relativa)
    destino = _libre(actual.parent, nombre_limpio(nombre))
    actual.rename(destino)
    return _entrada(destino, raiz)


def a_papelera(relativa: str) -> str:
    """Aparta un archivo o una carpeta: se va a `.papelera/<cuándo>/<como se llamaba>`, de donde se puede restaurar.
    Devuelve la llave con que se restaura."""
    actual = resolver(relativa)
    raiz = raiz_personal()
    if raiz is None or actual == raiz.resolve() or actual == raiz:
        raise FueraDelArchivo(relativa)
    llave = f"{datetime.now():%Y%m%d-%H%M%S-%f}"
    caja = raiz / PAPELERA / llave
    caja.mkdir(parents=True, exist_ok=True)
    # De dónde salió, para devolverlo a su sitio.
    (caja / "de.txt").write_text(str(actual.relative_to(raiz)), encoding="utf-8")
    shutil.move(str(actual), str(caja / actual.name))
    return llave


def papelera() -> list[dict]:
    """Lo apartado, de lo más reciente a lo más viejo."""
    raiz = raiz_personal()
    if raiz is None or not (raiz / PAPELERA).is_dir():
        return []
    salida = []
    for caja in sorted((raiz / PAPELERA).iterdir(), reverse=True):
        if not caja.is_dir():
            continue
        cosas = [p for p in caja.iterdir() if p.name != "de.txt"]
        if not cosas:
            continue
        try:
            de = (caja / "de.txt").read_text(encoding="utf-8").strip()
        except OSError:
            de = ""
        salida.append({"llave": caja.name, "nombre": cosas[0].name, "carpeta": cosas[0].is_dir(),
                       "de": str(Path(de).parent) if de else "", "cuando": int(caja.stat().st_mtime)})
    return salida


def restaurar(llave: str) -> dict:
    """Devuelve a su sitio lo apartado. Si su carpeta ya no está, se rehace; si allí hay otro con ese nombre, va al
    lado con « (2)»."""
    raiz = raiz_personal()
    caja = (raiz / PAPELERA / nombre_limpio(llave)) if raiz else None
    if raiz is None or caja is None or not caja.is_dir():
        raise FueraDelArchivo(llave)
    cosas = [p for p in caja.iterdir() if p.name != "de.txt"]
    if not cosas:
        raise FueraDelArchivo(llave)
    try:
        de = Path((caja / "de.txt").read_text(encoding="utf-8").strip())
    except OSError:
        de = Path(cosas[0].name)
    padre = raiz / de.parent
    padre.mkdir(parents=True, exist_ok=True)
    destino = _libre(padre, cosas[0].name)
    shutil.move(str(cosas[0]), str(destino))
    shutil.rmtree(caja, ignore_errors=True)
    return _entrada(destino, raiz)


# --- La petición dentro del espacio personal ------------------------------------------------------------------------

CABECERA = "x-qillqa-espacio"
MODO: contextvars.ContextVar[bool] = contextvars.ContextVar("qillqa_espacio_personal", default=False)
# Lo que se puede LEER de otros módulos desde el espacio personal (nada se escribe en ellos).
LECTURAS = frozenset({"directorio.v1", "biblioteca.v1", "normas.v1", "identidad.v1"})
# Las tablas que llevan la marca `personal` (modelos.py): el documento y lo que cuelga de él.
_MARCADAS: tuple = ()


def en_espacio() -> bool:
    return MODO.get()


def entrar(usuario, cabecera: str | None) -> bool:
    """Lo llama el anfitrión al reconocer a la cuenta de la petición: enciende el espacio personal SOLO si la web lo
    pidió y la cuenta es la del dueño. Para cualquier otra cuenta la cabecera no hace nada (y nada se le dice)."""
    if (cabecera or "").strip().lower() == "personal" and es_dueno(usuario):
        MODO.set(True)
        return True
    return False


def silencio() -> bool:
    """¿Se calla lo que saldría hacia otros (eventos, avisos, otros módulos)? Dentro del espacio personal, siempre."""
    return MODO.get()


def opcional(nombre: str):
    """`tiqsi.modulo.opcional`, cerrado dentro del espacio personal: solo las lecturas de `LECTURAS`; para lo demás
    (la Agenda, las tareas, la Mesa de Partes, las etiquetas, el Mapa…) no hay módulo, como si no estuviera."""
    from tiqsi.modulo import opcional as _opcional

    if MODO.get() and nombre not in LECTURAS:
        return None
    return _opcional(nombre)


def instalar() -> None:
    """El filtro en la raíz (una vez por proceso): en cada SELECT del ORM que toque una tabla marcada, la condición
    `personal IS <MODO>`; y en cada fila nueva de una tabla marcada creada dentro del espacio personal, `personal`."""
    global _MARCADAS
    if _MARCADAS:
        return
    from sqlalchemy import event
    from sqlalchemy.orm import Session, with_loader_criteria

    from qillqasqa import modelos

    _MARCADAS = tuple(c for c in vars(modelos).values()
                      if isinstance(c, type) and issubclass(c, modelos.BaseQillqasqa) and c is not modelos.BaseQillqasqa
                      and "personal" in getattr(getattr(c, "__table__", None), "c", {}))

    @event.listens_for(Session, "do_orm_execute")
    def _filtrar(estado) -> None:  # noqa: ANN001
        if not estado.is_select or estado.is_column_load or estado.is_relationship_load:
            return
        clases = {m.class_ for m in estado.all_mappers}
        modo = MODO.get()
        opciones = [with_loader_criteria(c, c.personal.is_(modo), include_aliases=True) for c in _MARCADAS if c in clases]
        if opciones:
            estado.statement = estado.statement.options(*opciones)

    for clase in _MARCADAS:
        @event.listens_for(clase, "before_insert")
        def _marcar(_mapper, _conexion, fila) -> None:  # noqa: ANN001
            if MODO.get():
                fila.personal = True
