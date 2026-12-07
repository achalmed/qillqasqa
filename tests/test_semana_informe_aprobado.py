"""tests/test_semana_informe_aprobado.py — el informe APROBADO se cuenta en el chat con su PDF (2026-11-10, Edison: «solo
cuando lo ponga en aprobado en Qillqa, no cuando esté como borrador»): api/semanas_sr.py (`datos_informe_aprobado`,
`_trabajo`) y la ruta del PDF aprobado del contrato «semanas.v1» (`ruta_informe_aprobado`). Sin base de datos."""
import asyncio
import os
from types import SimpleNamespace as NS

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.api import semanas_sr as api  # noqa: E402
from qillqasqa.servicios import semanas_contrato  # noqa: E402

SEMANA = NS(id=7, codigo="SR-04", numero=4, carpeta="2026-11_SR-04_tema",
            expediente={"tema": "Agua y riego", "periodo": {"inicio": "2026-11-02", "fin": "2026-11-06"}},
            informe={"version": "1.0", "estado": "aprobado", "periodo_texto": "Del 2 al 6 de noviembre"})


def test_los_datos_del_aviso_llevan_semana_periodo_version_y_el_pdf():
    datos, clave = api.datos_informe_aprobado(SEMANA, {"pdfs": ["ISR-04_2026-11_v1.0.pdf", "ISR-04_2026-11_v1.0-1col.pdf"],
                                                       "isr": {"codigo": "ISR-04-2026"}, "inicio": "2026-11-10T09:00:00"}, 3)
    assert datos == {"semana": 7, "codigo": "SR-04", "tema": "Agua y riego", "isr": "ISR-04-2026",
                     "periodo": "Del 2 al 6 de noviembre", "version": "1.0", "pdf": "ISR-04_2026-11_v1.0.pdf",
                     "aprobo_id": 3, "error": ""}
    assert clave == "sr:7:informe:aprobado:v1.0:2026-11-10T09:00:00"


def test_sin_pdf_el_aviso_dice_por_que_y_cada_aprobacion_tiene_su_clave():
    semana = NS(**{**SEMANA.__dict__, "informe": {"version": "1.1"}})
    datos, clave = api.datos_informe_aprobado(semana, {"pdfs": [], "error": "LuaLaTeX falló", "inicio": "a"}, 3)
    assert datos["pdf"] == "" and datos["error"] == "LuaLaTeX falló" and datos["isr"] == "ISR-04"
    assert datos["periodo"] == "2026-11-02 al 2026-11-06"
    _, otra = api.datos_informe_aprobado(semana, {"pdfs": [], "inicio": "b"}, 3)
    assert clave != otra


def _correr(monkeypatch, aprobar: bool, falla: bool = False) -> list[dict]:
    """Corre `_trabajo` con el generador y el registro del ISR simulados; devuelve los avisos que emitió."""
    avisos: list[dict] = []

    async def generar(raiz, carpeta, edicion, columnas):
        if falla:
            raise RuntimeError("LuaLaTeX falló")
        sufijo = "" if columnas == 2 else "-1col"
        return {"pdf": f"ISR-04_2026-11_v1.0{'' if aprobar else '-borrador'}{sufijo}.pdf", "avisos": [], "registro": ""}

    async def registrar(semana_id, usuario_id, pdf):
        return {"id": 1, "codigo": "ISR-04-2026"}

    async def avisar(semana_id, usuario_id, trabajo):
        avisos.append({"semana": semana_id, "usuario": usuario_id, **trabajo})

    monkeypatch.setattr(api.generador_sr, "generar", generar)
    monkeypatch.setattr(api, "_registrar_isr", registrar)
    monkeypatch.setattr(api, "_avisar_aprobado", avisar)
    monkeypatch.setattr(api, "raiz_informes_sr", lambda: "/no/existe")
    api.TRABAJOS[7] = {"estado": "en_curso", "inicio": "x", "pdfs": [], "avisos": [], "registro": "", "error": None, "isr": None}
    datos = api.Generar(edicion="publica", columnas=[2, 1], aprobar=aprobar, version="1.0" if aprobar else None)
    asyncio.run(api._trabajo(7, SEMANA.carpeta, datos, 3))
    return avisos


def test_un_borrador_no_avisa(monkeypatch):
    assert _correr(monkeypatch, aprobar=False) == []


def test_aprobar_avisa_una_vez_con_el_pdf_de_dos_columnas(monkeypatch):
    avisos = _correr(monkeypatch, aprobar=True)
    assert len(avisos) == 1
    assert avisos[0]["pdfs"][0] == "ISR-04_2026-11_v1.0.pdf" and avisos[0]["estado"] == "listo" and avisos[0]["usuario"] == 3


def test_si_la_generacion_falla_igual_avisa_sin_pdf(monkeypatch):
    avisos = _correr(monkeypatch, aprobar=True, falla=True)
    assert len(avisos) == 1 and avisos[0]["pdfs"] == [] and avisos[0]["estado"] == "error"


def test_la_ruta_del_pdf_aprobado_solo_si_existe_y_es_aprobada(tmp_path):
    (tmp_path / "salida").mkdir()
    (tmp_path / "salida" / "ISR-04_2026-11_v1.0.pdf").write_bytes(b"%PDF")
    ruta = semanas_contrato.ruta_informe_aprobado(tmp_path, 4, "2026-11_SR-04_tema", "1.0")
    assert ruta == str(tmp_path / "salida" / "ISR-04_2026-11_v1.0.pdf")
    assert semanas_contrato.ruta_informe_aprobado(tmp_path, 4, "2026-11_SR-04_tema", "1.1") is None   # no está
    assert semanas_contrato.ruta_informe_aprobado(tmp_path, 4, "2026-11_SR-04_tema", "0.3") is None   # un borrador
    assert semanas_contrato.ruta_informe_aprobado(tmp_path, 4, "2026-11_SR-04_tema", "") is None
    assert "informe_pdf" in dir(semanas_contrato.V1)
