"""latex/siglas.py — LAS SIGLAS QUE EL DOCUMENTO USA (2026-11-30, Edison: «sí, sigue»).

El marco documental ya sabe imprimir una declaración de siglas, pero solo de las que el documento MARCA; un `.tex`
generado no marcaba ninguna, así que al activar la declaración salía vacía. Aquí se cierra el circuito: al terminar
de armar el maestro se miran las siglas que el despacho tiene declaradas con significado y, de esas, las que
aparecen en el texto del documento; la orden `\\siglasdeldocumento{…}` entra en el preámbulo.

**No imprime nada.** `\\siglasdeldocumento` solo anota; la lista sale cuando el documento dice
`\\mostrar{siglas=true}` (`marco_documental/core/config/siglas.tex`). Mientras no se active, el PDF es el de
siempre.

De dónde salen las siglas: del archivo `siglas-diccionario.tex` que escribe la sincronización del diccionario
(`app/servicios/palabras_escritorio.py`), el mismo que el marco carga por TEXINPUTS. Es un archivo, no una consulta:
Qillqasqa no entra a la base de Qillqa. Si no está, no hay siglas que marcar y el maestro queda igual.
"""
from __future__ import annotations

import re
from pathlib import Path

from qillqasqa.config import ruta_siglas

#: Una línea del archivo: `\DeclararSigla{UGEL}{Unidad de Gestión Educativa Local}`.
_DECLARA = re.compile(r"^\\DeclararSigla\{([^}]+)\}", re.M)
#: Lo que separa una sigla de lo que la rodea. Se arma alrededor de la sigla, no se buscan «palabras en mayúsculas»:
#: así «SUNAT» no se encuentra dentro de «SUNATX» ni de «\sunat`, y nunca se marca una sigla que el despacho no
#: declaró.
_LETRA = r"0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ"

_cache: tuple[tuple[str, int, int], tuple[str, ...]] | None = None


def declaradas() -> tuple[str, ...]:
    """Las siglas que el despacho tiene con significado, tal como se escriben. Se relee si el archivo cambió."""
    global _cache
    ruta = ruta_siglas()
    try:
        info = ruta.stat()
        sello = (str(ruta), int(info.st_mtime), info.st_size)
    except OSError:
        _cache = None
        return ()
    if _cache is not None and _cache[0] == sello:
        return _cache[1]
    try:
        texto = ruta.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ()
    siglas = tuple(dict.fromkeys(_DECLARA.findall(texto)))
    _cache = (sello, siglas)
    return siglas


def del_documento(tex: str) -> list[str]:
    """Las siglas declaradas que aparecen en el CUERPO del maestro, en orden alfabético.

    Solo el cuerpo: en el preámbulo y en el comentario de cabecera hay mayúsculas que no son siglas de la entidad.
    Alfabético y no por orden de aparición, porque el `.tex` se regenera en cada guardado y un orden estable evita
    diferencias que no son cambios."""
    _, _, cuerpo = tex.partition("\\begin{document}")
    if not cuerpo:
        return []
    encontradas = []
    for sigla in declaradas():
        patron = re.compile(f"(?<![{_LETRA}]){re.escape(sigla)}(?![{_LETRA}])")
        if patron.search(cuerpo):
            encontradas.append(sigla)
    return sorted(encontradas)


def con_siglas(tex: str) -> str:
    """El maestro con la orden que anota sus siglas, si tiene alguna. No cambia una línea del documento impreso."""
    if "\\siglasdeldocumento" in tex or "\\begin{document}" not in tex:
        return tex
    siglas = del_documento(tex)
    if not siglas:
        return tex
    orden = ("%% Las siglas de la entidad que aparecen aquí. Solo quedan anotadas: la declaración se imprime si el\n"
             "%% documento dice \\mostrar{siglas=true} (marco_documental/core/config/siglas.tex).\n"
             "\\siglasdeldocumento{%s}\n" % ",".join(siglas))
    return tex.replace("\\begin{document}", orden + "\n\\begin{document}", 1)
