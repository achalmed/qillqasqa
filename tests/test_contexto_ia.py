"""El documento que Qillqa pega debajo del prompt de revisión: el bloque actual (servicios/contexto_ia.py)."""
import yaml

from qillqasqa.servicios.contexto_ia import bloque_actual, tipo_documental


def test_el_bloque_actual_se_lee_como_el_formato():
    campos = {
        "destinatario_nombre": "Nombre Apellido\nOtra Persona",
        "destinatario_cargo": "Ministro de Economía y Finanzas",
        "asunto": "Pedido de informe",
        "referencia": "Oficio N° 735-2026/CEN SUTEP",
        "vacio": "",
    }
    datos = yaml.safe_load(bloque_actual("oficio_multiple", campos, "Primer párrafo.\n\n- uno\n- dos"))
    assert datos["tipo"] == "documento-administrativo" and datos["version"] == 1
    assert datos["tipo_documental"] == "oficio_multiple"
    assert datos["destinatario_nombre"] == ["Nombre Apellido", "Otra Persona"]
    assert datos["referencia"] == ["Oficio N° 735-2026/CEN SUTEP"]
    assert datos["cuerpo"].startswith("Primer párrafo.\n\n- uno")
    assert "vacio" not in datos and "con_copia" not in datos


def test_un_tipo_propio_cae_en_su_familia():
    assert tipo_documental("oficio_bancada") == "oficio"
    assert tipo_documental("memorando_multiple") == "memorando"
    assert tipo_documental("isr") == "oficio"


def test_los_destinos_del_seguimiento():
    """Cada destinatario y cada copia con su clave (2026-11-12): el seguimiento de cada uno es independiente."""
    from types import SimpleNamespace

    from qillqasqa.servicios.contexto_ia import destinos, lineas_actuaciones, lineas_destinos

    campos = {"destinatario_nombre": "Juan Pérez Rojas", "destinatario_cargo": "Gobernador Regional",
              "destinatario_institucion": "Gobierno Regional de Valle Alto",
              "con_copia": "Señora:\nAna Quispe Huamán\nDirectora Regional de Educación"}
    lista = destinos(campos)
    assert [(d["clave"], d["rol"]) for d in lista] == [("Juan Pérez Rojas", "destinatario"), ("Ana Quispe Huamán", "copia")]
    cargo = SimpleNamespace(etiqueta="Ana Quispe Huamán", categoria="recepcion_copia", fecha_recepcion="2026-11-11", medio="mesa_partes")
    lineas = lineas_destinos(lista, [cargo])
    assert "sin cargo todavía" in lineas[0] and "cargo del 11/11/2026 en mesa de partes" in lineas[1]
    varios = destinos({"destinatario_nombre": "Ana Ríos — Alcaldesa\nLuis Soto — Alcalde"})
    assert [d["clave"] for d in varios] == ["Ana Ríos", "Luis Soto"]
    acts = lineas_actuaciones([{"fecha": "2026-11-12", "clase": "recepcion", "texto": "Recepcionado", "destino": "Ana Quispe Huamán",
                                "codigo": "2026-0017518", "confirmada": False},
                               {"fecha": "2026-11-11", "clase": "nota", "texto": "retirada", "retirada": True}])
    assert acts == ["- 2026-11-12 · recepcion · Recepcionado (destino «Ana Quispe Huamán» · código 2026-0017518 · por confirmar)"]


def test_la_linea_del_plazo_registrado():
    from qillqasqa.servicios.contexto_ia import linea_plazo

    assert linea_plazo({}) == ""
    assert linea_plazo({"activo": True}) == "- activado a mano: 15 días hábiles desde la recepción (la fecha del cargo)"
    assert linea_plazo({"norma": "TUO de la Ley 27806", "articulo": "11, literal b", "dias": 10, "desde": "2026-09-22",
                        "vence": "2026-10-06"}) == "- TUO de la Ley 27806 11, literal b: 10 días hábiles desde 2026-09-22 vence 2026-10-06"
    assert linea_plazo({"activo": False}).startswith("- desactivado")
