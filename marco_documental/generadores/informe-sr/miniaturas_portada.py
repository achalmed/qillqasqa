#!/usr/bin/env python3
"""generadores/informe-sr/miniaturas_portada.py — las miniaturas de las portadas que la Semana ofrece al elegir.

Objetivo: que en la pestaña «Informe» se VEA cada portada antes de elegirla (Edison, 2026-11-11: «debe
  mostrarme todos los estilos visuales»), con los colores y las fuentes del marco, no con los de escritura.
Método: escribe templates/informe-sr/portadas-catalogo.tex (GENERADO: la portada de siempre y una por cada
  estilo de config.catalogo_de_portadas(), con datos de muestra neutros y la foto sintética de escritura),
  lo compila con scripts/build.sh y rasteriza cada página en portadas/<id>.png, que la API sirve en
  GET /api/semanas/portadas/{id}/miniatura.
Uso: python3 miniaturas_portada.py [--sin-compilar]
Límite: con el perfil neutro (sin MDD_PERFIL) salen los colores del núcleo del marco; con el perfil del
  despacho, los suyos. Hay que correrlo de nuevo al añadir un estilo.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import config

MAESTRO = config.MDD / "templates" / "informe-sr" / "portadas-catalogo.tex"
FOTO = "templates/portadas/img/muestra-paisaje.jpg"     # de escritura (TEXINPUTS por WRITING_DIR)
DATOS = ("kicker={Informe N.º 00 · Septiembre de 2026}, titulo={Semana de\\\\Representación}, "
         "subtitulo={Provincia de ejemplo y sus distritos}, institucion={Congreso de la República · Cámara de Diputados}, "
         "numero=00, fecha={Septiembre de 2026}, foto={" + FOTO + "}, logo={escudo-peru.png,logo-camara-mono.png}")


def maestro(portadas: list[dict]) -> str:
    L = ["%% templates/informe-sr/portadas-catalogo.tex -- GENERADO por generadores/informe-sr/miniaturas_portada.py; no editar.",
         "%% TEST de las portadas que la Semana ofrece: la de siempre (\\portadainforme) y una por estilo visual del catálogo",
         "%% de escritura, con los roles y voces del marco (\\isrportadacatalogo). Sus páginas son las miniaturas de la web.",
         "\\documentclass{informe-sr}", "\\input{metadata.tex}", "\\isrportadacatalogo", "\\begin{document}",
         "\\portadainforme[kicker={Informe N.º 00 · Septiembre de 2026}, titulo={Semana de\\\\Representación}, "
         "ambito={Provincia de ejemplo y sus distritos}, foto={" + FOTO + "}]"]
    for p in portadas[1:]:
        L.append(f"\\portadacatalogo[estilo={p['valor']}, {DATOS}]")
    L.append("\\end{document}")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sin-compilar", action="store_true")
    a = ap.parse_args(argv)
    portadas = config.catalogo_de_portadas()
    MAESTRO.write_text(maestro(portadas), encoding="utf-8")
    print(f"escrito {MAESTRO.relative_to(config.MDD)} ({len(portadas)} portadas)")
    if a.sin_compilar:
        return 0
    r = subprocess.run(["bash", str(config.BUILD_SH), str(MAESTRO)], capture_output=True, text=True, env=dict(os.environ))
    pdf = MAESTRO.with_suffix(".pdf")
    if r.returncode or not pdf.exists():
        print(r.stdout[-2000:], r.stderr[-2000:])
        return 1
    config.DIR_MINIATURAS_PORTADA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", "36", "-png", str(pdf), f"{tmp}/p"], check=True)
        paginas = sorted(Path(tmp).glob("p-*.png"))
        if len(paginas) != len(portadas):
            print(f"✗ {len(paginas)} páginas para {len(portadas)} portadas")
            return 1
        for p, png in zip(portadas, paginas):
            destino = config.DIR_MINIATURAS_PORTADA / f"{p['valor']}.png"
            destino.write_bytes(png.read_bytes())
            print(f"✓ portadas/{destino.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
