"""Un campo guardado como lista no tumba la bandeja ni el documento (incidente del 2026-10-26).

Un script mandó por `PUT /api/documentos/{id}` `destinatario_nombre` y `con_copia` como listas JSON:
el PUT respondió 500 al compilar, pero después del commit, y la lista quedó guardada; desde ahí la
bandeja y el GET de cada documento daban 500 para todo el equipo. Fija las tres defensas:

1. Entrada: toda lista de un campo se vuelve texto de una línea por elemento, como lo manda la web.
2. Guardado: un fallo inesperado de la compilación no responde 500 con lo escrito ya guardado; si
   /generar ya asignó el número, el error lo dice.
3. Lectura: la bandeja y el trámite toleran un valor que no es texto; una fila mala se omite.

Pruebas puras (sin PostgreSQL). Uso: .venv/bin/python -m pytest -q tests/test_campos_lista.py
"""
import asyncio
import os
from datetime import datetime, timezone
from types import SimpleNamespace

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from fastapi import HTTPException  # noqa: E402
from sqlalchemy import inspect  # noqa: E402

from qillqasqa.api import documentos as api  # noqa: E402
from qillqasqa.latex.redaccion import campos_en_texto, linea_por_elemento  # noqa: E402
from qillqasqa.modelos import Documento  # noqa: E402
from qillqasqa.servicios import compilacion  # noqa: E402
from qillqasqa.servicios import copias as svc_copias  # noqa: E402
from qillqasqa.servicios import incorporacion, tramite  # noqa: E402

# Lo que mandó el script del 2026-10-26 (datos inventados).
LISTAS = {
    "destinatario_nombre": ["Ana Pérez — Alcaldesa", None, "  ", "Luis Rojas — Gerente"],
    "con_copia": ["Señor:", "Carlos Díaz", "Presidente de la Comisión"],
    "asunto": "Pedido de información",
}


# ------------------------------ 1. entrada --------------------------

def test_linea_por_elemento_como_la_web():
    assert linea_por_elemento(["a", None, " b ", "", ["c", None]]) == "a\nb\nc"
    assert linea_por_elemento(("x", 2)) == "x\n2"
    assert linea_por_elemento([]) == ""
    # Lo que no es lista pasa tal cual (los fmt_* pueden ser números).
    assert linea_por_elemento("ya\ntexto") == "ya\ntexto"
    assert linea_por_elemento(11) == 11
    assert linea_por_elemento(None) is None


def test_campos_en_texto_no_muta_la_entrada():
    original = {"destinatario_nombre": ["a", "b"]}
    assert campos_en_texto(original) == {"destinatario_nombre": "a\nb"}
    assert original == {"destinatario_nombre": ["a", "b"]}
    assert campos_en_texto(None) == {}


def test_el_put_recibe_texto_aunque_lleguen_listas():
    datos = api.DatosDocumento(campos=dict(LISTAS, fmt_tamano=11))
    assert datos.campos["destinatario_nombre"] == "Ana Pérez — Alcaldesa\nLuis Rojas — Gerente"
    assert datos.campos["con_copia"] == "Señor:\nCarlos Díaz\nPresidente de la Comisión"
    assert datos.campos["fmt_tamano"] == 11
    # El camino que dio el primer 500 (ordenar_copias → parsear_copias → .splitlines()) ya no falla.
    assert svc_copias.ordenar_copias(api._campos_entrantes("oficio", datos.campos)["con_copia"])


def test_parecidos_recibe_texto():
    assert api.CamposEnPantalla(campos=LISTAS).campos["destinatario_nombre"].count("\n") == 1


def test_borrador_nuevo_e_incorporar_tambien_convierten():
    # _campos_entrantes también recibe los campos del borrador creado desde un Word, sin DatosDocumento.
    entrantes = api._campos_entrantes("oficio", LISTAS)
    assert isinstance(entrantes["destinatario_nombre"], str)
    # incorporar (documentos manuales) recibe los campos en un formulario.
    limpios = incorporacion._campos_limpios("oficio", LISTAS)
    assert isinstance(limpios["destinatario_nombre"], str)
    assert isinstance(limpios["con_copia"], str)


# ------------------------------ 2. guardado -------------------------

AHORA = datetime(2026, 10, 26, 10, 0, tzinfo=timezone.utc)

class SesionFalsa:
    def __init__(self):
        self.rollbacks = 0
        self.refrescos = 0
        self.commits = 0

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1

    async def refresh(self, doc):
        self.refrescos += 1


def _doc(campos: dict, id_: int = 1) -> Documento:
    return Documento(id=id_, tipo="oficio", serie="OF", periodo="2026-2027", estado="BORRADOR",
                     origen="qillqa", campos=campos, cuerpo={}, despacho_id=1, creado_por=1, oculto=False,
                     creado_en=AHORA, actualizado_en=AHORA)


def test_fallo_inesperado_al_compilar_no_responde_500(monkeypatch):
    async def revienta(sesion, doc, rapido=False):
        # Lo que pasó el 2026-10-26: compilar() ya hizo commit y el generador falló después.
        raise AttributeError("'list' object has no attribute 'splitlines'")

    monkeypatch.setattr(api.compilacion, "compilar", revienta)
    sesion = SesionFalsa()
    resultado = asyncio.run(api._compilar_sin_perder(sesion, _doc({})))
    assert resultado["compilado"] is False
    assert "AttributeError" in resultado["error_compilacion"]
    assert (sesion.rollbacks, sesion.refrescos) == (1, 1)


def test_error_de_latex_sigue_como_antes(monkeypatch):
    async def latex(sesion, doc, rapido=False):
        raise HTTPException(500, "LaTeX no compiló")

    monkeypatch.setattr(api.compilacion, "compilar", latex)
    resultado = asyncio.run(api._compilar_sin_perder(SesionFalsa(), _doc({})))
    assert resultado == {"compilado": False, "error_compilacion": "LaTeX no compiló", "estado_compilacion": {}}


def test_compilar_explica_un_fallo_inesperado(monkeypatch):
    """El servicio (no solo el PUT) convierte el fallo en uno explicado y lo deja en estado_compilacion."""
    async def revienta(sesion, doc, rapido, permitir_perdida):
        raise AttributeError("'list' object has no attribute 'splitlines'")

    monkeypatch.setattr(compilacion, "_compilar", revienta)
    sesion, doc = SesionFalsa(), _doc({}, id_=901)
    try:
        asyncio.run(compilacion.compilar(sesion, doc, permitir_perdida=False))
    except HTTPException as error:
        assert error.status_code == 500 and "AttributeError" in error.detail
    else:
        raise AssertionError("debía explicar el fallo")
    assert doc.estado_compilacion["ok"] is False and "AttributeError" in doc.estado_compilacion["error"]
    # El commit previo de compilar() y el que deja constancia del fallo.
    assert (sesion.rollbacks, sesion.refrescos, sesion.commits) == (1, 1, 2)


def test_compilar_deja_pasar_el_error_de_latex(monkeypatch):
    async def latex(sesion, doc, rapido, permitir_perdida):
        raise HTTPException(422, "Falta una tabla")

    monkeypatch.setattr(compilacion, "_compilar", latex)
    sesion = SesionFalsa()
    try:
        asyncio.run(compilacion.compilar(sesion, _doc({}, id_=902)))
    except HTTPException as error:
        assert (error.status_code, error.detail) == (422, "Falta una tabla")
    assert sesion.rollbacks == 0


def _generar_falla(monkeypatch, recien_numerado: bool):
    async def latex(sesion, doc, rapido=False, permitir_perdida=True):
        raise HTTPException(500, "LaTeX no compiló.")

    renombrados = []

    async def renombrar(sesion, doc):
        renombrados.append(doc.id)
        return 0

    monkeypatch.setattr(api.compilacion, "compilar", latex)
    monkeypatch.setattr(api.svc_adjuntos, "renombrar_al_numerar", renombrar)
    doc = _doc({}, id_=903)
    doc.numero = 160
    try:
        asyncio.run(api._compilar_numerado(SesionFalsa(), doc, recien_numerado))
    except HTTPException as error:
        return error, renombrados
    raise AssertionError("debía fallar")


def test_generar_que_falla_tras_numerar_dice_el_numero(monkeypatch):
    error, renombrados = _generar_falla(monkeypatch, recien_numerado=True)
    assert error.status_code == 500
    assert error.detail["codigo"] == "numerado_sin_pdf" and error.detail["numero"] == 160
    assert error.detail["numero_completo"] in error.detail["mensaje"]
    assert "LaTeX no compiló." in error.detail["mensaje"]
    # Los adjuntos toman el número aunque el PDF falle: regenerar ya no los renombraría.
    assert renombrados == [903]


def test_regenerar_un_numerado_falla_como_antes(monkeypatch):
    error, renombrados = _generar_falla(monkeypatch, recien_numerado=False)
    assert (error.status_code, error.detail) == (500, "LaTeX no compiló.")
    assert renombrados == []


# ------------------------------ 3. lectura --------------------------

def test_tramite_destinatarios_tolera_listas_y_otros_valores():
    assert tramite.destinatarios(_doc(LISTAS)) == ["Ana Pérez", "Luis Rojas"]
    assert tramite.destinatarios(_doc({"destinatario_nombre": {"raro": 1}})) == ["{'raro': 1}"]
    assert tramite.destinatarios(_doc({})) == []


def test_leer_como_texto_no_marca_la_fila_como_modificada():
    doc = _doc(dict(LISTAS))
    api._leer_como_texto([doc])
    assert doc.campos["destinatario_nombre"] == "Ana Pérez — Alcaldesa\nLuis Rojas — Gerente"
    # Leer nunca escribe: sin cambios pendientes, el próximo commit no toca la base.
    assert not inspect(doc).attrs.campos.history.has_changes()


def _bandeja_sin_base(monkeypatch):
    """Las consultas de `_enriquecer`, vacías: queda solo el armado de cada fila."""
    async def vacio(*args, **kwargs):
        return {}

    async def vacio_conjunto(*args, **kwargs):
        return set()

    async def vacia_lista(*args, **kwargs):
        return []

    for modulo, nombre, falso in [
        (api.svc_adjuntos, "por_categoria", vacio), (api.svc_adjuntos, "conteo_anexos", vacio),
        (api.svc_ambito, "indice_congreso", vacio), (api.svc_inst, "indice", vacio),
        (api.svc_com, "conteo_pendientes", vacio), (api.svc_plazos, "de_documentos", vacio),
        (api.svc_plazos, "con_respuesta_documental", vacio_conjunto), (api.puertos, "nombres_de", vacio),
        (api.svc_etiquetado, "catalogo", vacia_lista),
    ]:
        monkeypatch.setattr(modulo, nombre, falso)
    monkeypatch.setattr(api.svc_adjuntos, "primera_recepcion", lambda cat: {})
    monkeypatch.setattr(api.svc_inst, "mostrar", lambda c, idx: c)
    monkeypatch.setattr(api.svc_ambito, "clasificar", lambda d, congreso: "externo")


def test_la_bandeja_no_se_apaga_por_un_documento(monkeypatch):
    _bandeja_sin_base(monkeypatch)
    sano = _doc({"destinatario_nombre": "Rosa Quispe — Directora", "asunto": "Invitación"}, id_=1)
    con_listas = _doc(dict(LISTAS), id_=2)
    # Un valor que ni la conversión prevé: esa fila se omite con su aviso, las demás se muestran.
    imprevisto = _doc({"destinatario_nombre": {"raro": 1}}, id_=3)
    usuario = SimpleNamespace(id=1, rol="administrador")
    filas = asyncio.run(api._enriquecer(None, [sano, con_listas, imprevisto], usuario))
    por_id = {f["id"]: f for f in filas}
    assert set(por_id) == {1, 2}
    assert por_id[2]["destinatarios"] == ["Ana Pérez", "Luis Rojas"]
    assert por_id[1]["destinatarios"] == ["Rosa Quispe"]
