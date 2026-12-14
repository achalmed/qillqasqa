"""Modelos de Qillqasqa: Gestión documental, Proyectos de ley y Semana de representación (fase 10.2b, Q5a,
2026-10-21; antes en app/modelos.py).

Su `BaseQillqasqa` es la de su base propia (QILLQASQA_DATABASE_URL; mientras no se separe, la documental): su
`create_all` y sus migraciones las hace el módulo (servicios/qillqasqa_db.py::preparar), no la plataforma. La cuenta,
la persona del directorio y lo pegado se guardan como número, sin clave foránea hacia Qillqa; las bases que ya las
tenían las conservan hasta que se separen. Las claves foráneas entre sus tablas (la semana y los proyectos hacia sus
documentos) son internas y se quedan.

Sus ajustes (formato por tipo, bandeja, STD, Formato Word, preferencias, notas normativas, titular de la mesa de
partes) viven en `qillqasqa_ajustes` y su bandeja de salida en `qillqasqa_bandeja`.
"""

from datetime import datetime

from sqlalchemy import false as sql_false
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from tiqsi.bandeja_sql import tabla_bandeja


class BaseQillqasqa(DeclarativeBase):
    """Las tablas de Qillqasqa (su `create_all` es el del módulo)."""


class AjusteQillqasqa(BaseQillqasqa):
    """Sus ajustes (clave -> JSON): los que antes vivían en `ajustes` de la plataforma (se traen una vez al preparar)."""

    __tablename__ = "qillqasqa_ajustes"

    clave: Mapped[str] = mapped_column(String(60), primary_key=True)
    valor: Mapped[dict] = mapped_column(JSONB, default=dict)


class Emisor(BaseQillqasqa):
    """Quién EMITE un documento con las plantillas de la entidad (2026-10-29, pedido de Edison: la bancada, una
    municipalidad…). La fila `principal` es el despacho: sus datos vacíos son los del perfil LaTeX y lo que se llene
    aquí lo corrige. Las demás heredan del principal todo lo que no llenen. Lo demás (logo, sello, marca de agua,
    firma, pie, forma del número) vive en `datos`; servicios/emisores.py dice qué significa cada clave."""

    __tablename__ = "qillqasqa_emisores"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Letras que anteceden a la serie del tipo (JP -> JPOF, JPOM); '' en el principal.
    codigo: Mapped[str] = mapped_column(String(4), default="")
    nombre: Mapped[str] = mapped_column(String(300), default="")
    principal: Mapped[bool] = mapped_column(default=False)
    activo: Mapped[bool] = mapped_column(default=True)
    datos: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class EtiquetaDocumento(BaseQillqasqa):
    """Una ETIQUETA para ordenar los documentos (2026-10-29, Edison: «etiquetas como las de la matriz de Eisenhower, por
    actividad u otras, con colores, que se vean en el modo Word y se filtren combinándolas»). Cada una con su grupo
    (Prioridad, Actividad, Tipo de sindicato…) y su color; el documento guarda los ids en `Documento.etiquetas`.
    No confundir con «etiquetas.v1» de la plataforma, que es el nombre legible de lo vinculado."""

    __tablename__ = "qillqasqa_etiquetas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    grupo: Mapped[str] = mapped_column(String(60), default="")
    # #RRGGBB: el de la pestaña en el Formato Word y el de la marca en la bandeja.
    color: Mapped[str] = mapped_column(String(9), default="#5F6368")
    orden: Mapped[int] = mapped_column(Integer, default=0)
    activa: Mapped[bool] = mapped_column(default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Documento(BaseQillqasqa):
    __tablename__ = "documentos"
    __table_args__ = (
        # Un numero oficial no puede repetirse dentro de su serie y
        # periodo (los borradores sin numero no chocan: NULL != NULL). La
        # serie entra desde 2026-10-29: un oficio de otro emisor (JPOF) lleva
        # su propia numeracion junto al de la entidad (OF), con el mismo tipo.
        UniqueConstraint("despacho_id", "tipo", "serie", "periodo", "numero", name="documentos_tipo_serie_numero"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    despacho_id: Mapped[int] = mapped_column(Integer, default=1)
    periodo: Mapped[str] = mapped_column(String(20))
    tipo: Mapped[str] = mapped_column(String(30))       # p. ej. "oficio"
    serie: Mapped[str] = mapped_column(String(10))      # p. ej. "OF"; "JPOF" si emite otro (servicios/emisores.py)
    numero: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Quién EMITE el documento (2026-10-29): NULL = el despacho; si no, una fila de `qillqasqa_emisores` (la bancada,
    # una municipalidad). Se elige en borrador y fija la serie; numerado, ya no cambia.
    emisor_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # El número tal como se imprimió al numerarlo (2026-10-29): editar después las siglas o el formato del emisor no
    # cambia lo que muestran los documentos ya numerados. NULL en los anteriores: se compone como siempre.
    numero_impreso: Mapped[str | None] = mapped_column(String(160), nullable=True)
    # BORRADOR | EN_REVISION | OBSERVADO | APROBADO | FIRMADO | ENVIADO | ARCHIVADO
    estado: Mapped[str] = mapped_column(String(20), default="BORRADOR")
    # qillqa = nacido en la plataforma (cuerpo = JSON TipTap, lo regenera
    # el serializador). framework = importado del archivo de la entidad
    # (su .tex y PDF originales se conservan verbatim; el editor visual
    # no los toca para no perder la personalizacion LaTeX). manual =
    # elaborado FUERA del sistema (Word u otro editor) e incorporado con su
    # PDF y su numero ya impreso: el PDF es la fuente, no hay .tex ni
    # recompilacion (servicios/incorporacion.py, Edison 2026-09-11).
    origen: Mapped[str] = mapped_column(String(20), default="qillqa")
    # Solo documentos importados: carpeta original y PDF institucional.
    ruta_original: Mapped[str | None] = mapped_column(Text, nullable=True)
    pdf_archivo: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Número de folios del documento físico (lo registra la secretaría a
    # mano desde la bandeja; None = aún no registrado).
    folios: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Oculto por el administrador: INVISIBLE para los demás roles (bandeja,
    # apertura y sincronización) y relegado al final de la bandeja del admin.
    # No elimina nada: el documento sigue en el sistema.
    oculto: Mapped[bool] = mapped_column(default=False)
    # Borrador PRIVADO (2026-10-29, Edison: «mis borradores salían primero y estorbaban a los demás»): solo lo ven su
    # autor (`creado_por`) y su responsable, en la bandeja, la búsqueda, la apertura, la sincronización y la API
    # (servicios/visibilidad.py). Solo rige sin número: al numerarse o pasar a revisión lo ven todos y ya no se oculta.
    privado: Mapped[bool] = mapped_column(default=False)
    # Con quién comparte su autor un borrador privado (2026-12-11; servicios/visibilidad.py): ids de cuentas.
    privado_con: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # Del ESPACIO PERSONAL (2026-11-18, Edison: «solo yo debo tener acceso… no mezclar»): solo lo ve el dueño del
    # espacio (servicios/personal.py), sea cual sea su número o su estado; para cualquier otra cuenta no existe (404).
    # Nunca sale en la bandeja de la entidad, ni en búsquedas, avisos, contratos, el Mapa ni la sincronía.
    personal: Mapped[bool] = mapped_column(default=False)
    # Las etiquetas del documento (2026-10-29): ids de `qillqasqa_etiquetas`, en su orden.
    etiquetas: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # Las automáticas que este documento apagó, por clave («auto:siglas:SUNAFIL»; servicios/etiquetado.py).
    etiquetas_apagadas: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # A qué CONTACTO del Directorio corresponde cada destinatario (2026-10-30, la matriz de seguimiento;
    # servicios/matriz.py): {clave del destinatario: [ids de personas]}. Solo lo vinculado a mano; lo demás se
    # reconoce por el nombre. La clave «*» es lo enviado a una organización sin destinatario con nombre.
    vinculos: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    # RESPONSABLE actual del documento: a quién se le encargó redactarlo,
    # corregirlo o revisarlo (pedido de Edison 2026-09-04). Se asigna desde la
    # bandeja o el editor; cada cambio queda en `asignaciones_documento` y en
    # la bitácora. NULL = sin responsable asignado (nadie lo tiene «en mano»).
    responsable_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    # --- Registro en el STD (Sistema de Trámite Documentario) del Congreso ---
    # Último paso de la ruta del oficio: todo documento enviado a la entidad
    # debe quedar registrado en el STD, y para registrarlo hace falta la
    # CONSTANCIA DE RECEPCIÓN. El sistema exige ese orden (servicios/tramite.py).
    std_registrado: Mapped[bool] = mapped_column(default=False)
    std_numero: Mapped[str] = mapped_column(String(120), default="")   # n.º de expediente STD
    std_fecha: Mapped[str] = mapped_column(String(20), default="")     # ISO
    std_nota: Mapped[str] = mapped_column(Text, default="")
    # N.º de expediente (o de registro, hoja de ruta, CUT…) que la ENTIDAD destinataria dio al
    # documento al recibirlo: se lee solo del cargo de recepción y sirve para el seguimiento.
    expediente_entidad: Mapped[str] = mapped_column(String(120), default="")
    # Plazo LEGAL de respuesta de la entidad (2026-10-11, pegado de seguimiento; auditoría RC-03/GD-05):
    # {norma, articulo, dias, desde, vence}; distinto del plazo interno de la tarea.
    plazo_legal: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    # Estado de la última compilación (2026-10-12): {ok, en, error, reparaciones: [{paso, descripcion,
    # detalle, pierde}], pdf_al_dia}. La web lo muestra sobre el visor: una vista previa reparada o
    # desactualizada nunca se presenta como si fuera la actual.
    estado_compilacion: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
    # '' = lo deduce el sistema; 'interno'/'externo' = lo fijó una persona.
    # Decide si el trámite exige cargo de recepción (ver servicios/ambito.py).
    ambito: Mapped[str] = mapped_column(String(20), default="")
    std_registrado_por: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    # Campos del formulario (destinatario, asunto, sumilla, lugar, ...)
    campos: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Cuerpo del documento: JSON de TipTap
    cuerpo: Mapped[dict] = mapped_column(JSONB, default=dict)
    creado_por: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # Versión del CONTENIDO (campos + cuerpo). Sube 1 en cada guardado, vista
    # previa, numeración o restauración; NO cambia por estado, archivos ni
    # seguimiento (para eso está actualizado_en). Es la base del control de
    # concurrencia: el editor manda la versión sobre la que editó
    # (`version_base`) y el servidor rechaza con 409 `documento_modificado`
    # si ya no es la vigente. Antes (2026-09-14) una pestaña con una copia
    # vieja —abierta mientras el servidor estaba caído, o simplemente sin
    # refrescar— pisaba en silencio lo que otra persona ya había guardado.
    version_contenido: Mapped[int] = mapped_column(default=0, server_default="0")
    # Edición simultánea (paso 5.6, 2026-10-05), como las partes del proyecto
    # de ley: interruptor por documento, generación del texto compartido
    # (`doc:<id>:<gen>`) y borrador vivo {campos, cuerpo} que deriva el
    # servidor compartido sin crear versión. Solo rige mientras el documento
    # es compartible (servicios/colab.py::documento_compartible).
    colaboracion: Mapped[bool] = mapped_column(default=True, server_default="true")
    colab_gen: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    borrador: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    borrador_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    borrador_por: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Contador(BaseQillqasqa):
    """Numeracion oficial sin huecos: una fila por (serie, periodo).

    El numero se toma con un UPDATE atomico dentro de la transaccion
    de aprobacion; un rollback lo devuelve. NUNCA usar SEQUENCE.
    """

    __tablename__ = "contadores"

    despacho_id: Mapped[int] = mapped_column(primary_key=True)
    serie: Mapped[str] = mapped_column(String(10), primary_key=True)
    periodo: Mapped[str] = mapped_column(String(20), primary_key=True)
    ultimo: Mapped[int] = mapped_column(Integer, default=0)


class Evento(BaseQillqasqa):
    """Bitacora append-only: quien hizo que y cuando. Nunca se borra."""

    __tablename__ = "eventos"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int | None] = mapped_column(
        ForeignKey("documentos.id"), nullable=True
    )
    # NULL = lo hizo el sistema, no una persona (2026-12-07): las pasadas automáticas anotan en la bitácora sin
    # usuario (la caducidad diaria de la Mesa de Partes, `punku/caducidad.py::pasar` con `usuario_id=None`). Todo el
    # camino ya lo admitía —`punku.eventos.bitacora` y `bitacora.desde_bus` toman `int | None`, `puertos.nombres_de`
    # descarta los ids falsos y el historial cae a cadena vacía—; solo esta columna era NOT NULL, así que la anotación
    # se perdía tras ocho reintentos y el recibido pasaba a la papelera sin rastro de por qué.
    usuario_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    accion: Mapped[str] = mapped_column(String(40))
    detalle: Mapped[str] = mapped_column(Text, default="")
    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Adjunto(BaseQillqasqa):
    """Archivo anexo de un documento (evidencia, respaldo). Se guarda en
    la carpeta del propio documento, bajo adjuntos/."""

    __tablename__ = "adjuntos"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"))
    nombre_original: Mapped[str] = mapped_column(String(255))
    nombre_archivo: Mapped[str] = mapped_column(String(255))
    tamano: Mapped[int] = mapped_column(Integer, default=0)
    tipo_mime: Mapped[str] = mapped_column(String(120), default="")
    # Categoría del adjunto: "" (evidencia genérica), "firmado" (PDF del
    # oficio firmado escaneado) o "recepcion" (cargo/constancia de recepción
    # sellada). La bandeja muestra una columna ✓ por cada categoría.
    categoria: Mapped[str] = mapped_column(String(20), default="")
    # Etiqueta libre: en constancias de recepción de un oficio MÚLTIPLE,
    # identifica a QUÉ destinatario corresponde (seguimiento n/m).
    etiqueta: Mapped[str] = mapped_column(String(160), default="")
    # Si el adjunto es el archivo de una RESPUESTA EXTERNA (categoría
    # 'respuesta'), a qué vínculo pertenece — una respuesta externa puede traer
    # VARIOS archivos. NULL para los adjuntos normales.
    relacion_id: Mapped[int | None] = mapped_column(
        ForeignKey("documento_relaciones.id", ondelete="SET NULL"), nullable=True
    )
    # Si es imagen y se marca, se incrusta como PÁGINA FINAL del PDF del
    # documento (anexo escaneado). Solo aplica a imágenes.
    es_anexo: Mapped[bool] = mapped_column(default=False)
    # Vigencia (2026-10-06, servicios/vigencia.py): SHA-256 del archivo (se
    # calcula al guardarlo; los anteriores, la primera vez que hace falta) y,
    # en un firmado, la huella de lo impreso que certifica. NULL = aún sin
    # calcular.
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    huella_impresa: Mapped[str | None] = mapped_column(String(90), nullable=True)
    # En un cargo (categoría «recepcion»): la fecha (ISO) en que la entidad lo recibió, leída del cargo o escrita al
    # subirlo (2026-10-26). Vacía en lo demás y en los cargos de antes: entonces vale la fecha de subida.
    fecha_recepcion: Mapped[str] = mapped_column(String(10), default="", server_default="")
    # Y por dónde se entregó: «mesa_partes», «correo», «whatsapp» o «presencial» (2026-10-26); vacío = no se dijo.
    medio: Mapped[str] = mapped_column(String(20), default="", server_default="")
    # El n.º que la entidad de ESTE destino le dio al recibirlo (2026-11-12, Edison: «debe mostrar el código de todos los
    # que ya recepcionaron el documento»): cada cargo, del destinatario o de una copia, guarda el suyo;
    # `documentos.expediente_entidad` sigue siendo el del destinatario principal.
    expediente: Mapped[str] = mapped_column(String(120), default="", server_default="")
    subido_por: Mapped[int] = mapped_column(Integer)
    subido_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class FirmadoRetirado(BaseQillqasqa):
    """Un firmado que se quitó A PROPÓSITO: su SHA-256 queda anotado para que la sincronización no lo vuelva a meter
    (2026-12-03, el oficio 0263).

    El camino «firmados que vuelven en el USB» (api/sync.py) incorpora cualquier «…[R].pdf» que halla en la carpeta
    sincronizada, y solo se defiende de los duplicados preguntando si ese SHA ya está registrado. Al ELIMINAR el
    firmado, que es justamente lo que se hace para corregir el documento y volver a firmarlo, ese SHA desaparece de
    `adjuntos`, así que el archivo que sigue en la carpeta vuelve a parecer un firmado nuevo y entra otra vez: el
    2026-12-03 reingresó cuatro veces seguidas en el mismo oficio y la secretaria no entendía por qué. Quitar algo
    tiene que ser distinguible de que nunca haya estado.

    Se levanta al subir ese mismo archivo A MANO desde la pantalla del documento: ahí sí lo está pidiendo una
    persona (todo automatismo, con su control manual que lo corrige).
    """

    __tablename__ = "firmados_retirados"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    # Sin clave foránea, como la papelera: el documento puede eliminarse y su retiro no debe estorbar al borrado.
    documento_id: Mapped[int] = mapped_column(Integer, index=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    # Con qué nombre llegó, para poder decirlo en palabras («…[R].pdf» o el FIRM-… que se bajó).
    nombre: Mapped[str] = mapped_column(String(255), default="")
    retirado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retirado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PuertaFirma(BaseQillqasqa):
    """Una puerta de firma: un código temporal con el que otra laptop, sin sesión ni instalación, baja el PDF vigente
    de unos documentos y devuelve su firmado (2026-12-11; servicios/puerta_firma.py tiene las reglas).

    Se guarda la HUELLA del código, nunca el código: quien lea la base no puede entrar. `documentos` es la lista
    cerrada de documentos que salen por esta puerta; nada más es alcanzable con su código.
    """

    __tablename__ = "puertas_firma"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    huella: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # Quien la abrió responde por lo que entra: el firmado queda a su nombre en el historial.
    abierta_por: Mapped[int] = mapped_column(Integer, index=True)
    abierta_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    vence_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # A mano desde Qillqa o con «Terminar» en la otra laptop; vacío mientras siga abierta o si solo venció.
    cerrada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    documentos: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # Lo que pasó por ella, para que quien la abrió lo vea: [{"documento", "que": "descargado"|"firmado", "cuando"}].
    movimientos: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    # Cuántas veces se entró con el código y cuándo fue la primera: una entrada que nadie esperaba se nota.
    entradas: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    primera_entrada: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PapeleraDocumento(BaseQillqasqa):
    """Un documento eliminado, guardado para poder recuperarlo (2026-10-22, Edison: «debe haber una función de
    recuperación de documentos eliminados por error»; servicios/papelera.py). Se guarda entero (datos, cuerpo,
    versiones y lo que tenía alrededor) y su carpeta pasa a `<archivo documental>/.papelera/`. Restaurar crea un
    BORRADOR nuevo, sin número: si era numerado, su número ya se liberó al eliminarlo (solo se elimina el último de su
    serie) y vuelve a darse al numerar. Se descarta solo a los 30 días."""

    __tablename__ = "papelera_documentos"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(Integer, index=True)   # el id que tenía (ya no existe)
    etiqueta: Mapped[str] = mapped_column(String(200), default="")
    tipo: Mapped[str] = mapped_column(String(60), default="")
    asunto: Mapped[str] = mapped_column(Text, default="")
    campos: Mapped[dict] = mapped_column(JSONB, default=dict)
    cuerpo: Mapped[dict] = mapped_column(JSONB, default=dict)
    # estado, número, serie, periodo, origen, folios, seguimiento, versiones y los adjuntos (nombre y categoría).
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)
    carpeta: Mapped[str] = mapped_column(Text, default="")            # dónde quedó su carpeta (vacío si no tenía)
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    eliminado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    eliminado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    restaurado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    restaurado_como: Mapped[int | None] = mapped_column(Integer, nullable=True)


class VersionDocumento(BaseQillqasqa):
    """Instantanea inmutable del contenido en cada guardado. Nunca se
    sobrescribe: permite consultar y restaurar versiones anteriores."""

    __tablename__ = "versiones_documento"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"))
    numero_version: Mapped[int] = mapped_column(Integer)
    campos: Mapped[dict] = mapped_column(JSONB, default=dict)
    cuerpo: Mapped[dict] = mapped_column(JSONB, default=dict)
    nota: Mapped[str] = mapped_column(String(120), default="")
    creado_por: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ReglaCopia(BaseQillqasqa):
    """Una copia (c.c.) que el sistema SUGIERE al redactar (Edison 2026-09-05).

    Hay copias que en el despacho van siempre —la del Presidente de la Mesa
    Directiva, por ejemplo— y que se olvidan justo cuando importan. El sistema
    las propone, pero NUNCA las pone solo: antes de numerar el documento hay
    que confirmarlas una por una, porque un funcionario cambia de cargo, llega
    otra autoridad, o esa copia simplemente no corresponde a ese oficio.

    `persona_id` la liga al DIRECTORIO: así el cargo que se sugiere es el
    vigente, y actualizar el directorio actualiza la sugerencia. Los tres
    campos de texto son el respaldo para cuando la copia no es una persona del
    directorio (una oficina, un cargo genérico), y también la «foto» con la que
    se detecta que el directorio cambió desde la última vez.

    `tipos` vacío = todos los tipos de documento; si no, la lista separada por
    comas de los códigos a los que aplica («oficio,oficio_multiple»).
    """

    __tablename__ = "reglas_copia"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipos: Mapped[str] = mapped_column(String(300), default="")
    persona_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    tratamiento: Mapped[str] = mapped_column(String(40), default="Señor:")
    nombre: Mapped[str] = mapped_column(String(200), default="")
    cargo: Mapped[str] = mapped_column(String(300), default="")
    # Por qué va esta copia (se muestra al confirmarla).
    motivo: Mapped[str] = mapped_column(Text, default="")
    orden: Mapped[int] = mapped_column(Integer, default=0)
    activa: Mapped[bool] = mapped_column(default=True)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DocumentoRelacion(BaseQillqasqa):
    """Vínculo de un documento con otro para el seguimiento de la
    correspondencia. Dos formas:

    - INTERNO-INTERNO: `origen_id` y `destino_id` apuntan a documentos del
      sistema. Dirigido: 'responde' = `origen` es respuesta de `destino`
      (desde el original se ve «Respondido por…», desde la respuesta «Responde
      a…»); 'relacionado' es simétrico. El reverso se calcula al listar.
    - INTERNO-EXTERNO: la respuesta (o el documento relacionado) NO está en el
      sistema (llegó de otra entidad). `origen_id` es el documento interno,
      `destino_id` es NULL y los datos del externo van en `externo_*`. Aquí el
      `tipo` se lee DESDE el interno: 'respondido' (el externo responde al
      interno), 'responde' (el interno responde al externo) o 'relacionado'.

    Se borra en cascada si el documento interno se elimina."""

    __tablename__ = "documento_relaciones"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())
    __table_args__ = (
        # No repetir el mismo vínculo interno (mismo par y tipo). Los externos
        # llevan destino_id NULL → NULL nunca choca, se permiten varios.
        UniqueConstraint("origen_id", "destino_id", "tipo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    origen_id: Mapped[int] = mapped_column(
        ForeignKey("documentos.id", ondelete="CASCADE")
    )
    # NULL cuando la relación es con un documento EXTERNO (datos en externo_*).
    destino_id: Mapped[int | None] = mapped_column(
        ForeignKey("documentos.id", ondelete="CASCADE"), nullable=True
    )
    tipo: Mapped[str] = mapped_column(String(20), default="relacionado")
    nota: Mapped[str] = mapped_column(Text, default="")
    # Documento de respuesta EXTERNO (no registrado en el sistema).
    externo_numero: Mapped[str] = mapped_column(String(120), default="")
    externo_tipo: Mapped[str] = mapped_column(String(60), default="")
    externo_institucion: Mapped[str] = mapped_column(String(300), default="")
    externo_fecha: Mapped[str] = mapped_column(String(20), default="")  # ISO
    externo_asunto: Mapped[str] = mapped_column(Text, default="")
    # Los archivos de una respuesta externa son Adjuntos categoría 'respuesta'
    # con su `relacion_id` apuntando a esta fila (1 respuesta → N archivos); se
    # ven en el visor derecho como el firmado y las constancias.
    creado_por: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# ------------------------ Comentarios y asignaciones ---------------------
# Pedidos de Edison 2026-09-04 (§3 y §4 del encargo):
#   - No se puede OBSERVAR un documento sin dejar dicho QUÉ se corrige.
#   - Al devolver un documento a BORRADOR se puede dejar la indicación del
#     trabajo a realizar y encargárselo a alguien (el diputado u otra persona).
# Ambas cosas son el MISMO objeto: un comentario dirigido a quien redacta.


class Comentario(BaseQillqasqa):
    """Comentario/observación de un documento, dirigido a quien lo redacta.

    `tipo` distingue la intención (la etiqueta que ve el usuario):
      - 'observacion': lo que hay que CORREGIR. Es obligatorio para pasar el
        documento a OBSERVADO u OBSERVADO_ENVIADO (ver api/documentos.py).
        Nace pendiente y se «levanta» (resuelto=True) al corregir.
      - 'indicacion': el encargo — qué trabajo hay que hacer (al mandar a
        BORRADOR o al asignar un responsable). También se puede dar por hecho.
      - 'nota': comentario libre, no pendiente de nada.

    Nunca se borra: es la trazabilidad de por qué un documento volvió atrás.
    """

    __tablename__ = "comentarios"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(
        ForeignKey("documentos.id", ondelete="CASCADE")
    )
    usuario_id: Mapped[int] = mapped_column(Integer)
    tipo: Mapped[str] = mapped_column(String(20), default="observacion")
    texto: Mapped[str] = mapped_column(Text)
    # A QUÉ PARTE del documento se refiere (Edison 2026-09-05): la clave de un
    # campo del formulario ('destinatario_nombre', 'asunto', 'con_copia'…) o
    # de una sección ('cuerpo', 'anexos', 'formato', 'archivos'). Vacío = el
    # documento en general. Con esto el editor pinta cada observación JUNTO
    # al campo que hay que corregir, y quien corrige no tiene que adivinar.
    seccion: Mapped[str] = mapped_column(String(40), default="")
    # Estado al que se movió el documento con este comentario ("" si el
    # comentario se dejó sin cambiar de estado).
    estado_destino: Mapped[str] = mapped_column(String(20), default="")
    # A quién va dirigido (el responsable del momento), si se indicó.
    dirigido_a: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    resuelto: Mapped[bool] = mapped_column(default=False)
    resuelto_por: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    resuelto_en: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Respuesta de quien corrigió (cómo se levantó la observación).
    respuesta: Mapped[str] = mapped_column(Text, default="")
    # Qué dijo quien OBSERVÓ al ver la subsanación (Edison 2026-09-05):
    # '' = aún no la revisó · 'conforme' · (si sigue pendiente, la observación
    # se reabre y vuelve a resuelto=False).
    conformidad: Mapped[str] = mapped_column(String(20), default="")
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Asignacion(BaseQillqasqa):
    """Historial de responsables de un documento (append-only).

    La fila más reciente es el responsable vigente; `documentos.responsable_id`
    lo cachea para que la bandeja no tenga que consultar esta tabla por fila.
    """

    __tablename__ = "asignaciones_documento"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(
        ForeignKey("documentos.id", ondelete="CASCADE")
    )
    # NULL = se quitó el responsable (el documento queda sin dueño).
    responsable_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    asignado_por: Mapped[int] = mapped_column(Integer)
    # EN CALIDAD DE QUÉ se le encargó (2026-12-11, Edison: «yo le puse revisor, pero aquí sale como responsable»):
    # «revisor» cuando se le eligió al enviar el documento a revisión; vacío, un encargo cualquiera. La de la fila
    # más reciente es la función de quien lo tiene hoy, y con ella se le nombra en la ficha.
    funcion: Mapped[str] = mapped_column(String(20), default="", server_default="")
    nota: Mapped[str] = mapped_column(Text, default="")
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# =====================================================================
#  PROYECTOS (plataforma, piloto 2026-10-01)
# ---------------------------------------------------------------------
#  Un PROYECTO es un trabajo con fases, tareas, equipo y partes redactadas
#  en colaboración, que termina en uno o varios documentos (Edison
#  2026-10-01: «personas + proyectos + documentos + tareas + datos +
#  conocimiento + seguimiento + trazabilidad»). El primer tipo es el
#  PROYECTO DE LEY: sus fases salen del procedimiento oficial y sus partes
#  del esquema `proyecto-de-ley` del ecosistema (escritura/esquemas/), el
#  mismo que valida la plantilla LaTeX del marco. Todo es ADITIVO: tablas
#  nuevas, sin tocar las de la gestión documental; se relaciona con ella
#  por `proyecto_documentos`. Las fases, partes y requisitos de cada tipo
#  son DATOS (servicios/proyectos_plantillas.py), no código.
# =====================================================================


class Proyecto(BaseQillqasqa):
    __tablename__ = "proyectos"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(30), default="proyecto_de_ley")
    # Código interno estable (PL-2026-001); el número oficial llega al presentarlo.
    codigo: Mapped[str] = mapped_column(String(30), unique=True)
    titulo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(30), default="en_elaboracion")
    numero_oficial: Mapped[str] = mapped_column(String(60), default="")
    fecha_presentacion: Mapped[str] = mapped_column(String(20), default="")
    # Ficha: problema, objetivo, propuesta, autor, grupo, cámara, comisiones…
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)
    responsable_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    creado_por: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # Fase 5 (2026-10-01): edición simultánea de las partes (Yjs/Hocuspocus).
    # Apagada por defecto: se enciende un proyecto, se prueba y se extiende.
    colaboracion: Mapped[bool] = mapped_column(default=True)
    # Eliminado (2026-10-01): se retira, no se borra; deja de listarse.
    eliminado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    eliminado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ProyectoMiembro(BaseQillqasqa):
    """Equipo del proyecto: responsable, redactor, revisor, colaborador."""

    __tablename__ = "proyecto_miembros"
    __table_args__ = (UniqueConstraint("proyecto_id", "usuario_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    usuario_id: Mapped[int] = mapped_column(Integer)
    rol: Mapped[str] = mapped_column(String(20), default="colaborador")


class ProyectoFase(BaseQillqasqa):
    """Fase del proyecto, copiada de la plantilla de su tipo al crearlo."""

    __tablename__ = "proyecto_fases"

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    orden: Mapped[int] = mapped_column(Integer)
    clave: Mapped[str] = mapped_column(String(40))
    nombre: Mapped[str] = mapped_column(String(120))
    descripcion: Mapped[str] = mapped_column(Text, default="")
    # interna = dentro de la entidad; congreso = tras presentarlo (seguimiento).
    ambito: Mapped[str] = mapped_column(String(20), default="interna")
    # pendiente | en_curso | hecha | omitida
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")
    responsable_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    inicio: Mapped[str] = mapped_column(String(10), default="")
    limite: Mapped[str] = mapped_column(String(10), default="")
    # Requisitos verificables de la fase: [{texto, fuente, hecho}]
    requisitos: Mapped[list] = mapped_column(JSONB, default=list)
    depende_de: Mapped[list] = mapped_column(JSONB, default=list)


class ProyectoTarea(BaseQillqasqa):
    __tablename__ = "proyecto_tareas"

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    fase_id: Mapped[int | None] = mapped_column(
        ForeignKey("proyecto_fases.id", ondelete="SET NULL"), nullable=True
    )
    # Parte del texto a la que se refiere (clave de sección), si alguna.
    seccion: Mapped[str] = mapped_column(String(40), default="")
    titulo: Mapped[str] = mapped_column(Text)
    detalle: Mapped[str] = mapped_column(Text, default="")
    responsable_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    # por_hacer | en_curso | hecha
    estado: Mapped[str] = mapped_column(String(20), default="por_hacer")
    limite: Mapped[str] = mapped_column(String(10), default="")
    creado_por: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    hecha_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProyectoSeccion(BaseQillqasqa):
    """Una PARTE del texto (componente del esquema: fórmula legal, fundamentos,
    costo-beneficio…). Cada parte se edita por separado, con su responsable,
    su estado y su candado de edición: así varias personas trabajan a la vez
    en partes distintas sin pisarse, y se sabe quién está en cuál."""

    __tablename__ = "proyecto_secciones"
    __table_args__ = (UniqueConstraint("proyecto_id", "clave"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    clave: Mapped[str] = mapped_column(String(40))
    titulo: Mapped[str] = mapped_column(String(160))
    grupo: Mapped[str] = mapped_column(String(40), default="")
    orden: Mapped[int] = mapped_column(Integer)
    obligatoria: Mapped[bool] = mapped_column(default=True)
    # APAGADA (2026-12-02, Edison: «quiero poder desactivar algunas secciones, o sea ocultar esta
    # sección en PDF u otros»): la parte conserva su texto, su historia y su sitio en el panel, pero
    # no se compone en el .tex ni viaja a las exportaciones (.docx, .md). Es lo contrario de
    # «Quitar», que la borra con sus versiones: una exposición de motivos trae secciones que se
    # trabajan y que ESTE proyecto no presenta. Nace encendida (false): nadie se apaga solo.
    apagada: Mapped[bool] = mapped_column(default=False)
    contenido: Mapped[dict] = mapped_column(JSONB, default=dict)
    # borrador | en_revision | observada | aprobada
    estado: Mapped[str] = mapped_column(String(20), default="borrador")
    responsable_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, default=0)
    # Candado blando: quién la tiene abierta para escribir y desde cuándo.
    editando_por: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    editando_desde: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actualizado_por: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    actualizado_en: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Edición simultánea (fase 5). `borrador` es el «borrador vivo»: el JSON
    # que deriva el servidor compartido de lo que se va escribiendo, SIN ser
    # versión («Guardar» sigue creando la versión con nota). `colab_gen` es la
    # generación del texto compartido: sube cada vez que el contenido se
    # reemplaza por fuera de Yjs (encender/apagar, restaurar, guardar por
    # turnos) y va en el nombre del documento compartido, así un estado viejo
    # nunca se mezcla con uno nuevo (servicios/colab.py).
    borrador: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    borrador_en: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    borrador_por: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    colab_gen: Mapped[int] = mapped_column(Integer, default=0)


class ProyectoSeccionVersion(BaseQillqasqa):
    """Cada guardado de una parte (append-only): quién, cuándo, qué texto."""

    __tablename__ = "proyecto_seccion_versiones"

    id: Mapped[int] = mapped_column(primary_key=True)
    seccion_id: Mapped[int] = mapped_column(
        ForeignKey("proyecto_secciones.id", ondelete="CASCADE")
    )
    version: Mapped[int] = mapped_column(Integer)
    contenido: Mapped[dict] = mapped_column(JSONB, default=dict)
    nota: Mapped[str] = mapped_column(String(200), default="")
    usuario_id: Mapped[int] = mapped_column(Integer)
    # Linaje (Edison 2026-10-01, §9): de qué versión parte (la anterior al
    # guardar; la elegida al restaurar: «v5 restaurada desde v2») y en qué
    # estado quedó la parte.
    basada_en: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default="")
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ProyectoFuente(BaseQillqasqa):
    """Fuente que sustenta una afirmación: norma, dato, estudio, documento.
    `clave_externa` enlaza con el ecosistema (calibre:ID, zotero:KEY,
    datafw:paquete) sin copiar nada."""

    __tablename__ = "proyecto_fuentes"

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    tipo: Mapped[str] = mapped_column(String(20), default="norma")
    referencia: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text, default="")
    clave_externa: Mapped[str] = mapped_column(String(120), default="")
    seccion: Mapped[str] = mapped_column(String(40), default="")
    nota: Mapped[str] = mapped_column(Text, default="")
    creado_por: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ProyectoDocumento(BaseQillqasqa):
    """Documento de la gestión documental ligado al proyecto (el oficio que
    pide opinión, el PDF presentado, el cargo…), sin duplicar nada."""

    __tablename__ = "proyecto_documentos"
    __table_args__ = (UniqueConstraint("proyecto_id", "documento_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id", ondelete="CASCADE"))
    rol: Mapped[str] = mapped_column(String(60), default="")
    creado_por: Mapped[int] = mapped_column(Integer)


class ProyectoArchivo(BaseQillqasqa):
    """Archivo del proyecto (el PDF presentado, antecedentes, estudios)."""

    __tablename__ = "proyecto_archivos"

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    categoria: Mapped[str] = mapped_column(String(30), default="")
    etiqueta: Mapped[str] = mapped_column(Text, default="")
    nombre_archivo: Mapped[str] = mapped_column(Text)
    tamano: Mapped[int] = mapped_column(Integer, default=0)
    # Huella SHA-256 del archivo al recibirlo (conservación: prueba que el
    # firmado o el generado que se guarda es el mismo que se subió; 2026-10-01).
    sha256: Mapped[str] = mapped_column(String(64), default="")
    # Vigencia (2026-10-06): huella del CONTENIDO del que salió un PDF generado
    # (vigencia.huella_proyecto) y, en un firmado, la del generado sobre el que
    # se firmó (`base_id`). '' = archivo anterior: se cae a las fechas.
    huella: Mapped[str] = mapped_column(String(90), default="", server_default="")
    base_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subido_por: Mapped[int] = mapped_column(Integer)
    subido_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ProyectoActividad(BaseQillqasqa):
    """Bitácora del proyecto (append-only) y conversación: los comentarios
    son actividad con `tipo='comentario'`, con menciones (`@usuario`) que
    notifican. Una sola línea de tiempo: quién hizo o dijo qué, cuándo, en
    qué parte."""

    __tablename__ = "proyecto_actividad"

    id: Mapped[int] = mapped_column(primary_key=True)
    proyecto_id: Mapped[int] = mapped_column(ForeignKey("proyectos.id", ondelete="CASCADE"))
    usuario_id: Mapped[int] = mapped_column(Integer)
    tipo: Mapped[str] = mapped_column(String(30))
    seccion: Mapped[str] = mapped_column(String(40), default="")
    texto: Mapped[str] = mapped_column(Text, default="")
    menciones: Mapped[list] = mapped_column(JSONB, default=list)
    resuelto: Mapped[bool] = mapped_column(default=False)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ColabEstado(BaseQillqasqa):
    """Estado Yjs (bytes) de un texto en edición simultánea (fase 5). Una fila
    por documento compartido: `pl:<proyecto>:<parte>:<generación>`. Solo lo
    escribe la API, a pedido del servidor de colaboración; el contenido que
    cuenta sigue siendo el JSON de la parte (versiones y borrador vivo)."""

    __tablename__ = "colab_estado"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    documento: Mapped[str] = mapped_column(String(120), primary_key=True)
    estado: Mapped[bytes] = mapped_column(LargeBinary)
    actualizado_por: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# --- Semana de representación (2026-10-02) ---------------------------------------
# La semana se registra y se informa DENTRO del sistema (Edison 2026-10-02: «que la
# Semana de Representación sea el lugar donde se registra la información y también
# donde se construye y genera su informe final»). El modelo es el MISMO del generador
# del marco (generadores/informe-sr, docs/arquitectura.md §3): cada fila guarda en
# `datos` el diccionario que el generador lee de su YAML, sin traducirlo, para que
# exportar al expediente (servicios/semanas_sr.py) devuelva exactamente lo importado.
# Solo se sacan a columnas el código, el orden y los vínculos con otras tablas.


class SemanaSR(BaseQillqasqa):
    """Una semana de representación: su expediente (`expediente.yaml`), los datos
    generales y la prosa del informe (`informe.yaml`) y el resto de cada YAML de
    datos que no es su lista (días de `actividades.yaml`, `_meta` y portada de
    `fotos.yaml`)."""

    __tablename__ = "semanas_sr"

    id: Mapped[int] = mapped_column(primary_key=True)
    # SR-02; el ISR que la informa es ISR-02 (mismo número).
    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    numero: Mapped[int] = mapped_column(Integer)
    # Carpeta del expediente en ISR_RAIZ: 2026-09_SR-02_educacion-superior.
    carpeta: Mapped[str] = mapped_column(String(200), unique=True)
    # borrador | activo | hecho | archivado (NORMATIVA §2.1, como expediente.yaml).
    estado: Mapped[str] = mapped_column(String(20), default="borrador")
    expediente: Mapped[dict] = mapped_column(JSONB, default=dict)
    informe: Mapped[dict] = mapped_column(JSONB, default=dict)
    # {"actividades": {"dias": […]}, "pedidos": {}, "fotos": {"_meta": …, "portada": …}}
    resto: Mapped[dict] = mapped_column(JSONB, default=dict)
    # El ISR registrado en la gestión documental (serie ISR), cuando se numera.
    documento_id: Mapped[int | None] = mapped_column(
        ForeignKey("documentos.id", ondelete="SET NULL"), nullable=True
    )
    # Control de concurrencia, como documentos.version_contenido.
    version_contenido: Mapped[int] = mapped_column(Integer, default=0)
    creado_por: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ActividadSR(BaseQillqasqa):
    """Una actividad (A-NN) de `actividades.yaml`."""

    __tablename__ = "actividades_sr"
    __table_args__ = (UniqueConstraint("semana_id", "codigo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    semana_id: Mapped[int] = mapped_column(ForeignKey("semanas_sr.id", ondelete="CASCADE"))
    codigo: Mapped[str] = mapped_column(String(10))
    orden: Mapped[int] = mapped_column(Integer, default=0)
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)


class PedidoSR(BaseQillqasqa):
    """Un pedido (P-NNN) de `pedidos.yaml`. `documento_id` es el oficio con que se
    derivó (relación real con la gestión documental; `datos.documento_salida`
    guarda su código para el informe)."""

    __tablename__ = "pedidos_sr"
    __table_args__ = (UniqueConstraint("semana_id", "codigo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    semana_id: Mapped[int] = mapped_column(ForeignKey("semanas_sr.id", ondelete="CASCADE"))
    codigo: Mapped[str] = mapped_column(String(10))
    orden: Mapped[int] = mapped_column(Integer, default=0)
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)
    documento_id: Mapped[int | None] = mapped_column(
        ForeignKey("documentos.id", ondelete="SET NULL"), nullable=True
    )


class FotoSR(BaseQillqasqa):
    """Una fotografía (F-NNN) de `fotos.yaml`; el original vive en el banco
    (`resto.fotos._meta.banco` + `datos.origen`), nunca en la base."""

    __tablename__ = "fotos_sr"
    __table_args__ = (UniqueConstraint("semana_id", "codigo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    semana_id: Mapped[int] = mapped_column(ForeignKey("semanas_sr.id", ondelete="CASCADE"))
    codigo: Mapped[str] = mapped_column(String(10))
    orden: Mapped[int] = mapped_column(Integer, default=0)
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)


class Relacion(BaseQillqasqa):
    """Relación GENÉRICA entre dos cosas del sistema (2026-10-06, «Automatización»):
    lo que un texto cita o menciona (una ley, un libro, un documento, una persona…) y lo
    que el sistema asocia solo (el oficio que presenta un informe SR). Origen y destino
    van con el MISMO identificador que el mapa de relaciones (`doc:12`, `pl:3`, `sr:2`,
    `persona:7`, `inst:4`, `pedido:9`, `norma:ley-27795`, `libro:10086`): así el mapa
    (servicios/grafo.py) las lee sin traducir nada.

    `fuente` dice quién la creó: 'editor' (un nodo `referencia` del texto; se sincroniza
    en cada guardado: si el nodo desaparece, la relación también), 'texto' (insertada en
    un área de texto plano, p. ej. los textos del informe SR; se depura si el texto ya no
    aparece), 'auto' (asociación automática del sistema) o 'manual'. `contexto` separa los
    textos de un mismo origen (`cuerpo`, `seccion:fundamentos`, `informe:resumen`): quitar
    una cita de una parte no borra la misma cita de otra. Las manuales nunca las toca la
    sincronización. `datos` guarda lo que el mapa muestra sin volver a buscar (cita APA,
    enlace de la norma)."""

    __tablename__ = "relaciones"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())
    __table_args__ = (UniqueConstraint("origen", "destino", "tipo", "contexto", "fuente"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    origen: Mapped[str] = mapped_column(String(80), index=True)
    destino: Mapped[str] = mapped_column(String(120), index=True)
    # cita | referencia_normativa | menciona | presenta_informe | …
    tipo: Mapped[str] = mapped_column(String(30), default="menciona")
    contexto: Mapped[str] = mapped_column(String(80), default="")
    fuente: Mapped[str] = mapped_column(String(20), default="editor")
    automatica: Mapped[bool] = mapped_column(default=True)
    texto: Mapped[str] = mapped_column(Text, default="")
    datos: Mapped[dict] = mapped_column(JSONB, default=dict)
    creado_por: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Actuacion(BaseQillqasqa):
    """Una actuación del seguimiento de un documento propio (`doc:N`) o de un recibido
    (`entrada:M`) (2026-10-11; `docs/plataforma/propuesta-automatizacion.md` §3.6): lo que
    pasó entre los hitos fijos del trámite (una llamada, una reiteración, un compromiso de
    la entidad, una respuesta, una derivación). `origen` dice quién la trajo: 'persona'
    (escrita a mano), 'pegado' (del resultado de un prompt; no cuenta en el estado del
    trámite hasta que alguien la confirma: `confirmada_por`) o 'sistema'. Nada se borra:
    `retirada_en` la aparta."""

    __tablename__ = "actuaciones"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    entidad: Mapped[str] = mapped_column(String(80), index=True)
    fecha: Mapped[str] = mapped_column(String(10), default="")  # AAAA-MM-DD
    # envio | reiteracion | llamada | reunion | respuesta | compromiso | derivacion | nota
    clase: Mapped[str] = mapped_column(String(20), default="nota")
    texto: Mapped[str] = mapped_column(Text, default="")
    fuente: Mapped[str] = mapped_column(String(200), default="")
    origen: Mapped[str] = mapped_column(String(20), default="persona")  # persona | pegado | sistema
    confirmada_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confirmada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pegado_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # La RUTA dentro de la entidad (2026-11-07, Edison: «en qué oficina se encuentra, qué funcionario está a cargo, cuándo
    # fue derivado, con qué código»): la oficina o unidad, el funcionario, el código de seguimiento o n.º de registro que
    # dio la entidad y el enlace de su mesa de partes para consultarlo. Solo lo que consta en la fuente.
    oficina: Mapped[str] = mapped_column(String(300), default="", server_default="")
    funcionario: Mapped[str] = mapped_column(String(300), default="", server_default="")
    codigo: Mapped[str] = mapped_column(String(120), default="", server_default="")
    enlace: Mapped[str] = mapped_column(String(500), default="", server_default="")
    # A QUIÉN del documento se refiere (2026-11-12, Edison: «se envió a un destinatario y con copia a otro; el seguimiento
    # debe ser de los dos de manera independiente»): el nombre del destinatario o de la copia tal como lo escribe el
    # documento (la misma clave que la etiqueta de su cargo); vacío = el documento entero o no consta.
    destino: Mapped[str] = mapped_column(String(300), default="", server_default="")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    retirada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EnvioDocumento(BaseQillqasqa):
    """Un envío de un documento propio a UN destinatario por WhatsApp, correo o en físico (2026-10-31,
    servicios/envios.py). Copiar el mensaje o abrir WhatsApp lo deja «pendiente»: no prueba nada. «enviado» y
    «confirmado» (por el destinatario) los declara una persona y quedan como confirmación manual. Un envío declarado
    cubre a su destinatario para el paso a ENVIADO; uno confirmado cuenta como su constancia de recepción. Nada se
    borra: `anulado_en`."""

    __tablename__ = "envios_documento"
    # Del espacio personal (2026-11-18): nace marcada si se crea dentro de él (servicios/personal.py).
    personal: Mapped[bool] = mapped_column(default=False, server_default=sql_false())

    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), index=True)
    # La clave del destinatario (servicios/matriz.py::Destino.clave; «*» = a la organización sin nombre) y cómo se
    # mostraba al enviarlo.
    destino_clave: Mapped[str] = mapped_column(String(200), default="")
    destinatario: Mapped[str] = mapped_column(String(300), default="")
    persona_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    via: Mapped[str] = mapped_column(String(20))  # whatsapp | correo | presencial
    contacto: Mapped[str] = mapped_column(String(200), default="")  # el número o el correo usado
    finalidad: Mapped[str] = mapped_column(String(20), default="")
    plantilla_version: Mapped[int] = mapped_column(Integer, default=1)
    texto: Mapped[str] = mapped_column(Text, default="")
    # El PDF que se compartió: el firmado (su adjunto) o el oficial (NULL).
    adjunto_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")  # pendiente | enviado | confirmado
    confirmacion: Mapped[str] = mapped_column(String(20), default="manual")
    creado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    enviado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    enviado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmado_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confirmado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anulado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



# --- Hojas (2026-11-19) -------------------------------------------------------------
# Edison: «modo Word, sin formularios, para que el usuario se sienta libre de tomar sus apuntes, sus notas, generar
# oralizaciones… no tiene nada de trámite documentario ni firma». Una hoja es un texto libre con el papel de la entidad
# (servicios/hojas.py): sin número, sin estado, sin versiones del trámite. Es de quien la crea; compartida, la ve y la
# edita el equipo.


class Hoja(BaseQillqasqa):
    __tablename__ = "hojas"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Cómo se llama en la lista (no se imprime salvo que se pida, `imprimir_titulo`).
    titulo: Mapped[str] = mapped_column(String(200), default="")
    imprimir_titulo: Mapped[bool] = mapped_column(default=False, server_default=sql_false())
    # El papel del PDF (2026-12-07; servicios/hojas_formatos.py::PAPELES): camara (por omisión), congreso o blanco. Lo aplica la
    # clase `hoja` del marco al leer \meta{papel}.
    papel: Mapped[str] = mapped_column(String(20), default="camara", server_default="camara")
    # El JSON del editor (TipTap), el mismo que el cuerpo de un documento.
    cuerpo: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Cada guardado la sube: dos pestañas no se pisan (409 si `version_base` no coincide).
    version: Mapped[int] = mapped_column(Integer, default=1)
    dueno_id: Mapped[int] = mapped_column(Integer, index=True)
    compartida: Mapped[bool] = mapped_column(default=False, server_default=sql_false())
    creada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    actualizada_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Quitarla la aparta (no se borra la fila).
    eliminada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

# Su bandeja de salida durable (Q4a; servicios/qillqasqa_eventos.py): lo que cuenta y avisa, para el repartidor.
BANDEJA = tabla_bandeja(BaseQillqasqa.metadata, "qillqasqa_bandeja")
