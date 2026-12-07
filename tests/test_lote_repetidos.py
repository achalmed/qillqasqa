"""tests/test_lote_repetidos.py — pegar dos veces la misma revisión con IA no duplica observaciones.

Edison, 2026-11-28: «he pegado dos veces el mismo resultado y se duplicaron». La primera versión solo
comparaba contra lo PENDIENTE, y una nota nace atendida (`crear`: solo observación e indicación quedan
pendientes), así que las notas se repetían en cada pegado.
Uso: cd . && .venv/bin/python -m pytest -q tests/test_lote_repetidos.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios.comentarios import cuales_faltan  # noqa: E402

OBS = "Revisión con IA: el inciso 4 cita una resolución sin adjunto."
NOTA = 'Revisión con IA: corregido "Oficial mayor" → "Oficial Mayor".'


def test_sin_nada_previo_entran_todas():
    assert cuales_faltan([], [(OBS, "cuerpo", "observacion"), (NOTA, "cuerpo", "nota")]) == [0, 1]


def test_la_misma_observacion_pendiente_no_se_repite():
    existentes = [(OBS, "cuerpo", "observacion", False)]
    assert cuales_faltan(existentes, [(OBS, "cuerpo", "observacion")]) == []


def test_una_observacion_ya_atendida_sí_vuelve():
    # Si la IA la vuelve a señalar, es que no quedó resuelta: tiene que verse otra vez.
    existentes = [(OBS, "cuerpo", "observacion", True)]
    assert cuales_faltan(existentes, [(OBS, "cuerpo", "observacion")]) == [0]


def test_una_nota_ya_registrada_no_vuelve_aunque_este_atendida():
    # Era el agujero: la nota nace atendida, así que no estaba entre las pendientes y se recreaba.
    existentes = [(NOTA, "cuerpo", "nota", True)]
    assert cuales_faltan(existentes, [(NOTA, "cuerpo", "nota")]) == []


def test_el_mismo_texto_en_otra_parte_es_otra_observacion():
    existentes = [(OBS, "cuerpo", "observacion", False)]
    assert cuales_faltan(existentes, [(OBS, "asunto", "observacion")]) == [0]


def test_dentro_del_mismo_lote_tampoco_se_repite():
    entrantes = [(OBS, "cuerpo", "observacion"), (OBS, "cuerpo", "observacion"), (NOTA, "cuerpo", "nota"), (NOTA, "cuerpo", "nota")]
    assert cuales_faltan([], entrantes) == [0, 2]


def test_los_espacios_de_sobra_no_crean_una_copia():
    existentes = [(OBS, "cuerpo", "observacion", False)]
    assert cuales_faltan(existentes, [("  " + OBS + "\n", "cuerpo", "observacion")]) == []


def test_funciona_con_generadores():
    # `existentes` se recorre dos veces; con un generador la segunda pasada vendría vacía y todo se duplicaría.
    existentes = ((t, s, ti, r) for t, s, ti, r in [(NOTA, "cuerpo", "nota", True)])
    assert cuales_faltan(existentes, [(NOTA, "cuerpo", "nota")]) == []


# ── Las copias que ya estaban en la base (scripts/juntar_comentarios_repetidos.py) ──────────────
from qillqasqa.servicios.comentarios import sobran_repetidos  # noqa: E402


def test_sin_copias_no_sobra_nada():
    filas = [(1, 10, OBS, "cuerpo", False), (2, 10, NOTA, "cuerpo", True)]
    assert sobran_repetidos(filas) == set()


def test_de_dos_copias_pendientes_se_queda_la_mas_antigua():
    filas = [(1, 10, OBS, "cuerpo", False), (5, 10, OBS, "cuerpo", False)]
    assert sobran_repetidos(filas) == {5}


def test_se_queda_la_pendiente_aunque_sea_posterior():
    # La atendida es más antigua, pero quitar la pendiente perdería el trabajo que alguien tiene delante.
    filas = [(1, 10, OBS, "cuerpo", True), (5, 10, OBS, "cuerpo", False)]
    assert sobran_repetidos(filas) == {1}


def test_si_todas_estan_atendidas_se_queda_la_mas_antigua():
    filas = [(3, 10, NOTA, "cuerpo", True), (9, 10, NOTA, "cuerpo", True), (12, 10, NOTA, "cuerpo", True)]
    assert sobran_repetidos(filas) == {9, 12}


def test_el_mismo_texto_en_otro_documento_no_es_copia():
    filas = [(1, 10, OBS, "cuerpo", False), (2, 11, OBS, "cuerpo", False)]
    assert sobran_repetidos(filas) == set()


def test_el_mismo_texto_en_otra_parte_no_es_copia():
    filas = [(1, 10, OBS, "cuerpo", False), (2, 10, OBS, "asunto", False)]
    assert sobran_repetidos(filas) == set()


def test_la_clase_de_comilla_no_hace_otra_observacion():
    # La IA puede devolver «así» una vez y “así” la otra: para quien lee es la misma observación.
    angulares = 'Revisión: corregido «cinco años» por «tres años».'
    curvas = 'Revisión: corregido “cinco años” por “tres años”.'
    filas = [(1, 10, angulares, "cuerpo", False), (2, 10, curvas, "cuerpo", False)]
    assert sobran_repetidos(filas) == {2}
    assert cuales_faltan([(angulares, "cuerpo", "observacion", False)], [(curvas, "cuerpo", "observacion")]) == []


def test_un_espacio_de_mas_no_hace_otra_observacion():
    filas = [(1, 10, "Falta  la fecha", "cuerpo", False), (2, 10, "Falta la fecha", "cuerpo", False)]
    assert sobran_repetidos(filas) == {2}
