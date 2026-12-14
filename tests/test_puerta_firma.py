"""La puerta de firma (servicios/puerta_firma.py, 2026-12-11): las reglas puras.

Uso: .venv/bin/python -m pytest -q tests/test_puerta_firma.py
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from qillqasqa.servicios import puerta_firma as pf  # noqa: E402

AHORA = datetime(2026, 12, 11, 20, 0, tzinfo=timezone.utc)


def test_el_codigo_se_lee_y_no_trae_letras_que_se_confunden():
    codigo = pf.nuevo_codigo()
    assert len(codigo) == 14 and codigo[4] == "-" and codigo[9] == "-"
    assert not set(codigo.replace("-", "")) & set("0O1IL")
    assert len({pf.nuevo_codigo() for _ in range(200)}) == 200


def test_el_codigo_se_acepta_como_lo_escriba_la_persona():
    codigo = pf.nuevo_codigo()
    crudo = codigo.replace("-", "")
    assert pf.normalizar(codigo.lower()) == crudo
    assert pf.normalizar(f"  {crudo[:4]} {crudo[4:8]} {crudo[8:]} ") == crudo
    assert pf.huella(codigo) == pf.huella(crudo.lower()) and len(pf.huella(codigo)) == 64


def test_lo_que_no_tiene_forma_de_codigo_ni_se_consulta():
    for malo in ("", None, "abc", "K7QF-2M9X-TB4", "K7QF-2M9X-TB4HH", "K7QF-2M9X-TB40", "' or 1=1 --"):
        assert pf.normalizar(malo) == "" and pf.huella(malo) == ""


def test_la_base_guarda_la_huella_no_el_codigo():
    codigo = pf.nuevo_codigo()
    assert codigo.replace("-", "") not in pf.huella(codigo)


def test_dura_lo_pedido_solo_si_es_una_duracion_permitida():
    assert pf.vence_en(AHORA, 15) == AHORA + timedelta(minutes=15)
    assert pf.vence_en(AHORA, 999) == AHORA + timedelta(minutes=pf.DURACION_POR_OMISION)
    assert pf.vence_en(AHORA, None) == AHORA + timedelta(minutes=pf.DURACION_POR_OMISION)


def test_se_cierra_sola_al_vencer_y_a_mano():
    vence = AHORA + timedelta(minutes=30)
    assert pf.situacion(vence, None, AHORA) == "abierta"
    assert pf.segundos_restantes(vence, None, AHORA) == 1800
    assert pf.situacion(vence, None, vence) == "vencida"
    assert pf.situacion(vence, AHORA + timedelta(minutes=5), AHORA + timedelta(minutes=6)) == "cerrada"
    assert pf.segundos_restantes(vence, AHORA, AHORA) == 0
    # Una fecha sin zona (como la devuelve alguna base) se toma como UTC, no revienta.
    assert pf.situacion(vence.replace(tzinfo=None), None, AHORA) == "abierta"


def test_solo_sale_lo_numerado_que_espera_firma_y_tiene_pdf():
    assert pf.sale_por_la_puerta("APROBADO", 19, True)
    assert not pf.sale_por_la_puerta("APROBADO", None, True)      # un borrador con estado raro
    assert not pf.sale_por_la_puerta("BORRADOR", 19, True)
    assert not pf.sale_por_la_puerta("FIRMADO", 19, True)         # ya se firmó
    assert not pf.sale_por_la_puerta("APROBADO", 19, False)


def test_al_terminar_se_dice_que_borrar():
    assert pf.por_borrar(["OM-0019-2026-2027_Reunion.pdf", "", "OM-0019-2026-2027_Reunion.pdf"]) == [
        "OM-0019-2026-2027_Reunion.pdf", "OM-0019-2026-2027_Reunion[R].pdf"]
    assert pf.por_borrar([]) == []


def test_quien_prueba_codigos_se_queda_sin_intentos():
    freno = pf.Freno(por_origen=3, ventana_s=600)
    for i in range(3):
        assert freno.permite("1.1.1.1", 100 + i)
        freno.fallo("1.1.1.1", 100 + i)
    assert not freno.permite("1.1.1.1", 104)
    assert freno.espera_s("1.1.1.1", 104) == 596
    assert freno.permite("1.1.1.1", 701), "pasada la ventana, puede volver a intentar"


def test_nadie_le_cierra_la_puerta_a_otro():
    """Muchos orígenes fallando no dejan fuera a quien sí tiene el código: no hay tope común."""
    freno = pf.Freno(por_origen=3, ventana_s=600)
    for i in range(500):
        freno.fallo(f"10.0.{i // 250}.{i % 250}", 100)
    assert freno.permite("9.9.9.9", 101) and freno.espera_s("9.9.9.9", 101) == 0


def test_la_memoria_del_freno_tiene_techo():
    freno = pf.Freno(por_origen=3, ventana_s=600, techo=50)
    for i in range(400):
        freno.fallo(f"10.0.0.{i}", 100)
    freno.permite("x", 101)
    assert len(freno._fallos) <= 50


def test_la_ip_no_se_disfraza_con_la_cabecera():
    assert pf.ip_real("127.0.0.1", "8.8.8.8, 190.1.2.3") == "190.1.2.3"      # la que puso el proxy, a la derecha
    assert pf.ip_real("127.0.0.1", "190.1.2.3, 127.0.0.1") == "190.1.2.3"
    assert pf.ip_real("190.9.9.9", "1.1.1.1") == "190.9.9.9", "a un par que no es local no se le cree la cabecera"
    assert pf.ip_real("127.0.0.1", "") == "127.0.0.1"


def test_los_movimientos_no_se_repiten_y_la_lista_es_nueva():
    antes = []
    uno = pf.con_movimiento(antes, 624, "descargado", AHORA, "OM-0019.pdf")
    assert uno is not antes and len(uno) == 1 and antes == []
    assert len(pf.con_movimiento(uno, 624, "descargado", AHORA, "OM-0019.pdf")) == 1
    # El documento cambió de asunto: su PDF se llama distinto y en la laptop quedan los dos.
    assert len(pf.con_movimiento(uno, 624, "descargado", AHORA, "OM-0019-corregido.pdf")) == 2
    dos = pf.con_movimiento(uno, 624, "firmado", AHORA)
    assert len(dos) == 2 and pf.paso(dos, 624, "firmado") and not pf.paso(dos, 625, "firmado")
