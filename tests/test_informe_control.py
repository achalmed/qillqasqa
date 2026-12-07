"""Lo automático del ISR bajo control de quien redacta (2026-11-12, lib/control.py del generador): concordancia del
párrafo del balance, títulos propios, cifras con etiqueta propia y elementos que se quitan."""
import sys
from collections import Counter
from pathlib import Path

GENERADOR = Path(__file__).resolve().parents[1] / "marco_documental" / "generadores" / "informe-sr"
sys.path.insert(0, str(GENERADOR))

from lib import control  # noqa: E402


def _stats(**cambios):
    base = dict(n_actividades=5, n_pedidos=4, n_dias=5, n_ie=1, n_entidades=2, n_con_hora=3, horas_decimal="6,5 h",
                provincias=["Huamanga"], pedidos_por_sector=Counter({"Educación": 3, "Salud": 1}),
                entidades=[("UGEL Huamanga", 3), ("DIRESA", 1)], por_prioridad=Counter({"urgente": 1, "alta": 2}))
    base.update(cambios)
    return base


def test_el_balance_concuerda_en_numero():
    t = control.balance_dato(_stats())
    assert "1 fue visita de trabajo a una institución educativa" in t
    assert "1 pedido es urgente" in t
    assert "3 (el 75 %) corresponden al sector educación" in t
    t = control.balance_dato(_stats(n_ie=0, por_prioridad=Counter(), pedidos_por_sector=Counter({"Agua": 1}), n_pedidos=1,
                                     entidades=[("ANA", 1)]))
    assert "ninguna fue visita" in t and "ningún pedido es urgente" in t
    assert t.startswith("El único pedido recogido corresponde al sector agua") and "de los 1" not in t


def test_sin_pedidos_dice_las_actividades_en_singular():
    assert control.balance_dato(_stats(n_pedidos=0, entidades=[], n_actividades=1)).endswith(
        "1 actividad sin pedidos individualizados.")


def test_titulos_propios_y_por_defecto():
    t = control.titulos({"titulos": {"presentacion": "Carta a la región", "resumen": "  "}})
    assert t["presentacion"] == "Carta a la región"
    assert t["resumen"] == "Resumen ejecutivo"


def test_las_cifras_admiten_etiqueta_y_fuente_propias():
    c = control.cifras({"cifras": {"pedidos": {"etiqueta": "pedidos de la ciudadanía"}}, "cifra_resumen": "ie"}, _stats())
    assert [x["clave"] for x in c] == ["actividades", "pedidos", "tercera", "entidades"]
    assert c[1]["etiqueta"] == "pedidos de la ciudadanía" and c[1]["etiqueta_auto"].startswith("pedidos y hallazgos")
    assert c[2]["valor"] == "1" and "instituciones educativas" in c[2]["etiqueta"]


def test_ocultar_solo_lo_que_se_puede_quitar():
    assert control.ocultos({"ocultar": ["ruta", "portada", "urgentes"]}) == {"ruta", "urgentes"}


def test_el_titulo_del_grafico_sigue_al_grafico_elegido():
    g = control.grafico({"grafico_balance": "entidades", "anio": 2026}, _stats(), "Noviembre")
    assert g["titulo"] == "Entidades más requeridas"
    assert g["fuente"] == "Registro de la Semana de Representación, noviembre de 2026. 4 pedidos."
    assert control.grafico({"grafico_balance_titulo": "Lo que pidió la gente", "anio": 2026}, _stats(), "Noviembre")["titulo"] == "Lo que pidió la gente"


def test_textos_propios_reemplazan_lo_automatico():
    ctl = control.control({"balance_dato": "Mi lectura.", "registro_fotografico": "Fotos propias.", "anio": 2026},
                          _stats(), [], [{"id": "P-001", "pedido": "Agua", "entidades": ["SUNASS"], "prioridad_propuesta": "urgente"}],
                          "Noviembre")
    assert ctl["balance_dato"] == "Mi lectura." and ctl["balance_dato_auto"].startswith("De los 4")
    assert ctl["registro"] == "Fotos propias."
    assert ctl["urgentes"] == [{"id": "P-001", "pedido": "Agua", "entidades": "SUNASS"}]


def test_con_foto_la_portada_usa_la_composicion_que_la_lleva(monkeypatch):
    """2026-11-12, Edison: «algunas plantillas no reconocen la imagen de portada»."""
    import config
    from lib import datos
    catalogo = [dict(valor="premium", composicion="campo", composicion_con_foto="foto-sangre"),
                dict(valor="minimalista", composicion="foto-inferior", composicion_con_foto="foto-inferior"),
                dict(valor="geometrico", composicion="geometrica", composicion_con_foto="")]
    monkeypatch.setattr(config, "catalogo_de_portadas", lambda: catalogo)
    monkeypatch.setattr(config, "estilos_de_portada", lambda: ["premium", "minimalista", "geometrico"])
    assert datos.portada({"portada": {"estilo": "premium"}}, hay_foto=True)["composicion"] == "foto-sangre"
    assert datos.portada({"portada": {"estilo": "premium"}}, hay_foto=False)["composicion"] == ""
    # Elegida a mano, manda; si la propia ya lleva la foto o ninguna la admite, todo queda como estaba.
    assert datos.portada({"portada": {"estilo": "premium", "composicion": "campo"}}, hay_foto=True)["composicion"] == "campo"
    assert datos.portada({"portada": {"estilo": "minimalista"}}, hay_foto=True)["composicion"] == ""
    assert datos.portada({"portada": {"estilo": "geometrico"}}, hay_foto=True)["composicion"] == ""
    assert datos.portada({"portada": {"estilo": "premium", "sinfoto": True}}, hay_foto=True)["composicion"] == ""
