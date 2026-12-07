"""El ESPACIO PERSONAL (2026-11-18, Edison: «solo yo debo tener acceso… no mezclar… los demás no deben por qué
enterarse»): servicios/personal.py, el filtro en la raíz y lo que nunca sale. Puras, sin base: el filtro se mira en el
SQL que emite el ORM contra una base en memoria (la tabla no existe; basta con ver la consulta)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import qillqasqa.db  # noqa: F401  (instala el filtro, como al arrancar)
from qillqasqa import eventos
from qillqasqa.latex.generador import numero_completo
from qillqasqa.modelos import Adjunto, Documento, Evento
from qillqasqa.servicios import personal, visibilidad


@pytest.fixture
def dueno(monkeypatch):
    monkeypatch.setenv("QILLQA_DUENO_PERSONAL", "dueno")
    monkeypatch.delenv("YACHAY_DUENO_TRABAJOS_PERSONALES", raising=False)


@pytest.fixture
def dentro(dueno):
    """La petición dentro del espacio personal, y fuera al terminar."""
    marca = personal.MODO.set(True)
    yield
    personal.MODO.reset(marca)


def cuenta(nombre: str, rol: str = "administrador", uid: int = 1):
    return SimpleNamespace(id=uid, nombre_usuario=nombre, rol=rol)


def sql_de(consulta) -> str:
    """El SQL que el ORM manda a la base para `consulta` (la tabla no existe en memoria: solo se mira la consulta)."""
    motor = create_engine("sqlite://")
    visto: list[str] = []
    event.listen(motor, "before_cursor_execute", lambda *a: visto.append(a[2]))
    with Session(motor) as s:
        try:
            s.execute(consulta)
        except OperationalError:
            pass
    return visto[-1]


# --- el dueño ---------------------------------------------------------------------------------------------------


def test_solo_el_dueno(dueno):
    assert personal.es_dueno(cuenta("dueno"))
    assert personal.es_dueno(cuenta("  Dueno "))
    assert not personal.es_dueno(cuenta("otra"))
    assert not personal.es_dueno(SimpleNamespace(id=2, rol="administrador"))   # sin nombre de cuenta


def test_sin_dueno_nadie(monkeypatch):
    monkeypatch.delenv("QILLQA_DUENO_PERSONAL", raising=False)
    monkeypatch.delenv("YACHAY_DUENO_TRABAJOS_PERSONALES", raising=False)
    assert not personal.es_dueno(cuenta(""))
    assert not personal.es_dueno(cuenta("admin"))


def test_cae_en_el_dueno_de_yachay(monkeypatch):
    monkeypatch.delenv("QILLQA_DUENO_PERSONAL", raising=False)
    monkeypatch.setenv("YACHAY_DUENO_TRABAJOS_PERSONALES", "dueno")
    assert personal.es_dueno(cuenta("dueno"))


def test_entrar_solo_con_cabecera_y_dueno(dueno):
    marca = personal.MODO.set(False)
    try:
        assert not personal.entrar(cuenta("otra"), "personal") and not personal.en_espacio()
        assert not personal.entrar(cuenta("dueno"), None) and not personal.en_espacio()
        assert not personal.entrar(cuenta("dueno"), "despacho") and not personal.en_espacio()
        assert personal.entrar(cuenta("dueno"), "Personal") and personal.en_espacio()
    finally:
        personal.MODO.reset(marca)


# --- el filtro en la raíz ---------------------------------------------------------------------------------------


def test_fuera_del_espacio_lo_personal_no_existe():
    for consulta in (select(Documento), select(Documento.id), select(func.count(Documento.id)),
                     select(Documento).where(Documento.id == 7)):
        sql = sql_de(consulta).lower()
        assert "personal is 0" in sql or "personal is false" in sql, sql


def test_dentro_del_espacio_solo_lo_personal(dentro):
    sql = sql_de(select(Documento)).lower()
    assert "personal is 1" in sql or "personal is true" in sql, sql


def test_lo_que_cuelga_de_un_documento_tambien(dentro):
    for modelo in (Evento, Adjunto):
        sql = sql_de(select(modelo)).lower()
        assert "personal is 1" in sql or "personal is true" in sql, (modelo, sql)


def test_las_tablas_marcadas():
    nombres = {c.__tablename__ for c in personal._MARCADAS}
    assert {"documentos", "eventos", "adjuntos", "papelera_documentos", "versiones_documento", "comentarios",
            "actuaciones", "envios_documento"} <= nombres


def test_lo_nuevo_dentro_nace_personal(dentro):
    """El oyente de `before_insert` marca la fila (se llama como lo haría el flush)."""
    from sqlalchemy import inspect

    fila = Evento()
    mapper = inspect(Evento)
    mapper.dispatch.before_insert(mapper, None, inspect(fila))
    assert fila.personal is True


# --- visibilidad ------------------------------------------------------------------------------------------------


def _doc(**k) -> Documento:
    base = dict(id=9, personal=True, oculto=False, privado=False, numero=3, estado="GENERADO", creado_por=1,
                responsable_id=None, origen="qillqa")
    base.update(k)
    return Documento(**base)


def test_un_documento_personal_solo_lo_ve_su_dueno(dueno):
    doc = _doc()
    assert visibilidad.visible_para(doc, cuenta("dueno"))
    assert not visibilidad.visible_para(doc, cuenta("otra", rol="administrador", uid=1))   # ni siendo su autor de id
    assert not visibilidad.es_publico(doc)
    assert visibilidad.puede_privar(doc, cuenta("dueno"))[0] is False


# --- nada sale --------------------------------------------------------------------------------------------------


def test_dentro_no_sale_ningun_evento(dentro, monkeypatch):
    llamados: list = []

    async def guardar(*a, **k):
        llamados.append(a)

    monkeypatch.setattr(eventos, "guardar", guardar)
    sesion = SimpleNamespace(add=lambda x: llamados.append(x))
    asyncio.run(eventos.emitir(sesion, "documento.numerado", "doc:9", {}))
    asyncio.run(eventos.conciliar(sesion, {}, 1))
    eventos.avisar(sesion, 5, "Le encargaron…", documento_id=9)
    assert llamados == []


def test_dentro_no_se_escribe_en_otros_modulos(dentro, monkeypatch):
    import tiqsi.modulo

    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda nombre: f"modulo:{nombre}")
    assert personal.opcional("agenda.v1") is None
    assert personal.opcional("tareas.v1") is None
    assert personal.opcional("recibidos.v1") is None
    assert personal.opcional("directorio.v1") == "modulo:directorio.v1"


def test_fuera_los_modulos_siguen_igual(monkeypatch):
    import tiqsi.modulo

    monkeypatch.setattr(tiqsi.modulo, "opcional", lambda nombre: f"modulo:{nombre}")
    assert personal.opcional("agenda.v1") == "modulo:agenda.v1"


# --- la serie propia y los nombres -------------------------------------------------------------------------------


def test_serie_y_numero_personales():
    assert personal.serie_de("SOL") == "PSOL"
    assert personal.periodo_de("2026-11-18") == "2026"
    cfg = dict(personal.identidad_numero(), sin_siglas=True)
    assert numero_completo(1, "2026", "DESPACHO-CD/CRP", "Solicitud", cfg) == "Solicitud N.° 0001-2026"
    assert numero_completo(None, "2026", "DESPACHO-CD/CRP", "Solicitud", cfg) == "Solicitud S/N-2026"


def test_nombre_de_la_carpeta_personal():
    assert (personal.nombre_base("PSOL", 1, "2026-11-18", "SOLICITO: Rendir el examen de quechua", 4)
            == "20261118_psol_0001_rendir_el_examen_de_quechua")
    assert personal.nombre_base("PSOL", None, "2026-11-18", "", 7) == "20261118_psol_borrador0007_documento"


def test_exordio_con_huecos_a_la_vista():
    assert "[DNI]" in personal.exordio({"autor": "Nombre Apellido"})
    assert "Nombre Apellido" in personal.exordio({"autor": "Nombre Apellido"})


def test_metadata_sin_nada_del_despacho():
    lineas = "\n".join(personal.metadata())
    for orden in ("\\sinmembrete", "\\sinpieinstitucional", "\\sinmarcaagua", "\\setmeta{sello}{no}"):
        assert orden in lineas


# --- Mi archivo -------------------------------------------------------------------------------------------------


@pytest.fixture
def archivo(tmp_path: Path, monkeypatch):
    raiz = tmp_path / "personal"
    (raiz / "01-identidad").mkdir(parents=True)
    (raiz / "01-identidad" / "20200101_dni.pdf").write_bytes(b"%PDF")
    (raiz / "09-2fa-vault").mkdir()
    (raiz / "09-2fa-vault" / "codigos.txt").write_text("x")
    (raiz / "CLAUDE.md").write_text("guía")
    (raiz / ".oculto").write_text("x")
    afuera = tmp_path / "afuera.txt"
    afuera.write_text("fuera")
    (raiz / "01-identidad" / "enlace").symlink_to(afuera)
    monkeypatch.setenv("QILLQA_PERSONAL_DIR", str(raiz))
    return raiz


def test_mi_archivo_lista_sin_la_boveda(archivo):
    assert [c["nombre"] for c in personal.resumen()] == ["01-identidad"]
    nombres = [e["nombre"] for e in personal.listar("01-identidad")["entradas"]]
    assert "20200101_dni.pdf" in nombres


@pytest.mark.parametrize("ruta", ["09-2fa-vault", "09-2fa-vault/codigos.txt", "../afuera.txt", "01-identidad/../../afuera.txt",
                                  ".oculto", "CLAUDE.md", "01-identidad/enlace", "/etc/passwd", "no-existe"])
def test_mi_archivo_no_deja_salir(archivo, ruta):
    with pytest.raises(personal.FueraDelArchivo):
        personal.resolver(ruta)


def test_mi_archivo_busca_por_nombre(archivo):
    assert [e["nombre"] for e in personal.buscar("DNI")] == ["20200101_dni.pdf"]
    assert personal.buscar("codigos") == []   # la bóveda no se busca


def test_lo_personal_vive_en_el_archivo_personal(archivo):
    assert personal.raiz_documentos("2026-11-18", "solicitudes") == archivo / "06-documentos-y-tramites" / "solicitudes" / "2026"


def test_una_carpeta_movida_se_reencuentra(archivo):
    nueva = personal.raiz_documentos("2026-11-18", "cartas") / "20261118_pcarta_0001_x"
    nueva.mkdir(parents=True)
    vieja = archivo / "06-solicitudes-y-declaraciones" / "2026" / "20261118_pcarta_0001_x"
    assert personal.reanclar(vieja, "2026-11-18", "cartas") == nueva
    perdida = archivo / "otra" / "20261118_pcarta_0002_y"
    assert personal.reanclar(perdida, "2026-11-18", "cartas") == perdida


def test_sin_archivo_personal_no_hay_donde_guardar(monkeypatch):
    monkeypatch.delenv("QILLQA_PERSONAL_DIR", raising=False)
    monkeypatch.delenv("PERSONAL_DIR", raising=False)
    with pytest.raises(RuntimeError):
        personal.raiz_documentos()


# --- la declaración jurada (2026-11-18) ----------------------------------------------------------------------------


def test_la_declaracion_jurada_solo_existe_dentro(dueno):
    from qillqasqa.tipos import lista_tipos

    assert "declaracion_jurada" not in {t["codigo"] for t in lista_tipos()}
    marca = personal.MODO.set(True)
    try:
        assert "declaracion_jurada" in {t["codigo"] for t in lista_tipos()}
    finally:
        personal.MODO.reset(marca)


def test_la_declaracion_jurada_nace_con_su_advertencia(monkeypatch):
    monkeypatch.setattr(personal, "datos_perfil", lambda: {"autor": "Nombre Apellido", "dni": "00000000"})
    texto = str(personal.cuerpo_inicial("declaracion_jurada"))
    assert "declaro bajo juramento" in texto and "artículo 438 del Código Penal" in texto and "[domicilio]" in texto


def test_el_maestro_de_la_declaracion():
    from qillqasqa.latex.generador import _MAESTROS

    tex = _MAESTROS["declaracion-jurada"]({"titulo": "", "fecha": "2026-11-18"}, {"type": "doc", "content": []})
    assert "\\documentclass" in tex and "{declaracion-jurada}" in tex and "\\titulodeclaracion{Declaración jurada}" in tex


def test_sin_perfil_nunca_el_del_despacho(archivo, tmp_path):
    """Sin «Mis datos», la carpeta recibe un perfil con huecos a la vista: el marco nunca cae en el de la entidad."""
    carpeta = tmp_path / "doc"
    carpeta.mkdir()
    assert personal.copiar_perfil(carpeta) is False
    texto = (carpeta / personal.PERFIL).read_text(encoding="utf-8")
    assert "[nombres y apellidos]" in texto and "\\setmeta{autor}" in texto and "\\setmeta{siglas}{}" in texto


def test_los_anexos_de_siempre(archivo):
    assert personal.leer_anexos() == []
    filas = personal.guardar_anexos([{"etiqueta": " Copia  del DNI ", "ruta": "01-identidad/20200101_dni.pdf"}])
    assert filas == [{"etiqueta": "Copia del DNI", "ruta": "01-identidad/20200101_dni.pdf", "existe": True}]
    (archivo / "01-identidad" / "20200101_dni.pdf").unlink()
    assert personal.leer_anexos()[0]["existe"] is False


@pytest.mark.parametrize("ruta", ["09-2fa-vault/codigos.txt", "../afuera.txt", "01-identidad"])
def test_un_anexo_nunca_sale_del_archivo(archivo, ruta):
    with pytest.raises(personal.FueraDelArchivo):
        personal.guardar_anexos([{"etiqueta": "x", "ruta": ruta}])


def test_firmas_configurables_solo_en_documentos_personales():
    import json

    from qillqasqa.latex.generador import generar_maestro

    campos = {
        "fmt_firma_personal": "no",
        "fmt_firmantes_personales": json.dumps([
            {"nombre": "Ana & Luz", "detalle": "Representante", "dni": "12345678"},
            {"nombre": "Diego", "detalle": "87654321"},
            {"nombre": " "},
        ]),
        "anexo": "Copia simple",
    }
    cuerpo = {"type": "doc", "content": []}
    maestro = generar_maestro("solicitud", campos, cuerpo, personal=True)
    assert r"\bloquefirma" not in maestro
    assert r"ANA \& LUZ" in maestro
    assert all(texto in maestro for texto in ("Representante", "DIEGO", "Copia simple", "DNI N.° 12345678", "DNI N.° 87654321"))
    assert maestro.count(r"\rule{0.85\linewidth}") == 2

    con_perfil = generar_maestro("solicitud", {**campos, "fmt_firma_personal": "si"}, cuerpo, personal=True)
    assert r"\bloquefirma" in con_perfil and "DIEGO" in con_perfil

    institucional = generar_maestro("solicitud", campos, cuerpo)
    assert r"\bloquefirma" in institucional and "DIEGO" not in institucional
    sin_firmas = generar_maestro("solicitud", {"fmt_firma_personal": "no"}, cuerpo, personal=True)
    assert r"\bloquefirma" not in sin_firmas and r"\rule{0.85\linewidth}" not in sin_firmas


def test_solicitud_personal_acerca_fecha_y_usa_distancia_de_firmas():
    from qillqasqa.latex.generador import generar_maestro

    campos = {
        "fmt_firma_personal": "no",
        "fmt_firma_espacio": "0.5cm",
        "fmt_firmantes_personales": '[{"nombre":"Firmante de prueba"}]',
    }
    cuerpo = {"type": "doc", "content": []}
    for clase in ("solicitud", "declaracion-jurada"):
        personal = generar_maestro(clase, campos, cuerpo, personal=True)
        assert r"\vfill" not in personal
        assert r"\addvspace{0.5cm}" in personal
        assert personal.index(r"\lugaryfecha") < personal.index("FIRMANTE DE PRUEBA")
        institucional = generar_maestro(clase, campos, cuerpo)
        assert r"\vfill" in institucional
        assert r"\bloquefirma[2.0cm]" in institucional
