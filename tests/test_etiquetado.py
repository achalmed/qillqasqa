"""tests/test_etiquetado.py — etiquetas de los documentos (2026-10-29, servicios/etiquetado.py). Pruebas puras."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.modelos import EtiquetaDocumento  # noqa: E402
from qillqasqa.servicios import etiquetado  # noqa: E402

_CAT = {
    1: EtiquetaDocumento(id=1, nombre="Urgente", grupo="Prioridad", orden=10, activa=True),
    2: EtiquetaDocumento(id=2, nombre="Importante", grupo="Prioridad", orden=20, activa=True),
    3: EtiquetaDocumento(id=3, nombre="Semana de representación", grupo="Actividad", orden=30, activa=True),
    4: EtiquetaDocumento(id=4, nombre="Vieja", grupo="", orden=40, activa=False),
}


def test_limpiar_ordena_quita_repetidas_inexistentes_y_retiradas():
    assert etiquetado.limpiar([3, 1, 3, 99, 4], _CAT) == [1, 3]


def test_limpiar_acepta_ids_en_texto():
    assert etiquetado.limpiar(["2", "x", 1], _CAT) == [1, 2]


def test_color_valido():
    assert etiquetado.color_valido("#1967d2") == "#1967d2"
    assert etiquetado.color_valido("rojo") == "#5F6368"


def test_el_catalogo_inicial_trae_lo_que_pidio_edison():
    nombres = {(g, n) for g, n, _ in etiquetado.POR_OMISION}
    assert ("Prioridad", "Urgente") in nombres and ("Prioridad", "Importante") in nombres
    assert ("Actividad", "Semana de representación") in nombres
    assert {n for g, n, _ in etiquetado.POR_OMISION if g == "Tipo de sindicato"} == {"Obreros", "CAS", "Administrativos", "Otro sindicato"}
    assert len({c for _, _, c in etiquetado.POR_OMISION}) == len(etiquetado.POR_OMISION)  # colores distintos


# --- Automáticas (2026-10-29) ---------------------------------------------------------------------------------------
from types import SimpleNamespace  # noqa: E402

_MUNI = SimpleNamespace(nombre="Municipalidad Provincial de Huamanga", siglas="MPH", tipo="municipalidad", nivel_gobierno="local", provincia="Huamanga")
_SUNAFIL = SimpleNamespace(nombre="Superintendencia Nacional de Fiscalización Laboral", siglas="SUNAFIL", tipo="organismo", nivel_gobierno="nacional", provincia="Lima")


def _nombres(auto):
    return [(e["grupo"], e["nombre"]) for e in auto]


def test_municipalidad_con_su_tipo_siglas_y_provincia():
    auto = etiquetado.automaticas([("Municipalidad Provincial de Huamanga", _MUNI)], {"asunto": "Visita"}, [])
    assert _nombres(auto) == [("Destinatario", "Municipalidad"), ("Siglas", "MPH"), ("Provincia", "Huamanga")]
    assert all(e["auto"] and e["clave"].startswith("auto:") for e in auto)


def test_organismo_nacional():
    assert etiquetado.tipo_destinatario("SUNAFIL", _SUNAFIL) == "Organismo nacional"


def test_el_sindicato_de_la_municipalidad_es_sindicato():
    texto = "Sindicato de Obreros de la Municipalidad Distrital de San Juan Bautista (SOMUN)"
    assert etiquetado.tipo_destinatario(texto, None) == "Sindicato"


def test_sin_directorio_por_el_nombre():
    assert etiquetado.tipo_destinatario("Gobierno Regional de Ayacucho", None) == "Gobierno Regional"
    assert etiquetado.tipo_destinatario("Secretario General", None) == ""


def test_semana_de_representacion_por_el_asunto_salvo_si_ya_esta_a_mano():
    campos = {"asunto": "Solicitud de visita de trabajo por Semana de Representación"}
    assert ("Actividad", "Semana de representación") in _nombres(etiquetado.automaticas([], campos, []))
    assert etiquetado.automaticas([], campos, ["Semana de representación"]) == []


def test_las_apagadas_no_se_ven():
    auto = etiquetado.automaticas([("MPH", _MUNI)], {}, [])
    assert [e["nombre"] for e in etiquetado.visibles(auto, ["auto:siglas:MPH"])] == ["Municipalidad", "Huamanga"]


def test_tipos_del_directorio_que_no_estan_en_el_comentario_del_modelo():
    gore = SimpleNamespace(nombre="Gobierno Regional de Ayacucho", siglas="GRA", tipo="gobierno_regional", nivel_gobierno="regional")
    gerencia = SimpleNamespace(nombre="Gerencia Regional de Desarrollo Social", siglas="", tipo="dependencia", nivel_gobierno="regional")
    assert etiquetado.tipo_destinatario("GRA", gore) == "Gobierno Regional"
    assert etiquetado.tipo_destinatario("Gerencia Regional de Desarrollo Social", gerencia) == "Gobierno Regional"
    unidad = SimpleNamespace(nombre="Unidad de prueba", siglas="", tipo="organo", nivel_gobierno="Nacional")
    assert etiquetado.tipo_destinatario("Unidad de prueba", unidad) == "Entidad nacional"


def test_las_siglas_del_texto_si_no_esta_en_el_directorio():
    texto = "Sindicato de Obreros de la Municipalidad Distrital de San Juan Bautista (SOMUN)"
    assert _nombres(etiquetado.automaticas([(texto, None)], {}, [])) == [("Destinatario", "Sindicato"), ("Siglas", "SOMUN")]
