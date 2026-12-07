"""La agenda alimenta la Semana de representación (2026-11-09; qillqasqa/servicios/semana_agenda.py): qué entra, qué
queda fuera y por qué, lo que se revisa y la actividad con lo compartido tomado del evento vigente."""
from qillqasqa.servicios import semana_agenda as sa

INICIO, FIN, HOY = "2026-11-02", "2026-11-06", "2026-11-09"
AUTO = {"automatica": True, "incluir": [], "excluir": []}


def ev(i, fecha="2026-11-04", tipo="semana_representacion", estado="realizado", **otros):
    nombres = {"semana_representacion": "Semana de representación", "despacho": "Reunión en el despacho"}
    estados = {"realizado": "Realizado", "confirmado": "Confirmado", "propuesto": "Por confirmar", "cancelado": "Cancelado"}
    return {"id": i, "titulo": f"Evento {i}", "tipo": tipo, "tipo_nombre": nombres.get(tipo, tipo), "estado": estado,
            "estado_nombre": estados.get(estado, estado), "fecha": fecha, "hora_inicio": "08:40", "hora_fin": "",
            "todo_el_dia": False, "dias": 1, "lugar": "UGEL Huamanga", "serie": False, "participantes": [], **otros}


def test_entra_lo_de_la_semana_confirmado_o_realizado():
    r = sa.clasificar([ev(1), ev(2, estado="confirmado", fecha="2026-11-10")], INICIO, FIN, AUTO, HOY)
    assert [f["id"] for f in r["entran"]] == [1]
    assert r["fuera"][0]["motivo"] == "Fuera del periodo de la semana"


def test_lo_que_no_es_de_la_semana_se_muestra_fuera_con_su_motivo():
    # Alguien del equipo que no viajó agenda una reunión en el despacho dentro de la semana.
    r = sa.clasificar([ev(1), ev(2, tipo="despacho"), ev(3, estado="propuesto"), ev(4, estado="cancelado")], INICIO, FIN, AUTO, HOY)
    assert [f["id"] for f in r["entran"]] == [1]
    assert {f["id"]: f["motivo"] for f in r["fuera"]} == {
        2: "No es de la Semana: Reunión en el despacho", 3: "Por confirmar", 4: "Cancelado"}


def test_la_marca_de_la_semana_y_las_series_no_son_actividades():
    marca = ev(1, fecha=INICIO, todo_el_dia=True, dias=5, hora_inicio="")
    serie = ev(2, serie=True)
    r = sa.clasificar([marca, serie], INICIO, FIN, AUTO, HOY)
    assert not r["entran"]
    assert [f["motivo"] for f in r["fuera"]] == ["Marca los días de la semana, no es una actividad",
                                                 "Se repite en la agenda (una serie no entra sola)"]


def test_confirmado_que_ya_paso_entra_por_revisar():
    r = sa.clasificar([ev(1, estado="confirmado"), ev(2)], INICIO, FIN, AUTO, HOY)
    assert {f["id"]: f["por_revisar"] for f in r["entran"]} == {1: True, 2: False}
    # Si aún no pasó, no se revisa.
    r = sa.clasificar([ev(1, estado="confirmado")], INICIO, FIN, AUTO, "2026-11-03")
    assert r["entran"][0]["por_revisar"] is False


def test_a_mano_y_automatico_apagado():
    ajustes = {"automatica": False, "incluir": [2, 3], "excluir": [1]}
    r = sa.clasificar([ev(1), ev(2, tipo="despacho"), ev(3, estado="cancelado"), ev(4)], INICIO, FIN, ajustes, HOY)
    # Incluida a mano: entra aunque sea de la entidad; lo cancelado no entra ni a mano (no ocurrió).
    assert [(f["id"], f["a_mano"]) for f in r["entran"]] == [(2, True)]
    assert {f["id"]: f["motivo"] for f in r["fuera"]} == {
        1: "Excluido a mano", 3: "Cancelado", 4: "Lo automático está apagado"}


def test_ajustes_por_omision():
    assert sa.ajustes_de({}) == AUTO
    assert sa.ajustes_de({"agenda": {"automatica": False, "incluir": ["4", 4, "x"]}})["incluir"] == [4]


def test_superponer_toma_lo_compartido_del_evento():
    datos = {"id": "A-03", "evento": sa.ref(9), "titulo": "Visita UGEL", "fecha": "2026-11-04", "hora_inicio": "08:00",
             "sector": "educacion", "hallazgos": ["Falta de docentes"]}
    ficha = {**ev(9), "titulo": "Visita a la UGEL Huamanga", "hora_inicio": "08:40"}
    v = sa.superponer(datos, ficha)
    assert (v["titulo"], v["hora_inicio"], v["lugar"], v["sector"]) == ("Visita a la UGEL Huamanga", "08:40", "UGEL Huamanga", "educacion")
    assert v["agenda"]["estado"] == "realizado"
    # Lo de la pantalla no se guarda ni va al informe.
    assert "agenda" not in sa.para_guardar(v) and "evento" not in sa.para_informe(v)
    # Sin la Agenda, los datos como están.
    assert sa.superponer(datos, None) == datos
    assert sa.evento_de(datos) == 9 and sa.evento_de({"evento": "otra:cosa:1"}) is None


def test_ordenar_dias_por_la_hora_vigente():
    class F:
        def __init__(self, codigo, fecha, hora):
            self.codigo, self.datos = codigo, {"fecha": fecha, "hora_inicio": hora}

    filas = [F("A-01", "2026-11-04", "16:00"), F("A-02", "2026-11-04", "08:40"), F("A-03", "2026-11-05", None)]
    sa.ordenar_dias(filas)
    assert [(f.codigo, f.datos["orden_dia"]) for f in filas] == [("A-01", 2), ("A-02", 1), ("A-03", 1)]


def test_casar_la_actividad_ya_registrada():
    sueltas = [{"id": "A-01", "fecha": "2026-11-04", "titulo": "Visita UGEL Huamanga", "hora_inicio": "08:40"},
               {"id": "A-02", "fecha": "2026-11-04", "titulo": "Reunión con trabajadores de SEDA", "hora_inicio": "16:00"},
               {"id": "A-03", "fecha": "2026-11-05", "titulo": "Visita a la UGEL Huamanga", "hora_inicio": "08:40"}]
    assert sa.casar({**ev(1), "titulo": "Visita a la UGEL Huamanga"}, sueltas) == "A-01"
    # Otro título pero la misma hora y algo en común.
    assert sa.casar({**ev(2), "titulo": "Reunión con los representantes de los trabajadores de SEDA Ayacucho", "hora_inicio": "16:00"}, sueltas) == "A-02"
    # Nada parecido ese día: se crea una nueva.
    assert sa.casar({**ev(3), "titulo": "Fiscalización de la obra vial", "hora_inicio": "11:00"}, sueltas) is None
    # Dos igual de parecidas: no se adivina.
    dobles = [dict(sueltas[0]), {**sueltas[0], "id": "A-09"}]
    assert sa.casar({**ev(1), "titulo": "Visita a la UGEL Huamanga"}, dobles) is None


def test_pie_y_cambio_compartido():
    guardado = {"titulo": "Reunion DREA", "localidad": "Huamanga", "hora_inicio": "11:00", "lugar": None}
    ficha = {**ev(1), "titulo": "Reunión con la DREA Ayacucho", "hora_inicio": "11:00", "lugar": "Sede de la DREA", "fecha": "2026-11-05"}
    c = sa.cambio_compartido(guardado, ficha)
    assert c["titulo"] == "Reunión con la DREA Ayacucho" and c["lugar"] == "Sede de la DREA" and "hora_inicio" not in c
    assert sa.pie(guardado) == "Reunion DREA, Huamanga"
    assert sa.pie({**guardado, **c}) == "Reunión con la DREA Ayacucho, Huamanga"
    assert sa.pie({"titulo": "Visita a Huamanga", "localidad": "Huamanga"}) == "Visita a Huamanga"
    assert sa.cambio_compartido(guardado, None) == {}
