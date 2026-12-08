"""tests/test_papelera_conserva_el_nombre.py — vaciar la papelera borra todo menos el nombre (2026-12-07).

Lo que CITA a un documento le sobrevive: un evento de la Agenda ligado a uno descartado dibujaba «doc:386», su
identificador interno. Antes `vaciar_viejos` borraba la fila y con ella lo único que podía decir qué era. Sin base.
"""
from types import SimpleNamespace

from qillqasqa.servicios import papelera


def _fila(**kw):
    return SimpleNamespace(**{"documento_id": 386, "etiqueta": "Oficio N°0170-2026-2027-ABC-CD/CRP",
                              "tipo": "oficio", "asunto": "Pedido de información al MEF",
                              "campos": {"destinatario": "MEF"}, "cuerpo": {"parrafos": ["…"]},
                              "datos": {"estado": "enviado", "adjuntos": [1, 2], "serie": "ABC"},
                              "carpeta": "", "restaurado_en": None, **kw})


def test_descartar_deja_el_nombre_y_borra_lo_demás():
    f = _fila()
    papelera.descartar(f)

    assert papelera.solo_el_nombre(f) is True
    assert f.etiqueta == "Oficio N°0170-2026-2027-ABC-CD/CRP"   # lo que alguien tiene que poder leer
    assert f.asunto == "Pedido de información al MEF"
    assert f.campos == {} and f.cuerpo == {} and f.carpeta == ""
    assert f.datos == {"descartada": True}                        # ni estado, ni adjuntos, ni serie


def test_descartarlo_otra_vez_no_lo_toca():
    """`vaciar_viejos` vuelve a verlo cada día, porque su fecha de eliminación no cambia: no debe repetir el trabajo
    ni perder lo que quedó."""
    f = _fila()
    papelera.descartar(f)
    papelera.descartar(f)
    assert f.etiqueta == "Oficio N°0170-2026-2027-ABC-CD/CRP" and f.datos == {"descartada": True}


def test_lo_descartado_no_se_restaura():
    import asyncio

    f = _fila()
    papelera.descartar(f)
    try:
        asyncio.run(papelera.restaurar(None, f, 1, "2026-2027"))
    except ValueError as e:
        assert "ya se descartó" in str(e)
    else:
        raise AssertionError("restauró un documento del que solo queda el nombre")


def test_una_fila_viva_no_es_solo_el_nombre():
    assert papelera.solo_el_nombre(_fila()) is False
    assert papelera.solo_el_nombre(_fila(datos={})) is False


# ── Nombrar lo que ya está vinculado: `descripciones(..., con_papelera=True)` ────────────────────────────────────
# Las pruebas de arriba cubren `descartar` y `solo_el_nombre`, que son puras. El defecto del 2026-12-07 no estaba
# ahí: estaba en la consulta, que pedía solo las filas sin restaurar. Restaurar crea un BORRADOR NUEVO con otro id,
# así que una fila marcada como restaurada tiene un `documento_id` que ya no existe en `documentos` — justo el caso
# en que su nombre es lo único que queda. Eran cuatro (376, 383, 384 y 396) y a `doc:384` lo cita un evento.


class _Scalars:
    """Lo que devuelve `.scalars()`: se recorre y también responde `.all()`."""

    def __init__(self, filas):
        self._filas = list(filas)

    def __iter__(self):
        return iter(self._filas)

    def all(self):
        return list(self._filas)


class SesionFalsa:
    """Lo justo para `descripciones`: la consulta de `documentos` y la de la papelera.

    Honra la única condición que estas pruebas vigilan: si la consulta pide `restaurado_en IS NULL`, las filas
    restauradas NO salen. Así el filtro que las dejaba fuera hace fallar la prueba y no se puede volver a poner.
    """

    def __init__(self, vivos=(), en_papelera=()):
        self.vivos, self.en_papelera = list(vivos), list(en_papelera)
        self.consultas: list[str] = []

    async def execute(self, stmt):
        sql = str(stmt)
        self.consultas.append(sql)
        if "papelera_documentos" in sql:
            filas = self.en_papelera
            if "restaurado_en IS NULL" in sql:
                filas = [f for f in filas if f.restaurado_en is None]
        else:
            filas = self.vivos
        return SimpleNamespace(scalars=lambda: _Scalars(filas))

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


def _describe(monkeypatch, sesion, ids, con_papelera=True):
    import asyncio

    from qillqasqa import db
    from qillqasqa.servicios import documentos_contrato as contrato

    monkeypatch.setattr(db, "SesionQillqasqa", lambda: sesion)
    return asyncio.run(contrato.descripciones(ids, con_papelera=con_papelera))


def test_un_documento_restaurado_cuyo_id_ya_no_existe_sigue_teniendo_nombre(monkeypatch):
    """El caso de producción: `doc:384` se eliminó y se restauró el mismo día, el borrador nuevo tomó otro id y el
    384 no volvió nunca. Lo cita `evento:102`, y su nombre solo vive en la papelera."""
    fila = _fila(documento_id=384, etiqueta="Oficio S/N-2026-2027-ABC-CD/CRP",
                 restaurado_en="2026-10-27T12:00:00+00:00")
    salida = _describe(monkeypatch, SesionFalsa(en_papelera=[fila]), [384])

    assert salida[384]["vigente"] == "Oficio S/N-2026-2027-ABC-CD/CRP"
    assert salida[384]["estado"] == "papelera"


def test_lo_descartado_se_nombra_pero_dice_que_ya_no_se_puede_volver(monkeypatch):
    f = _fila()
    papelera.descartar(f)
    salida = _describe(monkeypatch, SesionFalsa(en_papelera=[f]), [386])

    assert salida[386]["vigente"] == "Oficio N°0170-2026-2027-ABC-CD/CRP"
    assert salida[386]["estado"] == "eliminado"     # de la papelera se vuelve; de esto, no


def test_por_omisión_lo_eliminado_no_sale(monkeypatch):
    """La papelera sirve para que lo eliminado no se cuele en una lista ni en una cuenta: hay que pedirlo."""
    sesion = SesionFalsa(en_papelera=[_fila()])
    assert _describe(monkeypatch, sesion, [386], con_papelera=False) == {}
    assert not any("papelera_documentos" in c for c in sesion.consultas)


def test_lo_vivo_gana_y_la_papelera_no_se_mira(monkeypatch):
    """Si el documento existe, se describe entero y la segunda consulta no se hace."""
    vivo = SimpleNamespace(id=386, tipo="oficio", campos={}, serie="ABC", numero=170, origen="qillqa",
                           estado="enviado", oculto=False, expediente_entidad="", responsable_id=None,
                           periodo="2026-2027", emisor_id=None, numero_impreso=None)
    sesion = SesionFalsa(vivos=[vivo], en_papelera=[_fila()])
    salida = _describe(monkeypatch, sesion, [386])

    assert salida[386]["estado"] == "enviado"
    assert not any("papelera_documentos" in c for c in sesion.consultas)


def test_las_claves_son_las_mismas_que_las_de_describir(monkeypatch):
    """Decían `expediente` y `encargado`, que `describir` no tiene: el primero que leyera algo más que el nombre se
    llevaba un KeyError. Quien lee una descripción no tiene por qué saber si vino de la papelera."""
    from qillqasqa.servicios import documentos_contrato as contrato

    vivo = SimpleNamespace(id=386, tipo="oficio", campos={}, serie="ABC", numero=170, origen="qillqa",
                           estado="enviado", oculto=False, expediente_entidad="", responsable_id=None,
                           periodo="2026-2027", emisor_id=None, numero_impreso=None)
    assert set(contrato._describir_de_papelera(_fila())) == set(contrato.describir(vivo))
