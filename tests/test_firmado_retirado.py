"""Un firmado QUITADO A PROPÓSITO no vuelve solo desde la carpeta sincronizada (2026-12-03, el oficio 0263).

La secretaria elimina el firmado para corregir el documento y volver a firmarlo; el «…[R].pdf» sigue en su carpeta
y, hasta hoy, el siguiente «Sincronizar» lo incorporaba de nuevo (cuatro veces en el 0263), de modo que el casillero
nunca quedaba vacío. Ahora el SHA de lo quitado se recuerda (`modelos.FirmadoRetirado`) y
`POST /api/sync/firmado` responde «retirado». El firmado NUEVO tiene otra huella y entra como siempre.

Pruebas puras (sin PostgreSQL). Uso: .venv/bin/python -m pytest -q tests/test_firmado_retirado.py
"""
import asyncio
import os
from datetime import datetime, timezone
from types import SimpleNamespace as NS

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.api import sync as api_sync  # noqa: E402
from qillqasqa.modelos import FirmadoRetirado  # noqa: E402
from qillqasqa.servicios import vigencia  # noqa: E402


class SesionFalsa:
    """Lo justo para estos caminos: `execute` devuelve lo que se le diga y `add` acumula."""

    def __init__(self, primero=None):
        self._primero = primero
        self.agregados: list = []
        self.borrados = 0

    async def execute(self, consulta):  # noqa: ANN001
        if getattr(consulta, "is_delete", False):
            self.borrados += 1
            return NS(rowcount=1)
        return NS(first=lambda: self._primero,
                  scalars=lambda: NS(first=lambda: self._primero, all=lambda: []))

    def add(self, fila) -> None:  # noqa: ANN001
        self.agregados.append(fila)

    async def commit(self) -> None:
        pass


def doc(id_=549):
    return NS(id=id_, numero=263, pdf_archivo="OF-0263-2026-2027_Asunto.pdf", serie="OF", periodo="2026-2027")


# --- la memoria del retiro ---------------------------------------------------------------------


def test_al_quitarlo_queda_anotado():
    sesion = SesionFalsa()
    adj = NS(sha256="a" * 64, nombre_original="FIRM-OF-0263-2026-2027_Asunto.pdf")
    sha = asyncio.run(vigencia.retirar_firmado(sesion, doc(), adj, NS(id=7)))
    assert sha == "a" * 64
    (anotado,) = sesion.agregados
    assert isinstance(anotado, FirmadoRetirado)
    assert (anotado.documento_id, anotado.sha256, anotado.retirado_por) == (549, "a" * 64, 7)


def test_quitarlo_dos_veces_no_duplica():
    """Un firmado puede ir y venir varias veces: la anotación es una sola por archivo."""
    sesion = SesionFalsa(primero=(1,))
    adj = NS(sha256="b" * 64, nombre_original="x.pdf")
    assert asyncio.run(vigencia.retirar_firmado(sesion, doc(), adj, NS(id=7))) == "b" * 64
    assert sesion.agregados == []


def test_sin_huella_no_se_anota_nada():
    """Un adjunto antiguo sin SHA y sin archivo en disco: no se inventa un retiro."""
    sesion = SesionFalsa()
    adj = NS(sha256=None, nombre_original="x.pdf", nombre_archivo="x.pdf")
    assert asyncio.run(vigencia.retirar_firmado(sesion, NS(id=1, ruta_original=""), adj, NS(id=7))) is None
    assert sesion.agregados == []


def test_subirlo_a_mano_levanta_el_retiro():
    sesion = SesionFalsa()
    assert asyncio.run(vigencia.levantar_retiro(sesion, doc(), "c" * 64)) is True
    assert sesion.borrados == 1


def test_sin_huella_no_hay_retiro_que_levantar():
    sesion = SesionFalsa()
    assert asyncio.run(vigencia.levantar_retiro(sesion, doc(), None)) is False
    assert asyncio.run(vigencia.retiro_de(sesion, doc(), "")) is None
    assert sesion.borrados == 0


# --- el camino de la sincronización ------------------------------------------------------------


class ArchivoFalso:
    filename = "OF-0263-2026-2027_Asunto [R].pdf"

    async def read(self) -> bytes:
        return b"%PDF-1.7 el mismo de siempre"

    async def seek(self, n: int) -> None:
        pass


def incorporar(sesion, usuario=NS(id=7, rol="asistente")):
    return asyncio.run(api_sync.incorporar_firmado(
        archivo=ArchivoFalso(), ruta="documentos/oficios/OF-0263/OF-0263 [R].pdf",
        usuario=usuario, sesion=sesion,
    ))


def test_el_quitado_no_vuelve_a_entrar(monkeypatch):
    sesion = SesionFalsa()
    monkeypatch.setattr(api_sync, "_documento_de", lambda *a, **k: _async(doc()))
    monkeypatch.setattr(vigencia, "retiro_de", lambda *a, **k: _async(
        NS(retirado_en=datetime(2026, 12, 3, 11, 49, tzinfo=timezone.utc), nombre="FIRM-OF-0263.pdf")))
    guardado = []
    monkeypatch.setattr(api_sync.svc_adjuntos, "guardar", lambda *a, **k: guardado.append(a))
    r = incorporar(sesion)
    assert r["estado"] == "retirado" and r["documento"] == 549
    assert guardado == [], "un firmado quitado a propósito no se guarda de nuevo"
    assert any("se quitó de Qillqa" in m for m in r["motivos"])


def test_el_que_ya_estaba_sigue_respondiendo_ya_estaba(monkeypatch):
    """La defensa vieja (mismo archivo ya registrado) no cambia."""
    sesion = SesionFalsa(primero=(11,))
    monkeypatch.setattr(api_sync, "_documento_de", lambda *a, **k: _async(doc()))
    assert incorporar(sesion)["estado"] == "ya_estaba"


def test_un_invitado_no_incorpora():
    assert incorporar(SesionFalsa(), NS(id=9, rol="invitado"))["estado"] == "pendiente"


def _async(valor):
    async def hecho():
        return valor
    return hecho()


# --- cuándo se quitó, en palabras --------------------------------------------------------------


def test_cuando_dice_la_fecha():
    texto = api_sync._cuando(datetime(2026, 12, 3, 16, 49, tzinfo=timezone.utc))
    assert texto.startswith(" el 03/12/2026 a las ")


def test_cuando_sin_fecha_calla():
    assert api_sync._cuando(None) == ""


# --- el firmado de una versión anterior (2026-12-11, el oficio múltiple 0019) ---------------------------------


def test_el_de_una_version_anterior_no_entra_y_se_dice(monkeypatch):
    """Se corrigió el documento y alguien firmó el PDF de antes: no se guarda, responde «anterior» (la carpeta lo
    aparta) y queda en el historial una sola vez."""
    motivo = "Se firmó una versión anterior del documento (el PDF del 11/12/2026 a las 12:37); después cambió."
    monkeypatch.setattr(api_sync, "_documento_de", lambda *a, **k: _async(doc()))
    monkeypatch.setattr(vigencia, "retiro_de", lambda *a, **k: _async(None))
    monkeypatch.setattr(api_sync, "carpeta_de", lambda d: None)
    monkeypatch.setattr(api_sync.validar_firmado, "version_anterior", lambda contenido, generado: motivo)
    guardado = []
    monkeypatch.setattr(api_sync.svc_adjuntos, "guardar", lambda *a, **k: guardado.append(a))

    sesion = SesionFalsa()
    r = incorporar(sesion)
    assert (r["estado"], r["documento"], r["motivos"]) == ("anterior", 549, [motivo])
    assert guardado == [], "el firmado de una versión anterior no se guarda"
    (evento,) = sesion.agregados
    assert evento.accion == "firmado_anterior" and "12:37" in evento.detalle

    # La carpeta no pudo apartarlo y lo manda otra vez: la misma respuesta, sin repetir el historial.
    sesion = SesionFalsa()
    vistas = iter([None, (1,)])   # 1.ª consulta: ¿ya está registrado ese archivo? no · 2.ª: ¿ya se anotó? sí
    async def execute(consulta):  # noqa: ANN001, E306
        valor = next(vistas)
        return NS(first=lambda: valor)
    sesion.execute = execute
    assert incorporar(sesion)["estado"] == "anterior"
    assert sesion.agregados == []
