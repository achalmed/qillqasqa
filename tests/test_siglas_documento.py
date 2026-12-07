"""Las siglas que el documento usa quedan ANOTADAS en su maestro, y nada más: la declaración no se imprime hasta
que el documento diga \\mostrar{siglas=true} (2026-11-30). Desde la raíz del repo:
    .venv/bin/python -m pytest -q tests/test_siglas_documento.py
"""
import pytest

from qillqasqa.latex import siglas as mod

DICCIONARIO = """%% GENERADO por Qillqa desde su diccionario (las siglas con significado); no editar a mano.
\\providecommand{\\DeclararSigla}[2]{}

\\DeclararSigla{UGEL}{Unidad de Gestión Educativa Local}
\\DeclararSigla{MINEDU}{Ministerio de Educación}
\\DeclararSigla{SUNAT}{Superintendencia Nacional de Aduanas y de Administración Tributaria}
"""

MAESTRO = """%% GENERADO por qillqa desde la base de datos (2026-11-30); no editar a mano
\\documentclass{oficio}

\\input{metadata.tex}

\\confolio
\\begin{document}
La UGEL de Huamanga informó al MINEDU lo actuado; la UGEL remitirá el informe.
\\end{document}
"""


@pytest.fixture
def diccionario(tmp_path, monkeypatch):
    ruta = tmp_path / "siglas-diccionario.tex"
    ruta.write_text(DICCIONARIO, encoding="utf-8")
    monkeypatch.setattr(mod, "ruta_siglas", lambda: ruta)
    mod._cache = None
    return ruta


def test_la_ruta_sale_de_la_configuracion(monkeypatch, tmp_path):
    """SIGLAS_TEX manda; si falta, el diccionario compartido del ecosistema."""
    import qillqasqa.config as cfg
    monkeypatch.setattr(cfg.config, "siglas_tex", str(tmp_path / "mio.tex"))
    assert cfg.ruta_siglas() == tmp_path / "mio.tex"
    monkeypatch.setattr(cfg.config, "siglas_tex", "")
    # XDG_DATA_HOME se lee del entorno, no de la configuración: es del estándar, no de la entidad
    # (el porqué está en el comentario de ruta_siglas).
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert cfg.ruta_siglas() == tmp_path / "qillqa" / "diccionario" / "siglas-diccionario.tex"


def test_se_anotan_solo_las_que_aparecen(diccionario):
    assert mod.declaradas() == ("UGEL", "MINEDU", "SUNAT")
    # SUNAT no está en el texto; UGEL sale dos veces y se anota una.
    assert mod.del_documento(MAESTRO) == ["MINEDU", "UGEL"]
    salida = mod.con_siglas(MAESTRO)
    assert "\\siglasdeldocumento{MINEDU,UGEL}" in salida
    assert "SUNAT" not in salida
    # La orden va en el preámbulo, antes de abrir el documento.
    assert salida.index("\\siglasdeldocumento") < salida.index("\\begin{document}")
    # Y no toca una línea de lo impreso: lo único que cambia es el preámbulo. Que la lista salga o no lo decide
    # \mostrar{siglas=true} en el marco, no esto.
    assert salida.partition("\\begin{document}")[2] == MAESTRO.partition("\\begin{document}")[2]
    assert "\\declaraciondesiglas" not in salida


def test_una_sigla_no_se_encuentra_dentro_de_otra_palabra(diccionario):
    tex = "\\begin{document}\nLa SUNATX no existe, \\sunat tampoco, y ugel menos.\n\\end{document}"
    assert mod.del_documento(tex) == []


def test_el_preambulo_y_la_cabecera_no_cuentan(diccionario):
    """En la cabecera y el preámbulo hay mayúsculas que no son siglas de la entidad."""
    tex = "%% GENERADO por qillqa\n\\documentclass{oficio}\n\\setmeta{siglas}{UGEL}\n\\begin{document}\nTexto.\n\\end{document}"
    assert mod.del_documento(tex) == []
    assert mod.con_siglas(tex) == tex


def test_sin_archivo_el_maestro_no_cambia(tmp_path, monkeypatch):
    """Si nadie sincronizó el diccionario, no hay siglas que anotar y el .tex queda igual."""
    monkeypatch.setattr(mod, "ruta_siglas", lambda: tmp_path / "no-existe.tex")
    mod._cache = None
    assert mod.declaradas() == ()
    assert mod.con_siglas(MAESTRO) == MAESTRO


def test_anotar_dos_veces_no_duplica(diccionario):
    una = mod.con_siglas(MAESTRO)
    assert mod.con_siglas(una) == una


# — El interruptor del documento (fmt_siglas) —

def _oficio(campos_extra: dict | None = None) -> str:
    from qillqasqa.latex.generador import generar_maestro
    campos = {"destinatario_nombre": "Jefe de la UGEL", "destinatario_cargo": "Director", "asunto": "Informe",
              "numero": "0001", "anio": "2026"}
    campos.update(campos_extra or {})
    return generar_maestro("oficio", campos, {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "La UGEL informó lo actuado al MINEDU."}]}]})


def test_de_fabrica_el_documento_no_declara_nada():
    tex = _oficio()
    assert "\\mostrar{siglas" not in tex and "\\declaraciondesiglas" not in tex


def test_con_el_interruptor_el_documento_declara_al_final_del_texto():
    """fmt_siglas=si enciende el interruptor del marco y pone la lista después del texto, antes de la firma."""
    tex = _oficio({"fmt_siglas": "si"})
    assert "\\mostrar{siglas=true}" in tex
    assert "\\declaraciondesiglas" in tex
    assert tex.index("\\declaraciondesiglas") < tex.index("\\bloquefirma")


def test_el_interruptor_vuelve_al_leer_un_tex():
    """Un .tex que ya traía la declaración vuelve al editor con su campo puesto (origen framework)."""
    from qillqasqa.latex.lector import extraer_formato
    assert extraer_formato("\\mostrar{folio=true, siglas=true}\n\\begin{document}").get("fmt_siglas") == "si"
    assert "fmt_siglas" not in extraer_formato("\\mostrar{folio=true}\n\\begin{document}")
