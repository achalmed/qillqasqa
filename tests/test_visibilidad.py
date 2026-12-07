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
