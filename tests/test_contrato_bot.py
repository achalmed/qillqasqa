"""tests/test_contrato_bot.py — lo que «documentos.v1», «proyectos.v1» y «semanas.v1» ofrecen al bot del chat
(2026-11-10): los filtros de los listados, los rechazos con su mensaje y lo que NO se ofrece. Pruebas puras: sin base."""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

import qillqasqa.db as db  # noqa: E402
from qillqasqa import puertos  # noqa: E402
from qillqasqa.api import seguimiento as api_seguimiento  # noqa: E402
from qillqasqa.config import config  # noqa: E402
from qillqasqa.modelos import Documento  # noqa: E402
from qillqasqa.servicios import documentos_contrato as dc  # noqa: E402
from qillqasqa.servicios import proyectos_contrato as pc  # noqa: E402
from qillqasqa.servicios import semanas_contrato as sc  # noqa: E402
from qillqasqa.servicios import semanas_sr  # noqa: E402
from qillqasqa.servicios.consolidados import ESTADO_PEDIDO  # noqa: E402

MARCO = Path(__file__).resolve().parents[1] / "marco_documental"


def _fila(**k) -> dict:
    base = dict(id=1, numero="OF-0001-2026", corta="OF-0001", tipo="oficio", estado="BORRADOR", fecha="2026-03-10",
                creado_en="2026-03-09T10:00:00", asunto="Solicito información", sumilla="", referencia="",
                destinatario="Persona de Prueba", destinatario_cargo="Directora", institucion="Municipalidad de Ejemplo",
                responsable_id=None, creado_por=7, situacion=None, con_respuesta=False)
    return {**base, **k}


FILAS = [
    _fila(id=1),
    _fila(id=2, estado="ENVIADO", situacion="vencido", institucion="Dirección Regional de Educación", fecha="2026-04-02",
          asunto="Pedido de mantenimiento de aulas", responsable_id=8),
    _fila(id=3, estado="ENVIADO", situacion="respondido", con_respuesta=True, fecha="2026-04-20", creado_por=8),
    _fila(id=4, estado="OBSERVADO_ENVIADO", situacion="en_plazo", fecha="2026-05-05", tipo="carta"),
    _fila(id=5, estado="EN_REVISION", fecha="", creado_en="2026-05-20T09:00:00", tipo="acta", asunto="Acta de la reunión de coordinación"),
    _fila(id=6, estado="ARCHIVADO", fecha="", creado_en=None),
]


def _ids(filtros) -> list[int]:
    return [f["id"] for f in dc.filtrar_filas(FILAS, filtros)]


# --- documentos: los filtros del listado ------------------------------------------------------------------------


def test_sin_filtros_o_con_filtros_vacios_pasan_todas():
    assert _ids(None) == _ids({}) == _ids({"estado": "", "entidad": None, "estados": []}) == [1, 2, 3, 4, 5, 6]


def test_por_estado_uno_o_varios_sin_importar_mayusculas():
    assert _ids({"estado": "enviado"}) == [2, 3]
    assert _ids({"estados": ["BORRADOR", "en_revision"]}) == [1, 5]


def test_enviados_incluye_el_observado_despues_de_enviar_y_no_el_archivado():
    assert _ids({"enviados": True}) == [2, 3, 4]
    assert _ids({"enviados": False}) == [1, 5, 6]


def test_en_seguimiento_es_el_que_lleva_plazo_y_aun_no_tiene_respuesta():
    assert _ids({"en_seguimiento": True}) == [2, 4]
    assert _ids({"vencido": True}) == [2]
    assert _ids({"con_respuesta": True}) == [3]
    assert _ids({"enviados": True, "con_respuesta": False}) == [2, 4]


def test_por_entidad_sin_tildes_y_con_todas_las_palabras():
    assert _ids({"entidad": "educacion regional"}) == [2]
    assert _ids({"entidad": "MUNICIPALIDAD"}) == [1, 3, 4, 5, 6]
    assert _ids({"entidad": "educacion salud"}) == []


def test_por_encargado_por_autor_y_por_cualquiera_de_los_dos():
    assert _ids({"responsable_id": 8}) == [2]
    assert _ids({"autor_id": "8"}) == [3]
    assert _ids({"de": 8}) == [2, 3]
    with pytest.raises(ValueError, match="número de una cuenta"):
        dc.filtrar_filas(FILAS, {"de": "alguien"})


def test_por_fechas_usa_la_fecha_escrita_y_si_falta_el_dia_de_creacion():
    assert _ids({"desde": "2026-04-01", "hasta": "2026-04-30"}) == [2, 3]
    assert _ids({"desde": "2026-05-01"}) == [4, 5]          # el 5 no tiene fecha: cuenta el día en que se creó
    assert 6 not in _ids({"hasta": "2030-01-01"})            # sin fecha alguna, no entra en un rango


def test_por_texto_y_por_tipo():
    assert _ids({"texto": "aulas mantenimiento"}) == [2]
    assert _ids({"texto": "of 0001"}) == [1, 2, 3, 4, 5, 6]
    assert _ids({"tipo": "acta"}) == [5] and _ids({"tipo": ["carta", "acta"]}) == [4, 5]


def test_un_filtro_desconocido_o_una_fecha_mal_escrita_se_rechazan():
    with pytest.raises(ValueError, match="No conozco el filtro «color»"):
        dc.filtrar_filas(FILAS, {"color": "rojo"})
    with pytest.raises(ValueError, match="AAAA-MM-DD"):
        dc.filtrar_filas(FILAS, {"desde": "ayer"})


def test_listar_rechaza_el_filtro_antes_de_leer_la_base():
    with pytest.raises(ValueError, match="No conozco el filtro"):
        asyncio.run(dc.listar({"cualquiera": 1}))


# --- documentos: los rechazos y lo que no se ofrece -------------------------------------------------------------


def test_el_rechazo_de_la_api_llega_con_su_mensaje_y_su_clase():
    sin_permiso = dc._como_error(SimpleNamespace(status_code=403, detail="La cuenta de invitado solo puede consultar."))
    assert isinstance(sin_permiso, PermissionError) and str(sin_permiso) == "La cuenta de invitado solo puede consultar."
    faltan = dc._como_error(SimpleNamespace(status_code=422, detail={"codigo": "faltan_datos", "mensaje": "Falta el asunto.", "faltan": ["asunto"]}))
    assert isinstance(faltan, ValueError) and str(faltan) == "Falta el asunto."
    assert str(dc._como_error(SimpleNamespace(status_code=409, detail=""))) == "La operación no procede."


def test_observar_lleva_a_observado_o_a_observado_posterior_y_solo_desde_ahi():
    assert dc.destino_de_observar("EN_REVISION") == "OBSERVADO"
    assert dc.destino_de_observar("ENVIADO") == "OBSERVADO_ENVIADO"
    for estado in ("BORRADOR", "OBSERVADO", "APROBADO", "FIRMADO", "ARCHIVADO"):
        with pytest.raises(ValueError, match="no se puede observar"):
            dc.destino_de_observar(estado)


def test_el_texto_pedido_se_recorta_y_se_mide():
    assert dc._texto_pedido("  Llamé a la oficina.  ", "qué pasó") == "Llamé a la oficina."
    with pytest.raises(ValueError, match="Escriba qué pasó"):
        dc._texto_pedido("   ", "qué pasó")
    with pytest.raises(ValueError, match="al menos 5"):
        dc._texto_pedido("no", "qué hay que corregir", 5)
    with pytest.raises(ValueError, match="muy largo"):
        dc._texto_pedido("a" * (dc.LARGO_MAXIMO + 1), "qué pasó")


def _con_cuenta(monkeypatch, cuenta):
    async def falsa(_uid):
        return cuenta

    monkeypatch.setattr(puertos, "cuenta", falsa)


def test_sin_cuenta_activa_no_se_consulta_ni_se_escribe(monkeypatch):
    for cuenta in (None, SimpleNamespace(id=9, rol="asesor", activo=False)):
        _con_cuenta(monkeypatch, cuenta)
        with pytest.raises(PermissionError, match="No reconozco su cuenta"):
            asyncio.run(dc._quien(9))


def test_el_invitado_consulta_pero_no_escribe(monkeypatch):
    invitado = SimpleNamespace(id=9, rol="invitado", activo=True)
    _con_cuenta(monkeypatch, invitado)
    assert asyncio.run(dc._quien(9)) is invitado
    with pytest.raises(PermissionError, match="solo puede consultar"):
        asyncio.run(dc._quien(9, escribe=True))


def test_las_escrituras_validan_el_texto_antes_de_tocar_nada():
    with pytest.raises(ValueError, match="no puede quedar vacía"):
        asyncio.run(dc.registrar_actuacion(1, " ", 7))
    with pytest.raises(ValueError, match="AAAA-MM-DD"):
        asyncio.run(dc.registrar_actuacion(1, "Se llamó a la oficina.", 7, fecha="mañana"))
    with pytest.raises(ValueError, match="qué hay que corregir"):
        asyncio.run(dc.observar(1, "mal", 7))
    with pytest.raises(ValueError, match="indicación es muy larga"):
        asyncio.run(dc.reasignar(1, 8, 7, nota="a" * (dc.LARGO_MAXIMO + 1)))


def test_la_superficie_ofrece_lo_del_bot_y_nada_que_numere_firme_o_elimine():
    ofrece = dir(dc.DOCUMENTOS_V1)
    for nombre in ("listar", "ficha_completa", "registrar_actuacion", "observar", "mandar_a_revision", "reasignar"):
        assert nombre in dc.NOMBRES and nombre in ofrece
    for vedado in ("generar", "numerar", "aprobar", "firmar", "enviar", "marcar_enviado", "eliminar", "archivar"):
        assert vedado not in dc.NOMBRES


# --- documentos: una escritura confirmada nunca termina en excepción (revisión del 2026-11-10) -----------------


class _Sesion:
    """Sesión doble: da el documento por su id y no toca ninguna base."""

    def __init__(self, doc):
        self.doc = doc

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def get(self, _modelo, i, **_):
        return self.doc if i == self.doc.id else None

    async def refresh(self, _x):
        pass


def _borrador(**k) -> Documento:
    base = dict(id=7, tipo="oficio", estado="BORRADOR", privado=True, numero=None, creado_por=1, responsable_id=2,
                campos={}, oculto=False, origen="qillqa")
    return Documento(**{**base, **k})


def _con_dobles(monkeypatch, doc, escrito: list):
    cuentas = {n: SimpleNamespace(id=n, rol="asesor", activo=True, nombre_completo=f"Cuenta {n}") for n in (1, 2, 3)}

    async def cuenta(uid):
        return cuentas.get(uid)

    async def nombres_de(_ids=None):
        return {}

    async def cambiar_responsable(doc_id, datos, _usuario, _sesion):
        doc.responsable_id = datos.responsable_id      # lo que el endpoint deja confirmado (commit)
        escrito.append((doc_id, datos.responsable_id))
        return {"ok": True, "responsable_id": datos.responsable_id, "responsable": f"Cuenta {datos.responsable_id}"}

    monkeypatch.setattr(puertos, "cuenta", cuenta)
    monkeypatch.setattr(puertos, "nombres_de", nombres_de)
    monkeypatch.setattr(api_seguimiento, "cambiar_responsable", cambiar_responsable)
    monkeypatch.setattr(db, "SesionQillqasqa", lambda: _Sesion(doc))


def test_el_encargado_que_pasa_a_otro_un_borrador_privado_ajeno_recibe_hecho_y_nada_del_documento(monkeypatch):
    doc, escrito = _borrador(), []
    _con_dobles(monkeypatch, doc, escrito)

    async def no_debe_leerse(*_):
        raise AssertionError("la ficha de un documento que ya no ve no se lee")

    monkeypatch.setattr(dc, "_ficha_completa", no_debe_leerse)
    r = asyncio.run(dc.reasignar(7, 3, 2, "Revise el anexo."))
    assert escrito == [(7, 3)]
    assert r == {"id": 7, "enlace": "/documentos/7", "visible": False,
                 "hecho": {"accion": "reasignado", "responsable_id": 3, "responsable": "Cuenta 3"}}


def test_quien_sigue_viendo_el_documento_recibe_la_ficha_completa(monkeypatch):
    doc, escrito = _borrador(), []
    _con_dobles(monkeypatch, doc, escrito)

    async def ficha(_sesion, d, _usuario):
        return {"id": d.id, "estado": d.estado, "historial": []}

    monkeypatch.setattr(dc, "_ficha_completa", ficha)
    r = asyncio.run(dc.reasignar(7, 3, 1))           # la autora sigue viéndolo
    assert r["visible"] is True and r["historial"] == [] and r["hecho"]["responsable_id"] == 3


def test_si_la_ficha_no_se_puede_leer_la_escritura_igual_sale_hecha(monkeypatch):
    doc, escrito = _borrador(privado=False), []
    _con_dobles(monkeypatch, doc, escrito)

    async def falla(*_):
        raise RuntimeError("la base se cayó al leer")

    monkeypatch.setattr(dc, "_ficha_completa", falla)
    r = asyncio.run(dc.reasignar(7, 3, 2))
    assert escrito == [(7, 3)] and r["visible"] is True and r["hecho"]["accion"] == "reasignado"
    assert "Quedó hecho" in r["aviso"] and set(r) == {"id", "enlace", "visible", "hecho", "aviso"}


def test_un_id_de_cuenta_que_no_es_numero_se_rechaza_en_espanol(monkeypatch):
    _con_dobles(monkeypatch, _borrador(privado=False), [])
    with pytest.raises(ValueError, match="No reconozco a esa persona"):
        asyncio.run(dc.reasignar(7, "Persona", 1))
    with pytest.raises(ValueError, match="No reconozco a esa persona"):
        asyncio.run(dc.mandar_a_revision(7, 1, revisor_id="Persona"))
    with pytest.raises(PermissionError, match="No reconozco su cuenta"):
        asyncio.run(dc.ficha_completa(7, "yo"))
    with pytest.raises(ValueError, match="límite del listado es un número"):
        asyncio.run(dc.listar({}, None, "muchos"))


# --- proyectos de ley -------------------------------------------------------------------------------------------

PROYECTOS = [
    {"id": 1, "codigo": "PL-2026-001", "titulo": "Ley de fomento de la lectura", "materia": "Educación", "objetivo": None,
     "problema": None, "comisiones": ["Educación, Juventud y Deporte"]},
    {"id": 2, "codigo": "PL-2026-002", "titulo": "Ley que mejora el riego", "materia": "Agricultura",
     "objetivo": "Ampliar el riego tecnificado en la pequeña agricultura", "problema": None, "comisiones": None},
    {"id": 3, "codigo": "PL-2026-003", "titulo": "Ley de bibliotecas escolares", "materia": None, "objetivo": None,
     "problema": "Faltan bibliotecas en la educación rural", "comisiones": None},
]


def test_pendiente_es_el_proyecto_que_sigue_en_el_despacho():
    assert all(pc.es_pendiente(e) for e in ("idea", "en_elaboracion", "en_revision", "listo_para_presentar"))
    assert not any(pc.es_pendiente(e) for e in ("presentado", "en_comision", "ley_publicada", "archivado", "retirado"))


def test_por_tema_busca_sin_tildes_en_materia_titulo_objetivo_problema_y_comisiones():
    assert [f["id"] for f in pc.filtrar_por_tema(PROYECTOS, "educacion")] == [1, 3]
    assert [f["id"] for f in pc.filtrar_por_tema(PROYECTOS, "RIEGO tecnificado")] == [2]
    assert [f["id"] for f in pc.filtrar_por_tema(PROYECTOS, "deporte")] == [1]
    assert pc.filtrar_por_tema(PROYECTOS, "minería") == [] and pc.filtrar_por_tema(PROYECTOS, "  ") == []
    with pytest.raises(ValueError, match="Diga el tema"):
        asyncio.run(pc.por_tema(" "))


def test_la_cuenta_de_partes_por_estado():
    cuenta = pc.cuenta_de_partes([("aprobada", True), ("observada", True), ("observada", False), ("borrador", True)])
    assert cuenta == {"n_partes": 4, "n_partes_aprobadas": 1, "n_partes_observadas": 2, "n_partes_en_revision": 0, "n_partes_borrador": 1}
    assert pc.cuenta_de_partes([])["n_partes"] == 0


def _parte(**k):
    base = dict(clave="fundamentos", titulo="Fundamentos", grupo="exposicion", orden=3, obligatoria=True, estado="observada",
                responsable_id=7, version=4, editando_por=None, editando_desde=None)
    return SimpleNamespace(**{**base, **k})


def test_la_parte_dice_su_estado_su_encargado_y_quien_la_escribe_solo_si_el_candado_vive():
    ahora = datetime(2026, 5, 4, 10, 0, tzinfo=timezone.utc)
    nombres = {7: "Persona Siete", 8: "Persona Ocho"}
    fila = pc.fila_de_parte(_parte(), nombres, ahora)
    assert (fila["estado"], fila["estado_etiqueta"], fila["responsable"], fila["version"]) == ("observada", "observada", "Persona Siete", 4)
    assert fila["editando_por"] is None and fila["editando"] == ""
    viva = pc.fila_de_parte(_parte(editando_por=8, editando_desde=ahora - timedelta(seconds=30)), nombres, ahora)
    assert (viva["editando_por"], viva["editando"]) == (8, "Persona Ocho")
    vencida = pc.fila_de_parte(_parte(editando_por=8, editando_desde=ahora - timedelta(minutes=10)), nombres, ahora)
    assert vencida["editando_por"] is None
    assert pc.fila_de_parte(_parte(estado="en_revision", responsable_id=None))["estado_etiqueta"] == "en revisión"


def test_observar_una_parte_pide_texto_y_cuenta_que_escriba(monkeypatch):
    with pytest.raises(ValueError, match="qué hay que corregir"):
        asyncio.run(pc.observar_parte("PL-2026-001", "fundamentos", "no", 7))
    _con_cuenta(monkeypatch, SimpleNamespace(id=9, rol="invitado", activo=True))
    with pytest.raises(PermissionError, match="solo puede consultar"):
        asyncio.run(pc.observar_parte("PL-2026-001", "fundamentos", "Falta citar la fuente del dato.", 9))
    _con_cuenta(monkeypatch, None)
    with pytest.raises(PermissionError, match="No reconozco su cuenta"):
        asyncio.run(pc.observar_parte("PL-2026-001", "fundamentos", "Falta citar la fuente del dato.", 9))


def test_proyectos_ofrece_lo_del_bot_y_no_aprobar():
    for nombre in ("partes", "resumenes", "pendientes", "observados", "por_tema", "observar_parte"):
        assert nombre in pc.NOMBRES and nombre in dir(pc.PROYECTOS_V1)
    assert not any("aprobar" in n or "presentar" in n or "eliminar" in n for n in pc.NOMBRES)


# --- Semana de representación -----------------------------------------------------------------------------------

PEDIDOS = [
    {"id": 1, "semana": "SR-01", "semana_id": 10, "codigo": "P-001", "estado": "registrado", "distrito": "Villa Ejemplo", "con_oficio": False},
    {"id": 2, "semana": "SR-01", "semana_id": 10, "codigo": "P-002", "estado": "derivado", "distrito": "San Ejemplo", "con_oficio": True},
    {"id": 3, "semana": "SR-02", "semana_id": 11, "codigo": "P-001", "estado": "registrado", "distrito": None, "con_oficio": False},
]
ACTIVIDADES = [
    {"id": 1, "semana": "SR-01", "semana_id": 10, "codigo": "A-001", "distrito": "Villa Ejemplo"},
    {"id": 2, "semana": "SR-01", "semana_id": 10, "codigo": "A-002", "distrito": "Árbol Alto"},
    {"id": 3, "semana": "SR-02", "semana_id": 11, "codigo": "A-001", "distrito": "villa ejemplo "},
    {"id": 4, "semana": "SR-02", "semana_id": 11, "codigo": "A-002", "distrito": None},
]


def test_pedidos_por_semana_estado_distrito_y_oficio(monkeypatch):
    monkeypatch.setattr(config, "mdd_ruta", str(MARCO))   # los estados salen del generador del informe
    ids = lambda **k: [f["id"] for f in sc.filtrar_pedidos(PEDIDOS, **k)]  # noqa: E731
    assert ids() == [1, 2, 3]
    assert ids(semana="sr-01") == ids(semana=10) == ids(semana="10") == [1, 2]
    assert ids(estado="Registrado") == [1, 3] and ids(estado="registrado", semana="SR-02") == [3]
    assert ids(distrito="san ejemplo") == [2] and ids(con_oficio=False) == [1, 3] and ids(con_oficio=True) == [2]
    with pytest.raises(ValueError, match="No conozco el estado de pedido «pendiente»"):
        sc.filtrar_pedidos(PEDIDOS, estado="pendiente")
    with pytest.raises(ValueError, match="No conozco el estado de pedido"):
        asyncio.run(sc.pedidos_de(estado="pendiente"))


def test_actividades_agrupadas_por_distrito_en_orden_y_las_sin_distrito_al_final():
    grupos = sc.agrupar_por_distrito(ACTIVIDADES)
    assert list(grupos) == ["Árbol Alto", "Villa Ejemplo", "villa ejemplo", "(sin distrito)"]
    assert [f["id"] for f in grupos["(sin distrito)"]] == [4]
    de_villa = sc.agrupar_por_distrito(ACTIVIDADES, "VILLA")
    assert sorted(f["id"] for filas in de_villa.values() for f in filas) == [1, 3]
    assert list(sc.agrupar_por_distrito(ACTIVIDADES, "arbol", semana="SR-01")) == ["Árbol Alto"]
    assert sc.agrupar_por_distrito(ACTIVIDADES, "arbol", semana="SR-02") == {}


def test_derivar_un_pedido_pide_cuenta_que_escriba_y_los_dos_datos(monkeypatch):
    _con_cuenta(monkeypatch, SimpleNamespace(id=9, rol="invitado", activo=True))
    with pytest.raises(PermissionError, match="solo puede consultar"):
        asyncio.run(sc.derivar_pedido("SR-01", "P-001", 9))
    _con_cuenta(monkeypatch, SimpleNamespace(id=7, rol="asesor", activo=True))
    with pytest.raises(ValueError, match="Diga la semana y el código"):
        asyncio.run(sc.derivar_pedido("SR-01", " ", 7))


def test_semanas_ofrece_lo_del_bot_sin_perder_lo_que_ya_ofrecia():
    for nombre in ("pedidos_de", "actividades_por_distrito", "actas", "derivar_pedido", "pedidos", "actividades", "cambiar_actividad"):
        assert nombre in sc.FUNCIONES and nombre in dir(sc.V1) and callable(getattr(sc.V1, nombre))
    with pytest.raises(AttributeError):
        sc.V1.generar_informe


def test_los_estados_de_pedido_son_los_del_generador_del_informe(monkeypatch):
    estados = tuple(semanas_sr.config_generador(str(MARCO)).ESTADOS_PEDIDO)
    assert tuple(ESTADO_PEDIDO) == estados          # el consolidado rotula cada estado real, y solo esos
    monkeypatch.setattr(config, "mdd_ruta", str(MARCO))
    assert sc.estados_pedido() == estados
    respondido = [{"id": 9, "semana": "SR-01", "semana_id": 10, "codigo": "P-009", "estado": "respondido", "distrito": None}]
    assert [f["id"] for f in sc.filtrar_pedidos(respondido, estado="Respondido")] == [9]
    with pytest.raises(ValueError, match="Los que hay: registrado, derivado, respondido, cerrado"):
        sc.filtrar_pedidos(respondido, estado="atendido")
    assert sc.filtrar_pedidos(respondido, estado="cerrado", estados=("cerrado",)) == []   # pura con `estados`
    monkeypatch.setattr(config, "mdd_ruta", str(MARCO / "no-existe"))
    with pytest.raises(ValueError, match="generador del informe"):
        sc.estados_pedido()
    assert [f["id"] for f in sc.filtrar_pedidos(respondido)] == [9]    # sin estado no hace falta el generador


def test_filtro_es_pedido():
    """`es_pedido` filtra en el módulo (2026-11-12): el chat ya no trae mil filas para separarlas él."""
    filas = [_fila(id=1, es_pedido=True), _fila(id=2, es_pedido=False), _fila(id=3)]
    assert [f["id"] for f in dc.filtrar_filas(filas, {"es_pedido": True})] == [1]
    assert [f["id"] for f in dc.filtrar_filas(filas, {"es_pedido": False})] == [2, 3]


def test_filtros_ambito_numero_y_anio():
    """`ambito`, `numero` y `anio` filtran en el módulo (2026-11-12): el chat ya no lista por texto ni separa él."""
    filas = [_fila(id=1, corta="OF-0204", periodo="2026-2027", ambito="externo"),
             _fila(id=2, corta="OM-0204", fecha="2025-06-01", periodo="2024-2025", ambito="interno"),
             _fila(id=3, corta="OF-0020", ambito="externo"), _fila(id=4, corta=None)]
    assert [f["id"] for f in dc.filtrar_filas(filas, {"numero": 204})] == [1, 2]
    assert [f["id"] for f in dc.filtrar_filas(filas, {"numero": "204", "anio": "2026"})] == [1]
    assert [f["id"] for f in dc.filtrar_filas(filas, {"ambito": "Interno"})] == [2]
    for malo in ({"ambito": "ambos"}, {"numero": "doscientos"}, {"anio": "26"}):
        with pytest.raises(ValueError):
            dc.filtrar_filas(filas, malo)


def test_leer_codigo():
    assert dc.leer_codigo("OF-0204") == ("OF", 204, "")
    assert dc.leer_codigo("OF-204-2026") == ("OF", 204, "2026")
    assert dc.leer_codigo("Oficio N.º 204-2026-2027") == ("Oficio", 204, "2026")
    assert dc.leer_codigo("N.º 12") == ("", 12, "")
    assert dc.leer_codigo("204") == ("", 204, "")
    assert dc.leer_codigo("sin número") is None


def test_por_codigo_separa_la_serie(monkeypatch):
    """La serie primero por su código; si ninguno lo lleva, por el nombre del tipo."""
    filas = [_fila(id=1, corta="OF-0204", serie="OF", tipo_nombre="Oficio"),
             _fila(id=2, corta="OM-0204", serie="OM", tipo="oficio_multiple", tipo_nombre="Oficio múltiple"),
             _fila(id=3, corta="CA-0204", serie="CA", tipo="carta", tipo_nombre="Carta")]
    vistos = []

    async def listar(filtros, usuario_id=None, limite=200):
        vistos.append((filtros, usuario_id))
        return {"total": len(filas), "documentos": filas}

    monkeypatch.setattr(dc, "listar", listar)
    assert [f["id"] for f in asyncio.run(dc.por_codigo("OM-204", usuario_id=5))["documentos"]] == [2]
    assert vistos[-1] == ({"numero": 204}, 5)
    assert [f["id"] for f in asyncio.run(dc.por_codigo("oficio 204-2026"))["documentos"]] == [1, 2]
    assert vistos[-1][0] == {"numero": 204, "anio": "2026"}
    assert asyncio.run(dc.por_codigo("204"))["total"] == 3
    with pytest.raises(ValueError):
        asyncio.run(dc.por_codigo("ninguno"))
    assert "por_codigo" in dir(dc.DOCUMENTOS_V1)
