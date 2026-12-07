"""tests/test_documentos_de_contacto.py — lo enviado a una persona o a una institución del Directorio
(servicios/documentos_de_contacto.py, 2026-11-14): por el número de su ficha, por el vínculo a mano y, de respaldo, por el
nombre sin tildes, mayúsculas ni tratamiento; como destinatario o con copia, también en un oficio a varios. Sin base de
datos. Uso: .venv/bin/python -m pytest -q tests/test_documentos_de_contacto.py
"""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import documentos_de_contacto as dc  # noqa: E402
from qillqasqa.servicios.instituciones_destino import Indice  # noqa: E402

ANA = "Ana María Quispe Rojas"


def test_el_nombre_sin_tildes_ni_tratamiento_y_con_primer_nombre_y_apellido():
    assert dc.misma_persona("Sra. ANA MARÍA QUISPE ROJAS", ANA)
    assert dc.misma_persona("Ing. Ana Quispe", ANA)                 # primer nombre y primer apellido
    assert dc.misma_persona("Ana María Quispe Rojas de Pérez", ANA)
    assert not dc.misma_persona("Mariana Quispe", ANA)              # palabras enteras
    assert not dc.misma_persona("Ana Rojas", ANA)                   # el primer apellido es Quispe
    assert not dc.misma_persona("", ANA)
    assert not dc.misma_persona("Ana", "Ana")                       # una sola palabra no basta
    assert dc.claves_de_nombre("Dr. Juan Carlos Pérez García") == ["juan", "perez"]


def test_destinataria_por_el_numero_de_su_ficha():
    campos = {"destinatario_nombre": "Ana Quispe", "destinatario_persona_id": "7", "destinatario_persona_texto": "Ana Quispe"}
    assert dc.de_persona(campos, {}, 7, ANA) == ("destinatario", "ficha")
    # El número de OTRA ficha (un homónimo) gana al nombre.
    assert dc.de_persona(campos, {}, 8, ANA) is None
    # Si el texto cambió desde que se eligió, el número ya no vale y se reconoce por el nombre.
    cambiado = {**campos, "destinatario_nombre": "Ana María Quispe Rojas"}
    assert dc.de_persona(cambiado, {}, 8, ANA) == ("destinatario", "nombre")


def test_con_copia_y_en_un_oficio_a_varios():
    multiple = {"destinatario_nombre": "Luis Huamán Torres — Alcalde\nSra. Ana Quispe Rojas — Directora",
                "con_copia": "Señor:\nPedro Soto Lima\nGerente"}
    assert dc.de_persona(multiple, {}, 3, ANA) == ("destinatario", "nombre")
    assert dc.de_persona(multiple, {}, 4, "Pedro Soto Lima") == ("copia", "nombre")
    assert dc.de_persona(multiple, {}, 5, "Rosa Pari Mamani") is None
    # Destinataria y además con copia: cuenta como destinataria.
    doble = {"destinatario_nombre": "Ana Quispe Rojas", "con_copia": "Señora:\nAna Quispe Rojas\nDirectora"}
    assert dc.de_persona(doble, {}, 3, ANA) == ("destinatario", "nombre")


def test_el_vinculo_a_mano_de_la_matriz():
    multiple = {"destinatario_nombre": "Ana Quispe — Directora\nSindicato de Obreros"}
    assert dc.de_persona(multiple, {"Sindicato de Obreros": [9]}, 9, "Rosa Pari Mamani") == ("destinatario", "vinculo")
    # Vinculado a mano a otro contacto: el nombre ya no lo atribuye a esta persona.
    assert dc.de_persona(multiple, {"Ana Quispe": [2]}, 3, ANA) is None
    assert dc.de_persona(multiple, {"Ana Quispe": [3]}, 3, ANA) == ("destinatario", "vinculo")


def test_la_institucion_por_numero_por_nombre_por_siglas_y_por_el_cargo():
    idx = Indice([("Municipalidad Provincial de Huanta", "MPH"), ("Dirección Regional de Educación de Ayacucho", "DREA")])
    por_numero = {"destinatario_nombre": "Luis Huamán", "destinatario_institucion": "Municipalidad Provincial de Huanta",
                  "destinatario_institucion_id": "4", "destinatario_institucion_texto": "Municipalidad Provincial de Huanta"}
    assert dc.de_institucion(por_numero, 4, "Municipalidad Provincial de Huanta", "MPH", idx) == ("destinatario", "ficha")
    assert dc.de_institucion(por_numero, 5, "Municipalidad Provincial de Huanta", "MPH", idx) is None   # otra ficha
    escrita = {"destinatario_nombre": "Luis Huamán", "destinatario_institucion": "MUNICIPALIDAD PROVINCIAL DE HUANTA"}
    assert dc.de_institucion(escrita, 4, "Municipalidad Provincial de Huanta", "MPH", idx) == ("destinatario", "nombre")
    siglas = {"destinatario_nombre": "Luis Huamán", "destinatario_institucion": "MPH"}
    assert dc.de_institucion(siglas, 4, "Municipalidad Provincial de Huanta", "MPH", idx) == ("destinatario", "nombre")
    # El cargo se vuelve institución, en una línea de un oficio a varios.
    multiple = {"destinatario_nombre": "Luis Huamán — Alcalde de la Municipalidad Provincial de Huanta\nAna Quispe — Directora"}
    assert dc.de_institucion(multiple, 4, "Municipalidad Provincial de Huanta", "MPH", idx) == ("destinatario", "nombre")
    # Con copia a la entidad.
    copia = {"destinatario_nombre": "Luis Huamán", "destinatario_institucion": "Municipalidad Provincial de Huanta",
             "con_copia": "Señor:\nDirector de la Dirección Regional de Educación de Ayacucho (DREA)"}
    assert dc.de_institucion(copia, 6, "Dirección Regional de Educación de Ayacucho", "DREA", idx) == ("copia", "nombre")
    assert dc.de_institucion(copia, 7, "Gobierno Regional de Ayacucho", "GRA", idx) is None


def test_un_valor_en_lista_no_rompe_la_lectura():
    # Un script guardó listas el 2026-10-26: se leen como una línea por elemento.
    campos = {"destinatario_nombre": ["Ana Quispe Rojas — Directora", "Luis Huamán — Alcalde"], "con_copia": ["Señor:", "Pedro Soto"]}
    assert dc.de_persona(campos, {}, 3, ANA) == ("destinatario", "nombre")


# --- el contrato: «documentos.v1».de_destinatario (sobre filas, sin base) ----------------------------------------------

from types import SimpleNamespace  # noqa: E402

from qillqasqa.servicios import documentos_contrato as contrato  # noqa: E402


def _doc(i, fecha, estado="ENVIADO", numero=1, tipo="oficio", vinculos=None, **campos):
    return SimpleNamespace(id=i, tipo=tipo, estado=estado, numero=numero, origen="qillqa", vinculos=vinculos or {},
                           campos={"fecha": fecha, "asunto": f"Asunto {i}\ncon salto", **campos}, creado_en=None)


def test_el_contrato_lista_lo_enviado_del_mas_nuevo_al_mas_viejo(monkeypatch):
    monkeypatch.setattr(contrato, "hay", lambda contrato_: False)   # sin anfitrión: la fecha, solo ISO
    monkeypatch.setattr(contrato, "breve", lambda d: {"id": d.id, "numero": f"OF-{d.id}", "estado": d.estado, "asunto": d.campos["asunto"]})
    docs = [
        _doc(1, "2026-10-01", destinatario_nombre="Ana Quispe Rojas"),
        _doc(2, "2026-11-02", destinatario_nombre="Luis Huamán", con_copia="Señora:\nAna Quispe\nDirectora"),
        _doc(3, "2026-11-03", destinatario_nombre="Pedro Soto Lima"),                       # a otra persona
        _doc(4, "2026-11-04", estado="ARCHIVADO", numero=None, destinatario_nombre="Ana Quispe"),   # descartado
        _doc(5, "2026-11-05", tipo="recibido_externo", destinatario_nombre="Ana Quispe"),    # tipo que no existe: no es externo
        _doc(6, "2026-11-06", destinatario_nombre="Ana Quispe"),                            # oculto para quien mira
    ]
    ver = lambda d: d.id != 6  # noqa: E731
    filas = contrato.enviados_a(docs, persona={"id": 3, "nombre": ANA}, ver=ver)
    assert [(f["id"], f["rol"], f["por"]) for f in filas] == [(5, "destinatario", "nombre"), (2, "copia", "nombre"), (1, "destinatario", "nombre")]
    assert filas[0]["fecha"] == "2026-11-05" and filas[0]["numero"] == "OF-5"
    assert "\n" not in filas[0]["asunto"]                                                  # una sola línea
    assert contrato.enviados_a(docs) == []                                                 # sin persona ni institución, nada
    assert "de_destinatario" in contrato.NOMBRES and "de_destinatario" in dir(contrato.DOCUMENTOS_V1)


def test_el_contrato_por_institucion(monkeypatch):
    monkeypatch.setattr(contrato, "hay", lambda contrato_: False)
    monkeypatch.setattr(contrato, "breve", lambda d: {"id": d.id, "numero": f"OF-{d.id}", "estado": d.estado, "asunto": "x"})
    idx = Indice([("Municipalidad Provincial de Huanta", "MPH")])
    docs = [_doc(1, "2026-10-01", destinatario_nombre="Luis Huamán", destinatario_institucion="MPH"),
            _doc(2, "2026-10-02", destinatario_nombre="Luis Huamán", destinatario_institucion="Gobierno Regional de Ayacucho")]
    filas = contrato.enviados_a(docs, institucion={"id": 4, "nombre": "Municipalidad Provincial de Huanta", "siglas": "MPH"}, idx=idx)
    assert [f["id"] for f in filas] == [1]


# --- el relleno del número de la ficha -------------------------------------------------------------------------------

def test_el_relleno_solo_pone_lo_que_el_texto_dice_sin_duda():
    personas = dc.indice_de_personas([{"id": 3, "nombre": ANA}, {"id": 4, "nombre": "Luis Huamán"}, {"id": 5, "nombre": "Luis Huaman"},
                                      {"id": 6, "nombre": "Pedro"}])
    insts = dc.indice_de_instituciones([{"id": 9, "nombre": "Municipalidad Provincial de Huanta", "siglas": "MPH"}])
    idx = Indice([("Municipalidad Provincial de Huanta", "MPH")])
    r = dc.relleno({"destinatario_nombre": "Sra. Ana María Quispe Rojas", "destinatario_institucion": "MPH"}, personas, insts, idx)
    assert r == {"destinatario_persona_id": "3", "destinatario_persona_texto": "Sra. Ana María Quispe Rojas",
                 "destinatario_institucion_id": "9", "destinatario_institucion_texto": "MPH"}
    assert dc.relleno({"destinatario_nombre": "Luis Huamán"}, personas, insts, idx) == {}          # dos fichas: duda
    assert dc.relleno({"destinatario_nombre": "Ana Quispe"}, personas, insts, idx) == {}           # no es el nombre entero
    assert dc.relleno({"destinatario_nombre": "Ana María Quispe Rojas\nLuis Huamán"}, personas, insts, idx) == {}   # varios
    puesto = {"destinatario_nombre": ANA, "destinatario_persona_id": "8", "destinatario_persona_texto": "otro"}
    assert dc.relleno(puesto, personas, insts, idx) == {}                                           # ya tiene número
    # La institución como destinataria, sin persona.
    assert dc.relleno({"destinatario_nombre": "Municipalidad Provincial de Huanta"}, personas, insts, idx) == {
        "destinatario_institucion_id": "9", "destinatario_institucion_texto": "Municipalidad Provincial de Huanta"}
