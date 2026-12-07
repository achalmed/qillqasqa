"""tests/test_matriz.py — la matriz de seguimiento de «Mi área» (2026-10-30, servicios/matriz.py). Pruebas puras."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from types import SimpleNamespace  # noqa: E402

from qillqasqa.servicios import matriz  # noqa: E402
from qillqasqa.servicios.instituciones_destino import Indice  # noqa: E402

_CONTACTOS = [
    {"id": 1, "nombre": "Juan Pérez Quispe", "organizacion": "Sindicato de Obreros Municipales de Huamanga",
     "organizacion_siglas": "SOMH", "provincia": "Huamanga", "distrito": "Ayacucho", "institucion_id": None},
    {"id": 2, "nombre": "Ana Rojas", "organizacion": "Sindicato de Obreros Municipales de Huamanga",
     "organizacion_siglas": "SOMH", "provincia": "Huamanga", "distrito": "Ayacucho", "institucion_id": None},
    {"id": 3, "nombre": "Luis Huamán", "organizacion": "Frente de Defensa de Huanta", "organizacion_siglas": "FEDIH",
     "provincia": "Huanta", "distrito": "Huanta", "institucion_id": None},
    {"id": 4, "nombre": "Luis Huamán", "organizacion": "", "organizacion_siglas": "", "provincia": "", "distrito": "",
     "institucion_id": 10},
]
_C = matriz.Contactos.de(_CONTACTOS)
_FICHA = SimpleNamespace(id=10, nombre="Municipalidad Provincial de Huamanga", siglas="MPH", tipo="municipalidad_provincial",
                         nivel_gobierno="local", provincia="Huamanga", distrito="Ayacucho")
_IDX = Indice([(_FICHA.nombre, _FICHA.siglas)], fichas=[_FICHA])


def test_destinos_multiple_con_persona_y_organizacion_sola():
    campos = {"destinatario_nombre": "Señor Juan Pérez Quispe — Secretario general del SOMH\n"
                                     "Sindicato de Trabajadores CAS de la Municipalidad de Huamanga"}
    d = matriz.destinos(campos)
    assert [x.clave for x in d] == ["Señor Juan Pérez Quispe", "Sindicato de Trabajadores CAS de la Municipalidad de Huamanga"]
    assert d[0].nombre == "Juan Pérez Quispe" and d[0].cargo == "Secretario general del SOMH"
    assert d[1].nombre == "" and d[1].institucion.startswith("Sindicato")


def test_destinos_uno_solo_y_sin_nombre():
    uno = matriz.destinos({"destinatario_nombre": "Ana Rojas", "destinatario_cargo": "Secretaria de defensa",
                           "destinatario_institucion": "Sindicato de Obreros Municipales de Huamanga (SOMH)"})
    assert uno[0].clave == "Ana Rojas" and uno[0].institucion.endswith("(SOMH)")
    sin = matriz.destinos({"destinatario_institucion": "Frente de Defensa de Huanta"})
    assert sin[0].clave == matriz.SIN_NOMBRE and sin[0].nombre == ""
    assert matriz.destinos({}) == []


def test_contacto_por_nombre_sin_tildes_ni_tratamiento():
    d = matriz.Destino(clave="Sr. JUAN PEREZ QUISPE", nombre=matriz.sin_tratamiento("Sr. JUAN PEREZ QUISPE"))
    assert matriz.elegir_contacto(d, _C, "") == ([1], [])


def test_homonimos_se_resuelven_por_la_organizacion_o_quedan_como_candidatos():
    d = matriz.Destino(clave="Luis Huamán", nombre="Luis Huamán")
    assert matriz.elegir_contacto(d, _C, "fedih") == ([3], [])
    assert matriz.elegir_contacto(d, _C, "") == ([], [3, 4])


def test_organizacion_escrita_se_reconoce_por_los_contactos_y_por_el_directorio():
    assert matriz.organizacion_de_texto("SOMH", _C, _IDX)[:2] == ("Sindicato de Obreros Municipales de Huamanga", "SOMH")
    nombre, siglas, ficha = matriz.organizacion_de_texto("MUNICIPALIDAD PROVINCIAL DE HUAMANGA", _C, _IDX)
    assert (nombre, siglas, ficha) == ("Municipalidad Provincial de Huamanga", "MPH", _FICHA)


def test_organizacion_del_contacto_manda_sobre_su_institucion():
    assert matriz.organizacion_de_contacto(_CONTACTOS[0], _IDX, {10: _FICHA})[:2] == ("Sindicato de Obreros Municipales de Huamanga", "SOMH")
    assert matriz.organizacion_de_contacto(_CONTACTOS[3], _IDX, {10: _FICHA}) == ("Municipalidad Provincial de Huamanga", "MPH", _FICHA)


def test_estado_del_envio():
    assert matriz.estado_envio("BORRADOR", False, False, False) == "redaccion"
    assert matriz.estado_envio("FIRMADO", True, False, False) == "por_enviar"
    assert matriz.estado_envio("ENVIADO", True, False, False) == "enviado"
    assert matriz.estado_envio("ENVIADO", True, True, False) == "recibido"
    assert matriz.estado_envio("ARCHIVADO", True, True, True) == "respondido"


def test_cargo_por_destinatario_en_un_multiple():
    d = matriz.Destino(clave="Ana Rojas", nombre="Ana Rojas")
    assert matriz.tiene_cargo(d, [{"etiqueta": "Ana Rojas"}], 2)
    assert not matriz.tiene_cargo(d, [{"etiqueta": "Juan Pérez Quispe"}], 2)
    assert matriz.tiene_cargo(d, [{"etiqueta": ""}], 1)


def test_tipo_de_organizacion_con_el_tipo_de_sindicato():
    assert matriz.tipo_organizacion("Sindicato de Obreros Municipales", None, ["Obreros"]) == "Sindicato · Obreros"
    assert matriz.tipo_organizacion("Frente de Defensa de Huanta", None, []) == "Organización"
    assert matriz.tipo_organizacion("Municipalidad Provincial de Huamanga", _FICHA, []) == "Municipalidad"


def test_misma_organizacion():
    assert matriz.misma_organizacion(("", ""), ("Sindicato X", "SX"))
    assert matriz.misma_organizacion(("Sindicato de Obreros Municipales de Huamanga", ""), ("Sindicato de Obreros Municipales de Huamanga", "SOMH"))
    assert matriz.misma_organizacion(("", "somh"), ("Otro nombre", "SOMH"))
    assert not matriz.misma_organizacion(("Ministerio de Salud", ""), ("Gobierno Regional de Ayacucho", "GRA"))
    assert not matriz.misma_organizacion(("Ministerio de Salud", ""), ("", ""))


def test_lugar_de_la_organizacion_por_sus_integrantes():
    assert _C.lugares["somh"] == {"provincia": "Huamanga", "distrito": "Ayacucho"}
