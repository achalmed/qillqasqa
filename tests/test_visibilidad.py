"""tests/test_visibilidad.py — quién ve cada documento (2026-10-29, servicios/visibilidad.py). Pruebas puras."""
import os
from types import SimpleNamespace

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.modelos import Documento  # noqa: E402
from qillqasqa.servicios import visibilidad as vis  # noqa: E402

AUTORA = SimpleNamespace(id=7, rol="asesor")
OTRA = SimpleNamespace(id=8, rol="asesor")
ADMIN = SimpleNamespace(id=1, rol="administrador")


def _doc(**k) -> Documento:
    base = dict(origen="qillqa", numero=None, estado="BORRADOR", oculto=False, privado=False, creado_por=7, responsable_id=None)
    return Documento(**{**base, **k})


def test_por_omision_lo_ven_todos():
    d = _doc()
    assert all(vis.visible_para(d, u) for u in (AUTORA, OTRA, ADMIN))


def test_privado_solo_su_autor_y_su_responsable():
    d = _doc(privado=True)
    assert vis.visible_para(d, AUTORA)
    assert not vis.visible_para(d, OTRA)
    assert not vis.visible_para(d, ADMIN)  # «solo lo ve su autor»: tampoco el administrador en la bandeja
    assert vis.visible_para(_doc(privado=True, responsable_id=8), OTRA)


def test_con_numero_o_fuera_del_borrador_lo_ven_todos():
    assert vis.visible_para(_doc(privado=True, numero=12, estado="APROBADO"), OTRA)
    assert vis.visible_para(_doc(privado=True, estado="EN_REVISION"), OTRA)


def test_oculto_sigue_siendo_del_administrador():
    d = _doc(oculto=True)
    assert vis.visible_para(d, ADMIN) and not vis.visible_para(d, AUTORA)


def test_solo_su_autor_lo_vuelve_privado_y_solo_en_borrador_sin_numero():
    assert vis.puede_privar(_doc(), AUTORA)[0]
    assert not vis.puede_privar(_doc(), OTRA)[0]
    assert not vis.puede_privar(_doc(numero=3, estado="APROBADO"), AUTORA)[0]
    assert not vis.puede_privar(_doc(estado="EN_REVISION"), AUTORA)[0]
    assert not vis.puede_privar(_doc(origen="manual"), AUTORA)[0]


def test_lo_publico_para_otros_modulos():
    assert vis.es_publico(_doc()) and not vis.es_publico(_doc(privado=True)) and not vis.es_publico(_doc(oculto=True))


def test_privado_compartido_con_algunos():
    """2026-12-11: el autor suma personas; para ellas el borrador se ve y nada más cambia."""
    TERCERA = SimpleNamespace(id=9, rol="asesor")
    d = _doc(privado=True, privado_con=[8, 8, 7, "x", True])
    assert vis.compartido_con(d) == [8]  # sin repetir, sin el autor, solo ids
    assert vis.visible_para(d, OTRA) and vis.lo_ve(d, OTRA)
    assert not vis.visible_para(d, TERCERA)
    assert not vis.visible_para(d, ADMIN)
    # Solo el autor elige con quién, y un invitado no puede mostrarlo a todos por serlo.
    assert vis.puede_compartir(d, AUTORA) and not vis.puede_compartir(d, OTRA)
    assert not vis.es_suyo(d, OTRA)
    # Sigue sin ser público para los demás módulos, y con número lo ven todos.
    assert not vis.es_publico(d)
    assert vis.visible_para(_doc(privado=True, privado_con=[8], numero=4, estado="APROBADO"), TERCERA)
    assert vis.compartido_con(_doc()) == []
