"""backend/tests/test_actuaciones.py — reglas puras de las actuaciones del seguimiento
(servicios/actuaciones.py): cuándo dos actuaciones son la misma y cómo se deduplican
las que trae un pegado frente a las ya registradas. Sin base de datos.
Uso: cd backend && .venv/bin/python -m pytest -q tests/test_actuaciones.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import actuaciones as a  # noqa: E402


def test_parecida_misma_fecha_clase_y_texto_parecido():
    x = {"fecha": "2026-09-20", "clase": "llamada", "texto": "Se consultó el estado; está en planeamiento"}
    assert a.parecida(x, {"fecha": "2026-09-20", "clase": "llamada", "texto": "Consulta del estado: en Planeamiento"})
    assert a.parecida(x, {"fecha": "2026-09-20", "clase": "llamada", "texto": "está en planeamiento"})
    assert not a.parecida(x, {"fecha": "2026-09-21", "clase": "llamada", "texto": x["texto"]})
    assert not a.parecida(x, {"fecha": "2026-09-20", "clase": "reiteracion", "texto": x["texto"]})
    assert not a.parecida(x, {"fecha": "2026-09-20", "clase": "llamada", "texto": "Reunión con el alcalde"})


def test_deduplicar_marca_igual_y_quita_repetidas_entre_si():
    existentes = [{"id": 7, "fecha": "2026-09-01", "clase": "envio", "texto": "Ingresó por mesa de partes virtual"}]
    propuestas = [
        {"fecha": "2026-09-01", "clase": "envio", "texto": "Ingreso por mesa de partes virtual"},
        {"fecha": "2026-09-20", "clase": "llamada", "texto": "Se consultó el estado"},
        {"fecha": "2026-09-20", "clase": "llamada", "texto": "Se consultó el estado del trámite"},
    ]
    r = a.deduplicar(propuestas, existentes)
    assert [x["estado"] for x in r] == ["igual", "nuevo"] and r[0]["existente_id"] == 7


def test_la_ruta_del_documento():
    """La ruta (2026-11-07): las etapas en orden con sus días, dónde está, los códigos; nada se supone."""
    from qillqasqa.servicios.actuaciones import ruta

    acts = [
        {"id": 1, "fecha": "2026-10-01", "clase": "envio", "confirmada": True},
        {"id": 2, "fecha": "2026-10-02", "clase": "recepcion", "confirmada": True, "codigo": "EXP-2026-0045", "enlace": "https://std.entidad.gob.pe/consulta"},
        {"id": 3, "fecha": "2026-10-06", "clase": "derivacion", "confirmada": True, "oficina": "Oficina de Planeamiento", "funcionario": "J. Pérez"},
        {"id": 4, "fecha": "2026-10-05", "clase": "llamada", "confirmada": True},
        {"id": 5, "fecha": "2026-10-09", "clase": "atencion", "confirmada": False},
    ]
    r = ruta(acts, "2026-10-16")
    assert [e["clase"] for e in r["etapas"]] == ["envio", "recepcion", "derivacion"]
    assert [e["dias"] for e in r["etapas"]] == [1, 4, 10]
    assert r["actual"]["oficina"] == "Oficina de Planeamiento" and not r["respondido"]
    assert r["codigos"] == ["EXP-2026-0045"] and r["enlaces"] == ["https://std.entidad.gob.pe/consulta"]
    assert r["dias_total"] == 15 and r["dias_sin_novedad"] == 10
    assert ruta([], "2026-10-16")["sin_informacion"]


def test_solo_enlaces_http():
    from qillqasqa.servicios.actuaciones import enlace_valido

    assert enlace_valido("https://std.gob.pe/x") == "https://std.gob.pe/x"
    assert enlace_valido("javascript:alert(1)") == "" and enlace_valido("ftp://x") == ""
