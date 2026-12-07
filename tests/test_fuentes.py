"""backend/tests/test_fuentes.py — fuentes enlazadas por clave estable (paso 4.6, 2026-10-01)."""
import os
import sqlite3

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:y@127.0.0.1/z")
os.environ.setdefault("JWT_SECRET", "prueba")

from qillqasqa.servicios import fuentes as f  # noqa: E402


def _bases(tmp_path):
    cal = tmp_path / "metadata.db"
    c = sqlite3.connect(cal)
    c.executescript(
        "CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT, pubdate TEXT);"
        "CREATE TABLE authors (id INTEGER PRIMARY KEY, name TEXT);"
        "CREATE TABLE books_authors_link (book INTEGER, author INTEGER);"
        "INSERT INTO books VALUES (7, 'Manual de Técnica Legislativa', '2021-01-01');"
        "INSERT INTO authors VALUES (1, 'Congreso de la República');"
        "INSERT INTO books_authors_link VALUES (7, 1);"
    )
    c.commit()
    c.close()
    dfw = tmp_path / "catalogo.sqlite"
    c = sqlite3.connect(dfw)
    c.executescript(
        "CREATE TABLE resultados (estudio TEXT, version TEXT, fecha TEXT, titulo TEXT, n_indicadores INTEGER);"
        "INSERT INTO resultados VALUES ('contexto-macro-peru', 'v1', '2026-09-08', 'Contexto macroeconómico', 5);"
    )
    c.commit()
    c.close()
    return {"calibre": cal, "datafw": dfw}


def test_claves_reconocidas():
    for clave in ("calibre:10086", "datafw:contexto-macro-peru@v1", "datafw:x@v2#pbi", "qillqa:doc:272", "zotero:ABCD1234"):
        assert f.es_clave(clave), clave
    for texto in ("Ley 30424", "calibre:", "datafw:x", "qillqa:doc:abc", "calibre:1; DROP"):
        assert not f.es_clave(texto), texto
    assert f.documento_id("qillqa:doc:272") == 272 and f.documento_id("calibre:1") is None


def test_la_evidencia_de_yachay_y_la_glosa_se_reconocen_pero_aqui_no_se_resuelven():
    """2026-12-02 (propuesta del Taller §9.7): un tema, un escenario, una ficha, un pasaje del acervo y una glosa
    están detrás de un módulo con permisos, así que aquí solo se RECONOCEN; quien dice lo que son es la API con la
    sesión y el rol de quien mira."""
    for clave in ("inteligencia:tema:12", "inteligencia:escenario:7", "inteligencia:ficha:84",
                  "inteligencia:unidad:1902", "inteligencia:idea:5", "lectura:glosa:3f9a1c0b7d4e2a86"):
        assert f.es_clave(clave), clave
        assert f.resolver(clave, {"calibre": None, "datafw": None}) is None, clave
    assert f.yachay_id("inteligencia:escenario:7") == ("escenario", 7)
    assert f.yachay_id(" inteligencia:unidad:1902 ") == ("unidad", 1902)
    assert f.yachay_id("lectura:glosa:3f9a1c0b7d4e2a86") is None and f.yachay_id("calibre:7") is None
    assert f.glosa_uid("lectura:glosa:3f9a1c0b7d4e2a86") == "3f9a1c0b7d4e2a86"
    assert f.glosa_uid("inteligencia:tema:12") == ""
    # El accesor de la idea, que nació antes, dice lo mismo que la familia.
    from qillqasqa.servicios.proyectos_contrato import id_de_idea

    assert id_de_idea("inteligencia:idea:5") == 5 and f.yachay_id("inteligencia:idea:5") == ("idea", 5)
    # Ni una cosa que Yachay no tiene, ni un uid que la base de lectura no acuñaría (es token_hex(8), en minúscula).
    for texto in ("inteligencia:nota:3", "inteligencia:tema:", "inteligencia:tema:x", "lectura:glosa:3F9A1C0B7D4E2A86",
                  "lectura:glosa:3f9a1c0b", "lectura:glosa:3f9a1c0b7d4e2a867", "lectura:glosa:zzzzzzzzzzzzzzzz"):
        assert not f.es_clave(texto), texto


def test_resuelve_biblioteca_y_datos(tmp_path):
    b = _bases(tmp_path)
    r = f.resolver("calibre:7", b)
    assert r == {"origen": "Biblioteca", "titulo": "Manual de Técnica Legislativa", "detalle": "Congreso de la República, 2021"}
    r = f.resolver("datafw:contexto-macro-peru@v1#pbi", b)
    assert r["titulo"] == "Contexto macroeconómico" and "indicador pbi" in r["detalle"]
    assert f.resolver("calibre:8", b) is None  # no existe: se verá la clave
    # Sin la base a mano (otra máquina, Docker), la fuente sigue valiendo.
    assert f.resolver("calibre:7", {"calibre": None, "datafw": None}) is None


def test_ruta_con_espacio_y_almohadilla(tmp_path):
    carpeta = tmp_path / "datafw #1"
    carpeta.mkdir()
    b = _bases(carpeta)
    assert f.resolver("calibre:7", b)["titulo"] == "Manual de Técnica Legislativa"


def test_zotero_con_cita_apa_sin_repetir_autores(monkeypatch):
    """2026-11-16 (toda fuente en APA 7): con la cita de Zotero, la lista muestra la referencia entera; el detalle
    queda en la clave y el archivo (autores y año ya van en la cita). Sin cita, como antes."""
    from qillqasqa import puertos

    obra = {"titulo": "Técnica legislativa", "autores": ["Pérez, J."], "anio": "2020", "citekey": "perez2020",
            "calibre_id": None, "cita": "Pérez, J. (2020). Técnica legislativa. Fondo Editorial."}
    monkeypatch.setattr(puertos, "obra", lambda _k: dict(obra))
    r = f.resolver("zotero:ABCD1234", {})
    assert r["cita"] == obra["cita"] and r["detalle"] == "@perez2020"
    monkeypatch.setattr(puertos, "obra", lambda _k: {**obra, "cita": ""})
    r = f.resolver("zotero:ABCD1234", {})
    assert r["cita"] == "" and r["detalle"] == "Pérez, J., 2020 · @perez2020"
