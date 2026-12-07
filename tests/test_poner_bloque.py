"""Una pieza del Taller, al texto de una parte («proyectos.v1».poner_bloque, 2026-11-29): la tabla que se arma, dónde
queda y cuándo se niega. Lo puro: sin base."""
import os
from datetime import datetime, timedelta, timezone

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import proyectos_contrato as pc  # noqa: E402

AHORA = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)
BLOQUE = {"titulo": "Objetivos e indicadores del proyecto", "columnas": ["Objetivo", "Indicador"],
          "filas": [["Reducir la anemia", "Prevalencia en menores de 3 años"], ["Ampliar la cobertura"], ["", ""]]}


def _parrafo(texto: str) -> dict:
    return {"type": "paragraph", "content": [{"type": "text", "text": texto}]}


def _textos(tabla: dict) -> list[list[str]]:
    return [["".join(t.get("text", "") for t in celda["content"][0].get("content", [])) for celda in fila["content"]]
            for fila in tabla["content"]]


def _motivo(**k) -> str:
    base = dict(estado_proyecto="borrador", colaboracion=True, grupo="exposicion", usuario_id=7, editando_por=None,
                editando_desde=None, borrador=None, contenido={"type": "doc", "content": [_parrafo("Texto")]},
                borrador_en=None, actualizado_en=AHORA - timedelta(days=1), actualizado_por=8, momento=AHORA)
    return pc.motivo_para_no_poner(**{**base, **k})


def test_la_tabla_lleva_cabecera_titulo_y_solo_las_filas_con_algo():
    tabla = pc.tabla_de_bloque(BLOQUE)
    assert tabla["type"] == "table" and tabla["attrs"] == {"titulo": "Objetivos e indicadores del proyecto"}
    assert _textos(tabla) == [["Objetivo", "Indicador"], ["Reducir la anemia", "Prevalencia en menores de 3 años"], ["Ampliar la cobertura", ""]]
    assert [c["type"] for c in tabla["content"][0]["content"]] == ["tableHeader", "tableHeader"]
    assert tabla["content"][1]["content"][0]["type"] == "tableCell"
    # Una celda vacía es un párrafo sin contenido: ProseMirror no admite un texto vacío.
    assert tabla["content"][2]["content"][1]["content"] == [{"type": "paragraph"}]


def test_solo_usa_nodos_y_atributos_que_el_esquema_del_editor_ya_tiene():
    """Un nodo o un atributo que el servidor de colaboración no conozca se descarta al convertir (arquitectura §14)."""
    tabla = pc.tabla_de_bloque({**BLOQUE, "fuente": "Elaboración propia."})
    tipos, atributos = set(), set()

    def rec(n):
        tipos.add(n["type"])
        atributos.update((n.get("attrs") or {}).keys())
        for m in n.get("marks") or []:
            tipos.add(m["type"])
        for h in n.get("content") or []:
            rec(h)

    rec(tabla)
    assert tipos == {"table", "tableRow", "tableHeader", "tableCell", "paragraph", "text", "bold"}
    assert atributos == {"titulo", "fuente", "colspan", "rowspan"}


@pytest.mark.parametrize("bloque", [
    {**BLOQUE, "titulo": ""}, {**BLOQUE, "columnas": []}, {**BLOQUE, "filas": [["", " "]]},
    {**BLOQUE, "filas": [["x"]] * (pc.TOPE_FILAS_BLOQUE + 1)}, {**BLOQUE, "columnas": ["c"] * (pc.TOPE_COLUMNAS_BLOQUE + 1)}])
def test_un_bloque_sin_titulo_sin_filas_o_desmedido_no_se_arma(bloque):
    with pytest.raises(ValueError):
        pc.tabla_de_bloque(bloque)


def test_se_añade_al_final_y_al_volver_a_llevar_se_reemplaza_sin_tocar_lo_demas():
    antes = {"type": "doc", "content": [_parrafo("Primero."), _parrafo("Segundo.")]}
    doc, accion = pc.poner_en_doc(antes, pc.tabla_de_bloque(BLOQUE))
    assert accion == "añade" and [n["type"] for n in doc["content"]] == ["paragraph", "paragraph", "table"]
    assert len(antes["content"]) == 2                      # no cambia lo que recibe
    # La persona escribe después de la tabla y le da estilo; la pieza cambia y se vuelve a llevar.
    doc["content"].append(_parrafo("Tercero."))
    doc["content"][2]["attrs"]["estilo"] = "cebra"
    nueva = pc.tabla_de_bloque({**BLOQUE, "filas": [["Uno solo", "Su indicador"]]})
    doc2, accion2 = pc.poner_en_doc(doc, nueva)
    assert accion2 == "reemplaza" and [n["type"] for n in doc2["content"]] == ["paragraph", "paragraph", "table", "paragraph"]
    assert _textos(doc2["content"][2])[1:] == [["Uno solo", "Su indicador"]]
    assert doc2["content"][2]["attrs"] == {"estilo": "cebra", "titulo": "Objetivos e indicadores del proyecto"}
    assert doc2["content"][0] == antes["content"][0] and doc2["content"][3] == _parrafo("Tercero.")


def test_otra_tabla_con_otro_titulo_no_se_toca_y_una_parte_en_blanco_queda_solo_con_el_cuadro():
    otra = {"type": "table", "attrs": {"titulo": "Presupuesto"}, "content": []}
    doc, accion = pc.poner_en_doc({"type": "doc", "content": [otra]}, pc.tabla_de_bloque(BLOQUE))
    assert accion == "añade" and doc["content"][0] == otra and len(doc["content"]) == 2
    for vacio in (None, {}, {"type": "doc", "content": [{"type": "paragraph"}]}):
        doc, accion = pc.poner_en_doc(vacio, pc.tabla_de_bloque(BLOQUE))
        assert accion == "añade" and [n["type"] for n in doc["content"]] == ["table"]


def test_procede_en_una_parte_de_la_exposicion_en_calma():
    assert _motivo() == ""
    assert _motivo(grupo="final") == ""
    # Lo que guardó uno mismo hace un momento no estorba; un borrador igual a la versión tampoco es texto sin guardar.
    assert _motivo(actualizado_en=AHORA - timedelta(seconds=5), actualizado_por=7) == ""
    assert _motivo(borrador={"content": [_parrafo("Texto")], "type": "doc"}, borrador_en=AHORA - timedelta(hours=1)) == ""


def test_no_se_toca_lo_presentado_ni_la_formula_legal():
    for estado in ("presentado", "en_comision", "ley_publicada", "archivado", "retirado"):
        assert "ya se presentó o se cerró" in _motivo(estado_proyecto=estado)
    assert "fórmula legal" in _motivo(grupo="formula")


def test_por_turnos_rige_el_candado_de_siempre():
    hace_poco = AHORA - timedelta(minutes=1)
    assert "está escribiendo" in _motivo(colaboracion=False, editando_por=8, editando_desde=hace_poco)
    assert _motivo(colaboracion=False, editando_por=7, editando_desde=hace_poco) == ""       # la tiene quien la lleva
    assert _motivo(colaboracion=False, editando_por=8, editando_desde=AHORA - timedelta(days=2)) == ""   # candado caduco
    # Por turnos no hay borrador vivo: la calma del compartido no aplica.
    assert _motivo(colaboracion=False, actualizado_en=AHORA - timedelta(seconds=5)) == ""


def test_en_compartido_se_niega_si_hay_texto_sin_versionar_o_alguien_acaba_de_escribir():
    assert "todavía no se guardó" in _motivo(borrador={"type": "doc", "content": [_parrafo("Texto y más")]},
                                             borrador_en=AHORA - timedelta(hours=3))
    assert "hace un momento" in _motivo(borrador_en=AHORA - timedelta(seconds=pc.CALMA_PARA_PONER - 1))
    assert _motivo(borrador_en=AHORA - timedelta(seconds=pc.CALMA_PARA_PONER + 1)) == ""
    assert "acaba de guardar" in _motivo(actualizado_en=AHORA - timedelta(seconds=30), actualizado_por=8)


def test_proyectos_v1_ofrece_poner_bloque_y_las_simulaciones_no_piden_candado_de_fila():
    assert "poner_bloque" in pc.NOMBRES and callable(pc.PROYECTOS_V1.poner_bloque)
    # Sigue sin ofrecerse aprobar, presentar ni eliminar por la capacidad.
    assert not any("aprobar" in n or "presentar" in n or "eliminar" in n for n in pc.NOMBRES)
