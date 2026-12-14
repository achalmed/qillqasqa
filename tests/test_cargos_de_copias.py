"""tests/test_cargos_de_copias.py — el cargo de recepción de cada persona con copia (2026-11-08,
servicios/copias.py y servicios/adjuntos.py). Pruebas puras."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import adjuntos, copias  # noqa: E402

# Tres copias: la del Oficial Mayor (no devuelve cargo) y dos que sí.
CON_COPIA = "\n".join([
    "Señor:", "Juan Ejemplo Uno", "Oficial Mayor de la Cámara de Diputados",
    "Señora:", "Ana Ejemplo Dos", "Directora Regional de Educación",
    "Señor:", "Luis Ejemplo Tres", "Defensor del Pueblo",
])


def test_las_dos_excepciones_no_devuelven_cargo():
    assert not copias.devuelve_cargo("Oficial Mayor de la Cámara de Diputados")
    assert not copias.devuelve_cargo("OFICIALÍA MAYOR")
    assert not copias.devuelve_cargo("Presidente de la Mesa Directiva de la Cámara de Diputados")
    assert not copias.devuelve_cargo("Presidenta de la Mesa Directiva")
    assert not copias.devuelve_cargo("Presidente del Congreso de la República")
    # Las demás copias sí, aunque se parezcan.
    assert copias.devuelve_cargo("Presidente de la Comisión de Educación")
    assert copias.devuelve_cargo("Presidente de la Cámara de Comercio de Huamanga")
    assert copias.devuelve_cargo("Directora Regional de Educación")
    assert copias.devuelve_cargo("")


def test_con_cargo_lista_cada_copia_con_su_clave():
    lista = copias.con_cargo(CON_COPIA)
    assert [c["clave"] for c in lista] == ["Juan Ejemplo Uno", "Ana Ejemplo Dos", "Luis Ejemplo Tres"]
    assert [c["devuelve_cargo"] for c in lista] == [False, True, True]
    assert lista[1]["cargo"] == "Directora Regional de Educación"
    assert copias.con_cargo("") == []


def test_estado_cargos_dos_por_recibir_y_uno_recibido():
    assert sum(c["pendiente"] for c in copias.estado_cargos(CON_COPIA, [])) == 2
    cargo = {"id": 7, "etiqueta": "ana ejemplo dos", "fecha": "2026-11-08", "nombre": "CR-OF-0001-2026-2027_Ana.pdf"}
    estado = copias.estado_cargos(CON_COPIA, [cargo])
    assert [c["pendiente"] for c in estado] == [False, False, True]
    assert estado[1]["cargo_recepcion"] == cargo
    assert estado[0]["cargo_recepcion"] is None  # el Oficial Mayor no tiene ni espera cargo


def test_el_cargo_de_una_copia_quitada_queda_suelto():
    viejo = {"id": 9, "etiqueta": "Persona Que Ya No Está", "fecha": "", "nombre": "x.pdf"}
    bueno = {"id": 10, "etiqueta": "Luis Ejemplo Tres", "fecha": "", "nombre": "y.pdf"}
    assert copias.cargos_sueltos(CON_COPIA, [viejo, bueno]) == [viejo]


def test_los_cargos_de_copia_no_cuentan_como_constancia_del_destinatario():
    # `por_categoria` los pone en «copias»: las constancias solo miran «recepciones».
    c = {"recepciones": [], "envios": [], "copias": [{"id": 1, "etiqueta": "Ana Ejemplo Dos", "fecha": ""}]}
    assert adjuntos.constancias(c, 1) == 0
    assert adjuntos.cubiertos(c, 1) == 0


def test_el_cargo_de_copia_hallado_en_la_carpeta_se_reconoce_por_su_nombre():
    campos = {"destinatario_nombre": "María Destinataria", "con_copia": CON_COPIA}
    assert adjuntos.copia_del_archivo("CR-OF-0001-2026-2027_Ana-Ejemplo-Dos", campos) == "Ana Ejemplo Dos"
    assert adjuntos.copia_del_archivo("CR-OF-0001-2026-2027_Maria-Destinataria", campos) is None
    assert adjuntos.copia_del_archivo("CR-OF-0001-2026-2027_Otra-Persona", campos) is None
    assert adjuntos.copia_del_archivo("CR-OF-0001-2026-2027", campos) is None


def test_el_nombre_del_cargo_de_copia_lleva_a_la_persona():
    from types import SimpleNamespace

    from qillqasqa.servicios import nombres

    assert nombres.PREFIJO["recepcion_copia"] == nombres.PREFIJO["recepcion"]
    doc = SimpleNamespace(tipo="oficio", numero=1, periodo="2026-2027", campos={"asunto": "Prueba"}, serie=None)
    assert nombres.derivado(doc, "recepcion_copia", "Ana Ejemplo Dos") == "CR-OF-0001-2026-2027_Ana-Ejemplo-Dos.pdf"


def test_los_destinatarios_para_la_mesa_de_partes_traen_las_copias():
    from types import SimpleNamespace

    from qillqasqa.servicios import documentos_contrato

    d = SimpleNamespace(id=1, tipo="oficio", numero=1, periodo="2026-2027", estado="ENVIADO", origen="qillqa", serie=None,
                        campos={"destinatario_nombre": "María Destinataria", "destinatario_cargo": "Alcaldesa",
                                "con_copia": CON_COPIA, "asunto": "Prueba"})
    r = documentos_contrato._destinatarios(d)
    assert r["destinatarios"] == ["María Destinataria — Alcaldesa"]
    assert r["copias"][1] == "Ana Ejemplo Dos — Directora Regional de Educación"


def test_sin_cc_ninguna_copia_espera_cargo():
    """Un documento que sale sin c.c. (`fmt_copia_mostrar='no'`) conserva su campo de copias, pero no entrega a nadie de
    él (2026-12-11): ninguna copia espera cargo, y uno ya subido a una de ellas se sigue viendo como suelto."""
    campos = {"con_copia": CON_COPIA, "fmt_copia_mostrar": "no"}
    assert copias.del_documento({"con_copia": CON_COPIA}) == CON_COPIA
    assert copias.del_documento(campos) == "" and copias.del_documento(None) == ""
    subido = [{"id": 7, "etiqueta": "Ana Ejemplo Dos", "fecha": "2026-12-11", "nombre": "CR.pdf"}]
    texto = copias.del_documento(campos)
    assert copias.estado_cargos(texto, subido) == []
    assert copias.cargos_sueltos(texto, subido) == subido
