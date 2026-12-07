"""Lo recibido en «Documentos recibidos y relacionados» (2026-11-12, un solo camino con la Mesa de Partes): cómo se lee el
grafo desde el documento, la fila de un recibido, los campos de la ventana y la simulación del paso de los registros
externos de antes. Pruebas puras: la Mesa de Partes es de mentira."""
import asyncio
from types import SimpleNamespace as N

from qillqasqa.servicios import recibidos_documento as rd


def test_el_grafo_se_lee_desde_el_documento():
    assert rd.tipo_en_el_grafo("entrada:5", "doc:12", "responde", "doc:12") == (5, "respondido")
    assert rd.tipo_en_el_grafo("doc:12", "entrada:5", "responde", "doc:12") == (5, "responde")
    assert rd.tipo_en_el_grafo("doc:12", "entrada:5", "cita", "doc:12") == (5, "relacionado")
    assert rd.tipo_en_el_grafo("doc:12", "pl:3", "cita", "doc:12") is None
    assert rd.tipo_en_el_grafo("doc:13", "entrada:5", "responde", "doc:12") is None
    assert rd.tipo_en_el_grafo("doc:12", "entrada:x", "responde", "doc:12") is None


FICHA = {"id": 5, "registro": "REC-2026-00039", "documento": "Oficio N° 77-2026-ENTIDAD", "remitente": "Entidad de prueba",
         "fecha_documento": "2026-11-01", "fecha": "2026-11-01", "estado": "nueva", "asunto": "Respuesta al pedido",
         "pdf": "/api/entradas/5/pdf", "enlace": "/recibidos?ver=5", "vinculo": "respondido", "rol": "respuesta",
         "anexos": [{"id": 8, "titulo": "Anexo 1", "nombre": "a.pdf", "ruta": "/api/entradas/5/archivos/8/pdf"}]}


def test_la_fila_de_un_recibido_trae_su_numero_su_visor_y_su_ficha():
    f = rd.fila_de_recibido(FICHA)
    assert f["tipo"] == "respondido" and f["etiqueta"] == "Respondido por" and f["externo"] and not f["sale"]
    assert f["relacion_id"] is None and f["clave"] == "entrada:5" and f["tiene_archivo"]
    assert f["documento"]["numero_completo"] == "REC-2026-00039" and f["documento"]["institucion"] == "Entidad de prueba"
    r = f["recibido"]
    assert r["pdf"] == "/api/entradas/5/pdf" and r["enlace"] == "/recibidos?ver=5" and r["quitable"]
    assert r["anexos"] == [{"id": 8, "titulo": "Anexo 1", "ruta": "/api/entradas/5/archivos/8/pdf"}]


def test_la_mesa_manda_en_el_vinculo_y_sin_el_vale_el_grafo():
    assert rd.fila_de_recibido({**FICHA, "vinculo": "responde"}, "relacionado")["sale"]
    solo_grafo = rd.fila_de_recibido({**FICHA, "vinculo": "", "registro": ""}, "relacionado")
    assert solo_grafo["tipo"] == "relacionado" and not solo_grafo["recibido"]["quitable"]
    assert solo_grafo["documento"]["numero_completo"] == "n.º 5"
    propuesta = rd.fila_de_recibido({**FICHA, "vinculo": "propuesto"})
    assert propuesta["recibido"]["propuesto"] and propuesta["etiqueta"].startswith("Posible respuesta")


def test_los_campos_de_la_ventana_pisan_solo_lo_escrito():
    assert rd.campos_de_externo("N° 77-2026-ENTIDAD", "Oficio", " Entidad ", "2026-11-01", "") == {
        "documento": "Oficio N° 77-2026-ENTIDAD", "remitente": "Entidad", "fecha_documento": "2026-11-01"}
    assert rd.campos_de_externo("Oficio N° 77", "Oficio", "", "", "Asunto")["documento"] == "Oficio N° 77"
    assert rd.campos_de_externo("", "Oficio", "", "", "") == {}


def test_que_se_hace_con_cada_registro_externo():
    con = [{"existe": True}]
    assert rd.accion_de("respondido", con, None)[0] == "registrar"
    assert rd.accion_de("responde", con, {"id": 5, "registro": "REC-2026-00039"}) == (
        "vincular", "ya está en la Mesa de Partes como REC-2026-00039")
    assert rd.accion_de("relacionado", con, None)[0] == "conservar"
    assert rd.accion_de("respondido", [], None)[0] == "conservar"
    assert rd.accion_de("respondido", [{"existe": False}], None) == ("conservar", "sus archivos no están en disco")


def test_sin_la_mesa_de_partes_la_seccion_sigue_como_antes(monkeypatch):
    monkeypatch.setattr(rd, "recibidos", lambda: None)
    assert asyncio.run(rd.de_documento(None, 12)) == []


def test_un_fallo_de_la_mesa_no_tumba_la_seccion(monkeypatch):
    async def de_documento(_doc, _ids):
        raise RuntimeError("caída")

    async def del_grafo(_sesion, _doc):
        return {5: "relacionado"}

    monkeypatch.setattr(rd, "recibidos", lambda: N(de_documento=de_documento))
    monkeypatch.setattr(rd, "del_grafo", del_grafo)
    assert asyncio.run(rd.de_documento(None, 12)) == []


def test_la_lista_une_la_mesa_y_el_grafo(monkeypatch):
    pedidos = []

    async def de_documento(doc, ids):
        pedidos.append((doc, ids))
        return [{**FICHA, "id": 5, "vinculo": ""}, {**FICHA, "id": 6, "vinculo": "responde"}]

    async def del_grafo(_sesion, _doc):
        return {5: "respondido"}

    monkeypatch.setattr(rd, "recibidos", lambda: N(de_documento=de_documento))
    monkeypatch.setattr(rd, "del_grafo", del_grafo)
    filas = asyncio.run(rd.de_documento(None, 12))
    assert pedidos == [(12, [5])] and [(f["clave"], f["tipo"]) for f in filas] == [("entrada:5", "respondido"),
                                                                                   ("entrada:6", "responde")]


def test_aplicar_sin_la_mesa_no_toca_nada(monkeypatch):
    monkeypatch.setattr(rd, "recibidos", lambda: None)
    plan = [{"accion": "registrar", "relacion_id": 1}]
    assert asyncio.run(rd.aplicar_externos(None, N(id=4), plan))[0]["resultado"] == "sin cambios"


def test_el_mismo_documento_por_su_numero():
    """2026-11-12: cinco respuestas estaban en la Mesa de Partes desde otra descarga; la huella no las reconocía."""
    pares = [("OFICIO N° 1716-2026-GRA/DREA-UGELHTA-DIR", "Oficio N° 001716-2026-GRA/DREA-UGELHTA-DIR"),
             ("OFICIO 000821-2026-GRA/DREA-UGELPSS-D", "Oficio N° 000821-2026-GRA/DREA-UGELPSS-D"),
             ("OFICIO D002198-2026-PCM-SG", "Oficio N° D002198-2026-PCM-SG"),
             ("OFICIO N° 02017-2026-MINEDU/DM", "Oficio N.º 02017-2026-MINEDU/DM")]
    for a, b in pares:
        assert rd.clave_numero(a) is not None and rd.clave_numero(a) == rd.clave_numero(b)
    assert rd.clave_numero("OFICIO N° 02016-2026-MINEDU/DM") != rd.clave_numero("Oficio N.º 02017-2026-MINEDU/DM")
    assert rd.clave_numero("OFICIO N° 02017-2025-MINEDU/DM") != rd.clave_numero("Oficio N.º 02017-2026-MINEDU/DM")
    assert rd.clave_numero("Carta sin número") is None and rd.clave_numero("") is None


def _externo(rid, numero):
    return {"relacion_id": rid, "externo": True, "tipo": "respondido", "documento": {"numero_completo": numero}}


def test_la_respuesta_se_ve_una_sola_vez():
    de_mesa = [rd.fila_de_recibido({**FICHA, "documento": "Oficio N° 001716-2026-GRA/DREA-UGELHTA-DIR"})]
    interno = {"relacion_id": 3, "externo": False, "tipo": "relacionado", "documento": {"numero_completo": "Oficio N°0005-2026-2027"}}
    otras = [_externo(1, "OFICIO N° 1716-2026-GRA/DREA-UGELHTA-DIR"), _externo(2, "Carta 12-2026 sin archivo"), interno]
    assert [r["relacion_id"] for r in rd.sin_externos_repetidos(de_mesa, otras)] == [2, 3]
    assert rd.sin_externos_repetidos([], otras) == otras


def test_un_externo_ya_vinculado_solo_se_retira():
    vinculado = {"id": 5, "registro": "REC-2026-00019"}
    assert rd.accion_de("respondido", [{"existe": True}], None, vinculado) == (
        "retirar", "ya está vinculado como REC-2026-00019: solo sale el registro externo")
    assert rd.accion_de("respondido", [], None, vinculado)[0] == "retirar"   # aunque no tenga archivo


def test_la_simulacion_reconoce_por_numero_lo_ya_vinculado_y_lo_ya_registrado(monkeypatch):
    rels = [N(id=6, origen_id=12, tipo="respondido", externo_numero="OFICIO N° 1716-2026-GRA/DREA-UGELHTA-DIR",
              externo_tipo="Oficio", externo_institucion="", externo_fecha="", externo_asunto="", nota=""),
            N(id=7, origen_id=12, tipo="respondido", externo_numero="OFICIO 000821-2026-GRA/DREA-UGELPSS-D",
              externo_tipo="Oficio", externo_institucion="", externo_fecha="", externo_asunto="", nota="")]

    class _Filas(list):
        def all(self):
            return list(self)

    class Sesion:
        """Las tres lecturas de `plan_externos`: los externos, sus documentos y sus adjuntos (ninguno)."""
        def __init__(self):
            self.n = 0

        async def execute(self, _q):
            self.n += 1
            filas = {1: rels, 2: [N(id=12)], 3: []}[self.n]
            return N(scalars=lambda: _Filas(filas))

    async def de_documento(did, ids):
        return [{"id": 19, "registro": "REC-2026-00019", "documento": "Oficio N° 001716-2026-GRA/DREA-UGELHTA-DIR"}]

    async def buscar_para_vincular(q, did, limite):
        assert q == "821-2026"
        return [{"id": 18, "registro": "REC-2026-00018", "documento": "Oficio N° 000821-2026-GRA/DREA-UGELPSS-D"}]

    async def por_huellas(_h):
        return {}

    from qillqasqa.servicios import numeracion
    monkeypatch.setattr(numeracion, "numero_mostrado", lambda d: f"doc {d.id}")
    monkeypatch.setattr(rd, "recibidos", lambda: N(de_documento=de_documento, buscar_para_vincular=buscar_para_vincular,
                                                   por_huellas=por_huellas))
    plan = asyncio.run(rd.plan_externos(Sesion()))
    assert [(p["relacion_id"], p["accion"], p["recibido"]["registro"]) for p in plan] == [
        (6, "retirar", "REC-2026-00019"), (7, "vincular", "REC-2026-00018")]
