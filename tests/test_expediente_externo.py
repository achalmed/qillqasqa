"""N.º de expediente de la entidad, leído del cargo de recepción."""
from qillqasqa.servicios.expediente_externo import detectar


def test_formas_comunes():
    assert detectar("Se registró con Expediente N° 2026-0012345 el día") == "2026-0012345"
    assert detectar("EXP. N.° 12345-2026") == "12345-2026"
    assert detectar("Número de registro: 000123456") == "000123456"
    assert detectar("Hoja de Ruta: HR-2026-00045") == "HR-2026-00045"
    assert detectar("CUT N° 123456-2026") == "123456-2026"


def test_no_confunde_fechas_ni_anios():
    assert detectar("Registro: 08/10/2026") == ""
    assert detectar("Trámite 2026") == ""
    assert detectar("Constancia de recepción sin número") == ""


def test_fecha_de_recepcion_del_cargo():
    # 2026-10-26: el plazo corre desde que la entidad lo RECIBIÓ, no desde que se subió el cargo.
    from qillqasqa.servicios.expediente_externo import detectar_fecha

    assert detectar_fecha("MESA DE PARTES\nRECIBIDO\nFecha: 14/10/2026 Hora 10:32") == "2026-10-14"
    # La que sigue a «recibido» gana a la fecha del oficio que el cargo repite.
    assert detectar_fecha("Ayacucho, 9 de setiembre de 2026. Recibido el 12 de octubre del 2026") == "2026-10-12"
    assert detectar_fecha("Lima, 3 de noviembre de 2026") == "2026-11-03"
    assert detectar_fecha("31/02/2026 no existe; sin otra fecha") == ""
    assert detectar_fecha("") == ""


def test_el_cargo_no_toma_lo_que_ya_dice_el_documento():
    """2026-10-26: un oficio subido como cargo daba «05HHN2-93127», el expediente de su referencia."""
    from qillqasqa.servicios.expediente_externo import detectar, detectar_fecha, lo_agregado

    oficio = (
        "Lima, 04 de agosto del 2026\n"
        "REFERENCIA : Carta 013-2026-AIP (Expediente N° 05HHN2-93127)\n"
        "Tengo el agrado de dirigirme a usted…\n"
    )
    assert detectar(lo_agregado(oficio, oficio), oficio) == ""
    assert detectar_fecha(lo_agregado(oficio, oficio)) == ""
    # El sello sí cuenta: es lo que el cargo agrega.
    cargo = oficio + "MESA DE PARTES  RECIBIDO 06/08/2026  Expediente N° 2026-0045123\n"
    agregado = lo_agregado(cargo, oficio)
    assert detectar(agregado, oficio) == "2026-0045123"
    assert detectar_fecha(agregado) == "2026-08-06"
