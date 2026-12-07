"""Mociones de orden del día: las doce clases del STD, sus firmas mínimas y el maestro LaTeX (2026-10-26)."""
from qillqasqa.latex.generador import _maestro_mocion, proemio_mocion
from qillqasqa.servicios import mociones
from qillqasqa.tipos import TIPOS

CUERPO = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Que, hay un hecho;"}]}]}
INTERPELACION = "Pedidos de interpelación al Consejo de Ministros o ministros"


def test_las_doce_clases_del_std_estan_en_el_formulario():
    opciones = next(c for c in TIPOS["mocion"]["campos"] if c["clave"] == "tipo_mocion")["opciones"]
    assert len(opciones) == 12
    assert "Mociones de saludo" in opciones and "Pedido de vacancia presidencial" in opciones


def test_el_nombre_del_std_en_mayusculas_y_sin_tildes_casa():
    assert mociones.tipo_mocion("CENSURA AL CONSEJO DE MINISTROS O A MINISTROS")["literal"] == "d"
    assert mociones.tipo_mocion("CONFORMACION DE COMISIONES ESPECIALES")["literal"] == "b"


def test_firmas_minimas_sobre_130_diputados():
    assert mociones.firmas_minimas(INTERPELACION) == 20                       # 15 %
    assert mociones.firmas_minimas("Censura al Consejo de Ministros o a ministros") == 33   # 25 %
    assert mociones.firmas_minimas("Censura a la Mesa Directiva") == 20       # 15 %
    assert mociones.firmas_minimas("Pedido de vacancia presidencial") == 39   # 30 %
    assert mociones.firmas_minimas("Mociones de saludo") == 0


def test_aviso_de_firmas_cuenta_autores_y_adherentes_sin_repetir():
    campos = {"tipo_mocion": INTERPELACION, "autores": "A\nB", "adherentes": "B; C"}
    assert "exige al menos 20 firmas y tiene 3" in mociones.aviso_firmas(campos)
    campos["adherentes"] = "\n".join(f"D{i}" for i in range(18))
    assert mociones.aviso_firmas(campos) == ""


def test_los_acuerdos_pierden_el_ordinal_que_trae_el_texto():
    assert mociones.acuerdos("PRIMERO.- Invitar\nSegundo. Disponer\n3) Remitir\nPrimeramente algo") == [
        "Invitar", "Disponer", "Remitir", "Primeramente algo"]
    assert mociones.ordinal(0, 1) == "" and mociones.ordinal(1, 3) == "SEGUNDO"


def test_proemio_singular_y_plural():
    uno = proemio_mocion({"tipo_mocion": "Censura a la Mesa Directiva", "autores": "Ana Pérez",
                          "grupo": "Grupo Parlamentario X"}, "Diputada de la República", "Ana Pérez")
    assert uno.startswith("La diputada de la República que suscribe, ANA PÉREZ, integrante del Grupo Parlamentario X")
    assert "el literal e) del artículo 99" in uno and uno.endswith("presenta la siguiente moción de orden del día:")
    varios = proemio_mocion({"tipo_mocion": INTERPELACION, "autores": "A", "adherentes": "B", "grupo": "Multipartidario"})
    assert varios.startswith("Los diputados de la República que suscriben, integrantes de diversos grupos")
    assert "artículo 154" in varios
    # La de saludo, con la forma del modelo de la entidad (2026-10-27); el grupo puede venir del perfil.
    saludo = proemio_mocion({"tipo_mocion": "Mociones de saludo", "autores": "Ana Pérez"}, "", "", "Grupo Parlamentario X")
    assert saludo == ("El Diputado de la República ANA PÉREZ, integrante del Grupo Parlamentario X, con arreglo a lo "
                      "dispuesto en los artículos 99 y 100 del Reglamento de la Cámara de Diputados, formula la siguiente "
                      "moción de saludo:")


def test_maestro_de_la_mocion():
    tex = _maestro_mocion({"tipo_mocion": INTERPELACION, "asunto": "Interpelar al ministro", "autores": "A\nB",
                           "acuerdo": "Interpelar al ministro.\nRemitir el pliego.", "pliego": "I. Eje\n1. ¿Qué?"}, CUERPO)
    assert "\\documentclass{mocion}" in tex and "\\titulomocion{Moción de orden del día}" in tex
    assert "\\acuerdomocion{PRIMERO}{Interpelar al ministro.}" in tex
    assert "\\preguntapliego{¿Qué?}" in tex and "\\ejepliego{I. Eje}" in tex
    assert tex.count("\\firmadigital{") == 2
    assert "\\formulamocion{La Cámara de Diputados del Congreso de la República}" in tex
    # El número oficial lo da la Cámara: el maestro no imprime el MOC.
    assert "\\numerodocumento" not in tex


def test_la_de_saludo_lleva_su_titulo():
    tex = _maestro_mocion({"tipo_mocion": "Mociones de saludo", "acuerdo": "EXPRESAR SALUDOS.\nTRANSCRIBIR."}, CUERPO)
    assert "\\titulomocion{Moción de saludo}" in tex
    # Sin sumilla ni lugar y fecha; «La Cámara de Diputados:» con RESUELVE y «Artículo Primero.-».
    assert "\\sumillamocion" not in tex and "\\lugaryfechamocion" not in tex and "POR TANTO" not in tex
    assert "\\formulasaludo{La Cámara de Diputados}" in tex
    assert "\\articulosaludo{Primero}{EXPRESAR SALUDOS.}" in tex and "\\articulosaludo{Segundo}{TRANSCRIBIR.}" in tex
    assert "\\firmacentradamocion{" in tex
    uno = _maestro_mocion({"tipo_mocion": "Mociones de saludo", "acuerdo": "Saludar."}, CUERPO)
    assert "\\articulosaludo{Único}{Saludar.}" in uno


# --- la ruta de una moción (T5 del Taller, 2026-11-29) -------------------------------------------------------------

def _campos(**extra):
    base = {"tipo_mocion": "Pedidos de invitación a Consejo de Ministros o ministros para informar ante Pleno o comisiones",
            "asunto": "Invitación al ministro", "autores": "Diputada Prueba", "acuerdo": "INVITAR al ministro."}
    base.update(extra)
    return base


def test_los_pasos_de_una_mocion_van_de_la_clase_al_seguimiento():
    pasos = mociones.pasos_de_ruta(_campos(), estado="BORRADOR", numerada=False, con_cuerpo=True)
    claves = [p["clave"] for p in pasos]
    assert claves == ["clase", "considerandos", "acuerdos", "revision", "firmas", "numero", "presentacion", "seguimiento"]
    etapas = {p["clave"]: p["etapa"] for p in pasos}
    assert etapas["clase"] == "encargo" and etapas["acuerdos"] == "redaccion"
    assert etapas["firmas"] == "entrega" and etapas["seguimiento"] == "observacion"
    # Lo que ya está, hecho; lo que falta, pendiente.
    hechos = {p["clave"] for p in pasos if p["estado"] == "hecha"}
    assert {"clase", "considerandos", "acuerdos", "firmas"} <= hechos
    assert {"revision", "numero", "presentacion", "seguimiento"} & hechos == set()


def test_la_clase_que_exige_pliego_suma_su_paso_con_su_articulo():
    interpelacion = INTERPELACION
    pasos = mociones.pasos_de_ruta(_campos(tipo_mocion=interpelacion), estado="BORRADOR", numerada=False, con_cuerpo=True)
    pliego = next(p for p in pasos if p["clave"] == "pliego")
    assert pliego["estado"] == "pendiente" and "art. 154.a" in pliego["requisitos"][0]["fuente"]
    con = mociones.pasos_de_ruta(_campos(tipo_mocion=interpelacion, pliego="¿Por qué?"), estado="BORRADOR",
                          numerada=False, con_cuerpo=True)
    assert next(p for p in con if p["clave"] == "pliego")["estado"] == "hecha"


def test_las_firmas_dicen_cuántas_faltan_y_de_dónde_sale_el_mínimo():
    interpelacion = INTERPELACION   # 15 % de 130 = 20
    pasos = mociones.pasos_de_ruta(_campos(tipo_mocion=interpelacion), estado="BORRADOR", numerada=False, con_cuerpo=True)
    firmas = next(p for p in pasos if p["clave"] == "firmas")
    assert firmas["estado"] == "pendiente"
    assert "1 de las 20 firmas" in firmas["requisitos"][0]["texto"]
    assert firmas["requisitos"][0]["naturaleza"] == "oficial" and "154" in firmas["requisitos"][0]["fuente"]


def test_una_mocion_presentada_tiene_su_entrega_hecha():
    pasos = mociones.pasos_de_ruta(_campos(), estado="ENVIADO", numerada=True, con_cuerpo=True)
    por_clave = {p["clave"]: p for p in pasos}
    assert por_clave["numero"]["estado"] == "hecha" and por_clave["presentacion"]["estado"] == "hecha"
    assert por_clave["revision"]["estado"] == "hecha"
    # El seguimiento sigue abierto: hoy se lleva fuera de Qillqa, y la ruta lo dice en vez de callarlo.
    assert por_clave["seguimiento"]["estado"] == "pendiente"
