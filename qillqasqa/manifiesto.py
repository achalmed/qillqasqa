"""Los manifiestos de Qillqasqa: Gestión documental, Proyectos de ley y Semana de representación, tres módulos en un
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
    adjuntos, ajustes, colab, copias, documentos, estadisticas, heredados, incorporacion, informes_sr, proyectos,
    semanas_sr, seguimiento, sync, territorio, tipos,
)
from qillqasqa.api import mesa as api_mesa
from qillqasqa.api import referencias as api_referencias
from qillqasqa.servicios import bitacora, documentos_contrato, proyectos_contrato
from qillqasqa import db as qillqasqa_db
from qillqasqa import eventos as qillqasqa_eventos
from qillqasqa.servicios import relaciones_contrato, resolutores_documentales, semanas_contrato

VERSION = "0.1.0"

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
    ],
    # No se apaga: no tiene prefijos en el registro de módulos encendibles (servicios/modulos.py).
    prefijos=(),
    necesita=("identidad.v1",),
    aprovecha=("directorio.v1", "pegado.v1", "mapa.v1", "credenciales.v1", "etiquetas.v1", "biblioteca.v1"),
    resolutores={"documento": resolutores_documentales.resolver_documento},
    ofrece={"documentos.v1": documentos_contrato.DOCUMENTOS_V1,
            # El grafo de relaciones (lo que cita y lo que responde a qué; antes del núcleo, Punku P1b; Q4c).
            "relaciones.v1": relaciones_contrato.RELACIONES_V1},
    # Lo que Qillqasqa cuenta y avisa sale por su bandeja (Q4a): la de los tres módulos, declarada una vez.
    bandeja=qillqasqa_eventos.bandeja(), al_arrancar=[qillqasqa_db.preparar],
    # La bitácora es suya (Q4b): lo que anotan la plataforma y la Mesa de Partes llega por «bitacora.nueva».
    eventos={"bitacora.nueva": [bitacora.desde_bus]},
)

PROYECTOS = Manifiesto(
    id="proyectos", nombre="Proyectos de ley", version=VERSION, contrato="^0.1",
    routers=[proyectos.router], prefijos=("/api/proyectos",),
    necesita=("identidad.v1",),
    resolutores={"proyecto": resolutores_documentales.resolver_proyecto},
    ofrece={"proyectos.v1": proyectos_contrato.PROYECTOS_V1,
            # El catálogo legislativo (las comisiones del chat; antes del núcleo; Qillqasqa Q4c).
            "catalogos.v1": proyectos_contrato.CATALOGOS_V1},
)

REPRESENTACION = Manifiesto(
    id="representacion", nombre="Semana de representación", version=VERSION, contrato="^0.1",
    routers=[informes_sr.router, semanas_sr.router_pegar, semanas_sr.router, territorio.router],
    prefijos=("/api/semanas", "/api/informes-sr"),
    necesita=("identidad.v1",), aprovecha=("medios.v2", "pegado.v1"),
    ofrece={"semanas.v1": semanas_contrato.V1},
    resolutores={"semana": semanas_contrato.resolver_semana},
)

MANIFIESTOS = [DOCUMENTOS, PROYECTOS, REPRESENTACION]
