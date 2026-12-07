"""vista_previa.py — la vista previa de un proyecto de ley se compila cuando
cambia el CONTENIDO, no cuando alguien la mira (2026-12-03).

Compilar un proyecto con LuaLaTeX y Biber cuesta medio minuto largo (el
PL-2026-008, de 23 páginas, tardó 64 s el 3 de diciembre; el PL-2026-010, 29 s).
Abrir «El documento» desde el camino del Taller, abrir una herramienta o pasar
de una parte a otra sin escribir nada no cambia ni una coma de lo que se le da
al compilador, así que no hay nada que rehacer: se sirve el PDF que ya está.

**Con qué se compara.** No con la versión de cada parte ni con la fecha del
.tex, sino con LO QUE ENTRA AL COMPILADOR: los dos .tex ya compuestos
(`metadata.tex` y el maestro), las fotografías que citan y el estado del marco
documental y del perfil de la entidad. Nada puede cambiar el PDF sin cambiar
antes un byte de esa entrada; al revés sí ocurre (el encabezado «GENERADO …»
lleva la fecha del día, de modo que la huella cambia sola cada día). Ese sesgo
es el que se quiere: más vale recompilar de más que servir un PDF viejo como si
fuera el nuevo, porque ese PDF es el que se firma y se presenta.

La marca se escribe SOLO cuando la compilación salió bien, así que un fallo
deja la marca anterior y el PDF anterior juntos y de acuerdo: el siguiente
intento vuelve a compilar y, mientras tanto, lo que se ve sigue siendo el
último PDF bueno.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

# El nombre empieza con punto: la carpeta de vista previa se compila entera y
# el marco no debe ver la marca como un archivo suyo.
MARCA = ".vista-previa.json"

# Lo que el compilador lee del marco además del maestro: las clases, los
# módulos y los scripts del build. Un despliegue que los cambie cambia la
# huella y obliga a recompilar, aunque el texto sea el mismo.
DEL_MARCO = ("classes", "core", "structures", "scripts", "config")


def _firma_de_arbol(raiz: Path | None, dentro: tuple[str, ...] = ()) -> list[list]:
    """(ruta, tamaño, fecha) de cada archivo bajo `raiz`, en orden. Se usan los
    datos del inodo y no el contenido: son decenas de archivos que no cambian
    entre compilaciones y leerlos enteros en cada vista previa no compensa."""
    if raiz is None:
        return []
    carpetas = [raiz / nombre for nombre in dentro] if dentro else [raiz]
    firma: list[list] = []
    for carpeta in carpetas:
        if not carpeta.is_dir():
            continue
        for ruta in sorted(carpeta.rglob("*")):
            try:
                if not ruta.is_file():
                    continue
                datos = ruta.stat()
            except OSError:
                continue
            firma.append([str(ruta.relative_to(raiz)), datos.st_size, datos.st_mtime_ns])
    return firma


def huella(maestro: Path, marco: Path | None = None, perfil: Path | None = None) -> str:
    """Huella de TODO lo que entra al compilador para esta vista previa.

    `maestro` es el .tex que se compila; a su lado viven `metadata.tex` y la
    carpeta `imagenes/` que compuso `_componer`."""
    carpeta = maestro.parent
    resumen = hashlib.sha256()
    for nombre in sorted({maestro.name, "metadata.tex"}):
        ruta = carpeta / nombre
        resumen.update(nombre.encode("utf-8"))
        resumen.update(ruta.read_bytes() if ruta.is_file() else b"")
    cuerpo = {
        "imagenes": _firma_de_arbol(carpeta / "imagenes"),
        "marco": _firma_de_arbol(marco, DEL_MARCO),
        "perfil": _firma_de_arbol(perfil),
    }
    resumen.update(json.dumps(cuerpo, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    return resumen.hexdigest()


def leer(carpeta: Path) -> dict:
    """La marca del último PDF que sí se compiló: {} si no hay o está rota."""
    ruta = carpeta / MARCA
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {}


def al_dia(carpeta: Path, pdf: Path, actual: str) -> dict | None:
    """La marca si el PDF que está en disco corresponde a `actual`; si no, None
    (y entonces hay que compilar). Sin PDF no hay nada que servir, por mucho
    que coincida la huella."""
    if not actual or not pdf.is_file():
        return None
    marca = leer(carpeta)
    return marca if marca.get("huella") == actual else None


def anotar(carpeta: Path, actual: str, paginas: int) -> dict:
    """Deja la marca del PDF recién compilado. Se llama DESPUÉS de mover el PDF
    a su sitio y nunca tras un fallo."""
    marca = {"huella": actual, "paginas": paginas, "en": datetime.now().astimezone().isoformat(timespec="seconds")}
    try:
        (carpeta / MARCA).write_text(json.dumps(marca, ensure_ascii=False), encoding="utf-8")
    except OSError:
        # Sin marca no se pierde nada: la próxima vista previa vuelve a compilar.
        pass
    return marca
