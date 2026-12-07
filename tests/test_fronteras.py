"""tests/test_fronteras.py — Qillqasqa solo usa lo suyo, Tiqsi y sus dependencias declaradas: nada de Qillqa (`app.`) ni
de otro proyecto de la plataforma. Así funciona igual dentro de Qillqa que sola. Y lo que viaja con ella (el marco
documental, la edición simultánea, sus catálogos) está en el repositorio."""
import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PAQUETE = RAIZ / "qillqasqa"
TERCEROS = {"fastapi", "sqlalchemy", "pydantic", "pydantic_settings", "starlette", "tiqsi", "docx", "yaml", "multipart",
            "PIL"}  # Pillow: las piezas gráficas de los emisores (pyproject.toml)


def _importados(archivo: Path) -> set[str]:
    raiz = set()
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            raiz |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            raiz.add(nodo.module.split(".")[0])
    return raiz


def test_solo_usa_lo_suyo_tiqsi_y_sus_dependencias():
    estandar = set(sys.stdlib_module_names) | {"__future__"}
    faltas = {f"{p.relative_to(RAIZ)}: {m}" for p in PAQUETE.rglob("*.py") for m in _importados(p)
              if m not in estandar and m not in TERCEROS and m != "qillqasqa"}
    assert not faltas, sorted(faltas)


def test_lo_que_viaja_con_ella_esta_en_el_repositorio():
    """El marco (con el generador del informe de la semana), la edición simultánea, sus catálogos, el lector de proyectos
    de ley y la extensión de la mesa de partes: lo que su código busca por ruta."""
    for ruta in ("marco_documental/scripts/build.sh", "marco_documental/generadores/informe-sr/main.py",
                 "web/colab/servidor.ts", "qillqasqa/catalogos/normas.csv", "scripts/importar_proyecto_ley.py",
                 "extension/manifest.json"):
        assert (RAIZ / ruta).is_file(), ruta
    from qillqasqa.api import mesa
    from qillqasqa.servicios import importar_word, referencias

    assert mesa.EXTENSION == RAIZ / "extension"
    assert importar_word._RUTA == RAIZ / "scripts" / "importar_proyecto_ley.py"
    assert referencias.DATOS == PAQUETE / "catalogos"
