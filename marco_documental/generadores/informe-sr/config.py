"""generadores/informe-sr/config.py — Parámetros del generador de Informes de Semana de Representación (ISR).

TODO ajuste del usuario vive aquí, nunca en lib/ (mismo contrato que el resto
de herramientas del despacho: main.py orquesta, config.py parametriza, lib/ ejecuta).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

# --- Rutas ------------------------------------------------------------------
#  El generador vive DENTRO del marco documental (generadores/informe-sr/) y es
#  reutilizable: nada del despacho se conoce por ruta relativa, todo llega por
#  variables de entorno (las carga generar.sh del despacho desde su .env):
#    MDD_RUTA      raíz del marco documental (por defecto, este mismo repo)
#    ISR_RAIZ      carpeta de expedientes del despacho (representacion/): _plantilla/ y un
#                  expediente por semana AAAA-MM_SR-NN_slug/ (por defecto, el directorio actual)
#    DESPACHO_DIR  raíz del despacho, base de fotos.yaml:_meta.banco (por defecto, ISR_RAIZ/..)
#    ISR_TOKENS    tokens de color (colors.json) del perfil de marca
#    MDD_PERFIL    perfil LaTeX del despacho (lo consume build.sh vía TEXINPUTS)
RAIZ_SISTEMA = Path(__file__).resolve().parent          # generadores/informe-sr
MDD = Path(os.environ.get("MDD_RUTA") or RAIZ_SISTEMA.parents[1]).resolve()
BUILD_SH = MDD / "scripts" / "build.sh"                  # único compilador válido
RAIZ_SR = Path(os.environ.get("ISR_RAIZ") or Path.cwd()).resolve()
RAIZ_DESPACHO = Path(os.environ.get("DESPACHO_DIR") or RAIZ_SR.parent).resolve()
TOKENS_COLOR = Path(os.environ.get("ISR_TOKENS") or (RAIZ_DESPACHO / "perfil" / "marca" / "tokens" / "colors.json"))
# Sin perfil de marca, los tokens neutros del generador (2026-10-21; los mismos colores del núcleo del marco).
if not TOKENS_COLOR.is_file():
    TOKENS_COLOR = RAIZ_SISTEMA / "tokens-neutros.json"
# Desde M10 D5 (2026-09-15) los expedientes cuelgan directamente de ISR_RAIZ (representacion/) y la
# plantilla es _plantilla/; se aceptan los nombres anteriores (informes/AAAA/, _plantilla_informe/).
CARPETA_INFORMES = RAIZ_SR
PLANTILLAS_TEX = RAIZ_SISTEMA / "plantillas_tex"
# Sin la del despacho, la NEUTRA del generador (plantilla-semana/, 2026-10-21): Qillqasqa sola, una demo, una
# instalación nueva.
PLANTILLA_NEUTRA = RAIZ_SISTEMA / "plantilla-semana" / "_plantilla"
PLANTILLA_INFORME = next((p for p in (RAIZ_SR / "_plantilla", RAIZ_SR / "_plantilla_informe", PLANTILLA_NEUTRA)
                          if p.is_dir()), RAIZ_SR / "_plantilla")
ARCHIVO_EXPEDIENTE = "expediente.yaml"                   # registro de la semana (id SR-NN, estado, oficios, banco)

# Subcarpetas de cada informe (contrato del archivo histórico)
SUB_DATOS, SUB_FUENTES, SUB_FOTOS, SUB_ANEXOS, SUB_EDITABLES, SUB_SALIDA = (
    "datos", "fuentes", "fotos", "anexos", "editables", "salida")
ARCHIVO_MAESTRO = "informe.tex"                          # maestro LaTeX generado en editables/

# --- Nomenclatura de salida ---------------------------------------------------
#   ISR-01_2026-08_v0.1-borrador.pdf  ·  ISR-01_2026-08_v1.0.pdf  ·  ISR-01_2026-08_v1.0-interna.pdf
NOMBRE_PDF = "{codigo}_{anio}-{mes:02d}_v{version}{sufijo}{edicion}{variante}.pdf"
SUFIJO_ESTADO = {"borrador": "-borrador", "revision": "-revision", "aprobado": "", "hecho": "", "publicado": ""}   # hecho = aprobado (ciclo de vida de NORMATIVA_ARCHIVOS §2.1)
SUFIJO_COLUMNAS = {2: "", 1: "-1col"}                     # variante de lectura a una columna (2026-09-11)
SUFIJO_EDICION = {"publica": "", "interna": "-interna"}   # la interna archiva aparte: antes pisaba el PDF público aprobado (2026-09-30)

# --- Fotos -------------------------------------------------------------------------
FOTO_LADO_MAX = 1800            # px del lado mayor en fotos/seleccion: una apertura a 17 cm llega a 269 ppi si el original lo permite (antes 1400 = 209 ppi; 2000 hasta 2026-10-21: con seis fotos por galería el ISR-03 pasaba de los 8 MB del portal)
FOTO_CALIDAD = 85               # calidad JPEG, progresivo (antes 80: sobre fotos de WhatsApp se veía en bloques; 90 hasta 2026-10-21: con originales de iPhone el ISR-03 pasó de 9 MB, el tope del portal es 8)
FOTO_ASPECTO_H = (3, 2)         # recorte de fotos horizontales (galerías uniformes)
FOTO_ASPECTO_V = (2, 3)         # recorte de fotos verticales
PORTADA_ANCHO = 2200            # px de la foto de portada (21 cm ≈ 266 ppi; 2400 hasta 2026-10-22: una portada con mucho detalle dejaba el ISR-03 sobre los 8 MB)
PORTADA_ASPECTO = (3, 2)        # 21 cm x 14 cm: banda fotográfica de la portada
MAX_FOTOS_FICHA = 1             # foto en la columna derecha de la ficha
MAX_FOTOS_GALERIA_DIA = 4       # galería al cierre de cada día
GALERIA_ASPECTO = (3, 2)        # galería de la crónica: todas las fotos al mismo formato (las verticales se recortan)
GALERIA_COLUMNAS = 2            # fotos por fila en la galería de la crónica
GALERIA_LADO_MAX = 800          # px del lado mayor de las versiones «_g» (8,3 cm de ancho ≈ 245 dpi; 900 hasta 2026-10-21: con seis fotos por galería el ISR-03 pasaba de los 8 MB del portal)
GALERIA_CALIDAD = 85            # calidad JPEG de las «_g» (antes 72, 2026-09-30: artefactos visibles); el PDF debe quedar < 8 MB (portal)
PPI_MINIMO = 200                # bajo esta resolución efectiva una foto grande se ve blanda o pixelada: el generador avisa
ANCHO_IMPRESO_CM = {"portada": 21.0, "apertura": 17.0}   # ancho al que se imprimen portada y apertura (para el aviso de ppi)
MAX_FOTOS_GALERIA_CRONICA = 8   # tope por día cuando la galería se arma sola (sin dias[].galeria)
FOTO_COLUMNA_TRAS = 1           # crónica: la foto de columna va tras este párrafo del relato
                                # si informe.yaml no fija dias[].foto_columna_tras

# --- Gráficos (matplotlib → PDF vectorial) ---------------------------------------
# Portada (2026-11-11): `actual` es la sobria de structures/informe-sr/portada.tex; cualquier otra, un estilo visual
# del catálogo de escritura (informe.yaml → portada: {estilo, composicion, figura, sinfoto, sinlogo}).
PORTADA_POR_DEFECTO = "actual"


def dir_escritura() -> Path | None:
    """La carpeta de escritura, POR NOMBRE (WRITING_DIR de core/env.sh), como la busca scripts/lib/env.sh."""
    if os.environ.get("WRITING_DIR"):
        return Path(os.environ["WRITING_DIR"])
    for d in RAIZ_SISTEMA.parents:
        if (d / "core" / "env.py").is_file():
            import importlib.util
            spec = importlib.util.spec_from_file_location("env_ecosistema", d / "core" / "env.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return Path(mod.WRITING_DIR)
    return None


def _dir_del_ecosistema(variable: str) -> Path | None:
    """Una carpeta del ecosistema POR NOMBRE (core/env.py), como dir_escritura."""
    if os.environ.get(variable):
        return Path(os.environ[variable])
    for d in RAIZ_SISTEMA.parents:
        if (d / "core" / "env.py").is_file():
            import importlib.util
            spec = importlib.util.spec_from_file_location("env_ecosistema", d / "core" / "env.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return Path(getattr(mod, variable))
    return None


DIR_MINIATURAS_PORTADA = RAIZ_SISTEMA / "portadas"     # una miniatura PNG por portada (miniaturas_portada.py)
PORTADA_ACTUAL = {"valor": "actual", "etiqueta": "La de siempre", "grupo": "La portada actual del informe",
                  "descripcion": "Fotografía horizontal a sangre, título grande, número y periodo, ámbito y emblemas.",
                  "composiciones": []}


def catalogo_de_portadas() -> list[dict]:
    """Las portadas que la Semana ofrece, en el orden y con los grupos del catálogo: la de siempre y cada estilo
    visual de la capa de estilos (nombre, descripción, grupo, composición y las que admite). La capa se lee por
    nombre; sin ella, los estilos del espejo de escritura, sin descripción."""
    out = [dict(PORTADA_ACTUAL)]
    capa = _dir_del_ecosistema("ESTILOS_VISUALES_DIR")
    ev = capa / "catalogo" if capa else None
    if ev and (ev / "_grupos.yml").is_file():
        try:
            import yaml
        except ImportError:
            yaml = None
        if yaml:
            leer = lambda n: yaml.safe_load((ev / n).read_text(encoding="utf-8"))
            grupos, comps = leer("_grupos.yml"), leer("_composiciones.yml")
            for g in grupos.values():
                for eid in g.get("orden", []):
                    if not (ev / f"{eid}.yml").is_file():
                        continue
                    e = leer(f"{eid}.yml")
                    lista = [{"valor": c, "etiqueta": comps.get(c, {}).get("nombre", c),
                              "admite_foto": bool(comps.get(c, {}).get("admite_foto"))}
                             for c in e.get("composiciones", [])]
                    propia = next((c for c in lista if c["valor"] == e["composicion"]), None)
                    out.append({"valor": eid, "etiqueta": e["nombre"], "grupo": g["nombre"],
                                "descripcion": e.get("descripcion", ""), "composicion": e["composicion"],
                                "composiciones": lista,
                                # La que lleva la foto de portada (2026-11-12, Edison: «algunas plantillas no reconocen
                                # la imagen de portada»): la propia si la admite; si no, la primera del estilo que sí.
                                "composicion_con_foto": e["composicion"] if propia and propia["admite_foto"] else
                                next((c["valor"] for c in lista if c["admite_foto"]), "")})
            return out
    for eid in estilos_de_portada():
        out.append({"valor": eid, "etiqueta": eid.capitalize(), "grupo": "Estilos visuales", "descripcion": "",
                    "composiciones": []})
    return out


def composicion_con_foto(estilo: str) -> str:
    """La composición que hay que pedir para que el estilo lleve la foto de portada: '' si la propia ya la lleva,
    si ninguna la admite o si no se conoce la capa (entonces todo queda como estaba)."""
    for p in catalogo_de_portadas():
        if p["valor"] == estilo:
            con = p.get("composicion_con_foto", "")
            return "" if con == p.get("composicion") else con
    return ""


def estilos_de_portada() -> list[str]:
    """Los estilos visuales que el catálogo de escritura puede componer (su espejo de la capa)."""
    d = dir_escritura()
    espejo = d / "core" / "design" / "generado" if d else None
    if not espejo or not espejo.is_dir():
        return []
    return sorted(p.stem.removeprefix("se-estilovisual-") for p in espejo.glob("se-estilovisual-*.tex"))


GRAFICO_ANCHO_CM = 17.0
GRAFICO_FUENTE_TITULOS = "Archivo"
GRAFICO_FUENTE_DATOS = "Inter"
TOP_ENTIDADES = 10


def paleta() -> dict:
    """Colores de marca leídos de tokens/colors.json (fuente de verdad única)."""
    with open(TOKENS_COLOR, encoding="utf-8") as fh:
        t = json.load(fh)
    esc = t["escalas"]
    return {
        "puka": esc["puka"]["600"], "vino": esc["puka"]["800"], "puka300": esc["puka"]["300"],
        "qillu": esc["qillu"]["400"], "qillu600": esc["qillu"]["600"],
        "tinta": esc["neutral"]["900"], "gris": esc["neutral"]["600"],
        "gris300": esc["neutral"]["300"], "papel": esc["neutral"]["100"],
        "categorica": t["datos"]["categorica"],
    }


# --- Vocabularios (etiquetas legibles) ---------------------------------------------
SECTORES = {
    "educacion": "Educación", "salud": "Salud", "infraestructura": "Infraestructura",
    "agricultura": "Agricultura", "seguridad": "Seguridad", "justicia_ddhh": "Justicia y DD. HH.",
    "economia": "Economía", "gobierno": "Gobierno y territorio", "comunicacion": "Comunicación",
    "deporte": "Deporte",
}
TIPOS = {
    "fiscalizacion": "Fiscalización", "visita_ie": "Visita a institución educativa",
    "visita_salud": "Visita a establecimiento de salud", "visita_comunidad": "Visita a comunidad",
    "reunion": "Reunión de trabajo", "asamblea": "Asamblea", "entrevista": "Entrevista en medios",
    "evento": "Evento institucional",
}
PRIORIDADES = ("urgente", "alta", "ordinaria")
ESTADOS_PEDIDO = ("registrado", "derivado", "respondido", "cerrado")
ESTADOS_INFORME = ("borrador", "revision", "aprobado", "hecho", "publicado")

DIAS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES_ES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
            "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
