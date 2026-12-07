"""Lo que anota el SISTEMA en la bitácora no se pierde (2026-12-07, el recibido REC-2026-00256).

La caducidad diaria de la Mesa de Partes (`punku/caducidad.py::pasar`) corre sin usuario —nadie la pide— y anota en la
bitácora con `usuario_id=None`. La columna `eventos.usuario_id` era NOT NULL, así que el manejador de «bitacora.nueva»
reventaba con `NotNullViolationError`, lo reintentaba ocho veces y se rendía: el recibido pasaba a la papelera sin que
quedara rastro de por qué. Se vio en producción al reiniciar la API (24 trazas en `logs/api.log`).

Todo el resto del camino ya admitía el nulo —`punku.eventos.bitacora` y `bitacora.desde_bus` toman `int | None`,
`puertos.nombres_de` descarta los ids falsos y el historial cae a cadena vacía—, de modo que la columna era la única
pieza que no. Ahora NULL significa «lo hizo el sistema, no una persona».

Pruebas puras (sin PostgreSQL). Uso: .venv/bin/python -m pytest -q tests/test_bitacora_del_sistema.py
"""
import asyncio
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa import db  # noqa: E402
from qillqasqa.modelos import Evento  # noqa: E402
from qillqasqa.servicios import bitacora  # noqa: E402


class SesionFalsa:
    """Lo justo para `desde_bus`: acumula lo añadido y cuenta los commits."""

    def __init__(self) -> None:
        self.agregados: list = []
        self.commits = 0

    def add(self, fila) -> None:
        self.agregados.append(fila)

    async def commit(self) -> None:
        self.commits += 1

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


def test_la_columna_del_usuario_admite_nulo():
    """NULL = lo hizo el sistema. Si alguien la vuelve a poner NOT NULL, la caducidad deja de anotar."""
    assert Evento.__table__.c.usuario_id.nullable is True


def test_la_migracion_quita_el_not_null():
    """La columna ya existe en producción, así que `create_all` no la altera: hace falta el ALTER idempotente."""
    assert "ALTER TABLE eventos ALTER COLUMN usuario_id DROP NOT NULL" in db.MIGRACIONES


def test_una_anotacion_sin_usuario_entra_en_la_bitacora(monkeypatch):
    """El caso de producción: la caducidad anota sin usuario y la fila se guarda igual."""
    sesion = SesionFalsa()
    monkeypatch.setattr(db, "SesionQillqasqa", lambda: sesion)

    evento = type("EventoBus", (), {"datos": {
        "documento_id": None,
        "usuario_id": None,
        "accion": "entradas",
        "detalle": "Recibido REC-2026-00256 caducó (sin respuesta: 30 días) y pasó a la papelera por 30 días",
    }})()
    asyncio.run(bitacora.desde_bus(evento))

    assert sesion.commits == 1
    [fila] = sesion.agregados
    assert fila.usuario_id is None and fila.accion == "entradas"
    assert "REC-2026-00256" in fila.detalle


def test_una_anotacion_con_usuario_sigue_guardando_quien_fue():
    """El nulo es para el sistema; una persona sigue quedando anotada."""
    assert Evento(documento_id=None, usuario_id=7, accion="agendas", detalle="x").usuario_id == 7
