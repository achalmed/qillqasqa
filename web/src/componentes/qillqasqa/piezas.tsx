/**
 * Las piezas del anfitrión que Gestión documental, Proyectos de ley y la Semana pintan (Qillqasqa Q6b-2e, 2026-10-21),
 * con sus tipos, como las de la Mesa de Partes (`componentes/entradas/piezas.tsx`): el directorio (autocompletar y
 * agregar), la tabla del pegado y los botones del prompt, las actuaciones del seguimiento, quién más está (presencia),
 * la mesa de partes virtual, OpenProject, el visor completo, la Mediateca, la Agenda de un documento y los accesos al
 * directorio del destinatario (su ficha, su organigrama y la persona en una ventana sobre el documento).
 * Las da Qillqa por nombre (`<Pieza>` de Tiqsi web); sola, no están: el destinatario se escribe a mano y lo demás no
 * aparece.
 */
import type { ReactNode } from 'react'
import TextField from '@mui/material/TextField'
import { Pieza, hayPieza, type ArchivoVisor } from '@qillqa/tiqsi'
import type { Eleccion, FotoElegida, Persona, RefDir } from './apoyo'
import type { PegadoAplicado, RespuestaPegado } from './pegar'
import type { Como, PersonaDirectorio, Por } from '../../viasDestinatario'

// --- el directorio ---------------------------------------------------------------------------------------------------

export interface PropsAutocompletado {
  etiqueta: ReactNode
  valor: string
  alEscribir: (v: string) => void
  alElegir: (e: Eleccion) => void
  /** Al salir del campo (para preguntar si el nombre libre va al directorio). */
  alSalir?: () => void
  /** Texto pegado de varias líneas (un bloque de destinatario): true si lo repartió. */
  alPegar?: (texto: string) => boolean
  sx?: object
  /** Solo personas o solo instituciones (2026-11-12). Un anfitrión anterior ofrece las dos. */
  solo?: 'personas' | 'instituciones'
}

/** Sin el directorio (sola), el destinatario se escribe como texto libre. */
export function AutocompletadoDirectorio(props: PropsAutocompletado) {
  const respaldo = (
    <TextField fullWidth size="small" label={props.etiqueta} value={props.valor} onChange={(e) => props.alEscribir(e.target.value)}
      onBlur={props.alSalir} sx={props.sx} />
  )
  return <Pieza pieza="directorio.Autocompletado" respaldo={respaldo} {...props} />
}

export function DialogoAgregarDirectorio(props: {
  abierto: boolean
  inicial: { nombre: string; cargo: string; tratamiento?: string }
  /** Registro a editar (PUT); null = agregar uno nuevo. */
  editar?: RefDir | null
  alCerrar: () => void
  alCreado: (ref: RefDir) => void
  alAvisar?: (tipo: 'success' | 'error', texto: string) => void
}) {
  return <Pieza pieza="directorio.DialogoAgregar" {...props} />
}

/** Una pestaña propia en la ventana del directorio del destinatario (Gestión documental: otros documentos con esa
 *  institución). `institucion` es la ficha del directorio que se está mirando. */
export interface PestanaDirectorio {
  clave: string
  etiqueta: string
  icono?: ReactNode
  contenido: (contexto: { institucion: { id: number; nombre: string; siglas: string } | null; cerrar: () => void }) => ReactNode
}

/** Bajo «Institución o entidad del destinatario» (2026-10-28): lo que el directorio sabe del destinatario, en una
 *  ventana encima del documento. Sin nada conocido, o sola, no se pinta. `vertical`: una pastilla por renglón, en la
 *  columna izquierda de la ficha. */
export function AccesosDirectorio(props: {
  institucion: string; persona?: string; extras?: PestanaDirectorio[]; vertical?: boolean
  /** Desde la ficha del destinatario, poner a un contacto relacionado como destinatario o como copia (2026-10-31). */
  alUsar?: (p: PersonaDirectorio, por: Por, como: Como) => void
}) {
  return <Pieza pieza="directorio.Accesos" {...props} />
}

// --- el pegado y el seguimiento --------------------------------------------------------------------------------------

export interface PropsPegarResultado<P> {
  /** Endpoint de pegado del módulo (`/api/documentos/pegar`…). */
  ruta: string
  tipos: string[]
  actual: Record<string, unknown>
  cuerpoExtra?: Record<string, unknown>
  alAplicar: (campos: Record<string, unknown>, aplicado: PegadoAplicado, respuesta: RespuestaPegado<P>) => void
  propuestas?: (respuesta: RespuestaPegado<P>) => ReactNode
  abiertoAlInicio?: boolean
  compacto?: boolean
  etiquetaBoton?: string
  textoInicial?: string
}

export function PegarResultado<P = Record<string, unknown>>(props: PropsPegarResultado<P>) {
  return <Pieza pieza="pegado.Resultado" {...props} />
}

/** Copiar o descargar el prompt institucional de un formato. */
export function BotonesPrompt(props: { tipo: string; compacto?: boolean; soloCopiar?: boolean; soloDescargar?: boolean }) {
  return <Pieza pieza="pegado.BotonesPrompt" {...props} />
}

export function Actuaciones(props: { entidad: string; soloLectura?: boolean; compacto?: boolean; version?: number; acciones?: ReactNode }) {
  return <Pieza pieza="seguimiento.Actuaciones" {...props} />
}

// --- quién más está, la mesa de partes, OpenProject, el visor, la Mediateca y la Agenda ----------------------------

/** Quién más está en el documento o en el proyecto (la presencia del anfitrión). */
export function EquipoEnLinea(props: { documentoId?: number; lugar?: { proyecto_id: number; seccion?: string }; equipoExterno?: Persona[] }) {
  return <Pieza pieza="presencia.Equipo" {...props} />
}

/** ¿Hay mesa de partes virtual? (la da el anfitrión; sola, no se ofrece) */
export const hayMesaDePartes = (): boolean => hayPieza('mesa.Dialogo')

/** Enviar un documento por la mesa de partes virtual de su institución (con la extensión del navegador). */
export function DialogoMesaDePartes(props: { documentoId: number | null; alCerrar: () => void; alVolver?: () => void }) {
  return <Pieza pieza="mesa.Dialogo" {...props} />
}

/** «Ver en OpenProject» de `qillqa:doc:12`, `qillqa:pl:3`… si ya está reflejado. */
export function BotonOpenProject(props: { clave: string; compacto?: boolean }) {
  return <Pieza pieza="openproject.Boton" {...props} />
}

/** El visor completo (pdf.js, con la lista de archivos del documento, como Outlook). */
export function VisorAvanzado(props: {
  url: string
  nombre: string
  abierto: boolean
  alCerrar: () => void
  paginaInicial?: number
  alDescargar?: () => void
  archivos?: ArchivoVisor[]
  claveInicial?: string
}) {
  return <Pieza pieza="visor.Avanzado" {...props} />
}

/** ¿Está el visor de dentro de la ficha? Lo da el anfitrión; sola, la vista previa es el lector del navegador. */
export const hayVisorIncrustado = (): boolean => hayPieza('visor.Incrustado')

/** El mismo visor (pdf.js) DENTRO de la ficha, con una sola barra: buscar, hojas, zoom, girar, los botones del módulo
 *  (`acciones`), imprimir, descargar y ampliar. `clave` dice qué archivo es: mientras no cambie, una `url` nueva es el
 *  mismo archivo vuelto a armar y conserva la hoja y el zoom. */
export function VisorIncrustado(props: {
  url: string
  nombre: string
  clave?: string
  alDescargar?: () => void
  acciones?: ReactNode
  /** Lo último de la barra: cerrar u ocultar el panel que lo contiene. */
  final?: ReactNode
  alAmpliar?: () => void
  sx?: object
}) {
  return <Pieza pieza="visor.Incrustado" {...props} />
}

/** Elegir fotos de la Mediateca. */
export function Selector(props: {
  abierto: boolean
  titulo?: string
  multiple?: boolean
  accion?: string
  alCerrar: () => void
  alElegir: (fotos: FotoElegida[]) => void | Promise<void>
}) {
  return <Pieza pieza="mediateca.Selector" {...props} />
}

/** Las fechas de un documento en la Agenda (crear una tarea o un evento vinculado). */
export function BotonAgendaDocumento(props: {
  documentoId: string
  texto: string
  recarga?: unknown
  alAvisar?: (tipo: 'success' | 'error' | 'info', texto: string) => void
}) {
  return <Pieza pieza="tareas.BotonAgendaDocumento" {...props} />
}

// --- Yachay --------------------------------------------------------------------------------------------------------

/** ¿Está la ficha breve de una norma de Yachay? (la da el anfitrión con Yachay; sola, no). */
export const hayVistazoNorma = (): boolean => hayPieza('normas.Vistazo')

/** Una norma citada en una ventana sobre el documento (2026-11-14): su vigencia, sus estudios, cuadernos y análisis,
 *  «Ver la ficha completa» y «Armar un estudio». `antesDeSalir` guarda lo escrito antes de ir a Yachay. */
export function VistazoNorma(props: {
  clave: string
  abierto: boolean
  alCerrar: () => void
  alerta?: { estado: string; texto: string } | null
  antesDeSalir?: () => Promise<unknown> | void
}) {
  return <Pieza pieza="normas.Vistazo" {...props} />
}
