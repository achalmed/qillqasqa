"""tests/test_duplicados.py — cuándo dos documentos parecen el mismo hecho dos veces (servicios/duplicados.py,
2026-10-22). Sin base de datos."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import duplicados as dup  # noqa: E402


def doc(i, **cambios):
    base = dict(id=i, tipo="oficio", asunto="Solicito información sobre el presupuesto de la obra de agua de Huanta",
                destinatarios=["Juan Pérez Gómez"], destinatario="Juan Pérez Gómez",
                instituciones=["Ministerio de Economía y Finanzas"], fecha="2026-10-13", numero_completo=f"OF {i}",
                estado="APROBADO")
    return {**base, **cambios}


def test_el_mismo_oficio_dos_veces():
    assert dup.parecido(doc(1), doc(2, fecha="2026-10-14")) >= dup.UMBRAL
    assert dup.en_lista([doc(1), doc(2)])[1][0]["id"] == 2


def test_tildes_y_signos_no_cuentan():
    assert dup.parecido(doc(1), doc(2, asunto="SOLICITO INFORMACION SOBRE EL PRESUPUESTO DE LA OBRA DE AGUA, HUANTA.")) >= dup.UMBRAL


def test_a_otra_entidad_otro_tipo_o_lejos_en_el_tiempo_no():
    otra = doc(2, destinatarios=["María Quispe"], destinatario="María Quispe", instituciones=["Gobierno Regional de Ayacucho"])
    assert dup.parecido(doc(1), otra) == 0
    assert dup.parecido(doc(1), doc(2, tipo="memorando")) == 0
    assert dup.parecido(doc(1), doc(2, fecha="2026-03-01")) == 0


def test_misma_institucion_otra_persona_si():
    assert dup.parecido(doc(1), doc(2, destinatarios=["Ana Ruiz"], destinatario="Ana Ruiz")) >= dup.UMBRAL


def test_numeros_distintos_o_la_reiteracion_no_son_duplicado():
    assert dup.parecido(doc(1, asunto="Solicito información del Oficio 0149"), doc(2, asunto="Solicito información del Oficio 0150")) == 0
    assert dup.parecido(doc(1), doc(2, asunto="Reitero el pedido de información sobre el presupuesto de la obra de agua de Huanta")) == 0


def test_oficio_y_oficio_multiple_son_de_la_misma_familia():
    assert dup.parecido(doc(1), doc(2, tipo="oficio_multiple")) >= dup.UMBRAL
