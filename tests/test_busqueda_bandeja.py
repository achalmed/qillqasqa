"""EL BUSCADOR DE LA BANDEJA NO DEVUELVE LO QUE NADA TIENE QUE VER (2026-12-09).

Edison pidió mejorar «al máximo nivel» el buscador de Gestión documental. Medido contra la base de producción de la
Mesa de Partes, el mal era doble y el mismo de los dos lados:

  - se comparaba por FRAGMENTO (`'mina' in texto`), así que «mina» salía en 221 de 328 documentos —dentro de
    «determinar», «determinación», «indeterminado», «discriminación», «culminación», «terminal», «preliminar» y
    «denominado»— y «agua» en 76, dentro de «paraguas»;
  - y se buscaba en el TEXTO ENTERO del documento al mismo nivel que en su ficha, de modo que un documento que
    menciona «agua» en su página 6 pesaba igual que uno cuyo asunto es el agua.

Aquí se prueba lo puro: el principio de palabra (`busqueda.empieza_palabra`), los cuatro ámbitos y el puntaje
(`busqueda.medir_en_ambitos`), y los dos textos que la bandeja arma de cada documento
(`api/documentos._fuerte_de`, `_ficha_de`).
"""

from datetime import datetime

from qillqasqa.api import documentos as api
from qillqasqa.modelos import Documento
from qillqasqa.servicios import busqueda as bsq
from qillqasqa.servicios import referencias as ref

AHORA = datetime(2026, 12, 9, 9, 0, 0)

# Las palabras en que «mina» casaba y no debía, tal como aparecieron en la base de producción.
RUIDO_MINA = ("determinar", "determinación", "indeterminado", "discriminación", "culminación", "terminal",
              "preliminar", "denominado", "lámina")


# --- principio de palabra -----------------------------------------------------------------


def test_mina_ya_no_sale_dentro_de_determinacion():
    for palabra in RUIDO_MINA:
        assert not bsq.empieza_palabra(bsq.normalizar(palabra), "mina"), palabra


def test_mina_sigue_hallando_minas_y_minan():
    for palabra in ("mina", "minas", "MINAN"):
        assert bsq.empieza_palabra(bsq.normalizar(palabra), "mina"), palabra


def test_mina_halla_mineria_por_equivalencia_no_por_prefijo():
    """«minería» no empieza por «mina» (min-a / min-e): las junta `siglas.yml`, no el prefijo."""
    assert not bsq.empieza_palabra("mineria", "mina")
    assert "mineria" in bsq.variantes("mina")
    assert _medir("mina", fuerte="Sobre la pequeña minería")[1] == 1


def test_agua_ya_no_sale_en_paraguas():
    assert not bsq.empieza_palabra(bsq.normalizar("un paraguas"), "agua")
    assert bsq.empieza_palabra(bsq.normalizar("agua potable"), "agua")


def test_el_nombre_a_medias_sigue_valiendo():
    """Sigue siendo PREFIJO: lo que se perdió es el fragmento, no el nombre incompleto."""
    assert bsq.empieza_palabra(bsq.normalizar("Meerson Manrique Puelles"), "manri")
    assert bsq.empieza_palabra(bsq.normalizar("Huamanga, Ayacucho"), "ayacu")
    # Después de un guion también empieza una palabra: el registro «1117-2026-DP-OD-AYAC».
    assert bsq.empieza_palabra(bsq.normalizar("1117-2026-DP-OD-AYAC"), "ayac")


def test_la_palabra_entera_se_distingue_del_prefijo():
    assert bsq.empieza_palabra("las minas", "mina")
    assert not bsq.empieza_palabra("las minas", "mina", entera=True)
    assert bsq.empieza_palabra("la mina", "mina", entera=True)


# --- los cuatro ámbitos -------------------------------------------------------------------


def _medir(q: str, fuerte: str, ficha: str = "", texto: str = ""):
    """Lo mismo que hace la bandeja con lo escrito (`api/documentos.buscar_avanzado`)."""
    terminos = [t for t in bsq.normalizar(q).split() if t]
    grupos = bsq.grupos_de([t for t in terminos if t not in bsq.RELLENO] or terminos)
    return bsq.medir_en_ambitos(grupos, bsq.normalizar(fuerte), bsq.normalizar(ficha), bsq.normalizar(texto))


def test_lo_que_dice_la_ficha_cumple_en_el_primer_ambito():
    puntos, en_ficha, en_todo = _medir("agua", fuerte="Solicito agua potable para Acocro")
    assert (en_ficha, en_todo) == (1, 1)
    assert puntos == 4


def test_lo_que_solo_dice_el_texto_cuenta_aparte():
    """El documento de la página 6: cumple, pero no por su ficha, y la lista solo baja ahí si no hay nada mejor."""
    puntos, en_ficha, en_todo = _medir("agua", fuerte="Invitación al aniversario", texto="…y el agua de la zona…")
    assert (en_ficha, en_todo) == (0, 1)
    assert puntos == 1


def test_lo_que_no_esta_en_ninguna_parte_no_cumple():
    assert _medir("agua", fuerte="Invitación al aniversario", texto="la determinación del paraguas") == (0, 0, 0)


def test_la_ficha_que_cumple_todo_gana_a_la_que_cumple_una():
    dos = _medir("agua potable", fuerte="Agua potable para Acocro")
    una = _medir("agua potable", fuerte="Agua para Acocro")
    assert dos[1] == 2 and una[1] == 1
    assert dos[0] > una[0]


# --- el puntaje ---------------------------------------------------------------------------


def test_la_palabra_entera_pesa_mas_que_el_prefijo():
    """Lo enseñaron los datos: buscando «mina», el ministerio MINAN salía por encima de la pequeña minería."""
    entera = _medir("mina", fuerte="Sobre la mina de Apurímac")
    prefijo = _medir("mina", fuerte="Oficio al MINAN")
    assert entera[0] == 4 and prefijo[0] == 2
    assert entera[0] > prefijo[0]


def test_la_forma_equivalente_pesa_menos_que_la_escrita_y_mas_que_el_prefijo():
    escrita = _medir("minedu", fuerte="Oficio al MINEDU")
    equivalente = _medir("minedu", fuerte="Oficio al Ministerio de Educación")
    prefijo = _medir("minedu", fuerte="Oficio a MINEDUCAR")
    assert (escrita[0], equivalente[0], prefijo[0]) == (4, 3, 2)


def test_el_nombre_entero_de_una_sigla_es_una_sola_exigencia():
    """Sin descartar el «de», «ministerio de educacion» serían tres exigencias y no se fundiría con MINEDU."""
    puntos, en_ficha, _ = _medir("ministerio de educación", fuerte="Oficio al MINEDU")
    assert (puntos, en_ficha) == (3, 1)


def test_el_resto_de_la_ficha_vale_uno():
    assert _medir("oficio", fuerte="Solicito una reunión", ficha="Oficio")[0] == 1


# --- lo que se le cuenta a quien busca ----------------------------------------------------


def test_se_dicen_las_formas_que_dicen_algo_y_no_las_raices():
    assert bsq.formas_que_decir(bsq.grupos_de(["minedu"])) == ["ministerio de educacion"]
    assert bsq.formas_que_decir(bsq.grupos_de(["puelles"])) == []   # «puell» es del motor


# --- los dos textos de un documento -------------------------------------------------------


def _doc(campos: dict, cuerpo: dict | None = None) -> Documento:
    return Documento(id=1, tipo="oficio", serie="OF", periodo="2026-2027", estado="BORRADOR", origen="qillqa",
                     numero=95, campos=campos, cuerpo=cuerpo or {}, despacho_id=1, creado_por=1, oculto=False,
                     creado_en=AHORA, actualizado_en=AHORA)


def test_lo_fuerte_es_el_numero_el_asunto_y_a_quien_va():
    d = _doc({"asunto": "Pozo de agua para Acocro", "destinatario_nombre": "Rosa García Ñahui",
              "destinatario_institucion": "Ministerio de Educación", "lugar": "Ayacucho"})
    fuerte = api._fuerte_de(d, d.campos)
    assert "agua" in fuerte.split() and "garcia" in fuerte.split() and "nahui" in fuerte.split()
    assert "ayacucho" not in fuerte.split()       # el lugar es ficha, no lo que lo identifica
    assert "ayacucho" in api._ficha_de(d, d.campos).split()


def test_el_estado_y_el_tipo_se_buscan_en_la_ficha():
    d = _doc({"asunto": "Lo que sea"})
    ficha = api._ficha_de(d, d.campos)
    assert "oficio" in ficha and "borrador" in ficha


# --- el buscador de referencias comparte el arreglo ---------------------------------------


def test_el_buscador_de_referencias_tampoco_casa_por_fragmento():
    """Mismo mal, mismo sitio arreglado: `referencias.medir` usa `busqueda.empieza_palabra`."""
    grupos = ref.grupos_de_busqueda(["mina"])
    assert ref.medir(grupos, "Acta de determinación de linderos")[1] == 0
    assert ref.medir(grupos, "Informe sobre la mina")[1] == 1
