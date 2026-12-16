"""Anular la firma devuelve a pendiente los envíos declarados (2026-12-15, el oficio 0298).

Se corrigió un oficio firmado y enviado por WhatsApp: la firma se anuló, pero el envío siguió contando, y al subir el
firmado nuevo el documento habría pasado solo a ENVIADO sin que nadie enviara la versión corregida.

Pruebas puras (sin PostgreSQL). Uso: .venv/bin/python -m pytest -q tests/test_firma_anula_envios.py
"""
import asyncio
import os
from datetime import datetime, timezone
from types import SimpleNamespace as NS

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import adjuntos, bitacora, envio, firma, vigencia  # noqa: E402


class SesionFalsa:
    async def execute(self, _consulta):  # noqa: ANN001
        return NS(scalars=lambda: NS(all=lambda: []))


def _envio(estado):
    ahora = datetime(2026, 12, 14, tzinfo=timezone.utc)
    return NS(id=18, destino_clave="*", destinatario="Presidente", contacto="", via="whatsapp", estado=estado,
              enviado_por=2, enviado_en=ahora, confirmado_por=None, confirmado_en=None, anulado_en=None)


def _anular(monkeypatch, envios, estado="ENVIADO"):
    notas = []
    anuncios = []

    async def declarados(_s, _d):
        return envios

    async def sin_cargos(_s, _d):
        return []

    monkeypatch.setattr(vigencia, "envios_declarados", declarados)
    monkeypatch.setattr(vigencia, "cargos_vigentes", sin_cargos)
    monkeypatch.setattr(vigencia, "retirar_expediente", lambda *_a, **_k: None)
    monkeypatch.setattr(firma, "_dir_adjuntos", lambda _d: None)
    monkeypatch.setattr(bitacora, "registrar", lambda _s, _d, _u, accion, detalle="": notas.append((accion, detalle)))

    async def anunciar(_s, d, _u, anterior, *, extra=None, clave=None, avisar=True):  # noqa: ANN001
        anuncios.append({"estado": d.estado, "anterior": anterior, "extra": extra, "clave": clave})

    monkeypatch.setattr(envio, "anunciar_estado", anunciar)
    doc = NS(id=613, estado=estado, std_registrado=False)
    salida = asyncio.run(firma.anular_firma(SesionFalsa(), doc, NS(id=2), "modificación del documento"))
    _anular.anuncios = anuncios
    return doc, salida, notas


def test_el_envio_de_la_version_anulada_deja_de_contar(monkeypatch):
    for estado in ("enviado", "confirmado"):
        envio = _envio(estado)
        doc, salida, notas = _anular(monkeypatch, [envio])
        assert doc.estado == "APROBADO"
        assert (envio.estado, envio.enviado_en, envio.anulado_en) == ("pendiente", None, None)
        assert salida["envios"] == 1
        assert [a for a, _ in notas] == ["envio_declarado", "firma_invalidada"]
        # Con el firmado nuevo ya no hay destinatario cubierto: no pasa solo a ENVIADO.
        assert adjuntos.cubiertos({"envios": [{"clave": "*", "estado": envio.estado}]}, 1) == 0


def test_sin_envios_anula_como_siempre(monkeypatch):
    doc, salida, notas = _anular(monkeypatch, [])
    assert doc.estado == "APROBADO" and salida["envios"] == 0
    assert "envío" not in notas[-1][1]


def test_la_anulacion_se_anuncia_y_reemplaza_el_aviso_de_firmado(monkeypatch):
    """2026-12-15, el oficio 0309: anulada la firma, el aviso «Firmado — listo para enviar» con el PDF anterior siguió
    en el grupo hasta el firmado nuevo. Ahora el paso FIRMADO → APROBADO se anuncia como cualquier cambio de estado,
    marcado `firma_anulada`, con una clave que no choca con la de un APROBADO anterior de la misma versión."""
    doc, _salida, _notas = _anular(monkeypatch, [], estado="FIRMADO")
    (anuncio,) = _anular.anuncios
    assert anuncio["estado"] == "APROBADO" and anuncio["anterior"] == "FIRMADO"
    assert anuncio["extra"]["firma_anulada"] is True
    assert anuncio["clave"].startswith("doc:613:firma_anulada:FIRMADO:")
    doc2, _s, _n = _anular(monkeypatch, [], estado="FIRMADO")
    assert _anular.anuncios[0]["clave"] != anuncio["clave"]


def test_sin_cambio_de_estado_no_se_anuncia(monkeypatch):
    """Un APROBADO que no tenía firma: el estado no cambia y no hay nada que anunciar."""
    _doc, _salida, _notas = _anular(monkeypatch, [_envio("enviado")], estado="APROBADO")
    assert _anular.anuncios == []
