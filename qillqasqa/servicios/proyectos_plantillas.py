"""Plantillas de PROYECTO por tipo: partes del texto y fases del trabajo.

Son DATOS, no código: un tipo nuevo de proyecto (un informe, una moción)
se agrega aquí sin tocar la lógica. Del proyecto de ley:

  · PARTES = los componentes del esquema `proyecto-de-ley` del ecosistema
    (escritura/esquemas/proyecto-de-ley.tex: Reglamento de la Cámara de
    Diputados arts. 106-107 y Manual de Técnica Legislativa 2021, secs. VI y
    X), el mismo que
    exige la plantilla LaTeX del marco. Las claves coinciden con
    `\\componente{clave}` para que el PDF se genere desde estas partes.
  · FASES = el procedimiento (ver FASES_PL y docs/plataforma/), separadas en
    las que ocurren DENTRO de la entidad (interna) y las que se siguen en el
    Congreso tras presentarlo (congreso).
"""

from __future__ import annotations

# (clave, título, grupo, obligatoria)
#
# La exposición de motivos sigue, desde el 2026-11-18, el ORDEN DEL ARTÍCULO 106 del Reglamento de la Cámara de Diputados
# (el que usan los proyectos que el asesor presentó en noviembre de 2026, REC-2026-00229): I. Planteamiento del problema
# público; II. Evidencia; III. Objetivos generales y específicos; IV. Fundamentación; V. Antecedentes legislativos,
# investigaciones y fuentes; VI. Sectores comprendidos; VII. Normas que se modifican o derogan; VIII. Análisis
# costo-beneficio; IX. Impacto ambiental. Cuando el proyecto implica gasto, la Sentencia 158/2026 del Tribunal
# Constitucional (Exp. 00018-2023-PI/TC, f. 118.II) pide además X. Derechos económicos, sociales y culturales a
# garantizar; XI. Identificación expresa de la fuente de financiamiento; XII. Necesidades sociales básicas que se atienden.
# Las claves de siempre (fundamentos, antecedentes, efecto, costo-beneficio, ambiental, agenda) no cambian: son los
# marcadores del esquema LaTeX y de los proyectos ya escritos; las nuevas salen con su rótulo numerado, en su orden.
# La exposición sigue siendo OPCIONAL parte por parte (asesor, 2026-10-05: «el contenido varía según el tipo de PL»).
SECCIONES_PL: list[tuple[str, str, str, bool]] = [
    ("titulo", "Título de la ley", "formula", True),
    ("preliminar", "Título preliminar", "formula", False),
    ("sustantiva", "Parte sustantiva (articulado)", "formula", True),
    ("dcf", "Disposiciones complementarias finales", "formula", False),
    ("dct", "Disposiciones complementarias transitorias", "formula", False),
    ("dcm", "Disposiciones complementarias modificatorias", "formula", False),
    ("dcd", "Disposiciones complementarias derogatorias", "formula", False),
    # Lo que va tras el rótulo «EXPOSICIÓN DE MOTIVOS» y antes de la sección I, sin número (las siglas usadas, a qué
    # requisitos responden los rótulos): el proyecto de salud del 2026-11 lo trae.
    ("preambulo", "Nota preliminar (sin número)", "exposicion", False),
    ("problema", "Planteamiento del problema público", "exposicion", False),
    ("evidencia", "Evidencia que sustenta el problema", "exposicion", False),
    ("objetivos", "Objetivos generales y específicos", "exposicion", False),
    ("fundamentos", "Fundamentación de la iniciativa", "exposicion", False),
    ("antecedentes", "Antecedentes legislativos, investigaciones y fuentes utilizadas", "exposicion", False),
    ("sectores", "Sectores comprendidos", "exposicion", False),
    ("efecto", "Normas que se modifican o derogan", "exposicion", False),
    ("costo-beneficio", "Análisis costo-beneficio", "exposicion", False),
    ("ambiental", "Impacto ambiental", "exposicion", False),
    ("agenda", "Relación con la Agenda Legislativa y el Acuerdo Nacional", "exposicion", False),
    ("desc", "Derechos económicos, sociales y culturales a garantizar", "exposicion", False),
    ("financiamiento", "Identificación expresa de la fuente de financiamiento", "exposicion", False),
    ("necesidades", "Necesidades sociales básicas que se atienden", "exposicion", False),
    # No está en el Reglamento, pero el primer proyecto real (piloto 2026-10-01) la trae: «Conclusión de la
    # fundamentación». Opcional; el esquema del ecosistema la declara opcional desde el 2026-10-25.
    ("conclusion", "Conclusión de la fundamentación", "exposicion", False),
    ("comparativo", "Cuadro comparativo", "final", False),
    # Los listados que la ley invoca (beneficiarios, víctimas, padrones): cada anexo, en hoja propia con su rótulo.
    ("anexos", "Anexos", "final", False),
]

# Las partes con que un proyecto NO nace: se añaden desde «Partes» cuando el proyecto las necesita (la nota preliminar,
# la agenda, las tres de la Sentencia 158/2026 para un proyecto con gasto, la conclusión y los anexos).
OPCIONALES_PL = frozenset({"preambulo", "agenda", "desc", "financiamiento", "necesidades", "conclusion", "anexos"})

GRUPOS_PL = {
    "formula": "Fórmula legal",
    "exposicion": "Exposición de motivos",
    "final": "Complementos",
}

# Fuentes de las fases (vigentes desde el 27/07/2026):
#   RCD = Reglamento de la Cámara de Diputados, Res. Leg. 005-2025-2026-CR
#   RS  = Reglamento del Senado, Res. Leg. 006-2025-2026-CR
#   Const. = Constitución, texto de la Ley 31988 (bicameralidad)
#   MTL = Manual de Técnica Legislativa, 3.ª ed., 2021 (anterior a la
#         bicameralidad: buena práctica de forma, no norma vigente).
# Cada requisito es (texto, fuente[, naturaleza]): oficial (la norma), despacho
# (flujo interno) o buena_practica; si falta, se deduce de la fuente
# (servicios/proyectos.py::naturaleza_de). La interfaz no las mezcla.
RCD = "Reglamento de la Cámara de Diputados"
# Las dos normas de materia tributaria que el Taller comprueba desde el 2026-12-03; el verificador cita las
# mismas (`yachay/tecnica.py`, naturalezas `constitucion` y `codigo_tributario`).
CODIGO_TRIBUTARIO = "Código Tributario (TUO, D. S. 133-2013-EF), Norma VII del Título Preliminar"

FASES_PL: list[dict] = [
    # --- DENTRO DEL DESPACHO -------------------------------------------
    {
        "clave": "idea", "nombre": "Idea y encargo", "ambito": "interna",
        "descripcion": "Se define el problema público, quién lo trabaja y para cuándo.",
        "requisitos": [
            ("Problema público delimitado en una frase", "flujo de la entidad", "despacho"),
            ("Responsable y equipo asignados", "flujo de la entidad", "despacho"),
            # 2026-12-01: en el PL-2026-010 la búsqueda de duplicados se hizo (cinco búsquedas, 66 halladas,
            # 18 incluidas) y pasó dos días sin quedar escrita, porque el sitio donde se registra cuelga del
            # proyecto y esa búsqueda ocurre antes de que el proyecto exista. Queda como requisito de la fase
            # para que se pida, no como un trámite: el art. 107 manda rechazar de plano la iniciativa que
            # copia otros proyectos, así que buscar antes no es orden, es defensa.
            ("Búsqueda de duplicados registrada en la bitácora", f"{RCD}, art. 107", "despacho"),
        ],
    },
    {
        "clave": "investigacion", "nombre": "Investigación y evidencia", "ambito": "interna",
        "descripcion": "Evidencia del problema, antecedentes legislativos, normas vigentes y derecho comparado, con sus fuentes registradas.",
        "requisitos": [
            ("Evidencia que sustenta el problema", f"{RCD}, art. 106 b"),
            ("Antecedentes legislativos (proyectos y leyes previas)", f"{RCD}, art. 106 c"),
            ("Referencias a investigaciones o propuestas de terceros, sin omitirlas", f"{RCD}, art. 107"),
            # 2026-12-03, pedido de Edison: toda norma, ley, libro o investigación que se lea deja su rastro en
            # Ñawinchay por su procedimiento (glosa con su página impresa y su intención, volcada a la base de
            # lectura con origen `nawinchay`), y de ahí salen las fichas. En el PL-2026-010 el paso 2 sustituyó el
            # estudio y las fichas textuales por notas en markdown, y ese trabajo no quedó en ninguna parte
            # (`../qillqa/docs/plataforma/propuesta-taller-de-produccion.md` §9.3): el rastro es lo que lo evita.
            ("Cada norma, obra o investigación leída, glosada en Ñawinchay con su página y volcada a la base de lectura",
             "flujo de la entidad", "despacho"),
        ],
        "depende_de": ["idea"],
    },
    {
        "clave": "redaccion", "nombre": "Redacción", "ambito": "interna",
        "descripcion": "Fórmula legal y exposición de motivos, parte por parte.",
        "requisitos": [
            ("Sumilla o título", f"{RCD}, art. 106 a"),
            ("Problema público, evidencia, objetivos generales y específicos y exposición de motivos fundamentada", f"{RCD}, art. 106 b"),
            ("Sectores comprendidos", f"{RCD}, art. 106 d"),
            ("Cuadros y figuras con número, título y fuente (APA 7); las cifras, con su fuente primaria", "buena práctica (APA 7, caps. 7 y 8)", "buena_practica"),
            # 2026-12-03, pedido de Edison: «si no hay data en datafw, no tenemos por qué citar». Una cifra se cita
            # desde un paquete publicado de Data Studio (`estudio@vN#indicador`), que es el que la trae con su año,
            # su unidad, su documento y su método; si el dato no está, se implementa allá antes de escribir, y no se
            # toma de una nota de prensa ni de un cálculo suelto. El costo fiscal de un beneficio tributario sale
            # de `gastos-tributarios-peru`.
            ("Cada cifra citada desde un paquete publicado de Data Studio, no de una nota de prensa ni de un cálculo suelto",
             "flujo de la entidad", "despacho"),
            ("Normas que se modifican o derogan, con precisión de artículos", f"{RCD}, art. 106 e"),
            ("Análisis costo-beneficio: actores, efectos monetarios y no monetarios, impacto económico, presupuestal y ambiental", f"{RCD}, art. 106 f"),
            ("Relación con la Agenda Legislativa y el Acuerdo Nacional", "buena práctica (MTL 2021, cap. X)"),
            # 2026-12-03, leída la Norma VII antes del proyecto de derogatoria de exoneraciones. Son CINCO cosas
            # concurrentes, y la propia norma las llama «condición esencial para la evaluación y aprobación de la
            # propuesta legislativa». La ley que OTORGA una exoneración tiene que acreditarlas; la que la DEROGA se
            # funda en el espejo: que no se cumplieron, que el costo fiscal no compró lo que prometía o que el plazo
            # ya caducó. En los dos casos se escribe en esta fase, y en los dos la fuente es la misma.
            ("Si es materia de exoneraciones, incentivos o beneficios tributarios: objetivo y alcances, efecto sobre la "
             "legislación nacional, costo fiscal estimado con el ingreso alternativo, sustento de que es más eficaz y "
             "eficiente que la opción de gasto público, y evaluación de que no genera competencia desigual",
             CODIGO_TRIBUTARIO + ", inciso a (requisitos concurrentes)", "oficial"),
        ],
        "depende_de": ["investigacion"],
    },
    {
        "clave": "revision", "nombre": "Revisión técnico-legislativa", "ambito": "interna",
        "descripcion": "Revisión de forma, de técnica legislativa y de las causales de rechazo de plano.",
        "requisitos": [
            ("No crea ni aumenta gasto público", f"{RCD}, art. 107"),
            # 2026-11-18: el proyecto de salud del asesor (REC-2026-00229) se diseña conforme a esta sentencia.
            ("Si implica gasto en derechos sociales: coordinación con el Ejecutivo, fuente de financiamiento identificada, informe de "
             "sostenibilidad fiscal pedido a las comisiones, gasto prioritario en necesidades básicas y desarrollo progresivo",
             "Sentencia 158/2026 del Tribunal Constitucional (Exp. 00018-2023-PI/TC), f. 118.II"),
            # 2026-11-30, leído el artículo: el inciso b es categórico («deben contener la lista de los beneficiarios»);
            # el «cuando corresponda» del Reglamento es para el régimen penitenciario de las amnistías, no para la lista.
            ("Incluye la lista de los beneficiarios (en las amnistías, con el régimen penitenciario de quienes beneficia)",
             f"{RCD}, art. 107 b"),
            ("No copia otros proyectos", f"{RCD}, art. 107 c"),
            # El último párrafo del art. 107: lo que una ley expresa del Congreso exija para presentar una proposición
            # se rechaza de plano igual que los requisitos del Reglamento.
            ("Cumple los requisitos que alguna ley expresa del Congreso exija para esta materia", f"{RCD}, art. 107, último párrafo"),
            # El art. 106, último párrafo, y el art. 137 remiten a «los criterios de calidad y técnica legislativa»: la
            # forma no es un consejo. El verificador del Taller aplica las reglas mecánicas de la Guía rápida.
            ("Técnica legislativa: estructura, numeración, disposiciones y lenguaje, pasadas por el verificador",
             f"{RCD}, art. 106, último párrafo; MTL 2021, caps. VI y X"),
            ("Autoevaluación del primer pilar del Índice de Calidad Legislativa: problema público con evidencia, objetivos, "
             "análisis costo-beneficio, vínculo con políticas priorizadas y análisis del marco normativo",
             "Manual de Calidad Legislativa (Congreso, 1.ª ed., 2025), IV.4"),
            # 2026-12-03, leído el art. 79 en su texto vigente (Ley 31988, la del Congreso bicameral): el informe se
            # pide para la ley «referida a» beneficios o exoneraciones, sin distinguir entre concederlos y retirarlos,
            # así que a una derogatoria le pesa igual que a la que los otorga. Y se pide ANTES de presentar: es
            # condición de la aprobación, no un trámite de la comisión.
            ("Si es materia de beneficios o exoneraciones tributarias: informe previo del Ministerio de Economía y "
             "Finanzas, pedido antes de presentar; su aprobación necesita más de la mitad del número legal de miembros "
             "de cada cámara", "Constitución, art. 79, tercer párrafo (modificado por la Ley 31988)"),
            # El art. 74 cierra con que no surte efecto la norma tributaria dictada en violación suya: una vigencia mal
            # puesta no es un defecto de forma, deja la ley sin efecto. El verificador del Taller lo comprueba sobre el
            # texto (regla «vigencia_tributaria»); aquí consta como lo que es, una causal.
            ("Si toca un tributo de periodicidad anual: la vigencia fijada al 1 de enero del año siguiente al de su "
             "publicación", "Constitución, art. 74, últimos párrafos"),
        ],
        "depende_de": ["redaccion"],
    },
    {
        "clave": "aprobacion", "nombre": "Aprobación del autor", "ambito": "interna",
        "descripcion": "El diputado aprueba la versión final; desde aquí el texto queda congelado.",
        "requisitos": [("Versión final aprobada por el autor", "flujo de la entidad", "despacho")],
        "depende_de": ["revision"],
    },
    {
        "clave": "respaldo", "nombre": "Respaldo del grupo parlamentario", "ambito": "interna",
        "descripcion": "Firmas de los miembros del grupo y certificación del vocero; adhesiones de otros diputados.",
        "requisitos": [
            ("Firmas de no menos de cinco miembros del grupo parlamentario (o la mitad si el grupo tiene menos de cinco)", f"{RCD}, art. 107"),
            ("Certificación del vocero o de quien lo reemplace", f"{RCD}, art. 107"),
            # Práctica observada en los PL 2026-2031 del SPLEY (2026-10-01): el vocero
            # firma digitalmente el mismo PDF, bajo «Certificación del vocero del grupo».
            ("Firma digital (ReFirma, RENIEC) del autor, de los adherentes y del vocero en el mismo PDF", "práctica de la Cámara (PL 2026-2031 en el SPLEY)", "buena_practica"),
            ("Adhesiones de otros diputados", "buena práctica (MTL 2021, cap. X)"),
        ],
        "depende_de": ["aprobacion"],
    },
    {
        "clave": "presentacion", "nombre": "Presentación y registro", "ambito": "interna",
        "descripcion": "Se presenta por el Sistema de Trámite Documentario de la Cámara; la Oficialía Mayor verifica los "
                       "requisitos, lo registra con número y lo publica.",
        "requisitos": [
            # 2026-11-30, de la «Guía rápida: Presentación de proposiciones legislativas»: la presentación es
            # íntegramente digital por el Sistema de Trámite Documentario de la intranet, no por una mesa de partes.
            ("Registrado en el Sistema de Trámite Documentario como «PROYECTO DE LEY», con el título, el autor principal, "
             "los diputados adherentes y el directivo portavoz del grupo", f"{RCD}, arts. 111 y 97"),
            ("Archivo principal y anexos adjuntos en el sistema, sin marcar su firma digital ahí (el PDF ya va firmado)",
             "Guía rápida: Presentación de proposiciones legislativas (Congreso, 2026)", "buena_practica"),
            ("Número de registro único y estado «ENVIADO» comprobado en el sistema", f"{RCD}, art. 112"),
        ],
        "depende_de": ["respaldo"],
    },
    # --- EN EL CONGRESO (seguimiento) ------------------------------------
    {
        "clave": "decreto", "nombre": "Decreto de envío a comisión", "ambito": "congreso",
        "descripcion": "El Oficial Mayor lo deriva a una o dos comisiones (el orden fija la prelación).",
        "requisitos": [("Decreto de envío: fecha, número y comisiones", f"{RCD}, art. 113")],
        "depende_de": ["presentacion"],
    },
    {
        "clave": "comision", "nombre": "Estudio en comisión", "ambito": "congreso",
        "descripcion": "Admisibilidad, pedidos de opinión a entidades, sesiones. Plazo: 60 días hábiles.",
        "requisitos": [
            ("Pedidos de opinión y opiniones recibidas", f"{RCD}, art. 135"),
            ("Sustentación del autor ante la comisión, si se solicita", "flujo de la entidad", "despacho"),
        ],
        "depende_de": ["decreto"],
    },
    {
        "clave": "dictamen", "nombre": "Dictamen y publicación", "ambito": "congreso",
        "descripcion": "Dictamen (mayoría, minoría o unanimidad) y su publicación en el portal 7 días calendario antes del Pleno.",
        "requisitos": [
            ("Dictamen aprobado", f"{RCD}, arts. 136-139"),
            ("Publicado 7 días calendario (salvo exoneración)", f"{RCD}, art. 104 c"),
        ],
        "depende_de": ["comision"],
    },
    {
        "clave": "pleno", "nombre": "Pleno de la Cámara de Diputados", "ambito": "congreso",
        "descripcion": "Agenda de la Junta de Portavoces, debate y votación (sin «cargo a redacción»).",
        "requisitos": [
            ("En agenda del Pleno", f"{RCD}, art. 33"),
            ("Aprobado en el Pleno", f"{RCD}, arts. 76-77"),
        ],
        "depende_de": ["dictamen"],
    },
    {
        "clave": "senado", "nombre": "Revisión en el Senado", "ambito": "congreso",
        "descripcion": "Remisión en 15 días hábiles; una comisión del Senado (90 días hábiles), dictamen, Pleno.",
        "requisitos": [
            ("Remitido al Senado con el expediente completo", f"Const. art. 105; {RCD}, art. 148"),
            ("Revisado por el Senado", "Reglamento del Senado, arts. 110-116 y 148-151"),
        ],
        "depende_de": ["pleno"],
    },
    {
        "clave": "promulgacion", "nombre": "Autógrafa y promulgación", "ambito": "congreso",
        "descripcion": "Autógrafa al Presidente de la República: 15 días para promulgar u observar.",
        "requisitos": [
            ("Autógrafa remitida", "Reglamento del Senado, art. 148"),
            ("Promulgada u observada", f"Const. art. 108; {RCD}, arts. 151-152"),
        ],
        "depende_de": ["senado"],
    },
    {
        "clave": "publicacion", "nombre": "Publicación en El Peruano", "ambito": "congreso",
        "descripcion": "La ley rige desde el día siguiente de su publicación, salvo disposición contraria.",
        "requisitos": [("Ley publicada", "Const. art. 109")],
        "depende_de": ["promulgacion"],
    },
]

PLANTILLAS: dict[str, dict] = {
    "proyecto_de_ley": {
        "nombre": "Proyecto de ley",
        "prefijo": "PL",
        "secciones": SECCIONES_PL,
        "opcionales": OPCIONALES_PL,
        "grupos": GRUPOS_PL,
        "fases": FASES_PL,
    },
}
