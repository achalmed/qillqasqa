"""La búsqueda avanzada de la bandeja compara sin tildes ni mayúsculas (2026-11-13)."""

from qillqasqa.api.documentos import _plano


def test_plano_quita_tildes_enie_y_mayusculas():
    assert _plano("Rosa GARCÍA Ñahui") == "rosa garcia nahui"


def test_plano_junta_espacios_y_tolera_vacio():
    assert _plano("  Pedido   de\tinformación ") == "pedido de informacion"
    assert _plano(None) == ""
