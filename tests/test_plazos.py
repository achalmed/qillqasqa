"""tests/test_plazos.py — los plazos de 15 y 7 días hábiles de lo que el despacho pide (servicios/plazos.py,
2026-10-22): qué documentos los llevan, cómo se cuentan y cómo se redacta la reiteración. Sin base de datos."""
import os
from datetime import date

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import plazos as pz  # noqa: E402

# Feriados de noviembre y diciembre de 2026 en el Perú.
FERIADOS = {"2026-11-01", "2026-12-08", "2026-12-09", "2026-12-25"}


def calcular(**cambios):
    base = dict(tipo="oficio", asunto="Solicito información sobre el presupuesto de la obra", texto="", estado="ENVIADO",
                plazo_legal={}, recepcion="2026-10-22", fecha_documento="2026-10-20", respondido=False, reiteraciones=[],
                hoy=date(2026, 10, 23), no_habiles=FERIADOS)
    return pz.calcular(**{**base, **cambios})


def test_habiles_saltan_fines_de_semana_y_feriados():
    # Del jueves 29 de octubre: 30 (vie), 2 (lun; el 1 es domingo y feriado), 3… quince hábiles → 19 de noviembre.
    assert pz.sumar_habiles(date(2026, 10, 29), 15, FERIADOS) == date(2026, 11, 19)
    # Del viernes 4 de diciembre: lunes 7, (8 y 9 feriados), jueves 10, viernes 11.
    assert pz.sumar_habiles(date(2026, 12, 4), 3, FERIADOS) == date(2026, 12, 11)
    assert pz.habiles_entre(date(2026, 12, 4), date(2026, 12, 11), FERIADOS) == 3
    assert pz.habiles_entre(date(2026, 12, 11), date(2026, 12, 4), FERIADOS) == -3


def test_un_pedido_de_informacion_enviado_lleva_quince_dias_desde_el_cargo():
    p = calcular()
    assert p["dias"] == 15 and p["desde"] == "2026-10-22" and not p["estimado"] and p["desde_origen"] == "cargo"
    assert p["vence"] == pz.sumar_habiles(date(2026, 10, 22), 15, FERIADOS).isoformat()
    assert p["situacion"] == "en_plazo" and p["origen"] == "automatico"


def test_sin_cargo_se_estima_desde_la_fecha_del_documento():
    p = calcular(recepcion=None)
    assert p["estimado"] and p["desde"] == "2026-10-20" and p["desde_origen"] == "documento"
    assert calcular(plazo_legal={"desde": "2026-10-01"})["desde_origen"] == "fijado"


def test_lo_que_no_pide_no_lleva_plazo_salvo_que_se_active():
    assert calcular(asunto="Remito el informe de la semana") is None
    assert calcular(asunto="Remito el informe de la semana", plazo_legal={"activo": True})["origen"] == "manual"
    assert calcular(plazo_legal={"activo": False}) is None
    assert calcular(tipo="memorando") is None


def test_un_borrador_no_cuenta_salvo_con_fecha_de_inicio():
    assert calcular(estado="BORRADOR") is None
    assert calcular(estado="APROBADO", plazo_legal={"activo": True, "desde": "2026-10-01"}) is not None


def test_por_vencer_vencido_y_respondido():
    vence = date.fromisoformat(calcular()["vence"])
    assert calcular(hoy=vence)["situacion"] == "por_vencer"
    assert calcular(hoy=date(2026, 12, 1))["situacion"] == "vencido"
    assert calcular(hoy=date(2026, 12, 1), respondido=True)["situacion"] == "respondido"


def test_la_reiteracion_lleva_siete_dias():
    p = calcular(asunto="Reitero el pedido de información sobre el presupuesto", plazo_legal={"reitera": 12})
    assert p["dias"] == 7 and p["origen"] == "reiteracion" and p["reitera"] == 12


def test_lo_pegado_o_escrito_a_mano_manda():
    assert calcular(plazo_legal={"vence": "2026-11-30"})["vence"] == "2026-11-30"
    assert calcular(plazo_legal={"dias": 10})["dias"] == 10


def test_asunto_y_cuerpo_de_la_reiteracion_sin_rayas():
    assert pz.asunto_reiteracion("Solicito información sobre el presupuesto de la obra.") == \
        "Reitero el pedido de información sobre el presupuesto de la obra"
    assert pz.asunto_reiteracion("Presupuesto de la obra").startswith("Reitero el pedido del documento de la referencia")
    parrafos = pz.cuerpo_reiteracion(tratamiento="Señora:", recibido="2026-10-22", vence="2026-11-13", estimado=False,
                                     expediente="EXP-123")
    assert "saludarla" in parrafos[0] and "22 de octubre de 2026" in parrafos[0] and "13 de noviembre de 2026" in parrafos[0]
    assert "EXP-123" in parrafos[0] and parrafos[-1].startswith("Sin otro particular")
    assert not any(r in p for p in parrafos for r in ("—", "–"))
    assert "saludarlos" in pz.cuerpo_reiteracion(tratamiento="Señores:", recibido="2026-10-22", vence="2026-11-13",
                                                 estimado=True)[0]


def test_ampliacion_de_un_recibido():
    from qillqasqa.servicios import plazos

    assert plazos.asunto_ampliacion("Oficio N.° 0456-2026-UGEL-H/D.") == (
        "Solicito ampliación de plazo para la atención del Oficio N.° 0456-2026-UGEL-H/D")
    assert plazos.asunto_ampliacion("").endswith("del documento de la referencia")
    p = plazos.cuerpo_ampliacion(tratamiento="Señora:", recibido="2026-10-05", vence="2026-10-26", dias=7, nuevo="2026-11-04")
    assert "saludarla" in p[0] and "5 de octubre de 2026" in p[0] and "26 de octubre de 2026" in p[0] and "7 días hábiles" in p[0]
    assert "4 de noviembre de 2026" in p[1]
    assert not any("—" in x or " – " in x for x in p)


def test_lo_que_pide_algo_lleva_quince_dias_sin_el_art_159():
    # 2026-10-26, Edison: «los plazos deberían ser para la mayoría de los documentos».
    for asunto in ("Solicitud de reunión de trabajo sobre la deuda social", "Convoca a reunión técnica de urgencia",
                   "Solicito audiencia de trabajo", "Intervención de la Comisión de Salud",
                   "Interceder en la reconsideración de nueva fecha de reunión", "Traslado de denuncia sobre hostigamiento"):
        p = calcular(asunto=asunto)
        assert p is not None, asunto
        assert p["dias"] == 15 and p["regla"] == "solicitud" and p["norma"] == pz.NORMA_SOLICITUD and p["articulo"] == ""
    assert calcular()["regla"] == "pedido" and calcular()["articulo"] == pz.ARTICULO
    assert calcular(asunto="Convoca a reunión técnica", plazo_legal={"activo": False}) is None


def test_lo_que_no_espera_respuesta_no_lleva_plazo():
    for asunto in ("Respuesta a solicitud de reunión de trabajo", "Respuesta complementaria al Oficio N° 108",
                   "Se eleva el documento generado en respuesta al oficio múltiple", "Justificación de inasistencia",
                   "Informar sobre la realización del foro estudiantil", "Cancelación de vuelo Ayacucho – Lima",
                   "Atención de su pedido sobre el Hospital de Apoyo de Huanta", "Remito el Informe de Semana N.º 03",
                   "Número no utilizado, omitido al numerar a mano",
                   # Las invitaciones y las visitas se responden con el evento: a mano si hace falta.
                   "Invita al “1er Encuentro por la educación ayacuchana”", "INVITACIÓN AL I ENCUENTRO REGIONAL",
                   "Solicitud de visita de trabajo por semana de representación"):
        assert calcular(asunto=asunto) is None, asunto


def test_la_fecha_escrita_en_letras_cuenta():
    # Los incorporados de agosto dicen «04 de agosto del 2026»: sin leerla, el OM 11 enviado no tenía plazo.
    p = calcular(recepcion=None, fecha_documento="11 de agosto del 2026")
    assert p["desde"] == "2026-08-11" and p["estimado"]
    assert pz.fecha_larga("4 de setiembre de 2026") == "4 de septiembre de 2026"


def test_la_reiteracion_de_una_solicitud_no_cita_el_art_159():
    parrafos = pz.cuerpo_reiteracion(tratamiento="Señor:", recibido="2026-10-22", vence="2026-11-13", estimado=False,
                                     pedido=False)
    assert "159" not in " ".join(parrafos) and "representación" in parrafos[0]
    assert "159" in " ".join(pz.cuerpo_reiteracion(tratamiento="Señor:", recibido="2026-10-22", vence="2026-11-13",
                                                   estimado=False))
