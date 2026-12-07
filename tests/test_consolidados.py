"""tests/test_consolidados.py — lo que Gestión documental, Proyectos de ley y la Semana aportan al motor de consolidados
(servicios/consolidados.py): las fuentes se declaran sin errores y cada fila lleva sus campos (o None) y su procedencia."""
from datetime import datetime, timezone
from types import SimpleNamespace

from tiqsi.consolidados import Fuente

from qillqasqa.servicios import consolidados as c
from qillqasqa.servicios import documentos_contrato, proyectos_contrato, semanas_contrato


def test_las_fuentes_se_declaran_bien():
    for f in (*c.FUENTES_DOCUMENTOS, *c.FUENTES_PROYECTOS, *c.FUENTES_SEMANAS):
        assert f.errores() == [], f.errores()
        assert Fuente.desde_dict(f.como_dict()) == f
    assert c.FUENTE_DOCUMENTOS.enlaces == {"numero": "oficio", "institucion": "entidad", "cui": "cui"}
    assert "fuentes" in dir(documentos_contrato.DOCUMENTOS_V1) and "consolidado" in dir(proyectos_contrato.PROYECTOS_V1)
    assert "fuentes" in dir(semanas_contrato.V1)


def test_fila_de_documento():
    d = SimpleNamespace(id=473, tipo="oficio", serie="OF", numero=204, periodo="2026-2027", estado="ENVIADO", origen="qillqa", oculto=False,
                        campos={"fecha": "2026-11-05", "asunto": "Solicito servicio de control", "destinatario_institucion": "Contraloría", "con_copia": "A\nB",
                                "lugar": "Ayacucho", "destinatario_cargo": "Contralor"},
                        responsable_id=3, creado_por=1, etiquetas=[1, 9], expediente_entidad="", std_numero="12", std_fecha="",
                        creado_en=datetime(2026, 11, 5, tzinfo=timezone.utc), actualizado_en=datetime(2026, 11, 6, tzinfo=timezone.utc))
    desc = {"vigente": "Oficio N.º 204-2026-2027", "corta": "OF-0204", "nombre_tipo": "Oficio", "serie": "OF", "asunto": "Solicito servicio de control",
            "destinatario": "Juan", "institucion": "Contraloría"}
    f = c.fila_de_documento(d, desc, {"situacion": "en_plazo", "vence": "2026-11-20"}, 1, ["2026-11-06", ""], {1: "Urgente"}, ["2519492"], True)
    assert f["numero"] == "Oficio N.º 204-2026-2027" and f["corta"] == "OF-0204" and f["fecha"] == "2026-11-05"
    assert f["institucion"] == "Contraloría" and f["con_copia"] == ["A", "B"] and f["etiquetas"] == ["Urgente"]   # la 9 no existe: no se inventa
    assert f["situacion_etiqueta"] == "En plazo" and f["vence"] == "2026-11-20" and f["con_respuesta"] and f["n_actuaciones"] == 2
    assert f["ultima_actuacion"] == "2026-11-06" and f["cui"] == ["2519492"] and f["expediente_entidad"] is None and f["std_fecha"] is None
    assert f["_procedencia"] == "documento propio Oficio N.º 204-2026-2027 (Gestión documental)" and f["_enlace"] == "/documentos/473"
    assert f["ambito"] is None and c.fila_de_documento(d, desc, None, 0, [], {}, [], False, "externo")["ambito"] == "externo"
    sin_plazo = c.fila_de_documento(d, desc, None, 0, [], {}, [], False)
    assert sin_plazo["situacion_etiqueta"] is None and sin_plazo["vence"] is None and not sin_plazo["con_respuesta"] and sin_plazo["etiquetas"] is None


def test_fila_de_proyecto():
    p = SimpleNamespace(id=5, codigo="PL-2026-001", titulo="Ley contra las granjas de bots", estado="presentado", numero_oficial="", fecha_presentacion="",
                        datos={"autor": "X", "grupo": "G", "camara": "Cámara de Diputados", "objetivo": "Prevenir…", "comisiones": ["Constitución"]},
                        responsable_id=None, creado_en=None, actualizado_en=None)
    f = c.fila_de_proyecto(p, 2, 7, 4, 1)
    assert f["estado_etiqueta"] == "Presentado" and f["numero_oficial"] is None and f["materia"] is None and f["comisiones"] == ["Constitución"]
    assert f["n_documentos"] == 2 and f["n_fuentes"] == 7 and f["n_tareas_pendientes"] == 1 and f["_enlace"] == "/proyectos/5"


def test_filas_de_actividad_y_pedido():
    semana = {"id": 1, "codigo": "SR-01", "tema": "La Mar y Huamanga", "estado": "hecho"}
    a = SimpleNamespace(id=10, codigo="A-01", datos={"fecha": "2026-08-24", "titulo": "Visita al Hospital", "tipo": "fiscalizacion", "sector": "salud",
                                                     "lugar": "Hospital", "distrito": "Ayna", "provincia": "La Mar", "hallazgos": ["uno", "dos"],
                                                     "pedidos": ["P-001"], "participantes": [{"nombre": "Ana", "institucion": "GORE"}], "fotos": [1, 2, 3]})
    fa = c.fila_de_actividad(a, semana)
    assert fa["semana"] == "SR-01" and fa["n_hallazgos"] == 2 and fa["pedidos"] == ["P-001"] and fa["n_fotos"] == 3
    assert fa["instituciones"] == ["GORE"] and fa["participantes"] == ["Ana"] and fa["localidad"] is None and fa["_enlace"] == "/informes/1"
    p = SimpleNamespace(id=20, codigo="P-001", documento_id=55, datos={"actividad": "A-01", "fecha": "2026-08-24", "pedido": "Plan de riesgos",
                                                                      "actuacion": "Oficiar", "entidades": ["GORE", "OCI"], "estado": "registrado",
                                                                      "prioridad_propuesta": "alta"})
    fp = c.fila_de_pedido(p, semana, a.datos, "Oficio N.º 12")
    assert fp["distrito"] == "Ayna" and fp["sector"] == "salud" and fp["estado_etiqueta"] == "Registrado" and fp["prioridad"] == "alta"
    assert fp["documento_salida"] == "Oficio N.º 12" and fp["con_oficio"] and fp["plazo"] is None and fp["responsable"] is None
    assert fp["_procedencia"] == "pedido P-001 de la SR-01 (Semana de representación)"
