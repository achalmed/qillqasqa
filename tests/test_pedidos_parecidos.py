"""tests/test_pedidos_parecidos.py — los pedidos de la semana que se repiten de visita en visita
(servicios/semanas_sr.py::pedido_parecido, 2026-10-22). Sin base de datos."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import semanas_sr as sr  # noqa: E402

AGUA = {"pedido": "Ampliación del sistema de agua potable del centro poblado de Pampa Cangallo", "entidades": ["Ministerio de Vivienda"]}


def test_el_mismo_pedido_en_dos_visitas():
    otro = {"pedido": "Ampliación del sistema de agua potable en el centro poblado Pampa Cangallo", "entidades": ["Ministerio de Vivienda"]}
    assert sr.pedido_parecido(AGUA, otro) >= sr.UMBRAL_PEDIDO
    assert sr.pedidos_parecidos([("P-001", AGUA), ("P-004", otro)]) == {"P-001": ["P-004"], "P-004": ["P-001"]}


def test_a_otra_entidad_o_con_otros_numeros_no():
    assert sr.pedido_parecido(AGUA, {**AGUA, "entidades": ["Gobierno Regional de Ayacucho"]}) == 0
    assert sr.pedido_parecido({"pedido": "Arreglo del colegio 38001 de Huanta"}, {"pedido": "Arreglo del colegio 38005 de Huanta"}) == 0


def test_sin_entidad_basta_el_texto_y_los_ya_unidos_no_se_proponen():
    assert sr.pedido_parecido({"pedido": AGUA["pedido"]}, AGUA) >= sr.UMBRAL_PEDIDO
    unido = {**AGUA, "grupo": "P-001"}
    assert sr.pedidos_parecidos([("P-001", AGUA), ("P-004", unido)]) == {}


def test_pedidos_distintos_no():
    assert sr.pedido_parecido(AGUA, {"pedido": "Contratación de docentes para el instituto tecnológico", "entidades": ["Ministerio de Vivienda"]}) < sr.UMBRAL_PEDIDO
