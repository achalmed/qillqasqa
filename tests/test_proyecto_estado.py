"""tests/test_proyecto_estado.py — lo que cambia del trámite de un proyecto de ley se cuenta («proyecto.estado» y
«proyecto.numero_oficial», pendiente 4 de la auditoría de integraciones, 2026-11-12). Pura; datos inventados."""
from types import SimpleNamespace

from qillqasqa.api.proyectos import hechos_del_tramite


def _p(**k):
    base = dict(codigo="PL-2025-007", titulo="Ley que protege los humedales de prueba", estado="presentado",
                numero_oficial="1234/2025-CR", fecha_presentacion="2025-05-02", responsable_id=3)
    return SimpleNamespace(**{**base, **k})


def test_presentar_con_numero_cuenta_los_dos_hechos():
    h = hechos_del_tramite(_p(), "borrador", "")
    assert set(h) == {"proyecto.estado", "proyecto.numero_oficial"}
    e = h["proyecto.estado"]
    assert e["proyecto"] == "PL-2025-007" and e["estado_clave"] == "presentado" and e["numero_oficial"] == "1234/2025-CR"
    assert e["estado"] != e["estado_anterior"] and e["responsable_id"] == 3
    assert h["proyecto.numero_oficial"]["numero_anterior"] == ""


def test_solo_lo_que_cambio():
    assert set(hechos_del_tramite(_p(), "borrador", "1234/2025-CR")) == {"proyecto.estado"}
    assert set(hechos_del_tramite(_p(), "presentado", "999/2025-CR")) == {"proyecto.numero_oficial"}
    assert hechos_del_tramite(_p(), "presentado", "1234/2025-CR") == {}
    # Borrar el número no es «recibió su número».
    assert hechos_del_tramite(_p(numero_oficial=""), "presentado", "1234/2025-CR") == {}


def test_sin_codigo_va_el_titulo():
    assert hechos_del_tramite(_p(codigo=""), "borrador", "1234/2025-CR")["proyecto.estado"]["proyecto"].startswith("Ley que protege")
