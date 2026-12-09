"""EL BUSCADOR DE REFERENCIAS HALLA LO QUE SE BUSCA A MEDIAS (2026-12-09).

Edison, 2026-12-09, sobre el campo «Vinculada a» de la Agenda y el autocompletado de citas del editor: «no encuentra
lo que se está buscando; el usuario busca solo con palabras clave, porque no se acuerda de muchos datos: busca con
siglas, asunto, número o nombre incompletos y no logra ubicar el documento».

Aquí se prueba lo puro de los tres intentos: las SIGLAS y sus equivalencias (`servicios/busqueda.py` y
`catalogos/siglas.yml`), la RAÍZ de cada término, la puntuación por grupos (`referencias.medir`) y la cascada
exacta → aproximada → parecida (`referencias.elegir_modo`, `referencias.por_parecido`).
"""

from qillqasqa.servicios import busqueda as bsq
from qillqasqa.servicios import referencias as ref


# --- siglas y equivalencias ---------------------------------------------------------------


def test_la_sigla_halla_el_nombre_entero_y_al_reves():
    grupos = ref.grupos_de_busqueda(["minedu"])
    assert grupos == [["minedu", "ministerio de educacion"]]
    # Un documento que dice «Ministerio de Educación» en el membrete se halla escribiendo «MINEDU»…
    assert ref.medir(grupos, "Ministerio de Educación")[1] == 1
    # …y uno que dice «MINEDU» se halla escribiendo el nombre entero.
    assert ref.medir(ref.grupos_de_busqueda(["ministerio", "educacion"]), "Oficio del MINEDU")[1] == 1


def test_el_nombre_de_una_sigla_es_una_sola_exigencia():
    """«ministerio de educacion» no son tres palabras sueltas: es un término con dos formas."""
    grupos = ref.grupos_de_busqueda(["ministerio", "educacion"])
    assert grupos == [["ministerio de educacion", "minedu"]]
    # Si fueran dos exigencias, «MINEDU» cumpliría una sola y la búsqueda caería a aproximada.
    assert ref.puntuar(grupos, "MINEDU") > 0


def test_lo_que_la_persona_escribio_vale_mas_que_su_equivalente():
    grupos = ref.grupos_de_busqueda(["minedu"])
    assert ref.medir(grupos, "MINEDU")[0] > ref.medir(grupos, "Ministerio de Educación")[0]


def test_las_equivalencias_valen_en_los_dos_sentidos():
    assert "municipalidad" in bsq.variantes("municipio")
    assert "municipio" in bsq.variantes("municipalidad")
    assert ref.puntuar(ref.grupos_de_busqueda(["municipio"]), "Municipalidad Distrital de Acocro") > 0


def test_una_sigla_desconocida_no_inventa_formas():
    assert bsq.variantes("xyzqq") == ["xyzqq"]


# --- la raíz ------------------------------------------------------------------------------


def test_la_raiz_halla_el_singular_y_otras_terminaciones():
    assert bsq.raiz("invitaciones") == "invit"
    assert bsq.raiz("interculturales") == "intercultural"
    assert bsq.raiz("dialogos") == "dialogo"
    # «invitación» empieza por «invit»: la búsqueda por prefijo la alcanza.
    assert ref.puntuar(ref.grupos_de_busqueda(["invitaciones"]), "Invitación a la Primera Jornada") > 0


def test_la_raiz_no_deja_un_cabo_que_este_en_media_lista():
    assert bsq.raiz("andes") == "andes"      # quitarle el plural dejaría «and»
    assert bsq.raiz("ley") == "ley"
    assert bsq.raiz("2026") == "2026"


# --- los tres intentos --------------------------------------------------------------------


def _candidato(texto: str, cumplidos: int = 0, puntaje: int = 0, etiqueta: str = "", detalle: str = "") -> dict:
    return {"tipo": "persona", "id": "1", "texto": texto, "etiqueta": etiqueta or texto, "detalle": detalle,
            "grupo": "Personas", "puntaje": puntaje, "cumplidos": cumplidos}


def test_exacta_cuando_alguien_cumple_todos_los_terminos():
    todos = _candidato("A", cumplidos=2)
    modo, quedan = ref.elegir_modo([todos, _candidato("B", cumplidos=1)], exige=2)
    assert modo == "exacta"
    assert quedan == [todos]


def test_aproximada_cuando_nadie_los_cumple_todos():
    """Edison escribe una palabra de más y hoy se queda sin nada: se afloja en vez de callar."""
    modo, quedan = ref.elegir_modo([_candidato("A", cumplidos=1), _candidato("B")], exige=3)
    assert modo == "aproximada"
    assert [r["texto"] for r in quedan] == ["A"]


def test_la_aproximada_pone_arriba_al_que_cumple_mas():
    menos = _candidato("menos", cumplidos=1, puntaje=90)
    mas = _candidato("mas", cumplidos=2, puntaje=20)
    assert [r["texto"] for r in ref.ordenar_resultados([menos, mas], ())] == ["mas", "menos"]


def test_parecida_cuando_no_se_cumple_nada():
    modo, quedan = ref.elegir_modo([_candidato("A"), _candidato("B")], exige=2)
    assert (modo, quedan) == ("parecida", [])


def test_el_parecido_salva_la_errata_del_apellido():
    """«Manrrique» con dos erres: la persona existe y hoy no sale."""
    grupos = ref.grupos_de_busqueda(["manrrique"])
    assert ref.medir(grupos, "MEERSON RADYMIR MANRIQUE PUELLES")[1] == 0   # nada coincide literalmente
    quienes = ref.por_parecido([_candidato("MEERSON RADYMIR MANRIQUE PUELLES"), _candidato("Rosa García Ñahui")], grupos)
    assert [r["texto"] for r in quienes] == ["MEERSON RADYMIR MANRIQUE PUELLES"]
    assert quienes[0]["puntaje"] > 0


def test_el_parecido_no_adivina_numeros_ni_palabras_cortas():
    """Un número mal escrito es otro número, y en una palabra corta una letra cambiada ya es otra palabra."""
    assert ref.por_parecido([_candidato("Oficio N° 95")], ref.grupos_de_busqueda(["96"])) == []
    assert ref.por_parecido([_candidato("Casa de la Cultura")], ref.grupos_de_busqueda(["caja"])) == []
    # Con palabras largas sí se arriesga, pero solo cuando no hubo nada literal y la lista lo avisa: «Huanta» por
    # «Huanca» es mejor que la lista vacía.
    assert ref.por_parecido([_candidato("Oficio de Huanta")], ref.grupos_de_busqueda(["huanca"])) != []


# --- el nombre incompleto y en desorden ----------------------------------------------------


def test_el_nombre_incompleto_y_en_desorden_halla_a_la_persona():
    completo = "MEERSON RADYMIR MANRIQUE PUELLES"
    assert ref.puntuar(ref.grupos_de_busqueda(["puelles", "meerson"]), completo) > 0
    assert ref.puntuar(ref.grupos_de_busqueda(["manrique"]), completo) > 0


def test_sin_terminos_todo_vale_como_antes():
    """Con «@» a secas no se exige nada: la lista sale entera (comportamiento de siempre)."""
    assert ref.puntuar([], "lo que sea") == 1
