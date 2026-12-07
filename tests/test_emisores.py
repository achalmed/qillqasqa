"""tests/test_emisores.py — quién emite (servicios/emisores.py, 2026-10-29): el despacho sin cambios sale igual, otro
emisor hereda de la entidad lo que no llena, numera en su propia serie y su metadata nombra lo que el marco consume."""
import pytest

from qillqasqa.latex.generador import generar_metadata, numero_completo
from qillqasqa.servicios import emisores, nombres
from qillqasqa.tipos import TIPOS


@pytest.fixture(autouse=True)
def cache():
    emisores._PRINCIPAL.clear()
    emisores._EMISORES.clear()
    emisores._PRINCIPAL.update({"id": 1, "codigo": "", "nombre": "", "principal": True, "activo": True, "datos": {}})
    emisores._EMISORES[2] = {"id": 2, "codigo": "JP", "nombre": "Grupo Parlamentario\nJuntos por el Perú",
                             "principal": False, "activo": True, "datos": {}}
    yield
    emisores._PRINCIPAL.clear()
    emisores._EMISORES.clear()


def test_el_despacho_sin_cambios_no_escribe_nada():
    assert emisores.metadata(None, {"autor": "Nombre Apellido", "cargo": "Diputado"}) == []
    cfg = emisores.cfg_documento(TIPOS["oficio"], None)
    assert cfg["serie"] == "OF" and cfg["emisor_id"] is None
    assert generar_metadata({}, 5, "Oficio", TIPOS["oficio"]) == generar_metadata({}, 5, "Oficio", cfg)


def test_otro_emisor_numera_en_su_serie_con_las_siglas_del_despacho():
    cfg = emisores.cfg_documento(TIPOS["oficio_multiple"], 2)
    assert cfg["serie"] == "JPOM"
    assert numero_completo(1, "2026-2027", "SIGLAS", "Oficio Múltiple", cfg) == "Oficio Múltiple N°0001-2026-2027-SIGLAS"


def test_la_caja_del_emisor_va_en_sus_lineas_y_sin_el_cargo():
    lineas = emisores.metadata(2)
    assert "\\setmeta{emisor}{Grupo Parlamentario\\\\Juntos por el Perú}" in lineas
    assert not any("emisorlinea" in l or "cargo" in l for l in lineas)


def test_hereda_del_despacho_lo_que_no_llena():
    emisores._PRINCIPAL["datos"] = {"siglas": "XX-CD", "firmante": "Nombre Apellido", "linea": "Diputado"}
    emisores._EMISORES[2]["datos"] = {"siglas": "GP-JP"}
    datos = emisores.efectivo(2)
    assert datos["siglas"] == "GP-JP" and datos["firmante"] == "Nombre Apellido" and "linea" not in datos
    assert emisores.identidad_numero(2) == {"siglas": "GP-JP"}


def test_pie_propio_borra_los_datos_del_despacho_y_folio_lo_quita():
    emisores._EMISORES[2]["datos"] = {"pie": "propio", "correo": "mesa@institucion.gob.pe"}
    lineas = emisores.metadata(2)
    assert "\\setmeta{correo}{mesa@institucion.gob.pe}" in lineas and "\\setmeta{celular}{}" in lineas
    emisores._EMISORES[2]["datos"] = {"pie": "folio"}
    assert "\\solofoliopie" in emisores.metadata(2)


def test_las_piezas_solo_se_nombran_si_el_archivo_existe(tmp_path, monkeypatch):
    monkeypatch.setattr(emisores, "carpeta_archivos", lambda eid: tmp_path / str(eid))
    emisores._EMISORES[2]["datos"] = {"logo": "logo.png", "sin_escudo": True}
    assert "\\setmeta{logoemisor}{emisor-logo.png}" not in emisores.metadata(2)
    (tmp_path / "2").mkdir()
    (tmp_path / "2" / "logo.png").write_bytes(b"png")
    lineas = emisores.metadata(2)
    assert "\\setmeta{logoemisor}{emisor-logo.png}" in lineas and "\\setmeta{sinescudo}{si}" in lineas
    destino = tmp_path / "doc"
    destino.mkdir()
    emisores.copiar_archivos(2, destino)
    assert (destino / "emisor-logo.png").read_bytes() == b"png"


def test_la_bancada_regional_y_la_mocion_no_admiten_otro_emisor():
    assert emisores.admite_emisor(TIPOS["oficio"]) and emisores.admite_emisor(TIPOS["memorando"])
    assert not emisores.admite_emisor(TIPOS["oficio_bancada"])
    assert not emisores.admite_emisor(TIPOS["mocion"]) and not emisores.admite_emisor(TIPOS["recibido"])


def test_validar():
    with pytest.raises(ValueError):
        emisores.validar("jp", "Algo", {}, principal=False)
    with pytest.raises(ValueError):
        emisores.validar("JP", "  ", {}, principal=False)
    assert emisores.validar("JP", "Algo", {"numero_digitos": "3", "sin_marca": True, "lema": " "}, False) == {
        "numero_digitos": 3, "sin_marca": True}
    assert emisores.cambia_numero({}, {"siglas": "GP-JP"}) and not emisores.cambia_numero({"lema": "a"}, {})


def test_el_nombre_de_archivo_de_otro_emisor_se_lee():
    assert nombres.leer("FIRM-JPOF-0001-2026-2027_Asunto.pdf") == ("FIRM", "JPOF", 1, "2026-2027")
    assert nombres.leer("OF-0061-2026-2027_Asunto.pdf") == ("", "OF", 61, "2026-2027")
