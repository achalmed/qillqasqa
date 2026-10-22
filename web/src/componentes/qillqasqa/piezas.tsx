/**
 * Las piezas del anfitrión que Gestión documental, Proyectos de ley y la Semana pintan (Qillqasqa Q6b-2e, 2026-10-21),
 * con sus tipos, como las de la Mesa de Partes (`componentes/entradas/piezas.tsx`): el directorio (autocompletar y
 * agregar), la tabla del pegado y los botones del prompt, las actuaciones del seguimiento, quién más está (presencia),
 * la mesa de partes virtual, OpenProject, el visor completo, la Mediateca y la Agenda de un documento.
 * Las da Qillqa por nombre (`<Pieza>` de Tiqsi web); sola, no están: el destinatario se escribe a mano y lo demás no
 * aparece.
 */
import type { ReactNode } from 'react'
import TextField from '@mui/material/TextField'
import { Pieza, hayPieza, type ArchivoVisor } from '@qillqa/tiqsi'
import type { Eleccion, FotoElegida, Persona, RefDir } from './apoyo'
import type { PegadoAplicado, RespuestaPegado } from './pegar'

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
export function BotonesPrompt(props: { tipo: string; compacto?: boolean; soloCopiar?: boolean }) {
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
export function DialogoMesaDePartes(props: { documentoId: number | null; alCerrar: () => void }) {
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
