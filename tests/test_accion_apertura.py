"""tests/test_accion_apertura.py — la acción de apertura del PDF (/OpenAction) por documento.

2026-11-17: la Mesa de Partes del MINEDU rechazó los oficios 224 y 225 con «El archivo que intenta
subir no es válido»; la respuesta del servidor decía «OpenAction contiene una acción PDF que requiere
revisión: /GoTo». La acción va de fábrica; se quita sola si el destinatario es el MINEDU y se puede
poner o quitar a mano (fmt_apertura). Pruebas puras (sin base).
Uso: .venv/bin/python -m pytest -q tests/test_accion_apertura.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.latex import generador as g  # noqa: E402

MINEDU = {"destinatario_institucion_texto": "Ministerio de Educación"}
OTRO = {"destinatario_institucion_texto": "Ministerio de Economía y Finanzas"}


def _oficio(**campos) -> str:
    return g._maestro_oficio({"asunto": "Pedido", **campos}, {"type": "doc", "content": []})


def test_de_fabrica_la_lleva():
    assert "\\sinaccionapertura" not in _oficio(**OTRO)
    assert "\\sinaccionapertura" not in _oficio()


def test_para_el_minedu_se_quita_sola():
    assert "\\sinaccionapertura" in _oficio(**MINEDU)


def test_el_minedu_se_reconoce_en_mayusculas_sin_tildes_siglas_o_cargo():
    assert g.destino_sin_apertura({"destinatario_institucion": "MINISTERIO DE EDUCACION"})
    assert g.destino_sin_apertura({"destinatario_institucion_texto": "MINEDU"})
    assert g.destino_sin_apertura({"destinatario_cargo": "Ministra de Educación"})
    assert not g.destino_sin_apertura({"destinatario_cargo": "Director de la UGEL Huamanga"})
    assert not g.destino_sin_apertura({"asunto": "Ministerio de Educación"})


def test_oficio_multiple_con_el_minedu_entre_sus_filas():
    filas = [{"nombre": "Gobernador Regional"}, {"nombre": "Ministro de Educación"}]
    assert g.destino_sin_apertura({"destinatarios": filas})


def test_a_mano_manda_sobre_lo_automatico():
    assert "\\sinaccionapertura" not in _oficio(**MINEDU, fmt_apertura="si")
    assert "\\sinaccionapertura" in _oficio(**OTRO, fmt_apertura="no")


def test_un_valor_desconocido_vale_como_automatico():
    assert "\\sinaccionapertura" in _oficio(**MINEDU, fmt_apertura="quizas")
    assert "\\sinaccionapertura" not in _oficio(**OTRO, fmt_apertura="quizas")
