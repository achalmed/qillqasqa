"""tests/test_minimos.py — lo mínimo para pasar de fase (Edison 2026-10-29, servicios/minimos.py). Pruebas puras."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import minimos  # noqa: E402

_CUERPO = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Me dirijo a usted."}]}]}
_VACIO = {"type": "doc", "content": [{"type": "paragraph"}]}


def test_el_oficio_sin_nada_no_pasa():
    # El caso de la bandeja: «Oficio S/N (sin asunto)», sin destinatario, con la fecha que pone el sistema.
    assert minimos.faltantes("oficio", {"fecha": "2026-10-27", "lugar": "Lima"}, _VACIO) == ["destinatario", "asunto", "cuerpo"]


def test_el_oficio_con_lo_minimo_pasa():
    campos = {"destinatario_nombre": "Juan Pérez", "asunto": "Visita", "fecha": "2026-10-29"}
    assert minimos.faltantes("oficio", campos, _CUERPO) == []


def test_lo_opcional_y_lo_oculto_no_se_exigen():
    # Cargo, institución, referencia, copias, iniciales y el tratamiento (oculto, con valor por omisión).
    claves = [c for c, _ in minimos.requeridos("oficio")]
    assert claves == ["destinatario_nombre", "asunto", "fecha"]


def test_cada_tipo_trae_lo_suyo():
    assert [n for _, n in minimos.requeridos("memorando")] == ["destinatario (Para)", "remitente (De)", "asunto", "fecha"]
    assert "sumilla" in [n for _, n in minimos.requeridos("solicitud")]
    assert "acuerdo" in [n for _, n in minimos.requeridos("mocion")]


def test_la_mocion_no_exige_cuerpo_sino_acuerdo():
    campos = {"tipo_mocion": "Saludo", "asunto": "Saludo", "autores": "X", "fecha": "2026-10-29"}
    assert minimos.faltantes("mocion", campos, _VACIO) == ["acuerdo"]


def test_espacios_no_cuentan():
    assert "asunto" in minimos.faltantes("oficio", {"destinatario_nombre": "J", "asunto": "   ", "fecha": "x"}, _CUERPO)


def test_el_mensaje_es_breve_y_dice_que_falta():
    assert minimos.mensaje("EN_REVISION", ["asunto", "cuerpo"]) == "Para enviar a revisión falta: asunto y cuerpo."
    assert minimos.mensaje("APROBADO", ["destinatario", "asunto", "cuerpo"]) == "Para numerar falta: destinatario, asunto y cuerpo."
    d = minimos.detalle("EN_REVISION", ["asunto"])
    assert d["codigo"] == "faltan_datos" and d["faltan"] == ["asunto"]


def test_el_destinatario_vale_con_cargo_o_institucion_sin_nombre():
    # El caso del SOMUN-SJB (#425): «Secretario General» del sindicato, sin nombre: pasa.
    campos = {"destinatario_cargo": "Secretario General", "asunto": "Visita", "fecha": "2026-10-29"}
    assert minimos.faltantes("oficio", campos, _CUERPO) == []
    assert minimos.faltantes("oficio", {"destinatario_institucion": "SOMUN", "asunto": "V", "fecha": "x"}, _CUERPO) == []
    # Sin nombre, cargo ni institución sigue faltando; y el cuerpo sigue siendo obligatorio.
    assert minimos.faltantes("oficio", {"asunto": "V", "fecha": "x"}, _CUERPO) == ["destinatario"]
    assert minimos.faltantes("oficio", campos, _VACIO) == ["cuerpo"]
