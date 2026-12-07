"""El sello del manifiesto (2026-12-07): con él, «no hay nada que copiar» cuesta una petición."""
from qillqasqa.servicios.sync import sello


def _items(*pares):
    return [{"ruta": r, "version": v, "tamano": 1, "url": "/x"} for r, v in pares]


def test_mismo_contenido_mismo_sello_en_cualquier_orden():
    a = _items(("Oficios/OF-1/a.pdf", "10-1"), ("Recibidos/2026-12/b.pdf", "20-2"))
    b = _items(("Recibidos/2026-12/b.pdf", "20-2"), ("Oficios/OF-1/a.pdf", "10-1"))
    assert sello(a) == sello(b)


def test_un_documento_nuevo_cambia_el_sello():
    a = _items(("Oficios/OF-1/a.pdf", "10-1"))
    assert sello(a) != sello(a + _items(("Oficios/OF-2/c.pdf", "30-3")))


def test_un_documento_recompilado_cambia_el_sello():
    assert sello(_items(("Oficios/OF-1/a.pdf", "10-1"))) != sello(_items(("Oficios/OF-1/a.pdf", "10-2")))


def test_un_renombre_cambia_el_sello():
    assert sello(_items(("Oficios/OF-1/a.pdf", "10-1"))) != sello(_items(("Oficios/OF-1/FIRM-a.pdf", "10-1")))


def test_el_manifiesto_vacio_tiene_sello():
    assert sello([])


# --- El endpoint: con el sello de la última vez, «no hay nada que copiar» viene sin la lista ----------------
import asyncio

from qillqasqa.api import sync as api_sync


def _manifiesto_falso(items):
    async def _m(_sesion, _usuario):
        return items
    return _m


def _pedir(monkeypatch, items, sello_pedido=""):
    monkeypatch.setattr(api_sync.svc, "manifiesto", _manifiesto_falso(items))
    return asyncio.run(api_sync.manifest(sello=sello_pedido, usuario=None, sesion=None))


def test_sin_sello_viene_la_lista_entera(monkeypatch):
    items = _items(("Oficios/OF-1/a.pdf", "10-1"))
    r = _pedir(monkeypatch, items)
    assert r["sin_cambios"] is False
    assert len(r["archivos"]) == 1
    assert r["sello"] == sello(items)


def test_con_el_mismo_sello_no_viene_la_lista(monkeypatch):
    items = _items(("Oficios/OF-1/a.pdf", "10-1"), ("Oficios/OF-2/b.pdf", "20-2"))
    r = _pedir(monkeypatch, items, sello(items))
    assert r["sin_cambios"] is True
    assert r["archivos"] == []
    assert r["total_archivos"] == 2   # la carpeta sigue sabiendo cuántos tiene al día


def test_con_un_sello_viejo_viene_todo(monkeypatch):
    items = _items(("Oficios/OF-1/a.pdf", "10-1"))
    r = _pedir(monkeypatch, items, "sello-de-ayer")
    assert r["sin_cambios"] is False
    assert len(r["archivos"]) == 1
