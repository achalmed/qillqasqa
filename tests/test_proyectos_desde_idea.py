"""La idea de ley que se vuelve proyecto (2026-11-15; «proyectos.v1».crear_desde_idea y de_ideas): lo puro. Sin base."""
from qillqasqa.servicios import proyectos_contrato as C


def test_la_clave_de_la_idea_se_lee_y_lo_demas_no():
    assert C.id_de_idea("inteligencia:idea:12") == 12
    assert C.id_de_idea(" inteligencia:idea:7 ") == 7
    assert C.id_de_idea("inteligencia:idea:") is None
    assert C.id_de_idea("qillqa:doc:3") is None
    assert C.id_de_idea("") is None


def test_la_fase_en_curso_manda_luego_la_pendiente_luego_la_ultima_hecha():
    assert C.fase_actual([(1, "Idea y encargo", "hecha"), (2, "Investigación", "en_curso"), (3, "Redacción", "pendiente")]) == {"nombre": "Investigación", "estado": "en_curso"}
    assert C.fase_actual([(2, "Investigación", "pendiente"), (1, "Idea y encargo", "hecha")]) == {"nombre": "Investigación", "estado": "pendiente"}
    assert C.fase_actual([(1, "Idea", "hecha"), (2, "Publicación", "hecha"), (3, "Senado", "omitida")]) == {"nombre": "Publicación", "estado": "hecha"}
    assert C.fase_actual([]) is None


def test_las_lineas_de_una_idea_son_parrafos_del_editor():
    assert C.doc_de_lineas(["  El problema:  ", "", "Los becarios cobran tarde."]) == {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "El problema:"}]},
        {"type": "paragraph", "content": [{"type": "text", "text": "Los becarios cobran tarde."}]}]}
    assert C.doc_de_lineas([]) == {"type": "doc", "content": [{"type": "paragraph"}]}


def test_proyectos_v1_ofrece_el_paso_de_idea_a_proyecto():
    assert {"de_ideas", "crear_desde_idea"} <= set(C.NOMBRES)
