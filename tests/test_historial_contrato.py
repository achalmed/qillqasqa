"""tests/test_historial_contrato.py — el HISTORIAL del documento que «documentos.v1» da al aviso del seguimiento en el chat
(2026-11-14, Edison: «debe ir el histórico o el movimiento del documento, no párrafos»). Sin base."""
from qillqasqa.servicios import documentos_contrato as dc


def test_el_historial_va_de_lo_antiguo_a_lo_reciente_con_el_rotulo_de_la_convencion():
    actuaciones = [   # como las da `actuaciones.listar`: la más reciente primero
        {"id": 9, "fecha": "2026-11-12", "clase": "derivacion", "clase_texto": "Derivación", "texto": "A la DREA", "oficina": "DREA"},
        {"id": 8, "fecha": "2026-11-12", "clase": "registro", "texto": "Expediente 1", "oficina": "GORE"},
        {"id": 7, "fecha": "2026-11-11", "clase": "recepcion", "texto": "Cargo", "retirada": True},
        {"id": 6, "fecha": "2026-11-10", "clase": "envio", "texto": "Por correo", "destino": "Gobernador Regional",
         "confirmada": False},
    ]
    h = dc.historial_de(actuaciones)
    assert [(x["fecha"], x["clase"]) for x in h] == [("2026-11-10", "envio"), ("2026-11-12", "registro"), ("2026-11-12", "derivacion")]
    assert [x["clase_texto"] for x in h] == ["Envío", "Registrado en su mesa de partes", "Derivación"]
    assert h[0]["destino"] == "Gobernador Regional" and h[0]["confirmada"] is False
    assert dc.historial_de([]) == []


def test_documentos_v1_ofrece_el_historial():
    assert "historial" in dc.NOMBRES and callable(dc.DOCUMENTOS_V1.historial)
