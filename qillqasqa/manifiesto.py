"""Los manifiestos de Qillqasqa: Gestión documental, Proyectos de ley, Semana de representación y (2026-11-19) las Hojas, en un
repositorio (fase 10.2b, Q6a, 2026-10-21; antes en app/plataforma.py). Son los mismos para Qillqa y para Qillqasqa sola
(app/qillqasqa_sola.py), como el de la Mesa de Partes.

- Gestión documental («documentos»): redactar, numerar, compilar, firmar y la bandeja; ofrece «documentos.v1» y
  «relaciones.v1»; su bandeja de salida es la de los tres (servicios/qillqasqa_eventos.py) y su `preparar`, la de su
  base (servicios/qillqasqa_db.py); la bitácora es suya y escucha «bitacora.nueva».
- Proyectos de ley («proyectos»): ofrece «proyectos.v1» y el catálogo legislativo («catalogos.v1»).
- Semana de representación («representacion»): ofrece «semanas.v1»; sus fotos son las de la Mediateca («medios.v2»),
  que aprovecha: sola, la semana se registra e informa sin banco de fotos.
"""
from __future__ import annotations

from tiqsi import Manifiesto

from qillqasqa.api import actuaciones as api_actuaciones
from qillqasqa.api import (
    adjuntos, ajustes, colab, copias, documentos, emisores, envios, estadisticas, etiquetas, heredados, incorporacion, informes_sr, matriz,
    proyectos, semanas_sr, seguimiento, sync, territorio, tipos,
)
from qillqasqa.api import hojas as api_hojas
from qillqasqa.api import mesa as api_mesa
from qillqasqa.api import personal as api_personal
from qillqasqa.api import puerta_firma as api_puerta
from qillqasqa.api import referencias as api_referencias
from qillqasqa.api import reemplazo as api_reemplazo
from qillqasqa.servicios import bitacora, documentos_contrato, proyectos_contrato
from qillqasqa import db as qillqasqa_db
from qillqasqa import eventos as qillqasqa_eventos
from qillqasqa.servicios import relaciones_contrato, resolutores_documentales, semanas_contrato
from qillqasqa.servicios import unidas

VERSION = "0.1.0"


async def _saludos_aniversario(_anfitrion) -> None:
    """Las mociones de saludo por aniversario de distrito, cada hora (2026-10-27)."""
    from qillqasqa.servicios import saludos_aniversario

    await saludos_aniversario.bucle()

DOCUMENTOS = Manifiesto(
    id="documentos", nombre="Gestión documental", version=VERSION, contrato="^0.1",
    routers=[
        colab.router, tipos.router, documentos.router, seguimiento.router, heredados.router, incorporacion.router,
        adjuntos.router, adjuntos.router_lote, sync.router, estadisticas.router, copias.router,
        api_referencias.router, api_referencias.router_asociaciones, api_actuaciones.router,
        # El apoyo para presentar un documento PROPIO en la mesa de partes de otra entidad (antes con Recibidos).
        api_mesa.router,
        # Sus ajustes (formato por tipo, bandeja, STD, Formato Word, notas normativas; Qillqasqa Q3c).
        ajustes.router,
        # Quién emite: el despacho y las organizaciones que usan sus plantillas (2026-10-29).
        emisores.router,
        # Las etiquetas de los documentos: prioridad, actividad, tipo de sindicato… (2026-10-29).
        etiquetas.router,
        # La matriz de seguimiento de «Mi área»: a quién se envió cada documento y a quién falta (2026-10-30).
        matriz.router,
        # Enviar por WhatsApp, correo o en físico, con el mensaje que prepara el sistema (2026-10-31).
        envios.router, envios.router_ajustes,
        # El espacio personal de UNA cuenta (2026-11-18): su perfil y «Mi archivo»; solo para su dueño.
        api_personal.router,
        # La puerta de firma (2026-12-11): firmar en otra laptop con un código temporal. Su cara pública no pide
        # sesión: pide el código (api/puerta_firma.py).
        api_puerta.router, api_puerta.router_publico,
        # Los documentos de una reunión reemplazada por otra, desde la ficha del evento (2026-12-15): reescribir,
        # archivar el borrador de otro asunto, el oficio que precisa lo ya entregado.
        api_reemplazo.router,
    ],
    # No se apaga: no tiene prefijos en el registro de módulos encendibles (servicios/modulos.py).
    prefijos=(),
    necesita=("identidad.v1",),
    # «calendario.v1»: los días hábiles del Perú para los plazos de respuesta (2026-10-22; sin él, solo fines de semana).
    # «vinculos.v1» y «agenda.v1»: la reunión del documento en la Agenda, para el mensaje de envío (2026-10-31).
    aprovecha=("directorio.v1", "pegado.v1", "mapa.v1", "credenciales.v1", "etiquetas.v1", "biblioteca.v1", "calendario.v1",
               "vinculos.v1", "agenda.v1",
               # La respuesta a lo recibido (actuaciones, seguimiento, relaciones, la sincronía) y la tarea del seguimiento
               # (se usaban sin declararse; auditoría de integraciones, 2026-11-12).
               "recibidos.v1", "tareas.v1",
               # El aviso del chat y de Telegram a la vista al enviar a revisión (2026-11-17).
               "redaccion.v1",
               # Las normas que cita lo que se redacta, con su vigencia y sus estudios (2026-11-14, servicios/normas_citadas.py).
               "normas.v1"),
    resolutores={"documento": resolutores_documentales.resolver_documento},
    ofrece={"documentos.v1": documentos_contrato.DOCUMENTOS_V1,
            # El grafo de relaciones (lo que cita y lo que responde a qué; antes del núcleo, Punku P1b; Q4c).
            "relaciones.v1": relaciones_contrato.RELACIONES_V1},
    # Lo que Qillqasqa cuenta y avisa sale por su bandeja (Q4a): la de los tres módulos, declarada una vez.
    bandeja=qillqasqa_eventos.bandeja(), al_arrancar=[qillqasqa_db.preparar],
    # Lo que se hace solo (se ve y se apaga en la página de distritos): las mociones de saludo por aniversario.
    tareas=[_saludos_aniversario],
    # La bitácora es suya (Q4b): lo que anotan la plataforma y la Mesa de Partes llega por «bitacora.nueva».
    eventos={"bitacora.nueva": [bitacora.desde_bus],
             # El Directorio unió fichas repetidas (2026-11-12): las reglas de copia y los envíos pasan a la que quedó.
             "directorio.unidas": [unidas.al_unidas]},
)

PROYECTOS = Manifiesto(
    id="proyectos", nombre="Proyectos de ley", version=VERSION, contrato="^0.1",
    routers=[proyectos.router], prefijos=("/api/proyectos",),
    necesita=("identidad.v1",),
    # «normas.v1»: el mismo proyecto en el Congreso, con su estado y su enlace (2026-11-12, servicios/congreso.py).
    # «cuadernos.v1»: el título vivo de la idea de ley de la que nació un proyecto (2026-11-15, proyectos_contrato.py).
    # «rutas.v1»: la ruta del proyecto compuesta por el mismo catálogo que la de un escrito (2026-11-28, api/proyectos.py).
    # «evidencia.v1»: lo que es hoy la evidencia que una fuente del proyecto nombra, el estudio, el escenario de costo,
    # la ficha, el pasaje del acervo y la glosa, con el rol real de quien mira (2026-12-02, api/proyectos.py).
    aprovecha=("normas.v1", "cuadernos.v1", "rutas.v1", "evidencia.v1"),
    resolutores={"proyecto": resolutores_documentales.resolver_proyecto},
    ofrece={"proyectos.v1": proyectos_contrato.PROYECTOS_V1,
            # El catálogo legislativo (las comisiones del chat; antes del núcleo; Qillqasqa Q4c).
            "catalogos.v1": proyectos_contrato.CATALOGOS_V1},
)

REPRESENTACION = Manifiesto(
    id="representacion", nombre="Semana de representación", version=VERSION, contrato="^0.1",
    routers=[informes_sr.router, semanas_sr.router_pegar, semanas_sr.router, territorio.router],
    prefijos=("/api/semanas", "/api/informes-sr"),
    # «agenda.v1»: lo agendado que pasa solo a la Semana (servicios/semana_agenda.py; declarado el 2026-11-12).
    necesita=("identidad.v1",), aprovecha=("medios.v2", "pegado.v1", "agenda.v1"),
    ofrece={"semanas.v1": semanas_contrato.V1},
    resolutores={"semana": semanas_contrato.resolver_semana},
)

# Las hojas (2026-11-19, servicios/hojas.py): escribir libre en modo Word con el papel de la entidad, sin trámite. No se
# apaga (sin prefijos en el registro de módulos encendibles), como Gestión documental.
HOJAS = Manifiesto(
    id="hojas", nombre="Hojas", version=VERSION, contrato="^0.1",
    routers=[api_hojas.router], prefijos=(),
    necesita=("identidad.v1",),
)

MANIFIESTOS = [DOCUMENTOS, PROYECTOS, REPRESENTACION, HOJAS]
