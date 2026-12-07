"""La fuente que sustenta un artículo (2026-12-02; `servicios/relaciones.py`;
`../qillqa/docs/plataforma/propuesta-taller-de-produccion.md` §9.7.C). Lo puro y lo que se puede ver sin base: a qué
apunta un sustento, cómo se lee su contexto y qué se guarda. La escritura en la tabla se prueba con una sesión de
juguete, porque lo que importa es la forma de la relación, no el SQL."""
import asyncio
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import relaciones as R  # noqa: E402

UID = "lectura:glosa:3f9a1c0b7d4e2a86"


class _Fuente:
    def __init__(self, fid, clave="", referencia="", proyecto_id=3, tipo="estudio"):
        self.id = fid
        self.clave_externa = clave
        self.referencia = referencia
        self.proyecto_id = proyecto_id
        self.tipo = tipo


def test_el_sustento_apunta_a_la_evidencia_y_si_no_tiene_clave_a_su_fila():
    """Lo que sostiene el artículo es la obra, no el renglón: dos filas con la misma clave comparten el sustento."""
    assert R.destino_de_fuente(_Fuente(1, UID)) == UID
    assert R.destino_de_fuente(_Fuente(1, " calibre:10517 ")) == "calibre:10517"
    assert R.destino_de_fuente(_Fuente(7)) == "pf:7"
    assert R.destino_de_fuente(_Fuente(7, "")) == "pf:7"


def test_el_contexto_lleva_la_clave_de_la_unidad_entera():
    assert R.unidad_de_contexto("articulo:7") == "7"
    assert R.unidad_de_contexto("articulo:15-A") == "15-A"
    assert R.unidad_de_contexto("articulo:II") == "II"
    # Una final PRIMERA y una transitoria PRIMERA son dos cosas distintas: la clase viaja en la clave.
    assert R.unidad_de_contexto("articulo:dcf:PRIMERA") == "dcf:PRIMERA"
    # Los contextos de otras cosas (las citas de una parte) no son sustentos.
    assert R.unidad_de_contexto("seccion:sustantiva") == ""
    assert R.unidad_de_contexto("") == "" and R.unidad_de_contexto("cuerpo") == ""


def test_la_unidad_se_limpia_y_se_acota():
    assert R.limpiar_unidad("  dcf:PRIMERA  ") == "dcf:PRIMERA"
    assert R.limpiar_unidad("Artículo   7") == "Artículo 7"
    assert R.limpiar_unidad("") == "" and R.limpiar_unidad(None) == ""
    assert len(R.limpiar_unidad("x" * 200)) == R.LARGO_UNIDAD


def test_sin_unidad_no_se_engancha_nada():
    error = None
    try:
        asyncio.run(R.sustentar(_SesionVacia(), 3, _Fuente(1, UID), "   ", 9))
    except ValueError as e:
        error = str(e)
    assert error and "artículo o disposición" in error


# --- la forma de la relación que se guarda ----------------------------------------------------------------------------

class _SesionVacia:
    """Una sesión que no tiene nada y recuerda lo que se le añadió: así se ve la relación tal como se guardaría."""

    def __init__(self):
        self.añadidas: list = []
        self.borrados: list = []

    async def execute(self, consulta, *_a, **_k):
        self.borrados.append(str(consulta))

        class R_:
            rowcount = 0

            def scalars(self_inner):
                return self_inner

            def all(self_inner):
                return []

            def first(self_inner):
                return None

            def scalar_one_or_none(self_inner):
                return None
        return R_()

    def add(self, fila):
        self.añadidas.append(fila)

    async def flush(self):
        return None


def test_la_relacion_que_se_guarda_es_manual_y_lleva_la_fecha():
    """`fuente='manual'` es la garantía: la sincronización de las citas del texto no la toca, así que un enganche
    hecho a mano sobrevive a cada guardado del proyecto."""
    s = _SesionVacia()
    nueva = asyncio.run(R.sustentar(s, 3, _Fuente(1, UID, referencia="Benavides, M. (2024)."), "dcf:PRIMERA", 9))
    assert nueva is True
    [rel] = s.añadidas
    assert (rel.origen, rel.destino, rel.tipo) == ("pl:3", UID, "sustenta")
    assert rel.contexto == "articulo:dcf:PRIMERA"
    assert rel.fuente == "manual" and rel.automatica is False
    assert rel.texto == "Benavides, M. (2024)."
    assert rel.creado_por == 9
    # De cuándo es lo que se enganchó: un escenario de costo no tiene versión y su modelo se recalcula (§9.7.B).
    assert "enganchada_en" in rel.datos and rel.datos["enganchada_en"].count("-") == 2


def test_la_unidad_del_sustento_no_se_confunde_con_la_de_otra_clase():
    s = _SesionVacia()
    asyncio.run(R.sustentar(s, 3, _Fuente(1, UID), "dct:PRIMERA", 9))
    assert s.añadidas[0].contexto == "articulo:dct:PRIMERA"
    assert R.unidad_de_contexto(s.añadidas[0].contexto) != "dcf:PRIMERA"


def test_proyectos_v1_ofrece_el_sustento_al_taller():
    from qillqasqa.servicios import proyectos_contrato as C

    assert {"sustentos", "sustentar"} <= set(C.NOMBRES)
