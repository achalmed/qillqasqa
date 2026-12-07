"""El orden del trámite lo impone el servidor (auditoría GD-02 y SY-01, 2026-11-14): sin número oficial no hay firmado
(ni por la web, ni por el USB, ni por el barrido de las carpetas), y el «…[R].pdf» del USB se reconoce por la serie,
el número y el periodo de su nombre, no por el nombre del PDF guardado. Pruebas puras: la base es de mentira."""
import asyncio
from pathlib import Path
from types import SimpleNamespace as N

import pytest
from fastapi import HTTPException

from qillqasqa.api import adjuntos as api_adjuntos
from qillqasqa.api import sync as api_sync
from qillqasqa.servicios import adjuntos as svc_adjuntos


def test_el_codigo_del_firmado_sale_del_nombre():
    assert api_sync.codigo_del_firmado("OF-0127-2026-2027_Pedido-de-informacion [R].pdf") == ("OF", 127, "2026-2027")
    assert api_sync.codigo_del_firmado("of-0042-2026-2027 [R].pdf") == ("OF", 42, "2026-2027")
    assert api_sync.codigo_del_firmado("FIRM-JPOF-0003-2026_Asunto.pdf") == ("JPOF", 3, "2026")
    # El de un cargo, una respuesta o un adjunto no es el documento; un nombre cualquiera, tampoco.
    assert api_sync.codigo_del_firmado("CR-OF-0042-2026-2027_Entidad [R].pdf") is None
    assert api_sync.codigo_del_firmado("ADJ-OF-0042-2026-2027_anexo [R].pdf") is None
    assert api_sync.codigo_del_firmado("oficio firmado [R].pdf") is None


class _Resultado:
    def __init__(self, filas):
        self._filas = filas

    def scalars(self):
        return self

    def all(self):
        return self._filas

    def first(self):
        return self._filas[0] if self._filas else None


class _Sesion:
    """Responde, en orden, las filas de cada consulta y guarda las consultas."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.consultas = []

    async def execute(self, consulta):
        self.consultas.append(str(consulta.compile(compile_kwargs={"literal_binds": True})))
        return _Resultado(self.respuestas.pop(0) if self.respuestas else [])


def test_el_firmado_del_usb_se_busca_por_serie_numero_y_periodo():
    doc = N(id=9, numero=42, pdf_archivo="", oculto=False)   # un heredado sin pdf_archivo: antes no se reconocía
    sesion = _Sesion([doc])
    assert asyncio.run(api_sync._documento_de(sesion, "OF-0042-2026-2027_Asunto [R].pdf", "OF/x/y [R].pdf")) is doc
    assert "serie = 'OF'" in sesion.consultas[0] and "numero = 42" in sesion.consultas[0]
    assert "periodo = '2026-2027'" in sesion.consultas[0]


def test_por_la_carpeta_del_usb_solo_entre_los_numerados():
    sesion = _Sesion([])
    asyncio.run(api_sync._documento_de(sesion, "firmado [R].pdf", "Oficios/OF-BORRADOR0111-x/firmado [R].pdf"))
    assert "numero IS NOT NULL" in sesion.consultas[-1]


def test_el_usb_deja_pendiente_el_firmado_de_un_documento_sin_numero(monkeypatch):
    async def doc_de(*_):
        return N(id=111, numero=None, pdf_archivo="")

    monkeypatch.setattr(api_sync, "_documento_de", doc_de)
    archivo = N(filename="OF-BORRADOR0111 [R].pdf", read=lambda: _async(b"%PDF"), seek=lambda _: _async(None))
    r = asyncio.run(api_sync.incorporar_firmado(archivo, "", N(rol="secretaria"), _Sesion()))
    assert r == {"estado": "pendiente", "documento": 111, "motivos": [api_adjuntos.SIN_NUMERO]}


def test_la_web_no_acepta_firmado_sin_numero_ni_el_administrador_lo_fuerza(monkeypatch):
    async def doc(*_):
        return N(id=111, numero=None)

    async def no_llega(*_a, **_k):   # la guarda va antes de validar o guardar nada
        raise AssertionError("no debía validar el firmado")

    monkeypatch.setattr(api_adjuntos, "_doc", doc)
    monkeypatch.setattr(api_adjuntos, "_exigir_firmado_valido", no_llega)
    with pytest.raises(HTTPException) as e:
        asyncio.run(api_adjuntos.subir(111, N(filename="x.pdf"), categoria="firmado", etiqueta="", confirmar_anulacion=None,
                                       forzar="si", fecha_recepcion="", expediente=None, medio="",
                                       usuario=N(rol="administrador"), sesion=_Sesion()))
    assert e.value.status_code == 409 and e.value.detail == api_adjuntos.SIN_NUMERO


def test_el_barrido_deja_en_la_carpeta_el_r_de_un_documento_sin_numero(monkeypatch, tmp_path: Path):
    (tmp_path / "OF-BORRADOR0111 [R].pdf").write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(svc_adjuntos, "carpeta", lambda _doc: tmp_path)
    registrados = asyncio.run(svc_adjuntos.reconocer_en_carpeta(_Sesion([]), N(id=111, numero=None, campos={}), 1))
    assert registrados == [] and (tmp_path / "OF-BORRADOR0111 [R].pdf").exists()


async def _async(valor):
    return valor
