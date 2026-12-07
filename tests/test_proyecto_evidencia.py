"""La evidencia de Yachay que una fuente del proyecto nombra, resuelta por «evidencia.v1» (2026-12-02;
`api/proyectos.py::_evidencia_de`; `../qillqa/docs/plataforma/propuesta-taller-de-produccion.md` §9.7). Sin base: la
capacidad y la sesión se simulan."""
import asyncio
import os
import types

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.api import proyectos as api  # noqa: E402

UID = "3f9a1c0b7d4e2a86"
GLOSA = {"origen": "Yachay", "titulo": "el 60 % de institutos no publica su reglamento",
         "detalle": "Dato · Educación superior y derechos · p. 84 · anotada en Ñawinchay"}


class _Fuente:
    def __init__(self, fid, clave, referencia="", url=""):
        self.id = fid
        self.clave_externa = clave
        self.referencia = referencia
        self.url = url


def _capacidad(respuesta, registro):
    async def resolver(claves, usuario_id=None):
        registro.append((list(claves), usuario_id))
        return dict(respuesta)

    return types.SimpleNamespace(resolver=resolver)


def _con_capacidad(monkeypatch, respuesta, registro):
    from qillqasqa.servicios import personal

    monkeypatch.setattr(personal, "opcional", lambda n: _capacidad(respuesta, registro) if n == "evidencia.v1" else None)


def test_solo_pregunta_por_las_claves_de_evidencia_y_pasa_la_cuenta(monkeypatch):
    registro: list = []
    _con_capacidad(monkeypatch, {}, registro)
    fuentes = [_Fuente(1, f"lectura:glosa:{UID}"), _Fuente(2, "inteligencia:tema:12"), _Fuente(3, "calibre:10517"),
               _Fuente(4, "inteligencia:idea:5"), _Fuente(5, ""), _Fuente(6, "zotero:ABCD1234")]
    asyncio.run(api._evidencia_de(fuentes, 9))
    # La idea va por «cuadernos.v1»; el libro y la obra de Zotero, por `servicios/fuentes.py`.
    assert registro == [(["inteligencia:tema:12", f"lectura:glosa:{UID}"], 9)]


def test_sin_claves_de_evidencia_no_pregunta_nada(monkeypatch):
    registro: list = []
    _con_capacidad(monkeypatch, {}, registro)
    assert asyncio.run(api._evidencia_de([_Fuente(1, "calibre:10517"), _Fuente(2, "")], 9)) == {}
    assert registro == []


def test_sin_yachay_montado_o_dentro_del_espacio_personal_no_hay_nada_que_resolver(monkeypatch):
    """`personal.opcional` cierra lo que no es una lectura de `LECTURAS`: dentro del espacio personal, como si no
    estuviera. La fuente se queda con su clave a la vista."""
    from qillqasqa.servicios import personal

    monkeypatch.setattr(personal, "opcional", lambda _n: None)
    assert asyncio.run(api._evidencia_de([_Fuente(1, f"lectura:glosa:{UID}")], 9)) == {}


def test_si_yachay_falla_la_fuente_sigue_valiendo(monkeypatch):
    from qillqasqa.servicios import personal

    async def revienta(_claves, _usuario_id=None):
        raise RuntimeError("sin base")

    monkeypatch.setattr(personal, "opcional", lambda _n: types.SimpleNamespace(resolver=revienta))
    assert asyncio.run(api._evidencia_de([_Fuente(1, f"lectura:glosa:{UID}")], 9)) == {}


def test_la_fuente_resuelta_muestra_la_glosa_y_la_que_no_se_queda_con_su_clave(monkeypatch):
    registro: list = []
    _con_capacidad(monkeypatch, {f"lectura:glosa:{UID}": GLOSA}, registro)
    # Sin Calibre ni datafw a mano: aquí solo se mira la rama de la evidencia.
    monkeypatch.setattr(api.enlaces, "rutas", lambda: {"calibre": None, "datafw": None})

    fuentes = [_Fuente(1, f"lectura:glosa:{UID}", referencia=f"lectura:glosa:{UID}"),
               _Fuente(2, "inteligencia:escenario:7", referencia="inteligencia:escenario:7")]
    # Ninguna clave es de un documento de Qillqa, así que no se consulta la base: la sesión no hace falta.
    r = asyncio.run(api._resolver_fuentes(None, fuentes, 9))
    assert r[1] == GLOSA
    # El escenario no lo resolvió nadie (otra cuenta, o la base no está): no hay fila y la pantalla muestra la clave.
    assert 2 not in r
