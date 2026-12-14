"""La cara pública de la puerta de firma (api/puerta_firma.py, 2026-12-11): quién pasa y qué se comprueba antes de leer.

Las funciones se llaman directo, con una sesión y una petición de mentira (el patrón de test_firmado_retirado.py).
De punta a punta, con base y PDF reales, se ensaya en la instancia de prueba.

Uso: .venv/bin/python -m pytest -q tests/test_puerta_firma_api.py
"""
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.api import puerta_firma as api  # noqa: E402
from qillqasqa.servicios import puerta_firma as pf  # noqa: E402

AHORA = datetime.now(timezone.utc)


class Sesion:
    """Devuelve la puerta que se le diga a la consulta por huella, y cuenta las consultas."""

    def __init__(self, puerta=None):
        self.puerta, self.consultas, self.commits = puerta, 0, 0

    async def execute(self, _consulta):
        self.consultas += 1
        return NS(scalars=lambda: NS(first=lambda: self.puerta))

    async def commit(self):
        self.commits += 1


class Peticion:
    def __init__(self, codigo=None, ip="190.1.2.3", **cabeceras):
        self.headers = {k.replace("_", "-"): v for k, v in cabeceras.items()}
        if codigo is not None:
            self.headers[pf.CABECERA] = codigo
        self.client = NS(host=ip)
        self.leido = False

    async def form(self, **_):
        self.leido = True
        return {}


def puerta(vence_en_min=30, cerrada=False, documentos=(150,)):
    return NS(id=1, abierta_por=7, vence_en=AHORA + timedelta(minutes=vence_en_min), cerrada_en=AHORA if cerrada else None,
              documentos=list(documentos), movimientos=[], entradas=0, primera_entrada=None)


@pytest.fixture(autouse=True)
def freno_limpio(monkeypatch):
    monkeypatch.setattr(api, "FRENO", pf.Freno(por_origen=3))


def codigo_de(e: pytest.ExceptionInfo) -> int:
    return e.value.status_code


def test_el_codigo_bueno_abre_y_cualquier_otro_recibe_lo_mismo():
    bueno = pf.nuevo_codigo()
    assert asyncio.run(api._puerta(Peticion(bueno), Sesion(puerta()))).id == 1
    respuestas = set()
    for sesion, codigo in ((Sesion(None), pf.nuevo_codigo()), (Sesion(puerta(vence_en_min=-1)), bueno), (Sesion(puerta(cerrada=True)), bueno)):
        with pytest.raises(HTTPException) as e:
            asyncio.run(api._puerta(Peticion(codigo, ip=f"190.0.0.{len(respuestas) + 1}"), sesion))
        respuestas.add((e.value.status_code, e.value.detail))
    assert respuestas == {(404, api.NO_ABRE)}, "inventado, vencido y cerrado no se distinguen desde fuera"


def test_lo_que_no_tiene_forma_de_codigo_no_llega_a_la_base():
    sesion = Sesion(puerta())
    with pytest.raises(HTTPException) as e:
        asyncio.run(api._puerta(Peticion("' or 1=1 --"), sesion))
    assert codigo_de(e) == 404 and sesion.consultas == 0


def test_tres_equivocaciones_y_ese_origen_espera():
    for _ in range(3):
        with pytest.raises(HTTPException):
            asyncio.run(api._puerta(Peticion(pf.nuevo_codigo()), Sesion(None)))
    with pytest.raises(HTTPException) as e:   # ni el código bueno se mira
        asyncio.run(api._puerta(Peticion(pf.nuevo_codigo()), Sesion(puerta())))
    assert codigo_de(e) == 429 and int(e.value.headers["Retry-After"]) > 0
    assert asyncio.run(api._puerta(Peticion(pf.nuevo_codigo(), ip="190.9.9.9"), Sesion(puerta()))).id == 1, "otro origen no paga"


def test_sin_la_cabecera_no_es_un_intento():
    """Otra página puede hacer que el navegador mande un formulario, pero no una cabecera propia: eso no gasta intentos."""
    for _ in range(10):
        with pytest.raises(HTTPException) as e:
            asyncio.run(api._puerta(Peticion(None), Sesion(puerta())))
        assert codigo_de(e) == 404
    assert asyncio.run(api._puerta(Peticion(pf.nuevo_codigo()), Sesion(puerta()))).id == 1


def test_la_ip_sale_de_lo_que_puso_el_proxy():
    assert api._origen(Peticion("x", ip="127.0.0.1", x_forwarded_for="6.6.6.6, 190.1.2.3")) == "190.1.2.3"


def _recibir(peticion, sesion, monkeypatch):
    monkeypatch.setattr(api.puertos, "cuenta", lambda uid: _async(NS(id=uid, rol="secretaria", activo=True)))
    return asyncio.run(api.recibir_firmado(150, peticion, sesion))


def test_el_firmado_no_se_lee_sin_codigo_ni_si_pesa_de_mas(monkeypatch):
    sin_codigo = Peticion(pf.nuevo_codigo(), content_length="1000")
    with pytest.raises(HTTPException) as e:
        _recibir(sin_codigo, Sesion(None), monkeypatch)
    assert codigo_de(e) == 404 and not sin_codigo.leido

    enorme = Peticion(pf.nuevo_codigo(), ip="190.0.0.2", content_length=str(api.MAX_BYTES * 3))
    with pytest.raises(HTTPException) as e:
        _recibir(enorme, Sesion(puerta()), monkeypatch)
    assert codigo_de(e) == 413 and not enorme.leido

    sin_tamano = Peticion(pf.nuevo_codigo(), ip="190.0.0.3")
    with pytest.raises(HTTPException) as e:
        _recibir(sin_tamano, Sesion(puerta()), monkeypatch)
    assert codigo_de(e) == 411 and not sin_tamano.leido


def test_un_documento_fuera_de_la_puerta_no_existe(monkeypatch):
    p = Peticion(pf.nuevo_codigo(), content_length="1000")
    monkeypatch.setattr(api.puertos, "cuenta", lambda uid: _async(NS(id=uid, rol="secretaria", activo=True)))
    with pytest.raises(HTTPException) as e:
        asyncio.run(api.recibir_firmado(999, p, Sesion(puerta())))
    assert codigo_de(e) == 404 and not p.leido


def test_si_quien_la_abrio_ya_no_tiene_cuenta_la_puerta_no_sirve(monkeypatch):
    for cuenta in (None, NS(id=7, rol="secretaria", activo=False), NS(id=7, rol="invitado", activo=True)):
        monkeypatch.setattr(api.puertos, "cuenta", lambda uid, c=cuenta: _async(c))
        with pytest.raises(HTTPException) as e:
            asyncio.run(api._actor(puerta()))
        assert codigo_de(e) == 404


def test_por_la_puerta_nadie_es_administrador(monkeypatch):
    monkeypatch.setattr(api.puertos, "cuenta", lambda uid: _async(NS(id=7, rol="administrador", activo=True)))
    actor = asyncio.run(api._actor(puerta()))
    assert (actor.id, actor.rol) == (7, "puerta_firma"), "el firmado queda a su nombre, pero no puede forzar uno inválido"


def _async(valor):
    async def hecho():
        return valor
    return hecho()


def test_la_entrada_dice_lo_que_la_puerta_ya_dejo_en_la_laptop():
    # Si la puerta vence o la cierran desde Qillqa, la página ya no puede preguntar qué borrar: lo sabe desde que entró,
    # también lo que bajó antes de una recarga (visto en pantalla el 2026-12-11: decía «no se descargó nada»).
    p = puerta()
    p.movimientos = [
        {"documento": 150, "que": "descargado", "nombre": "OF-0006_Asunto.pdf"},
        {"documento": 150, "que": "descargado", "nombre": "OF-0006_Asunto-nuevo.pdf"},
        {"documento": 150, "que": "firmado", "nombre": "OF-0006_Asunto-nuevo[R].pdf"},
    ]
    vista = api._publica(p, {})
    assert vista["por_borrar"] == ["OF-0006_Asunto.pdf", "OF-0006_Asunto[R].pdf", "OF-0006_Asunto-nuevo.pdf", "OF-0006_Asunto-nuevo[R].pdf"]
    assert api._publica(puerta(), {})["por_borrar"] == []
