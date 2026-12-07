"""tests/test_reemplazo_foto_sr.py — reemplazar una foto del informe de la semana por otra (2026-10-22): la nueva toma
el lugar y las menciones de la vieja (servicios/semanas_sr.py). Sin base de datos."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import semanas_sr as sr  # noqa: E402


def test_las_menciones_del_informe_pasan_a_la_nueva():
    informe = {"foto_portada": "F-001", "foto_evidencia": "F-009",
               "cronicas": [{"foto": "F-001", "galeria": ["F-002", "F-001"], "relato": "Se ve en F-001."}]}
    nuevo = sr.citar_otra_foto(informe, "F-001", "F-050")
    assert nuevo["foto_portada"] == "F-050"
    assert nuevo["cronicas"][0]["foto"] == "F-050"
    assert nuevo["cronicas"][0]["galeria"] == ["F-002", "F-050"]
    assert nuevo["cronicas"][0]["relato"] == "Se ve en F-001."
    assert nuevo["foto_evidencia"] == "F-009"


def test_la_nueva_entra_con_lo_de_la_vieja_si_le_falta():
    sale, entra = sr.datos_del_reemplazo(
        {"id": "F-001", "actividad": "A-02", "pie": "Reunión en Huanta", "estado": "publica", "seleccion": True},
        {"id": "F-050", "actividad": None, "pie": "", "estado": "revisar", "seleccion": False},
    )
    assert sale["seleccion"] is False and sale["pie"] == "Reunión en Huanta"
    assert entra == {"id": "F-050", "actividad": "A-02", "pie": "Reunión en Huanta", "estado": "publica", "seleccion": True}
