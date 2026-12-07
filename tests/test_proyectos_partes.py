"""Partes editables de un proyecto (servicios/proyectos_partes.py): lógica pura."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import proyectos_partes as pp  # noqa: E402

TIPO = "proyecto_de_ley"


def test_clave_nueva_es_slug_unico_y_nunca_de_la_plantilla():
    assert pp.slug("Objetivos y sectores comprendidos") == "objetivos-y-sectores-comprendi"
    assert pp.slug("¿Análisis? ¡Ambiental!") == "analisis-ambiental"
    assert pp.slug("   ") == "parte"
    reservadas = set(pp.plantilla_de(TIPO))
    assert pp.clave_nueva("Fundamentos", set(), reservadas) == "fundamentos-2"
    assert pp.clave_nueva("Anexo", {"anexo"}, reservadas) == "anexo-2"
    assert pp.clave_nueva("Anexo", {"anexo", "anexo-2"}, reservadas) == "anexo-3"
    assert len(pp.clave_nueva("x" * 40, {"x" * 30}, set())) <= pp.LARGO_CLAVE


def test_disponibles_y_fijas():
    todas = set(pp.plantilla_de(TIPO))
    assert pp.disponibles(TIPO, todas) == []
    d = pp.disponibles(TIPO, todas - {"dct", "conclusion"})
    assert [x["clave"] for x in d] == ["dct", "conclusion"]
    assert pp.es_fija(TIPO, "dcf", "formula") and pp.es_fija(TIPO, "titulo", "formula")
    assert not pp.es_fija(TIPO, "fundamentos", "exposicion") and not pp.es_fija(TIPO, "anexo-2", "formula")


def test_normalizar_orden_respeta_grupos_y_la_formula_legal():
    partes = [("titulo", "formula"), ("sustantiva", "formula"), ("dcf", "formula"), ("fundamentos", "exposicion"), ("antecedentes", "exposicion"), ("comparativo", "final")]
    # La exposición se reordena libremente.
    assert pp.normalizar_orden(TIPO, partes, ["titulo", "sustantiva", "dcf", "antecedentes", "fundamentos", "comparativo"]) == ["titulo", "sustantiva", "dcf", "antecedentes", "fundamentos", "comparativo"]
    # Los grupos no se cruzan: una parte de la exposición pedida antes de la fórmula vuelve a su grupo.
    assert pp.normalizar_orden(TIPO, partes, ["antecedentes", "titulo", "sustantiva", "dcf", "fundamentos", "comparativo"]) == ["titulo", "sustantiva", "dcf", "antecedentes", "fundamentos", "comparativo"]
    # Las fijas de la fórmula no cambian de orden entre sí.
    assert pp.normalizar_orden(TIPO, partes, ["titulo", "dcf", "sustantiva", "fundamentos", "antecedentes", "comparativo"]) is None
    # Una parte nueva de la fórmula sí se mueve entre las fijas.
    con_anexo = partes + [("anexo-2", "formula")]
    assert pp.normalizar_orden(TIPO, con_anexo, ["titulo", "sustantiva", "anexo-2", "dcf", "fundamentos", "antecedentes", "comparativo"])[:4] == ["titulo", "sustantiva", "anexo-2", "dcf"]
    # Un pedido que no es permutación exacta se rechaza.
    assert pp.normalizar_orden(TIPO, partes, ["titulo", "sustantiva"]) is None
    assert pp.normalizar_orden(TIPO, partes, ["titulo", "sustantiva", "dcf", "fundamentos", "antecedentes", "comparativo", "otra"]) is None


def test_insertar_coloca_la_parte_en_su_grupo():
    partes = [("titulo", "formula"), ("sustantiva", "formula"), ("fundamentos", "exposicion"), ("comparativo", "final")]
    assert pp.insertar(partes, "nueva", "exposicion") == ["titulo", "sustantiva", "fundamentos", "nueva", "comparativo"]
    assert pp.insertar(partes, "nueva", "exposicion", despues_de="titulo") == ["titulo", "sustantiva", "fundamentos", "nueva", "comparativo"]
    assert pp.insertar(partes, "nueva", "formula", despues_de="titulo") == ["titulo", "nueva", "sustantiva", "fundamentos", "comparativo"]
    assert pp.insertar([("titulo", "formula"), ("comparativo", "final")], "nueva", "exposicion") == ["titulo", "nueva", "comparativo"]
    assert pp.insertar([], "nueva", "final") == ["nueva"]


# --- La parte de la exposición que la fórmula dejó vieja (PL-2026-010, 2026-12-01) ---------------

from datetime import datetime, timedelta  # noqa: E402

_T0 = datetime(2026, 12, 1, 10, 0)


def test_la_parte_que_describe_la_formula_y_es_anterior_se_marca():
    partes = [("sustantiva", "formula", _T0 + timedelta(hours=2)), ("efecto", "exposicion", _T0)]
    assert pp.por_revisar(partes) == {"efecto"}


def test_la_parte_posterior_al_ultimo_cambio_no_se_marca():
    partes = [("sustantiva", "formula", _T0), ("efecto", "exposicion", _T0 + timedelta(hours=1))]
    assert pp.por_revisar(partes) == set()


def test_una_parte_nunca_escrita_no_se_marca():
    partes = [("sustantiva", "formula", _T0), ("efecto", "exposicion", None)]
    assert pp.por_revisar(partes) == set()


def test_sin_formula_escrita_no_se_marca_nada():
    assert pp.por_revisar([("efecto", "exposicion", _T0)]) == set()


def test_solo_se_marcan_las_que_describen_la_formula():
    # «fundamentos» o «problema» no describen la fórmula: cambiar un artículo no los envejece.
    partes = [("sustantiva", "formula", _T0 + timedelta(hours=2)),
              ("efecto", "exposicion", _T0), ("costo-beneficio", "exposicion", _T0),
              ("fundamentos", "exposicion", _T0), ("problema", "exposicion", _T0)]
    assert pp.por_revisar(partes) == {"efecto", "costo-beneficio"}


def test_el_titulo_tambien_envejece_la_exposicion():
    # Al PL-2026-010 lo que lo desfasó fue justamente el cambio de título por decisión del autor.
    partes = [("titulo", "formula", _T0 + timedelta(hours=3)), ("efecto", "exposicion", _T0)]
    assert pp.por_revisar(partes) == {"efecto"}


# --- Apagar una parte (2026-12-02, Edison) -------------------------------------------------------


def test_se_apaga_todo_menos_lo_obligatorio():
    # El título de la ley y la parte sustantiva son lo obligatorio de la plantilla: sin ellos no hay
    # proposición que presentar. Se comprueba el título también por su clave, como al quitar.
    pl = pp.plantilla_de(TIPO)
    assert [c for c, (_, _, o) in pl.items() if o] == ["titulo", "sustantiva"]
    assert not pp.se_apaga("titulo", True) and not pp.se_apaga("titulo", False)
    assert not pp.se_apaga("sustantiva", True)
    # Las secciones que el artículo 106 exige en la exposición SÍ se apagan: se avisa, no se impide.
    assert pp.se_apaga("costo-beneficio", False) and pp.se_apaga("efecto", False)
    assert pp.se_apaga("dcf", False) and pp.se_apaga("anexos", False) and pp.se_apaga("nueva-2", False)
