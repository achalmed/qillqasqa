"""Los FORMATOS de una hoja (2026-12-07): con qué nace y en qué papel sale.

Edison, después de rehacer a mano un texto sustitutorio para el diputado (encabezado, nombre de quien suscribe, sangría,
espacio para firmar): «esos formatos debemos tener listos en el módulo Hojas, para no estar pasando esta situación». Una
hoja nueva se elige de esta lista y nace con su texto: los rótulos, la fórmula de presentación con el nombre del titular,
el lugar y la fecha de hoy y el bloque de firma con su aire para firmar a mano. Lo que falta por escribir va entre
corchetes, «[Inserta aquí: …]», como en las plantillas del marco.

El nombre, el cargo y el lugar salen del PERFIL de la entidad (`catalogos_legislativos.perfil()`, el perfil-despacho.tex de
MDD_PERFIL), nunca de este repositorio: sin perfil, el formato usa «Nombre Apellido» y «Diputado de la República», como
las plantillas neutras del marco.

Puro (sin base de datos): pruebas en tests/test_hojas_formatos.py.
"""
from __future__ import annotations

import re
from datetime import date

# El papel del PDF (lo aplica la clase `hoja` del marco al leer \meta{papel}).
PAPELES: list[dict[str, str]] = [
    {"clave": "camara", "nombre": "Cámara de Diputados",
     "descripcion": "El papel del proyecto de ley: escudo, banda con el nombre, los dos lemas y el pie del Congreso."},
    {"clave": "congreso", "nombre": "Congreso, con los datos de la entidad",
     "descripcion": "El membrete del Congreso y, al pie, la dirección, el correo y el celular de la entidad."},
    {"clave": "blanco", "nombre": "Sin membrete",
     "descripcion": "Solo el texto y el número de página: para leer, ensayar o pegar en otro documento."},
    # El de la ayuda memoria (2026-12-07, Edison, con la de los PL 520, 608, 929 y 933 como modelo): sin membrete, la
    # cabecera corrida (el nombre de la hoja y el folio sobre una línea fina), el pie de la entidad y la letra serif del
    # modelo; los títulos de nivel 1, 3, 4 y 5 arman el bloque del título (hoja.cls: \hojaencabezado).
    {"clave": "memoria", "nombre": "Ayuda memoria",
     "descripcion": "Cabecera corrida con el nombre de la hoja, pie de la entidad y letra de lectura: para el diputado."},
    # La hoja HORIZONTAL (2026-12-10): la matriz de la Semana de Representación se armaba como LaTeX suelto porque la
    # hoja no tenía cómo ponerse horizontal (solo giraba cada cuadro, con su salto de página y el membrete de costado).
    # A4 horizontal con la cabecera corrida y el pie de la ayuda memoria, la letra de los datos y los cuadros en letra
    # pequeña (hoja.cls: «apaisado»; TABLA_DEL_PAPEL). `orientacion` le dice a la pantalla que la hoja es ancha.
    {"clave": "apaisado", "nombre": "Apaisado, para matrices", "orientacion": "horizontal",
     "descripcion": "La hoja horizontal, con cabecera corrida y pie de la entidad: para matrices y cuadros anchos."},
]
CLAVES_PAPEL = tuple(p["clave"] for p in PAPELES)
PAPEL_POR_OMISION = "camara"
# La letra de los cuadros en cada papel (claves de `fmt_tabla_tamano`, latex/generador.py): en el apaisado, pequeña, para
# que un cuadro de ocho columnas quepa; en los demás, la de siempre.
TABLA_DEL_PAPEL = {"apaisado": "diminuto"}

MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre",
         "diciembre")
LINEA_FIRMA = "_" * 39


def papel_valido(papel: str | None) -> str:
    return papel if papel in CLAVES_PAPEL else PAPEL_POR_OMISION


def tabla_del_papel(papel: str | None) -> str:
    """La clave del tamaño de letra de los cuadros en ese papel ('' = la de siempre)."""
    return TABLA_DEL_PAPEL.get(papel_valido(papel), "")


def papel_de(formato: str | None) -> str:
    """El papel con que nace una hoja de ese formato (la ayuda memoria, el suyo; los demás, el de la Cámara)."""
    f = next((x for x in FORMATOS if x["clave"] == formato), None)
    return papel_valido((f or {}).get("papel"))


def pie_despacho(perfil: dict[str, str] | None) -> str:
    """«Despacho del diputado Nombre Apellido» (o «de la diputada»): el pie del papel de la ayuda memoria."""
    f = firmante(perfil)
    cargo = f["quien_suscribe"].split()[1]
    return f"Despacho {'de la' if f['quien_suscribe'].startswith('la ') else 'del'} {cargo} {f['nombre']}"


def periodo_anual(d: date | None = None) -> str:
    """El periodo anual de sesiones: del 27 de julio de un año al 26 de julio del siguiente («2026-2027»)."""
    d = d or date.today()
    inicio = d.year if (d.month, d.day) >= (7, 27) else d.year - 1
    return f"{inicio}-{inicio + 1}"


def fecha_larga(d: date | None = None) -> str:
    """«7 de diciembre de 2026» (sin cero delante y con «de», como el Word de la entidad)."""
    d = d or date.today()
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def firmante(perfil: dict[str, str] | None) -> dict[str, str]:
    """Quién firma: nombre, cargo, lugar y el artículo de «el diputado que suscribe»."""
    p = perfil or {}
    nombre = (p.get("autor") or "").strip() or "Nombre Apellido"
    cargo = (p.get("cargo") or "").strip() or "Diputado de la República"
    primera = cargo.split()[0].lower() if cargo.split() else "diputado"
    femenino = primera in ("diputada", "senadora", "presidenta", "vicepresidenta")
    return {"nombre": nombre, "cargo": cargo, "lugar": (p.get("lugar") or "").strip() or "Lima",
            "quien_suscribe": f"{'la' if femenino else 'el'} {primera} que suscribe"}


# ── nodos del editor (TipTap) ───────────────────────────────────────────────

def _texto(t: str, negrita: bool = False) -> dict:
    nodo: dict = {"type": "text", "text": t}
    if negrita:
        nodo["marks"] = [{"type": "bold"}]
    return nodo


def _p(*partes: dict | str, alinear: str = "justify") -> dict:
    contenido = [_texto(x) if isinstance(x, str) else x for x in partes if x]
    nodo: dict = {"type": "paragraph", "attrs": {"textAlign": alinear}}
    if contenido:
        nodo["content"] = contenido
    return nodo


def _vacio() -> dict:
    return {"type": "paragraph", "attrs": {"textAlign": "justify"}}


def _titulo(t: str) -> dict:
    return _p(_texto(t, True), alinear="center")


def _encabezado(t: str, nivel: int) -> dict:
    """Un título del editor. En la hoja (hoja.cls: «hojaencabezado») el 2 es el de sección, el que crea la barra; el 1,
    el 3, el 4 y el 5 arman el bloque del título de la ayuda memoria (título, subtítulo, antetítulo y fecha)."""
    return {"type": "heading", "attrs": {"level": nivel}, "content": [_texto(t)]}


def _vinetas(*items: str) -> dict:
    return {"type": "bulletList", "content": [{"type": "listItem", "content": [_p(t)]} for t in items]}


def _rotulo(t: str) -> dict:
    return _p(_texto(t, True), alinear="left")


def _celda(t: str, cabecera: bool = False) -> dict:
    return {"type": "tableHeader" if cabecera else "tableCell", "attrs": {"colspan": 1, "rowspan": 1},
            "content": [{"type": "paragraph", "content": [_texto(t)] if t else []}]}


def _tabla(cabecera: list[str], filas: list[list[str]]) -> dict:
    return {"type": "table", "content": [
        {"type": "tableRow", "content": [_celda(c, True) for c in cabecera]},
        *({"type": "tableRow", "content": [_celda(c) for c in fila]} for fila in filas)]}


def bloque_firma(perfil: dict[str, str] | None, *, con_fecha: bool = True, hoy: date | None = None) -> list[dict]:
    """Lugar y fecha, TRES líneas en blanco (el aire para firmar a mano: la hoja las respeta en el PDF), la línea, el
    nombre en mayúsculas y el cargo. Edison, 2026-12-07: «no dejaste espacio para firmar»."""
    f = firmante(perfil)
    salida = [_p(f"{f['lugar']}, {fecha_larga(hoy)}.")] if con_fecha else []
    return salida + [_vacio(), _vacio(), _vacio(), _p(LINEA_FIRMA, alinear="center"),
                     _p(_texto(f["nombre"].upper(), True), alinear="center"), _p(f["cargo"], alinear="center")]


# ── los formatos ────────────────────────────────────────────────────────────

def _texto_sustitutorio(perfil: dict[str, str] | None, hoy: date | None) -> list[dict]:
    f = firmante(perfil)
    return [
        _titulo("TEXTO SUSTITUTORIO"),
        _p(_texto("SUSTENTACIÓN: ", True),
           "Que, en atención a que [Inserta aquí: las proposiciones legislativas y lo que plantean], "
           f"{f['quien_suscribe']}, {f['nombre']}, al amparo del artículo 141 del Reglamento de la Cámara de "
           "Diputados, presenta el siguiente texto sustitutorio al predictamen de la Comisión de [Inserta aquí]:"),
        _titulo("TEXTO SUSTITUTORIO"),
        _titulo("LEY QUE [INSERTA AQUÍ: EL OBJETO, EN UNA FRASE]"),
        _rotulo("Artículo único. [Inserta aquí: el epígrafe]"),
        _p("[Inserta aquí: el texto del artículo.]"),
        *bloque_firma(perfil, hoy=hoy),
    ]


def _oralizacion(perfil: dict[str, str] | None, hoy: date | None) -> list[dict]:
    return [
        _titulo("ORALIZACIÓN"),
        _p(_texto("Tema: ", True), "[Inserta aquí: el proyecto, el dictamen o la moción]"),
        _p(_texto("Tiempo: ", True), "[Inserta aquí: los minutos que da la Mesa]"),
        _vacio(),
        _p("Señor presidente, colegas diputados:"),
        _p("[Inserta aquí: de qué se trata, en dos frases.]"),
        _p("[Inserta aquí: el problema, con una cifra y su fuente.]"),
        _p("[Inserta aquí: qué propone el texto y a quién beneficia.]"),
        _p("[Inserta aquí: el pedido concreto a la representación nacional.]"),
        _p("Muchas gracias, señor presidente."),
    ]


def _ayuda_memoria(perfil: dict[str, str] | None, hoy: date | None) -> list[dict]:
    """La estructura es la de la norma (`prompts/06 legislativo/prompt_22_ayuda_memoria.md` y su contrato de pegado,
    `qillqa/backend/app/esquemas/pegado/ayuda-memoria.yml`): el título, «En pocas líneas» (tres como máximo), las
    afirmaciones en orden de lectura, cada una con su clase (H, D, I, E, Hi, P) y su fuente, las recomendaciones y las
    observaciones de lo que falta. Del modelo de los PL 520, 608, 929 y 933 (2026-12-07) viene solo el formato: el
    bloque del título por niveles y el papel «memoria» (Edison: «solo te pasé el formato, no la estructura»)."""
    return [
        _encabezado(f"Cámara de Diputados · Periodo {periodo_anual(hoy)}", 4),
        _encabezado("Ayuda memoria", 1),
        _encabezado("[Inserta aquí: el tema en una línea]", 3),
        _encabezado(f"[Inserta aquí: para qué, la reunión, el debate o la entrevista] · {fecha_larga(hoy)}", 5),
        _encabezado("En pocas líneas", 2),
        _p("[Inserta aquí: la respuesta a la pregunta, en tres líneas como máximo.]"),
        _encabezado("Afirmaciones", 2),
        _p("[H] [Inserta aquí: un hecho comprobado, con su fuente entre paréntesis.]"),
        _p("[D] [Inserta aquí: un dato oficial, con la entidad que lo publica.]"),
        _p("[I] [Inserta aquí: lo que significa la norma para el caso, con la norma que interpreta.]"),
        _p("[P] [Inserta aquí: lo que el diputado podría hacer, después de lo que lo sostiene.]"),
        _encabezado("Recomendaciones", 2),
        _vinetas("[Inserta aquí: un paso concreto.]"),
        _encabezado("Observaciones", 2),
        _vinetas("[VACÍO] [Inserta aquí: lo que las fuentes no dicen.]", "[VERIFICAR] [Inserta aquí: lo que falta confirmar.]"),
    ]


def _matriz(perfil: dict[str, str] | None, hoy: date | None) -> list[dict]:
    """Una matriz de trabajo (2026-12-10): el bloque del título y un cuadro ancho con el diseño de Consolidados, que se
    numera solo. Nace en el papel apaisado."""
    cabecera = ["", "Asunto", "Antecedente", "Respuesta recibida", "Acción propuesta", "Responsable", "Fecha"]
    anchos = [28, 120, 150, 130, 150, 70, 52]
    tabla = _tabla(cabecera, [["", "[Inserta aquí]", "", "", "", "", ""] for _ in range(3)])
    tabla["attrs"] = {"numerar": True, "estilo": "datos"}
    for celda, ancho in zip(tabla["content"][0]["content"], anchos):
        celda["attrs"]["colwidth"] = [ancho]
    return [
        _encabezado(f"Cámara de Diputados · Periodo {periodo_anual(hoy)}", 4),
        _encabezado("Matriz", 1),
        _encabezado("[Inserta aquí: de qué es la matriz]", 3),
        _encabezado(fecha_larga(hoy), 5),
        _encabezado("1. [Inserta aquí: el nombre del cuadro]", 2),
        tabla,
        _vacio(),
    ]


def _cuadro(cabecera: list[str], anchos: list[int], filas: int = 3, fuente: str = "", numerar: bool = False) -> dict:
    """Un cuadro de la matriz con el diseño de Consolidados, centrado en vertical y con filas vacías por llenar."""
    tabla = _tabla(cabecera, [["" for _ in cabecera] for _ in range(filas)])
    tabla["attrs"] = {"estilo": "datos", "vertical": "centro", "numerar": numerar, **({"fuente": fuente} if fuente else {})}
    for celda, ancho in zip(tabla["content"][0]["content"], anchos):
        celda["attrs"]["colwidth"] = [ancho]
    return tabla


# La verificación previa de las reuniones (2026-12-15): en la Semana de Representación salieron oficios que INVITABAN a
# reuniones que una comisión había pedido por Mesa de Partes, con su hora y su sede, y a destinatarios que no eran los
# titulares de su organización. Antes de oficiar una reunión se llena su fila; la revisión al numerar lo vuelve a mirar
# (servicios/verificacion.py, `alertas`). Las columnas son las de la sección 2.1 de la matriz de diciembre de 2026.
CABECERA_VERIFICACION = ["Reunión", "Quién convoca", "Pedido recibido", "Documento de la entidad", "Destinatario y fuente",
                         "Por confirmar"]
NOTA_VERIFICACION = ("Antes de oficiar una reunión se llena esta fila: si llegó un pedido a Mesa de Partes, quien lo pidió "
                     "convoca y fija el lugar, y el despacho solo confirma; si convoca el despacho, se invita. El "
                     "destinatario sale del Directorio cotejado con una fuente oficial con fecha; lo que no se confirma va "
                     "en la última columna y el oficio sale sin ese dato.")


def _matriz_sr(perfil: dict[str, str] | None, hoy: date | None) -> list[dict]:
    """La matriz de la Semana de Representación (2026-12-15): las acciones por problemática, el calendario con su
    verificación previa OBLIGATORIA de cada reunión, los pedidos de información y la programación de reuniones. Nace en el
    papel apaisado; la estructura es la de la matriz de diciembre de 2026, que se armó a mano."""
    return [
        _encabezado(f"Cámara de Diputados · Periodo {periodo_anual(hoy)}", 4),
        _encabezado("Semana de Representación de [Inserta aquí: el mes]", 1),
        _encabezado("Matriz de cumplimiento: problemáticas, pedidos de información, reuniones e iniciativas", 3),
        _encabezado("[Inserta aquí: el departamento y las provincias] · [Inserta aquí: del día al día]", 5),
        _encabezado("1. Matriz de acciones por problemática", 2),
        _cuadro(["N.º", "Problemática", "Pedidos de información", "Reunión institucional", "Reunión con organizaciones",
                 "Proyecto de ley", "Acción de fondo"], [34, 118, 185, 160, 150, 122, 135]),
        _encabezado("2. Calendario de actividades", 2),
        _cuadro(["", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"], [70, 150, 145, 145, 145, 140, 140], 4),
        _encabezado("2.1 Verificación previa de las reuniones", 2),
        _p(NOTA_VERIFICACION),
        _cuadro(CABECERA_VERIFICACION, [150, 150, 170, 150, 190, 140],
                fuente="Mesa de Partes, Gestión documental, Directorio y fuentes oficiales citadas; corte al "
                       f"{fecha_larga(hoy)}."),
        _encabezado("3. Pedidos de información", 2),
        _cuadro(["N.º", "Destinatario", "Objeto del pedido", "Tipo", "Antecedente", "Oficio", "Problemática"],
                [34, 150, 290, 78, 110, 120, 86]),
        _encabezado("4. Programación de reuniones", 2),
        _cuadro(["Mesa", "Convocados", "Teléfono", "Problemáticas", "Día, hora y sede"], [130, 250, 190, 90, 210]),
        _vacio(),
    ]


FORMATOS: list[dict] = [
    {"clave": "blanco", "nombre": "En blanco", "titulo": "",
     "descripcion": "Una hoja vacía, en papel de la Cámara.", "armar": lambda perfil, hoy: [_vacio()]},
    {"clave": "texto_sustitutorio", "nombre": "Texto sustitutorio", "titulo": "Texto sustitutorio",
     "descripcion": "Sustentación con el artículo 141 y el nombre de quien suscribe, la ley y la firma con su espacio.",
     "armar": _texto_sustitutorio},
    {"clave": "oralizacion", "nombre": "Oralización", "titulo": "Oralización",
     "descripcion": "Lo que se lee en el Pleno o en la comisión: saludo, sustento, pedido y cierre.", "armar": _oralizacion},
    {"clave": "ayuda_memoria", "nombre": "Ayuda memoria", "titulo": "Ayuda memoria", "papel": "memoria",
     "descripcion": "Para el diputado: en pocas líneas, las afirmaciones con su clase y su fuente, las recomendaciones y "
                    "lo que falta. Con su propio papel: cabecera corrida y pie de la entidad.",
     "armar": _ayuda_memoria},
    {"clave": "matriz", "nombre": "Matriz", "titulo": "Matriz", "papel": "apaisado",
     "descripcion": "Un cuadro ancho en hoja horizontal: asuntos, antecedentes, acciones, responsables y fechas.",
     "armar": _matriz},
    {"clave": "matriz_sr", "nombre": "Matriz de la Semana de Representación",
     "titulo": "Matriz de la Semana de Representación", "papel": "apaisado",
     "descripcion": "Acciones por problemática, calendario con la verificación previa de cada reunión (quién convoca, "
                    "pedido recibido, destinatario y fuente), pedidos de información y reuniones.",
     "armar": _matriz_sr},
]
CLAVES_FORMATO = tuple(x["clave"] for x in FORMATOS)


def lista() -> list[dict[str, str]]:
    """Lo que la pantalla muestra al crear una hoja (sin el texto)."""
    return [{k: x[k] for k in ("clave", "nombre", "descripcion")} for x in FORMATOS]


def armar(clave: str, perfil: dict[str, str] | None, hoy: date | None = None) -> tuple[str, dict]:
    """(título, cuerpo) de una hoja nueva con ese formato. Una clave desconocida da la hoja en blanco."""
    f = next((x for x in FORMATOS if x["clave"] == clave), FORMATOS[0])
    return f["titulo"], {"type": "doc", "content": f["armar"](perfil, hoy)}


# ── «Llevar a Hojas» (2026-12-07): una figura o un cuadro de Consolidados o del Observatorio ───────────────────────

# Edison: «el mejor lugar para el formato de tablas y figuras, tanto del Observatorio como de Consolidados, va a ser el
# módulo Hojas». Lo que llega es la PIEZA con sus datos (no una imagen): su título, su fuente, la tabla y, si la trae, la
# especificación del gráfico (las clases de figura de datafw). La hoja nace con la figura (nodo `grafico`, que se edita
# con todas sus herramientas) y el cuadro de datos debajo (nodo `table` con su rótulo y su fuente); en papel blanco no:
# en el de la Cámara, como toda hoja.

def _numero(v) -> float | None:
    from qillqasqa.latex.grafico import _numero as numero
    return numero(v)


def _cifra_celda(v) -> str:
    from qillqasqa.latex.grafico import cifra
    if v is None or v == "":
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return cifra(float(v))
    return str(v)


def _es_periodo(e: str) -> bool:
    return bool(_RE_PERIODO.match(e.strip()))


_RE_PERIODO = re.compile(r"^(\d{4}([-/ ]?(\d{1,2}|t[1-4]|s[12]))?|(%s)\.? ?\d{2,4})$" % "|".join(m[:3] for m in MESES), re.I)


def _tabla_larga(columnas: list[str], filas: list[list]) -> dict | None:
    """Una tabla «larga», como las del Observatorio (Territorio | Periodo | Valor | Unidad): una fila por grupo y periodo.
    Se pivota: los periodos son las categorías (en orden), cada grupo una serie (hasta doce) y la unidad, el título del
    eje. Sin columna de periodo y de valor, None."""
    cab = [c.strip().lower() for c in columnas]
    def col(*nombres: str) -> int | None:
        return next((j for j, c in enumerate(cab) if any(c.startswith(n) for n in nombres)), None)
    jp, jv = col("periodo", "período", "año", "anio", "fecha", "mes", "trimestre"), col("valor", "cifra", "monto")
    if jp is None or jv is None:
        return None
    ju = col("unidad")
    jg = next((j for j in range(len(columnas)) if j not in (jp, jv, ju)
               and all(_numero(f[j] if j < len(f) else None) is None for f in filas)), None)
    celda = lambda f, j: str(f[j]).strip() if j is not None and j < len(f) and f[j] is not None else ""  # noqa: E731
    periodos = sorted({celda(f, jp) for f in filas if celda(f, jp)})
    grupos = list(dict.fromkeys(celda(f, jg) for f in filas))[:12] if jg is not None else [""]
    valor = {(celda(f, jg) if jg is not None else "", celda(f, jp)): _numero(f[jv] if jv < len(f) else None) for f in filas}
    unidades = {celda(f, ju) for f in filas} - {""} if ju is not None else set()
    return {"tipo": "lineas" if len(periodos) > 8 else "columnas", "series": grupos if len(grupos) > 1 else [],
            "eje": next(iter(unidades)) if len(unidades) == 1 else str(columnas[jv]),
            "filas": [{"etiqueta": per, "valores": [valor.get((g, per)) for g in grupos]} for per in periodos[:60]]}


def grafico_desde_tabla(columnas: list[str], filas: list[list]) -> dict | None:
    """La especificación del gráfico que una tabla sugiere (pura): la primera columna da las categorías y las columnas con
    cifras, las series (hasta doce). Muchas filas o años: líneas; una sola serie: barras; varias: columnas. Sin
    columnas con cifras, ninguno."""
    if len(columnas) < 2 or not filas:
        return None
    larga = _tabla_larga(columnas, filas)
    if larga:
        return larga
    numericas = [j for j in range(1, len(columnas)) if any(_numero(f[j] if j < len(f) else None) is not None for f in filas)][:12]
    if not numericas:
        return None
    etiquetas = [str(f[0] if f else "") for f in filas]
    # Un PERIODO (2024, 2026-09, 2026-T3, «setiembre 2026») va en orden de tiempo: columnas si son pocos, líneas si son
    # muchos; nunca barras ordenadas de mayor a menor (2026-12-07: «Oficios enviados por mes» salió con octubre primero).
    periodos = bool(etiquetas) and all(_es_periodo(e) for e in etiquetas if e.strip())
    if periodos:
        tipo = "lineas" if len(filas) > 8 else "columnas"
    else:
        tipo = "lineas" if len(filas) > 15 else ("barras" if len(numericas) == 1 else "columnas")
    return {"tipo": tipo, "series": [str(columnas[j]) for j in numericas] if len(numericas) > 1 else [],
            "eje": str(columnas[numericas[0]]) if len(numericas) == 1 else "",
            "filas": [{"etiqueta": etiquetas[i], "valores": [_numero(f[j] if j < len(f) else None) for j in numericas]}
                      for i, f in enumerate(filas[:60])]}


def grafico_desde_consolidado(espec: dict) -> tuple[dict, list[str], list[list]]:
    """La especificación de un gráfico de Consolidados (servicios/graficos.py de Qillqa: categorías, series con su eje,
    unidad, unidad2 y referencias) → (la de aquí, columnas y filas del cuadro de datos). Pura."""
    categorias = [str(c) for c in (espec.get("categorias") or [])][:60]
    series = [s for s in (espec.get("series") or []) if isinstance(s, dict)][:12]
    nombres = [str(s.get("nombre") or f"Serie {i + 1}") for i, s in enumerate(series)]
    valores = [[_numero(v) for v in (s.get("valores") or [])] for s in series]
    filas = [{"etiqueta": c, "valores": [(v[i] if i < len(v) else None) for v in valores]} for i, c in enumerate(categorias)]
    segundo = [n for n, s in zip(nombres, series) if s.get("eje") == 2]
    grafico = {"tipo": espec.get("tipo") or "barras", "series": nombres if len(nombres) > 1 else [], "filas": filas,
               "unidad": str(espec.get("unidad") or ""), "eje": str(espec.get("unidad") or "") if len(nombres) > 1 else (nombres[0] if nombres else ""),
               "referencias": [r for r in (espec.get("referencias") or []) if isinstance(r, dict)][:3]}
    if segundo:
        grafico["eje2"] = str(espec.get("unidad2") or segundo[0])
    if grafico["tipo"] == "barras_h":
        grafico["ordenar"] = "desc"
    return grafico, ["Categoría", *nombres], [[f["etiqueta"], *f["valores"]] for f in filas]


def nodo_grafico(grafico: dict, titulo: str, fuente: str, nota: str = "") -> dict:
    """El nodo `grafico` del editor desde una especificación (tipo, series, filas y lo demás que lleve `datos`)."""
    import json
    from qillqasqa.latex.grafico import ALIAS, TIPOS
    tipo = ALIAS.get(str(grafico.get("tipo")), grafico.get("tipo"))
    datos = {k: grafico[k] for k in ("series", "filas", "referencias", "eje2", "tendencia") if grafico.get(k) not in (None, "", [])}
    datos.setdefault("series", [])
    datos.setdefault("filas", [])
    return {"type": "grafico", "attrs": {
        "tipo": tipo if tipo in TIPOS else "barras", "titulo": titulo, "fuente": fuente, "nota": nota,
        "eje": str(grafico.get("eje") or ""), "unidad": str(grafico.get("unidad") or ""), "ordenar": str(grafico.get("ordenar") or ""),
        "datos": json.dumps(datos, ensure_ascii=False)}}


def nodo_tabla(columnas: list[str], filas: list[list], titulo: str, fuente: str) -> dict:
    """El cuadro de datos: encabezado y filas, las cifras en español, con su rótulo y su fuente (CUADRO — N°). Con el
    diseño de la tabla de Consolidados (2026-12-07, Edison: «las tablas ya tienen su diseño»): la cabecera sobre una
    banda gris (estilo «datos»), una línea fina entre filas y las columnas de cifras a la derecha."""
    filas = filas[:500]
    nodo = _tabla([str(c) for c in columnas], [[_cifra_celda(f[j] if j < len(f) else None) for j in range(len(columnas))]
                                              for f in filas])
    nodo["attrs"] = {"titulo": titulo, "fuente": fuente, "estilo": "datos"}
    for j in range(len(columnas)):
        valores = [f[j] for f in filas if j < len(f) and f[j] not in (None, "")]
        if valores and all(_numero(v) is not None for v in valores):
            for fila in nodo["content"]:
                fila["content"][j]["attrs"]["align"] = "right"
    return nodo


def llevada(pieza: dict) -> tuple[str, dict]:
    """(título, cuerpo) de la hoja que nace de una pieza de Consolidados o del Observatorio (pura). `pieza`: titulo,
    fuente, nota, tabla {columnas, filas} y grafico (opcional: si no viene, se sugiere desde la tabla); `con_tabla` y
    `con_grafico` (por omisión, los dos)."""
    titulo = " ".join(str(pieza.get("titulo") or "").split())[:200]
    fuente = " ".join(str(pieza.get("fuente") or "").split())
    nota = " ".join(str(pieza.get("nota") or "").split())
    tabla = pieza.get("tabla") if isinstance(pieza.get("tabla"), dict) else {}
    columnas = [str(c) for c in (tabla.get("columnas") or [])][:30]
    filas = [list(f) for f in (tabla.get("filas") or []) if isinstance(f, (list, tuple))]
    grafico = pieza.get("grafico") if isinstance(pieza.get("grafico"), dict) else grafico_desde_tabla(columnas, filas)
    if grafico and "categorias" in grafico:
        # Un gráfico de Consolidados: su especificación se traduce, y sin tabla aparte, el cuadro sale de sus datos.
        grafico, cols, fils = grafico_desde_consolidado(grafico)
        if not columnas:
            columnas, filas = cols, fils
    contenido: list[dict] = []
    if grafico and pieza.get("con_grafico", True):
        contenido.append(nodo_grafico(grafico, titulo, fuente, nota))
    if columnas and filas and pieza.get("con_tabla", True):
        contenido.append(nodo_tabla(columnas, filas, titulo, fuente))
    contenido.append(_vacio())
    return titulo, {"type": "doc", "content": contenido}
