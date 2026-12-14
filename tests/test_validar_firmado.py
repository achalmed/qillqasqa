"""Validación del PDF firmado (servicios/validar_firmado.py, 2026-10-08). Pruebas puras."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from qillqasqa.servicios.validar_firmado import (
    codigo_del_nombre, coincidencia, es_pdf, motivos, nombre_valido, tiene_firma_digital,
)

GENERADO = "OF-0127-2026-2027_Ambiente-reunion.pdf"


def test_es_pdf():
    assert es_pdf(b"%PDF-1.7\n...")
    assert not es_pdf(b"\x89PNG\r\n")


def test_firma_digital():
    firmado = b"%PDF-1.7 << /Type /Sig /Filter /Adobe.PPKLite /ByteRange [0 100 200 300] /Contents <00> >>"
    assert tiene_firma_digital(firmado)
    assert not tiene_firma_digital(b"%PDF-1.7 << /Type /Page >>")


def test_nombre_del_firmador():
    assert codigo_del_nombre(GENERADO) == "OF-0127-2026-2027"
    assert nombre_valido("OF-0127-2026-2027_Ambiente-reunion[R].pdf", GENERADO) == ""
    assert nombre_valido("FIRM-OF-0127-2026-2027_Ambiente.pdf", GENERADO) == ""
    assert "[R]" in nombre_valido("OF-0127-2026-2027_Ambiente-reunion.pdf", GENERADO)
    assert "OF-0127" in nombre_valido("OF-0126-2026-2027_Otro[R].pdf", GENERADO)


def test_coincidencia():
    assert coincidencia(["uno", "dos", "tres"], ["uno", "dos", "tres", "sello"]) == 1.0
    assert coincidencia(["uno", "dos"], ["uno"]) == 0.5
    assert coincidencia([], ["x"]) == 1.0


def test_una_imagen_no_es_firmado():
    assert motivos(b"\x89PNG", "foto[R].png", None)[0].startswith("No es un PDF")


def test_proyecto_sin_exigir_nombre():
    firmado = b"%PDF-1.7 /Type /Sig /ByteRange [0 1 2 3]"
    assert motivos(firmado, "cualquier-nombre.pdf", None, exigir_nombre=False) == []


# --- ¿Se firmó la versión vigente? (2026-12-11, el oficio múltiple 0019) ---------------------------------------
# Se corrigieron los destinatarios de un oficio ya firmado; la secretaria volvió a firmar el PDF de antes, que seguía
# en su carpeta, y el sistema lo aceptó: con un destinatario menos, el 85 % de coincidencia no se entera.

import shutil  # noqa: E402

import pytest  # noqa: E402

from qillqasqa.servicios.validar_firmado import antes_de_firmar, generado_el, version_anterior  # noqa: E402

con_poppler = pytest.mark.skipif(shutil.which("pdftotext") is None, reason="sin poppler")


def _pdf(renglones: list[str], creado: str = "20261211123700") -> bytes:
    """Un PDF de una página con esos renglones, como lo dejaría el compilador (un solo %%EOF)."""
    texto = "BT /F1 11 Tf 72 720 Td 14 TL " + " ".join(f"({r}) Tj T*" for r in renglones) + " ET"
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(texto), texto.encode("latin-1")),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Producer (LuaTeX) /CreationDate (D:%s-05'00') >>" % creado.encode(),
    ]
    salida, posiciones = b"%PDF-1.5\n", []
    for i, cuerpo in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n%s\nendobj\n" % (i, cuerpo)
    xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    salida += b"".join(b"%010d 00000 n \n" % p for p in posiciones)
    salida += b"trailer\n<< /Size %d /Root 1 0 R /Info 6 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, xref)
    return salida


# Lo que el firmador añade al final: el archivo original queda intacto delante.
FIRMA = b"7 0 obj\n<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /ETSI.CAdES.detached /ByteRange [0 1 2 3] >>\nendobj\nstartxref\n0\n%%EOF\n"

ANTES = ["OFICIO MULTIPLE N 0019", "1. Presidente de la Escuela de Arqueologia", "2. Presidente de la Escuela de Historia",
         "3. Presidente de la Escuela de Antropologia", "Invita a reunion de trabajo"]
AHORA = ["OFICIO MULTIPLE N 0019", "1. Presidente de la Escuela de Arqueologia e Historia",
         "2. Presidente de la Escuela de Antropologia Social", "Invita a reunion de trabajo"]


def test_lo_que_se_firmo_es_el_archivo_hasta_el_primer_fin():
    original = _pdf(ANTES)
    assert antes_de_firmar(original + FIRMA) == original
    assert antes_de_firmar(original) is None            # sin nada añadido no hay un «antes»
    assert antes_de_firmar(b"%PDF-1.5 /ByteRange [0 1 2 3]\n%%EOF\nmas cosas") is None   # un firmador que reescribe
    assert antes_de_firmar(b"sin fin de archivo") is None


def test_la_fecha_del_pdf_se_dice_en_palabras():
    assert generado_el(_pdf(ANTES)) == " del 11/12/2026 a las 12:37"
    assert generado_el(b"%PDF sin fecha") == ""


@con_poppler
def test_el_firmado_de_una_version_anterior_no_entra(tmp_path):
    vigente = tmp_path / "OM-0019-2026-2027_Reunion.pdf"
    vigente.write_bytes(_pdf(AHORA, "20261211195600"))
    motivo = version_anterior(_pdf(ANTES) + FIRMA, vigente)
    assert "versión anterior" in motivo and "12:37" in motivo and "19:56" in motivo
    # Y es lo único que se dice: «solo 85 % igual» no le explica nada a quien firmó.
    assert motivos(_pdf(ANTES) + FIRMA, "OM-0019-2026-2027_Reunion[R].pdf", vigente) == [motivo]


@con_poppler
def test_el_firmado_del_pdf_vigente_entra(tmp_path):
    vigente = tmp_path / "OM-0019-2026-2027_Reunion.pdf"
    vigente.write_bytes(_pdf(AHORA, "20261211195600"))
    assert version_anterior(vigente.read_bytes() + FIRMA, vigente) == ""            # el mismo archivo
    assert motivos(vigente.read_bytes() + FIRMA, "OM-0019-2026-2027_Reunion[R].pdf", vigente) == []
    # Guardar sin cambios recompila: otra fecha, el mismo texto. Sigue siendo la versión vigente.
    assert version_anterior(_pdf(AHORA, "20261211180000") + FIRMA, vigente) == ""
    # El mismo texto con los renglones en otro orden (el pie que se lee antes) tampoco es otra versión.
    assert version_anterior(_pdf(list(reversed(AHORA))) + FIRMA, vigente) == ""


@con_poppler
def test_sin_un_antes_que_comparar_no_se_acusa(tmp_path):
    vigente = tmp_path / "x.pdf"
    vigente.write_bytes(_pdf(AHORA))
    assert version_anterior(_pdf(ANTES), vigente) == ""        # no trae tramo añadido
    assert version_anterior(_pdf(ANTES) + FIRMA, None) == ""   # no hay PDF generado
    assert version_anterior(_pdf(ANTES) + FIRMA, tmp_path / "no-esta.pdf") == ""
