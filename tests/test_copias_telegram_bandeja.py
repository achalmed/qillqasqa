"""¿El aviso de cada documento sigue en el grupo de Telegram? (2026-12-07; `puertos.copias_telegram`).

El 2026-12-07 la casilla «Delete all from …» de Telegram Desktop borró todos los mensajes del bot y nadie supo de qué
documentos se había ido el aviso. La bandeja lo pide al anfitrión UNA sola vez por página; aquí se comprueba eso y,
sobre todo, que «no se sabe» (`None`) nunca se confunda con «ninguno salió» (`{}`): de eso depende que la fila no
pinte un hueco raro cuando el chat está apagado.
"""
import asyncio

from qillqasqa import puertos


def correr(co):
    return asyncio.run(co)


class _Redaccion:
    """«redaccion.v1» de mentira: anota cada lectura para contarlas."""

    def __init__(self, filas):
        self.filas, self.pedidos = filas, []

    async def copias_telegram(self, entidades):
        self.pedidos.append(list(entidades))
        return self.filas


class _Vieja:
    """El anfitrión está, pero su versión todavía no ofrece la operación."""


class _Rota:
    async def copias_telegram(self, entidades):
        raise RuntimeError("el chat no responde")


def _poner(monkeypatch, redaccion):
    monkeypatch.setattr(puertos, "opcional", lambda nombre: redaccion if nombre == "redaccion.v1" else None)


def copia(**cambios):
    fila = {"entidad": "doc:95", "mensaje_id": 4001, "canal_id": 9, "tema": "Documentos · En revisión",
            "copia_id": 880, "enviado_en": "2026-12-05T10:00:00-05:00", "quitado_en": None}
    fila.update(cambios)
    return fila


def test_sin_anfitrion_no_se_sabe_y_la_fila_no_pinta_nada(monkeypatch):
    _poner(monkeypatch, None)
    assert correr(puertos.copias_telegram(["doc:95"])) is None


def test_un_anfitrion_sin_esa_operacion_tampoco_sabe(monkeypatch):
    _poner(monkeypatch, _Vieja())
    assert correr(puertos.copias_telegram(["doc:95"])) is None


def test_si_el_chat_falla_la_bandeja_se_abre_igual(monkeypatch):
    _poner(monkeypatch, _Rota())
    assert correr(puertos.copias_telegram(["doc:95"])) is None


def test_una_sola_lectura_para_toda_la_pagina(monkeypatch):
    redaccion = _Redaccion([copia(), copia(entidad="doc:97", mensaje_id=4002, copia_id=881)])
    _poner(monkeypatch, redaccion)
    salida = correr(puertos.copias_telegram([f"doc:{i}" for i in (95, 96, 97)]))
    assert redaccion.pedidos == [["doc:95", "doc:96", "doc:97"]]   # nunca una por fila
    assert [len(salida[c]) for c in ("doc:95", "doc:96", "doc:97")] == [1, 0, 1]
    # El que no tiene copias viaja con su lista VACÍA: la fila dirá «sin copia», que no es «no se sabe».
    assert salida["doc:96"] == []


def test_lo_que_no_se_pidio_no_entra(monkeypatch):
    _poner(monkeypatch, _Redaccion([copia(), copia(entidad="entrada:12"), copia(entidad="")]))
    salida = correr(puertos.copias_telegram(["doc:95"]))
    assert list(salida) == ["doc:95"]
    assert len(salida["doc:95"]) == 1


def test_una_pagina_vacia_no_molesta_al_chat(monkeypatch):
    redaccion = _Redaccion([])
    _poner(monkeypatch, redaccion)
    assert correr(puertos.copias_telegram([])) == {}
    assert correr(puertos.copias_telegram(None)) == {}
    assert redaccion.pedidos == []


def test_la_copia_quitada_llega_con_su_fecha(monkeypatch):
    _poner(monkeypatch, _Redaccion([copia(quitado_en="2026-12-07T09:30:00-05:00")]))
    salida = correr(puertos.copias_telegram(["doc:95"]))
    assert salida["doc:95"][0]["quitado_en"] == "2026-12-07T09:30:00-05:00"
    assert salida["doc:95"][0]["tema"] == "Documentos · En revisión"
