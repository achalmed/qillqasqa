"""tests/test_seguimiento_pegado.py — a qué documento va cada bloque de seguimiento pegado
(servicios/seguimiento_pegado.py, 2026-11-12) y los repetidos por destino (servicios/actuaciones.py). Sin base de datos.
Uso: .venv/bin/python -m pytest -q tests/test_seguimiento_pegado.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import actuaciones as a  # noqa: E402
from qillqasqa.servicios import seguimiento_pegado as s  # noqa: E402

FICHA = {"numero": "OFICIO N.° 0381-2026-2027-DVA", "numero_int": 381, "tipo": "oficio",
         "asunto": "Solicito reunión de trabajo sobre la infraestructura de los institutos de educación superior",
         "fecha": "2026-11-11", "codigos": {"2026-0021944"}}


def test_la_serie_que_nombra_el_bloque():
    assert s.serie_dicha("Oficio N.º 0381-2026-2027-DVA") == "oficio"
    assert s.serie_dicha("Oficio Múltiple N.º 004") == "oficio_multiple"
    assert s.serie_dicha("MEMORANDO N.º 12") == "memorando"
    assert s.serie_dicha("OF-0381-2026") == "oficio"
    assert s.serie_dicha("0381-2026") == ""
    assert s.misma_serie("oficio", "oficio") and not s.misma_serie("oficio", "memorando")
    assert not s.misma_serie("oficio", "oficio_multiple") and s.misma_serie("oficio_multiple", "oficio_multiple")
    assert s.misma_serie("", "carta")


def test_por_numero_por_codigo_y_por_asunto():
    assert s.coincidencia({"documento": "Oficio N.º 381-2026-2027-DVA"}, FICHA)["nivel"] == "numero"
    # El memorando 381 no es el oficio 381.
    assert s.coincidencia({"documento": "Memorando N.º 381-2026"}, FICHA)["nivel"] is None
    # Sin número, por el código que la entidad ya dio (escrito con otra forma).
    sin_numero = {"documento": None, "actuaciones": [{"codigo": "2026 0021944"}]}
    assert s.coincidencia(sin_numero, FICHA)["nivel"] == "expediente"
    # Sin número ni código, por el asunto y una fecha cercana.
    por_asunto = {"identificacion": {"asunto": "Reunión de trabajo sobre infraestructura de institutos de educación superior",
                                     "fecha_envio": "2026-11-11"}}
    assert s.coincidencia(por_asunto, FICHA)["nivel"] == "asunto"
    lejos = {"identificacion": {**por_asunto["identificacion"], "fecha_envio": "2026-03-01"}}
    assert s.coincidencia(lejos, FICHA)["nivel"] is None


def test_elegir_el_bloque_de_este_documento():
    otro = {"documento": "Oficio N.º 0398-2026-2027-DVA"}
    suyo = {"documento": None, "identificacion": {"codigos": ["2026-0021944"]}}
    i, c = s.elegir([otro, suyo], FICHA)
    assert i == 1 and c[1]["nivel"] == "expediente"
    assert s.elegir([otro], FICHA)[0] is None
    assert s.descripcion(otro) == "Oficio N.º 0398-2026-2027-DVA"
    assert s.descripcion({"identificacion": {"asunto": "Pedido de información"}}) == "«Pedido de información»"


def test_la_misma_recepcion_de_dos_destinos_son_dos():
    existentes = [{"id": 1, "fecha": "2026-11-12", "clase": "recepcion", "texto": "Recepcionado en mesa de partes",
                   "destino": "Gobernador Regional"}]
    propuestas = [{"fecha": "2026-11-12", "clase": "recepcion", "texto": "Recepcionado en mesa de partes",
                   "destino": "Directora Regional de Educación"}]
    assert a.deduplicar(propuestas, existentes)[0]["estado"] == "nuevo"
    # Sin destino en la registrada (anterior al 2026-11-12), se compara como antes.
    viejas = [{**existentes[0], "destino": ""}]
    assert a.deduplicar(propuestas, viejas)[0]["estado"] == "igual"


def test_mismo_codigo_misma_fecha_y_clase_es_el_mismo_hecho():
    x = {"fecha": "2026-11-12", "clase": "recepcion", "texto": "Recepcionado por R. Capelletti", "codigo": "2026-0017518"}
    y = {"fecha": "2026-11-12", "clase": "recepcion", "texto": "La mesa de partes recibió el oficio", "codigo": "2026 0017518"}
    assert a.parecida(x, y)
    # Recepción y derivación a la misma hora son dos hechos.
    assert not a.parecida(x, {**y, "clase": "derivacion"})


def test_lo_retirado_no_vuelve_como_nuevo():
    existentes = [{"id": 9, "fecha": "2026-11-12", "clase": "derivacion", "texto": "Remitido a la Dirección", "retirada": True}]
    r = a.deduplicar([{"fecha": "2026-11-12", "clase": "derivacion", "texto": "Remitido a la Dirección"}], existentes)
    assert r[0]["estado"] == "retirada" and r[0]["existente_id"] == 9


def test_repartir_entre_todos_los_documentos():
    """«Pegar seguimiento» desde la bandeja (2026-11-12): cada bloque a su documento, o los candidatos para elegir."""
    fichas = [{**FICHA, "id": 492},
              {"id": 490, "numero": "OFICIO N.° 0215-2026-2027-DVA", "numero_int": 215, "tipo": "oficio",
               "asunto": "Priorización de proyectos de inversión", "fecha": "2026-11-11", "codigos": set()},
              {"id": 300, "numero": "MEMORANDO N.° 0381-2026", "numero_int": 381, "tipo": "memorando",
               "asunto": "Otro asunto", "fecha": "2026-10-01", "codigos": set()}]
    assert s.repartir({"documento": "Oficio N.º 0381-2026-2027-DVA"}, fichas)["id"] == 492   # el memorando 381 no
    por_codigo = s.repartir({"documento": None, "identificacion": {"codigos": ["2026-0021944"]}}, fichas)
    assert por_codigo["id"] == 492 and "código" in por_codigo["motivo"]
    assert s.repartir({"documento": "Oficio N.º 0999-2026"}, fichas) == {"id": None, "motivo": "", "candidatos": []}
    # Dos documentos con el mismo asunto: no se elige, se proponen los dos.
    gemelo = {**FICHA, "id": 493, "numero": "OFICIO N.° 0382-2026-2027-DVA", "numero_int": 382, "codigos": set()}
    asunto = {"identificacion": {"asunto": FICHA["asunto"], "fecha_envio": "2026-11-11"}}
    r = s.repartir(asunto, [{**FICHA, "id": 492, "codigos": set()}, gemelo])
    assert r["id"] is None and {c["id"] for c in r["candidatos"]} == {492, 493}
