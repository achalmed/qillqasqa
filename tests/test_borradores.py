"""tests/test_borradores.py — cuándo un borrador se descarta al listar la bandeja (servicios/borradores.py).
El 2026-10-22 la purga se llevaba borradores del Formato Word con texto: el texto vivía en el borrador de la edición
simultánea, o el guardado de la pestaña que se cerraba llegaba después del listado. Sin base de datos.
Uso: .venv/bin/python -m pytest -q tests/test_borradores.py
"""
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios.borradores import GRACIA, es_vacio, sin_contenido  # noqa: E402

AHORA = datetime(2026, 10, 22, 18, 0, tzinfo=timezone.utc)
VIEJO = AHORA - GRACIA - timedelta(minutes=1)
TEXTO = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Hola"}]}]}


def doc(**cambios):
    base = dict(origen="qillqa", numero=None, estado="BORRADOR", version_contenido=0, campos={}, cuerpo={},
                borrador=None, creado_en=VIEJO, actualizado_en=VIEJO, borrador_en=None)
    return SimpleNamespace(**{**base, **cambios})


def test_viejo_y_sin_nada_se_descarta():
    assert es_vacio(doc(), AHORA)


def test_recien_creado_no_se_descarta():
    assert not es_vacio(doc(creado_en=AHORA, actualizado_en=AHORA), AHORA)


def test_texto_solo_en_el_borrador_vivo_no_se_descarta():
    assert not es_vacio(doc(borrador={"campos": {}, "cuerpo": TEXTO}), AHORA)
    assert not es_vacio(doc(borrador={"campos": {"asunto": "Solicito"}, "cuerpo": {}}), AHORA)


def test_guardado_alguna_vez_no_se_descarta():
    assert not es_vacio(doc(version_contenido=1), AHORA)


def test_campos_de_otros_tipos_cuentan():
    assert not es_vacio(doc(campos={"sumilla": "Pedido de información"}), AHORA)
    assert not es_vacio(doc(cuerpo=TEXTO), AHORA)


def test_numerado_o_ajeno_nunca_se_descarta():
    assert not es_vacio(doc(numero=12), AHORA)
    assert not es_vacio(doc(origen="framework"), AHORA)
    assert not es_vacio(doc(estado="EN_REVISION"), AHORA)


def test_recien_creado_sin_nada_no_se_lista_pero_no_se_borra():
    """2026-10-26: el borrador recién abierto no aparece en la bandeja hasta tener contenido."""
    nuevo = doc(creado_en=AHORA, actualizado_en=AHORA, campos={"fecha": "2026-10-26", "con_copia": "Señor:\nX"})
    assert sin_contenido(nuevo) and not es_vacio(nuevo, AHORA)
    assert not sin_contenido(doc(campos={"asunto": "Solicita"}))
    assert not sin_contenido(doc(cuerpo=TEXTO))
