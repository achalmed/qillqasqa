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


ESPERAN = ["Oficios/OF-0300-"]


def _pedir(monkeypatch, items, sello_pedido=""):
    monkeypatch.setattr(api_sync.svc, "manifiesto", _manifiesto_falso(items))
    monkeypatch.setattr(api_sync.svc, "esperan_firma", _manifiesto_falso(ESPERAN))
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


# --- Dónde buscar los firmados (2026-12-14): solo en lo que espera firma, no en todo el árbol ----------------
from qillqasqa.servicios.sync import prefijo_de_carpeta


def test_el_prefijo_sobrevive_a_un_cambio_de_asunto_o_de_fecha():
    assert prefijo_de_carpeta("Oficios/OF-0178-20261028-solicita-reunion") == "Oficios/OF-0178-"
    assert prefijo_de_carpeta("Oficios/OF-0178-20261027-otro-asunto") == "Oficios/OF-0178-"
    assert prefijo_de_carpeta("Emisores/JP/JPOF-0003-20261101") == "Emisores/JP/JPOF-0003-"


def test_una_carpeta_fuera_de_la_convencion_va_entera():
    assert prefijo_de_carpeta("Otros documentos/Convenio marco") == "Otros documentos/Convenio marco"
    assert prefijo_de_carpeta("OF-0178-20261028-suelta") == "OF-0178-20261028-suelta"


def test_lo_que_espera_firma_viaja_con_y_sin_cambios(monkeypatch):
    # Firmar no cambia el manifiesto: si la lista faltara en «sin cambios», el firmado no se recogería nunca.
    items = _items(("Oficios/OF-1/a.pdf", "10-1"))
    assert _pedir(monkeypatch, items)["esperan_firma"] == ESPERAN
    assert _pedir(monkeypatch, items, sello(items))["esperan_firma"] == ESPERAN
