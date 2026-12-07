"""tests/test_pdf_del_aviso.py: el aviso de un documento lleva el PDF YA ESCRITO (2026-12-07, Edison: el aviso de un
documento numerado llegaba a Telegram sin la imagen del documento). Numerar emite el hecho y `compilacion.compilar()`
hace commit antes de ejecutar LaTeX, así que el repartidor entregaba el evento con la compilación en curso: el aviso
salía sin imagen ni PDF, o con el `oficio.pdf` a medio escribir. Aquí: el contrato espera a que el candado del documento
se suelte, y `pdf.principal` no da por bueno un PDF vacío. Sin base de datos."""
import asyncio
import os
from types import SimpleNamespace as NS

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import compilacion, documentos_contrato, pdf  # noqa: E402


def test_el_aviso_espera_a_que_la_compilacion_suelte_el_candado():
    async def escenario():
        candado = compilacion._candado(9901)
        await candado.acquire()                       # LuaLaTeX está escribiendo el PDF
        espera = asyncio.create_task(documentos_contrato._pdf_escrito(9901))
        await asyncio.sleep(0.05)
        assert not espera.done()                      # el aviso no se arma todavía
        candado.release()                             # terminó de compilar
        await asyncio.wait_for(espera, 1)

    asyncio.run(escenario())


def test_sin_compilacion_en_curso_el_aviso_no_espera():
    asyncio.run(asyncio.wait_for(documentos_contrato._pdf_escrito(9902), 1))


def test_un_pdf_vacio_no_es_el_documento(tmp_path, monkeypatch):
    from qillqasqa.servicios import carpetas

    monkeypatch.setattr(carpetas, "carpeta", lambda doc: tmp_path)
    (tmp_path / "oficio.pdf").write_bytes(b"")                    # el intermedio, a medio escribir
    doc = NS(pdf_archivo="", id=1)
    assert pdf.principal(doc) is None
    bueno = tmp_path / "OF-0268-2026-2027_Pedido.pdf"
    bueno.write_bytes(b"%PDF")
    assert pdf.principal(doc) == bueno
