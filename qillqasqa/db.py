"""La base de Qillqasqa: Gestión documental, Proyectos de ley y Semana de representación (fase 10.2b, Q2 y Q5a,
2026-10-21). Su motor, su sesión y la preparación de sus tablas.

Con QILLQASQA_DATABASE_URL, su base propia (nace al arrancar si falta); sin ella, la documental. Sus tablas son las de
`BaseQillqasqa` (app/modelos_qillqasqa.py); sus migraciones ligeras vivían en main.py y viven aquí desde Q5a.

Separar sus datos de la base documental es una orden del módulo (simula por omisión; tiqsi.sql.separar copia y verifica
cada tabla). Lee el origen de DATABASE_URL y el destino de QILLQASQA_DATABASE_URL:

    python -m qillqasqa.db separar             # qué copiaría (filas y huella por tabla)
    python -m qillqasqa.db separar --aplicar   # copia, verifica y trae sus ajustes

Sus ajustes (formato por tipo, bandeja, STD, Formato Word, preferencias, notas normativas, titular de la mesa de partes
y las marcas de lo hecho una vez) vivían en `ajustes` de la plataforma: se traen a `qillqasqa_ajustes`, al separar o, en
la misma base, al preparar (sin pisar lo que ya tenga).
"""
from __future__ import annotations

import json
import re
from collections.abc import AsyncGenerator

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from qillqasqa.config import url_base

# lock_timeout (2026-10-24): una espera de bloqueo de más de dos minutos es un interbloqueo, no trabajo; falla esa
# petición en vez de apilar las demás hasta agotar el pool (el incidente del candado de compilación).
motor = create_async_engine(url_base(), pool_pre_ping=True,
                            connect_args={"server_settings": {"lock_timeout": "120000"}} if url_base().startswith("postgresql+asyncpg") else {})
SesionQillqasqa = async_sessionmaker(motor, expire_on_commit=False)

# El espacio personal (2026-11-18, servicios/personal.py): lo personal se aparta en la RAÍZ, en cada consulta del ORM.
from qillqasqa.servicios import personal as _personal  # noqa: E402

_personal.instalar()


async def obtener_sesion_qillqasqa() -> AsyncGenerator[AsyncSession, None]:
    """Dependencia de FastAPI: una sesión de la base de Qillqasqa, siempre cerrada."""
    async with SesionQillqasqa() as sesion:
        yield sesion


# Sus ajustes en `ajustes` de la plataforma (despacho 1), por su clave.
CLAVES_AJUSTES = ("bandeja_columnas", "tipos_documento_externo", "std_url", "notas_normativas", "titular",
                  "mesa_aprendido", "colab_por_omision", "titulos_ley_depurados")
PREFIJOS_AJUSTES = ("fmt_defecto_", "preferencias:", "espacio_word:")
_DE_AJUSTES = ("despacho_id = 1 AND (clave IN ({}) OR {})".format(
    ", ".join(f"'{c}'" for c in CLAVES_AJUSTES), " OR ".join(f"clave LIKE '{p}%'" for p in PREFIJOS_AJUSTES)))
TRAER_AJUSTES = ("INSERT INTO qillqasqa_ajustes (clave, valor) SELECT clave, valor FROM ajustes WHERE "
                 + _DE_AJUSTES + " ON CONFLICT (clave) DO NOTHING")

# Migraciones ligeras e idempotentes (antes en main.py): lo que `create_all` no altera en tablas ya existentes. Sin
# claves foráneas hacia Qillqa (la cuenta, la persona y lo pegado se guardan como número).
MIGRACIONES = (
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS es_anexo boolean NOT NULL DEFAULT false",
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS categoria varchar(20) NOT NULL DEFAULT ''",
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS folios integer",
    # N.º de expediente que la ENTIDAD destinataria dio al documento (2026-10-08; servicios/expediente_externo.py).
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS expediente_entidad varchar(120) NOT NULL DEFAULT ''",
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS etiqueta varchar(160) NOT NULL DEFAULT ''",
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS oculto boolean NOT NULL DEFAULT false",
    # Borrador privado (2026-10-29; servicios/visibilidad.py): nace en falso, nadie queda oculto de golpe.
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS privado boolean NOT NULL DEFAULT false",
    # Con quién se comparte un borrador privado (2026-12-11): ids de cuentas; vacío, solo su autor y su responsable.
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS privado_con jsonb NOT NULL DEFAULT '[]'::jsonb",
    # Del espacio personal (2026-11-18; servicios/personal.py): nace en falso, ningún documento cambia de dueño.
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS personal boolean NOT NULL DEFAULT false",
    # Y lo que cuelga de un documento personal lleva su propia marca, puesta al crearse dentro del espacio personal.
    *(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS personal boolean NOT NULL DEFAULT false" for t in (
        "eventos", "adjuntos", "papelera_documentos", "versiones_documento", "documento_relaciones", "comentarios",
        "asignaciones_documento", "relaciones", "actuaciones", "envios_documento", "colab_estado")),
    "CREATE INDEX IF NOT EXISTS documentos_personal ON documentos (id) WHERE personal",
    # Etiquetas del documento (2026-10-29; servicios/etiquetado.py).
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS etiquetas jsonb NOT NULL DEFAULT '[]'::jsonb",
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS etiquetas_apagadas jsonb NOT NULL DEFAULT '[]'::jsonb",
    # Los contactos vinculados a mano a cada destinatario (2026-10-30; servicios/matriz.py).
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS vinculos jsonb NOT NULL DEFAULT '{}'::jsonb",
    # Control de concurrencia del contenido (2026-09-14): ver modelos_qillqasqa.Documento.version_contenido.
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS version_contenido integer NOT NULL DEFAULT 0",
    # La exposición de motivos es opcional parte por parte (2026-10-05; servicios/proyectos_plantillas.py).
    "UPDATE proyecto_secciones SET obligatoria = false WHERE obligatoria "
    "AND clave IN ('fundamentos', 'antecedentes', 'efecto', 'costo-beneficio')",
    # Documentos relacionados: destino_id NULL = documento externo, con sus columnas.
    "ALTER TABLE documento_relaciones ALTER COLUMN destino_id DROP NOT NULL",
    # Bitácora: usuario_id NULL = lo hizo el sistema (2026-12-07; modelos.Evento). La caducidad diaria de la Mesa de
    # Partes anota sin usuario y la columna era NOT NULL: la anotación se perdía tras ocho reintentos.
    "ALTER TABLE eventos ALTER COLUMN usuario_id DROP NOT NULL",
    *(f"ALTER TABLE documento_relaciones ADD COLUMN IF NOT EXISTS {c}" for c in (
        "externo_numero varchar(120) NOT NULL DEFAULT ''", "externo_tipo varchar(60) NOT NULL DEFAULT ''",
        "externo_institucion varchar(300) NOT NULL DEFAULT ''", "externo_fecha varchar(20) NOT NULL DEFAULT ''",
        "externo_asunto text NOT NULL DEFAULT ''", "externo_adjunto_id integer")),
    # Una respuesta externa puede traer VARIOS archivos (Adjunto categoría 'respuesta' con relacion_id).
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS relacion_id integer",
    # Seguimiento del trámite (2026-09-04): responsable, registro en el STD y ámbito.
    *(f"ALTER TABLE documentos ADD COLUMN IF NOT EXISTS {c}" for c in (
        "responsable_id integer", "std_registrado boolean NOT NULL DEFAULT false",
        "std_numero varchar(120) NOT NULL DEFAULT ''", "std_fecha varchar(20) NOT NULL DEFAULT ''",
        "std_nota text NOT NULL DEFAULT ''", "std_registrado_por integer", "ambito varchar(20) NOT NULL DEFAULT ''")),
    # Linaje de versiones de partes de proyecto.
    "ALTER TABLE proyecto_seccion_versiones ADD COLUMN IF NOT EXISTS basada_en integer",
    "ALTER TABLE proyecto_seccion_versiones ADD COLUMN IF NOT EXISTS estado varchar(20) NOT NULL DEFAULT ''",
    # Conformidad de quien observó y observaciones ancladas a una parte.
    "ALTER TABLE comentarios ADD COLUMN IF NOT EXISTS conformidad varchar(20) NOT NULL DEFAULT ''",
    "ALTER TABLE comentarios ADD COLUMN IF NOT EXISTS seccion varchar(40) NOT NULL DEFAULT ''",
    # Edición simultánea (fase 5) y proyectos retirados.
    "ALTER TABLE proyectos ADD COLUMN IF NOT EXISTS colaboracion boolean NOT NULL DEFAULT false",
    "ALTER TABLE proyectos ADD COLUMN IF NOT EXISTS eliminado_en timestamptz",
    "ALTER TABLE proyectos ADD COLUMN IF NOT EXISTS eliminado_por integer",
    *(f"ALTER TABLE proyecto_secciones ADD COLUMN IF NOT EXISTS {c}" for c in (
        "borrador jsonb", "borrador_en timestamptz", "borrador_por integer", "colab_gen integer NOT NULL DEFAULT 0")),
    # Partes apagadas (2026-12-02; modelos.ProyectoSeccion.apagada): nace en falso, ninguna parte
    # deja de imprimirse de golpe en los proyectos que ya existen.
    "ALTER TABLE proyecto_secciones ADD COLUMN IF NOT EXISTS apagada boolean NOT NULL DEFAULT false",
    *(f"ALTER TABLE documentos ADD COLUMN IF NOT EXISTS {c}" for c in (
        "colaboracion boolean NOT NULL DEFAULT false", "colab_gen integer NOT NULL DEFAULT 0", "borrador jsonb",
        "borrador_en timestamptz", "borrador_por integer")),
    "ALTER TABLE documentos ALTER COLUMN colaboracion SET DEFAULT true",
    "ALTER TABLE proyectos ALTER COLUMN colaboracion SET DEFAULT true",
    # Huellas de los archivos (conservación del firmado y vigencia, 2026-10-01 y 2026-10-06).
    "ALTER TABLE proyecto_archivos ADD COLUMN IF NOT EXISTS sha256 varchar(64) NOT NULL DEFAULT ''",
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS sha256 varchar(64)",
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS huella_impresa varchar(90)",
    # Cuándo recibió la entidad el documento, según su cargo (2026-10-26): de ahí corre el plazo, no del día de subida.
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS fecha_recepcion varchar(10) NOT NULL DEFAULT ''",
    # Por dónde se entregó (2026-10-26): mesa de partes, correo, WhatsApp o en persona; solo la mesa da expediente.
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS medio varchar(20) NOT NULL DEFAULT ''",
    # El expediente de cada cargo (2026-11-12): el destinatario y cada copia tienen el suyo.
    "ALTER TABLE adjuntos ADD COLUMN IF NOT EXISTS expediente varchar(120) NOT NULL DEFAULT ''",
    "ALTER TABLE proyecto_archivos ADD COLUMN IF NOT EXISTS huella varchar(90) NOT NULL DEFAULT ''",
    "ALTER TABLE proyecto_archivos ADD COLUMN IF NOT EXISTS base_id integer",
    "CREATE INDEX IF NOT EXISTS actuaciones_entidad_fecha ON actuaciones (entidad, fecha)",
    # La ruta dentro de la entidad (2026-11-07): oficina, funcionario, código de seguimiento y enlace de consulta.
    "ALTER TABLE actuaciones ADD COLUMN IF NOT EXISTS oficina varchar(300) NOT NULL DEFAULT ''",
    "ALTER TABLE actuaciones ADD COLUMN IF NOT EXISTS funcionario varchar(300) NOT NULL DEFAULT ''",
    "ALTER TABLE actuaciones ADD COLUMN IF NOT EXISTS codigo varchar(120) NOT NULL DEFAULT ''",
    "ALTER TABLE actuaciones ADD COLUMN IF NOT EXISTS enlace varchar(500) NOT NULL DEFAULT ''",
    "ALTER TABLE actuaciones ADD COLUMN IF NOT EXISTS destino varchar(300) NOT NULL DEFAULT ''",
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS plazo_legal jsonb NOT NULL DEFAULT '{}'::jsonb",
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS estado_compilacion jsonb NOT NULL DEFAULT '{}'::jsonb",
    # El nombre viejo sale de los datos (2026-10-22, fase 10.4; propuesta §8.9): idempotente, al arrancar; el corte lo aplica
    # sobre los datos de producción y su vuelta atrás es restaurar el respaldo del corte.
    # Emisores (2026-10-29, servicios/emisores.py): quién emite y el número tal como se imprimió. La unicidad del
    # número pasa a incluir la serie (cada emisor numera aparte con el mismo tipo): el índice nuevo es más laxo que la
    # restricción vieja, así que se crea sin riesgo sobre los datos existentes, y después se quita la vieja.
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS emisor_id integer",
    "ALTER TABLE documentos ADD COLUMN IF NOT EXISTS numero_impreso varchar(160)",
    "CREATE UNIQUE INDEX IF NOT EXISTS documentos_tipo_serie_numero "
    "ON documentos (despacho_id, tipo, serie, periodo, numero)",
    "ALTER TABLE documentos DROP CONSTRAINT IF EXISTS documentos_despacho_id_tipo_periodo_numero_key",
    "UPDATE documentos SET origen = 'qillqa' WHERE origen = 'sgdp'",
    "UPDATE proyecto_fuentes SET clave_externa = 'qillqa:' || substr(clave_externa, 6) WHERE clave_externa LIKE 'sgdp:%'",
    # El papel de cada hoja (2026-12-07): nace en «camara», el que todas tomaron ese día.
    "ALTER TABLE hojas ADD COLUMN IF NOT EXISTS papel varchar(20) NOT NULL DEFAULT 'camara'",
    # En calidad de qué se encargó un documento (2026-12-11): «revisor» al enviarlo a revisión.
    "ALTER TABLE asignaciones_documento ADD COLUMN IF NOT EXISTS funcion varchar(20) NOT NULL DEFAULT ''",
)


async def _hecho(conexion, marca: str) -> bool:
    return (await conexion.execute(text("SELECT 1 FROM qillqasqa_ajustes WHERE clave = :c"), {"c": marca})).first() is not None


async def _marcar(conexion, marca: str, fecha: str) -> None:
    await conexion.execute(text("INSERT INTO qillqasqa_ajustes (clave, valor) VALUES (:c, CAST(:v AS jsonb)) "
                                "ON CONFLICT (clave) DO NOTHING"), {"c": marca, "v": json.dumps({"aplicado": fecha})})


async def _una_vez(conexion) -> None:
    """Lo que se hace UNA vez sobre los datos (antes en main.py), con su marca en sus ajustes."""
    # Edición simultánea POR OMISIÓN (Edison 2026-10-05): lo existente se enciende una vez; después, quien la apague la
    # deja apagada. Encender reinicia el texto compartido y suelta los candados de las partes.
    if not await _hecho(conexion, "colab_por_omision"):
        await conexion.execute(text(
            "UPDATE proyecto_secciones SET colab_gen = colab_gen + 1, borrador = NULL, borrador_en = NULL, "
            "borrador_por = NULL, editando_por = NULL, editando_desde = NULL "
            "WHERE proyecto_id IN (SELECT id FROM proyectos WHERE NOT colaboracion)"))
        await conexion.execute(text(
            "DELETE FROM colab_estado WHERE documento LIKE 'pl:%' AND split_part(documento, ':', 2)::int "
            "IN (SELECT id FROM proyectos WHERE NOT colaboracion)"))
        await conexion.execute(text("UPDATE proyectos SET colaboracion = true WHERE NOT colaboracion"))
        await conexion.execute(text(
            "UPDATE documentos SET colaboracion = true, colab_gen = colab_gen + 1, borrador = NULL WHERE NOT colaboracion"))
        await _marcar(conexion, "colab_por_omision", "2026-10-05")
    # Títulos de ley pegados de Word (2026-10-06): «Ley que PROPOSICIÓN LEGISLATIVA QUE…» se depura una vez; la parte
    # «titulo» gana una versión y su texto compartido se reinicia.
    if not await _hecho(conexion, "titulos_ley_depurados"):
        from qillqasqa.servicios.proyectos import titulo_ley

        for pid, titulo, autor in (await conexion.execute(text("SELECT id, titulo, creado_por FROM proyectos"))).all():
            nuevo = titulo_ley(titulo)
            if not nuevo or nuevo == titulo:
                continue
            doc = json.dumps({"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": nuevo}]}]})
            await conexion.execute(text("UPDATE proyectos SET titulo = :t WHERE id = :p"), {"t": nuevo, "p": pid})
            sec = (await conexion.execute(text(
                "UPDATE proyecto_secciones SET contenido = CAST(:d AS jsonb), version = version + 1, "
                "colab_gen = colab_gen + 1, borrador = NULL WHERE proyecto_id = :p AND clave = 'titulo' "
                "RETURNING id, version, estado"), {"d": doc, "p": pid})).first()
            if sec is not None:
                await conexion.execute(text(
                    "INSERT INTO proyecto_seccion_versiones (seccion_id, version, contenido, nota, usuario_id, basada_en, estado) "
                    "VALUES (:s, :v, CAST(:d AS jsonb), 'Título depurado: sin el rótulo «Proposición legislativa» pegado de Word', "
                    ":u, :b, :e)"), {"s": sec[0], "v": sec[1], "d": doc, "u": autor, "b": sec[1] - 1, "e": sec[2]})
                await conexion.execute(text("DELETE FROM colab_estado WHERE documento LIKE :n"), {"n": f"pl:{pid}:titulo:%"})
        await _marcar(conexion, "titulos_ley_depurados", "2026-10-06")
    # Los revisores de antes (2026-12-11): un encargo hecho en el mismo acto en que el documento pasó a revisión era
    # la elección del revisor. La bitácora lo dice: el evento «… → EN_REVISION» del mismo documento, en el mismo momento.
    if not await _hecho(conexion, "revisores_con_su_funcion"):
        await conexion.execute(text(
            "UPDATE asignaciones_documento a SET funcion = 'revisor' WHERE a.funcion = '' AND a.responsable_id IS NOT NULL "
            "AND EXISTS (SELECT 1 FROM eventos e WHERE e.documento_id = a.documento_id AND e.accion = 'estado' "
            "AND e.detalle LIKE '%→ EN_REVISION%' AND abs(extract(epoch FROM (e.fecha - a.creado_en))) < 5)"))
        await _marcar(conexion, "revisores_con_su_funcion", "2026-12-11")


# --- los contadores: continuar la numeración real del archivo documental (antes en app/semillas.py) -------------


def _series() -> list[str]:
    from qillqasqa.tipos import TIPOS

    return sorted({t["serie"] for t in TIPOS.values()}, key=len, reverse=True)


def maximos_en_el_archivo() -> dict[str, int]:
    """El mayor número de cada serie en las carpetas del archivo documental (SERIE-NNNN-fecha-descripción)."""
    from qillqasqa.config import raiz_documentos

    series = _series()
    patron = re.compile(r"^(" + "|".join(re.escape(s) for s in series) + r")-(\d{4})-")
    maximos = {s: 0 for s in series}
    raiz = raiz_documentos()
    if not raiz.is_dir():
        return maximos
    for carpeta in raiz.glob("*/*/"):
        m = patron.match(carpeta.name)
        if m:
            maximos[m.group(1)] = max(maximos[m.group(1)], int(m.group(2)))
    return maximos


async def sembrar_contadores() -> None:
    """Los contadores se SIEMBRAN una sola vez leyendo el archivo documental, para continuar la numeración oficial
    existente; después, la base es la única fuente de verdad."""
    from qillqasqa.modelos import Contador
    from qillqasqa.config import config

    async with SesionQillqasqa() as sesion:
        if (await sesion.execute(select(Contador.serie))).first():
            return
        for serie, maximo in maximos_en_el_archivo().items():
            sesion.add(Contador(despacho_id=1, serie=serie, periodo=config.periodo, ultimo=maximo))
        await sesion.commit()


class SinSeparar(SystemExit):
    """Su base propia está vacía y la documental aún tiene los documentos: arrancar así empezaría un módulo vacío."""


async def _sin_separar() -> bool:
    """¿Su base es otra, está vacía y la documental aún tiene documentos, proyectos o semanas? Solo si DATABASE_URL está
    definida (sola, no)."""
    import os

    from tiqsi.sql import sin_separar

    from qillqasqa.config import config

    if not config.qillqasqa_database_url or "DATABASE_URL" not in os.environ:
        return False
    return await sin_separar(config.qillqasqa_database_url, config.database_url, ("documentos", "proyectos", "semanas_sr"))


async def preparar(_anfitrion=None) -> None:
    """Su base (si falta), sus tablas, sus migraciones, sus ajustes, lo que se hace una vez y sus contadores
    (idempotente). Se NIEGA a arrancar sobre su base propia vacía si la documental aún tiene sus datos (separe
    primero; tiqsi.sql.sin_separar)."""
    from tiqsi.sql import crear_base_si_falta

    from qillqasqa.modelos import BaseQillqasqa

    await crear_base_si_falta(motor.url)
    if await _sin_separar():
        raise SinSeparar("La base propia está vacía y la documental aún tiene los documentos: sepárela primero "
                         "(python -m qillqasqa.db separar --aplicar).")
    async with motor.begin() as conexion:
        await conexion.run_sync(BaseQillqasqa.metadata.create_all)
        for sql in MIGRACIONES:
            await conexion.execute(text(sql))
        if (await conexion.execute(text("SELECT to_regclass('ajustes')"))).scalar():
            await conexion.execute(text(TRAER_AJUSTES))   # en la misma base: sus ajustes, una vez
        await _una_vez(conexion)
    await sembrar_contadores()
    from qillqasqa.servicios import emisores

    async with SesionQillqasqa() as sesion:
        await emisores.recargar(sesion, crear_principal=True)
    from qillqasqa.servicios import etiquetado

    async with SesionQillqasqa() as sesion:
        await etiquetado.sembrar(sesion)


async def separar(aplicar: bool = False) -> dict:
    """Sus tablas, de la base documental (DATABASE_URL) a la suya (QILLQASQA_DATABASE_URL), y sus ajustes."""
    from tiqsi.sql import crear_base_si_falta, separar as separar_tablas

    from qillqasqa.modelos import BaseQillqasqa
    from qillqasqa.config import config

    if not config.qillqasqa_database_url:
        raise SystemExit("Falta QILLQASQA_DATABASE_URL (la base propia de Qillqasqa).")
    if aplicar:
        await crear_base_si_falta(motor.url)
    plan = await separar_tablas(config.database_url, config.qillqasqa_database_url, BaseQillqasqa.metadata, aplicar=aplicar)
    origen = create_async_engine(config.database_url)
    try:
        async with origen.connect() as o:
            ajustes = ((await o.execute(text("SELECT clave, valor FROM ajustes WHERE " + _DE_AJUSTES))).all()
                       if (await o.execute(text("SELECT to_regclass('ajustes')"))).scalar() else [])
    finally:
        await origen.dispose()
    plan["(ajustes → qillqasqa_ajustes)"] = {"filas": len(ajustes), "huella": "-"}
    if aplicar and ajustes:
        async with motor.begin() as d:
            for clave, valor in ajustes:
                await d.execute(text("INSERT INTO qillqasqa_ajustes (clave, valor) VALUES (:c, CAST(:v AS jsonb)) "
                                     "ON CONFLICT (clave) DO NOTHING"), {"c": clave, "v": json.dumps(valor)})
    return plan


def _principal(argv: list[str]) -> int:
    import argparse
    import asyncio

    from tiqsi.sql import ErrorDeSeparacion

    p = argparse.ArgumentParser(prog="python -m qillqasqa.db", description="La base propia de Qillqasqa.")
    sub = p.add_subparsers(dest="orden", required=True)
    s = sub.add_parser("separar", help="sus tablas a su base (simula sin --aplicar)")
    s.add_argument("--aplicar", action="store_true")
    a = p.parse_args(argv)
    try:
        plan = asyncio.run(separar(a.aplicar))
    except ErrorDeSeparacion as e:
        print(f"[error] {e}")
        return 1
    for tabla, d in plan.items():
        print(f"  {tabla:<36} {d['filas']:>7} filas  {d['huella'][:12]}")
    print("Copiado y verificado." if a.aplicar else "Simulación: nada se copió (--aplicar para hacerlo).")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(_principal(sys.argv[1:]))
