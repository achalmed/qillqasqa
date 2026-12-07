"""La última edición de los textos del informe de la Semana (2026-11-11): quién guardó y cuándo, para la línea
«Última edición: …, hace N min» de la pestaña «Informe», como en Documentos."""
from datetime import datetime
from types import SimpleNamespace

from qillqasqa.api.semanas_sr import editado_por


def test_con_el_nombre_de_la_cuenta():
    marca = editado_por(SimpleNamespace(id=3, rol="asesor", nombre_completo="Ana Quispe", usuario="ana"))
    assert marca["por"] == "Ana Quispe"
    assert datetime.fromisoformat(marca["en"]).tzinfo is not None


def test_sin_nombre_usa_el_usuario_y_si_no_queda_vacio():
    assert editado_por(SimpleNamespace(id=3, rol="asesor", nombre_completo=None, usuario="ana"))["por"] == "ana"
    assert editado_por(SimpleNamespace(id=3, rol="asesor"))["por"] == ""
