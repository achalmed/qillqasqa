"""tests/test_archivos_del_envio.py: el aviso de un documento ENVIADO lleva el documento, sus adjuntos y sus cargos
(2026-11-10, Edison: «si un documento fue enviado, también considerar enviar su cargo y sus adjuntos»):
`documentos_contrato.en_orden_de_envio` y `archivos_del_envio` (documentos.v1), y el evento `documento.cargo` del cargo
que llega con el documento ya enviado (servicios/envio.py). Sin base de datos."""
import asyncio
import os
from types import SimpleNamespace as NS

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import documentos_contrato, envio  # noqa: E402


def _archivo(carpeta, nombre):
    ruta = carpeta / nombre
    ruta.write_bytes(b"%PDF")
    return ruta


def test_el_documento_sus_adjuntos_y_sus_cargos_en_ese_orden(tmp_path):
    pdf = _archivo(tmp_path, "FIRM-OF-0152-2026-2027_Pedido.pdf")
    adj = _archivo(tmp_path, "ADJ-OF-0152-2026-2027_Cuadro.xlsx")
    cr = _archivo(tmp_path, "CR-OF-0152-2026-2027_UGEL-Huanta.pdf")
    falta = tmp_path / "ADJ-OF-0152-2026-2027_Borrado.pdf"
    assert documentos_contrato.en_orden_de_envio(str(pdf), [adj, falta, None], [cr, cr]) == [
        {"nombre": pdf.name, "ruta": str(pdf), "clase": "documento"},
        {"nombre": adj.name, "ruta": str(adj), "clase": "adjunto"},
        {"nombre": cr.name, "ruta": str(cr), "clase": "cargo"},
    ]


def test_sin_pdf_ni_adjuntos_quedan_los_cargos(tmp_path):
    cr = _archivo(tmp_path, "CR-OF-0152-2026-2027_UGEL.pdf")
    assert [a["clase"] for a in documentos_contrato.en_orden_de_envio(None, [], [cr])] == ["cargo"]
    assert documentos_contrato.en_orden_de_envio(None, None, None) == []


def test_el_contrato_lo_ofrece():
    assert "archivos_del_envio" in dir(documentos_contrato.DOCUMENTOS_V1)


def test_solo_el_cargo_que_llega_con_el_documento_ya_enviado_se_anuncia():
    assert envio.cargo_tardio("recepcion", "ENVIADO", False)
    assert envio.cargo_tardio("recepcion_copia", "ENVIADO", False)
    assert not envio.cargo_tardio("recepcion", "ENVIADO", True)    # pasó a ENVIADO con él: ya lo lleva su aviso
    assert not envio.cargo_tardio("recepcion", "FIRMADO", False)   # falta otro cargo: aún no hay aviso de Enviados
    assert not envio.cargo_tardio("", "ENVIADO", False)            # un adjunto cualquiera
    assert not envio.cargo_tardio("firmado", "ENVIADO", False)


def test_el_evento_del_cargo_lleva_el_documento_y_una_clave_por_cargo(monkeypatch):
    from qillqasqa import eventos

    emitidos = []

    async def emitir(sesion, nombre, entidad, datos=None, clave=None, usuario=None, usuario_id=None):
        emitidos.append((nombre, entidad, datos, clave))

    monkeypatch.setattr(eventos, "emitir", emitir)
    monkeypatch.setattr(documentos_contrato, "datos_evento", lambda doc, usuario: {"numero": "OF-0152", "asunto": "Pedido"})
    doc = NS(id=12, estado="ENVIADO")
    adj = NS(id=40, nombre_original="CR-OF-0152-2026-2027_UGEL.pdf", categoria="recepcion")
    asyncio.run(envio.anunciar_cargo(None, doc, adj, NS(id=3)))
    assert emitidos == [("documento.cargo", "doc:12", {"numero": "OF-0152", "asunto": "Pedido", "estado": "ENVIADO",
                                                       "cargo": "CR-OF-0152-2026-2027_UGEL.pdf", "categoria": "recepcion",
                                                       "parcial": False},
                         "doc:12:cargo:40")]
    # Con el documento firmado y sin completar el envío (2026-11-12), el mismo evento dice que es parcial.
    emitidos.clear()
    asyncio.run(envio.anunciar_cargo(None, NS(id=12, estado="FIRMADO"), adj, NS(id=3)))
    assert emitidos[0][2]["parcial"] is True


def test_archivos_del_envio_reune_el_firmado_los_adjuntos_y_primero_el_cargo_del_destinatario(monkeypatch, tmp_path):
    from qillqasqa import db
    from qillqasqa.servicios import adjuntos as svc_adjuntos
    from qillqasqa.servicios import vigencia

    doc = NS(id=12)
    for n in ("FIRM-OF-0152.pdf", "ADJ-OF-0152_Cuadro.pdf", "CR-OF-0152_Copia-Ana.pdf", "CR-OF-0152_UGEL.pdf"):
        _archivo(tmp_path, n)

    class Sesion:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

        async def get(self, _modelo, i):
            return doc if i == 12 else None

    async def pdf_de(_s, _d):
        return {"firmado": True, "ruta": str(tmp_path / "FIRM-OF-0152.pdf")}

    async def adjuntos(_s, _d):
        return [NS(id=5, nombre_archivo="ADJ-OF-0152_Cuadro.pdf")]

    async def cargos(_s, _d):   # por id: la copia se subió antes que el del destinatario
        return [NS(id=8, categoria="recepcion_copia", nombre_archivo="CR-OF-0152_Copia-Ana.pdf"),
                NS(id=9, categoria="recepcion", nombre_archivo="CR-OF-0152_UGEL.pdf")]

    monkeypatch.setattr(db, "SesionQillqasqa", Sesion)
    monkeypatch.setattr(documentos_contrato, "_pdf_de", pdf_de)
    monkeypatch.setattr(svc_adjuntos, "documentos_adjuntos", adjuntos)
    monkeypatch.setattr(svc_adjuntos, "ruta_en_disco", lambda _d, a: tmp_path / a.nombre_archivo)
    monkeypatch.setattr(vigencia, "cargos_vigentes", cargos)
    assert [a["nombre"] for a in asyncio.run(documentos_contrato.archivos_del_envio(12))] == [
        "FIRM-OF-0152.pdf", "ADJ-OF-0152_Cuadro.pdf", "CR-OF-0152_UGEL.pdf", "CR-OF-0152_Copia-Ana.pdf"]
    assert asyncio.run(documentos_contrato.archivos_del_envio(99)) == []
