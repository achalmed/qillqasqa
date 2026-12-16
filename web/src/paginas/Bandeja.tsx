import { ACEPTA_FIRMADO, subirFirmado } from '../firmados'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined'
import CompareOutlinedIcon from '@mui/icons-material/CompareOutlined'
import ExpandMoreIcon from '@mui/icons-material/ExpandMore'
import DialogoCompartir from '../componentes/DialogoCompartir'
import IosShareOutlinedIcon from '@mui/icons-material/IosShareOutlined'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import ViewListOutlinedIcon from '@mui/icons-material/ViewListOutlined'
import ViewKanbanOutlinedIcon from '@mui/icons-material/ViewKanbanOutlined'
import AltRouteOutlinedIcon from '@mui/icons-material/AltRouteOutlined'
import AccountBalanceOutlinedIcon from '@mui/icons-material/AccountBalanceOutlined'
import EventNoteOutlinedIcon from '@mui/icons-material/EventNoteOutlined'
import VistasBandeja, { type VistaBandeja } from '../componentes/VistasBandeja'
import EspacioSeguimiento from '../componentes/espacio/EspacioSeguimiento'
import VisorRapido from '../componentes/VisorRapido'
import { abreVisorRapido } from '../visorRapido'
import { pulsacionLarga, SX_SIN_SELECCION } from '../pulsacionLarga'
import { useLocation, useNavigate, useSearchParams } from 'react-router'
import Typography from '@mui/material/Typography'
import PersonOutlineIcon from '@mui/icons-material/PersonOutline'
import Container from '@mui/material/Container'
import Button from '@mui/material/Button'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TablePagination from '@mui/material/TablePagination'
import Paper from '@mui/material/Paper'
import Chip from '@mui/material/Chip'
import Alert from '@mui/material/Alert'
import Snackbar from '@mui/material/Snackbar'
import CircularProgress from '@mui/material/CircularProgress'
import Box from '@mui/material/Box'
import TextField from '@mui/material/TextField'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import InputAdornment from '@mui/material/InputAdornment'
import IconButton from '@mui/material/IconButton'
import Switch from '@mui/material/Switch'
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined'
import Tooltip from '@mui/material/Tooltip'
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked'
import Dialog from '@mui/material/Dialog'
import Divider from '@mui/material/Divider'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import ArrowDropDownIcon from '@mui/icons-material/ArrowDropDown'
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward'
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward'
import SearchIcon from '@mui/icons-material/Search'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import SwapVertIcon from '@mui/icons-material/SwapVert'
import TravelExploreIcon from '@mui/icons-material/TravelExplore'
import VisibilityIcon from '@mui/icons-material/Visibility'
import VisibilityOffIcon from '@mui/icons-material/VisibilityOff'
import ViewColumnIcon from '@mui/icons-material/ViewColumn'
import FactCheckIcon from '@mui/icons-material/FactCheck'
import SaveIcon from '@mui/icons-material/Save'
import AttachFileIcon from '@mui/icons-material/AttachFile'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import TuneIcon from '@mui/icons-material/Tune'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import VerticalSplitOutlinedIcon from '@mui/icons-material/VerticalSplitOutlined'
import EditNoteIcon from '@mui/icons-material/EditNote'
import SwapHorizIcon from '@mui/icons-material/SwapHoriz'
import AssignmentTurnedInIcon from '@mui/icons-material/AssignmentTurnedIn'
import Collapse from '@mui/material/Collapse'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import ListSubheader from '@mui/material/ListSubheader'
import useMediaQuery from '@mui/material/useMediaQuery'
import { alpha, useTheme, type Theme } from '@mui/material/styles'
import Checkbox from '@mui/material/Checkbox'
import Badge from '@mui/material/Badge'
import DownloadIcon from '@mui/icons-material/Download'
import FolderOpenIcon from '@mui/icons-material/FolderOpen'
import { COLOR_ESTADO, ETIQUETA_ESTADO } from '../estados'
import DialogoIncorporar from '../componentes/DialogoIncorporar'
import CargarWordDocumentos from '../componentes/CargarWordDocumentos'
import { type CampoEsquema } from '../componentes/FormularioCampos'
import AvisoSync from '../componentes/AvisoSync'
import GuiaFlujo from '../componentes/GuiaFlujo'
import BarraSinConexion from '../componentes/BarraSinConexion'
import BotonPaso from '../componentes/BotonPaso'
import type { Etapa } from '../flujo'
import PanelSeguimiento, { ChipTramite, faltaTramite, type Tramite, type MiembroEquipo } from '../componentes/PanelSeguimiento'
import { PALETA, api, esSinServidor, subirArchivo, descargarArchivo, avisar, confirmar, servicio, Marco, ElegirEntrada, TablaDesplazable,
  FICHA, FilaTeselas, FranjaTitulo, LineaContexto, Tesela, VacioFicha, entrada, filaVelo, parteDe } from '@qillqa/tiqsi'
import { EstadoDocumento } from '../componentes/EstadoDocumento'
import { BotonActualizar, MarcaCopiaTelegram } from '@qillqa/tiqsi/estilo'
import type { CopiaTelegram } from '@qillqa/tiqsi/copias-telegram'
import { carpetaGuardada, elegirCarpeta, escribirEn, guardarEn, ofrecerAlVolver, permisoCarpeta, puedeElegirCarpeta, traerArchivo } from '../componentes/qillqasqa/apoyo'
import { copiarTexto, textoDeMensaje, valorDelBloque } from '../componentes/qillqasqa/pegar'
import { DialogoMesaDePartes, hayMesaDePartes } from '../componentes/qillqasqa/piezas'
import DialogoEnviar from '../componentes/DialogoEnviar'
import SendOutlinedIcon from '@mui/icons-material/SendOutlined'
import FiltroColumna, { type ValorColumna } from '../componentes/FiltroColumna'
import { AvisoPlazo, DialogoReiterar, type PlazoDoc } from '../componentes/CeldaPlazo'
import DialogoPapelera from '../componentes/DialogoPapelera'
import DialogoRepartirSeguimiento from '../componentes/seguimiento/DialogoRepartirSeguimiento'
import DialogoCargo, { type DatosCargo } from '../componentes/DialogoCargo'
import DialogoRevision from '../componentes/DialogoRevision'
import DialogoDuplicar from '../componentes/DialogoDuplicar'
import { alCambiarDocumentos, avisarCambioDocumentos } from '../canalDocumentos'
import { viva } from '../lecturaViva'
import QuienLoVe, { pedirEquipo } from '../componentes/QuienLoVe'
import GroupAddOutlinedIcon from '@mui/icons-material/GroupAddOutlined'
import { detalleQuienLoVe, rotuloQuienLoVe } from '../quienLoVe'
import { miId } from '../sesion.ts'
import { esMio } from '../encargo'
import { destinatariosConConstancia } from '../canalesEntrega'
import { avisoFaltan, enumerar } from '../minimos'
import { FiltroEtiquetas, MarcasEtiquetas } from '../componentes/Etiquetas'
import { autosDisponibles, pasaEtiquetas, type ElegidaFiltro, type EtiquetaAuto } from '../etiquetas'
import { claveDia, conSeparadores, etiquetaDia, seccionBandeja, TITULO_SECCION } from '../diasBandeja'
import { coincideBusqueda, DESDE_BANDEJA, guardarLista, ordenar } from '../ordenBandeja'
import { avisaLaBusqueda, notaDeBusqueda } from '../ordenBandeja'
import type { ModoBandeja, Orden } from '../ordenBandeja'
import RestoreFromTrashOutlinedIcon from '@mui/icons-material/RestoreFromTrashOutlined'

interface Recepcion {
  id: number
  etiqueta: string
}

/** Cuántos destinatarios tienen ya algún cargo. No cuántos cargos hay: el mismo destinatario puede tener el de la mesa
 *  de partes, el del correo y el de WhatsApp (2026-12-11, `canalesEntrega.ts`). */
const conCargo = (doc: { destinatarios: string[]; recepciones: Recepcion[] }) =>
  destinatariosConConstancia(doc.destinatarios, doc.recepciones.map((r) => ({ ...r, nombre: '' })), [])

type Pieza = 'pdf' | 'firmado' | 'cargos' | 'expediente'
const textoPiezas = (p: Set<Pieza>) =>
  [...p].map((k) => ({ pdf: 'PDF', firmado: 'firmados', cargos: 'cargos', expediente: 'expedientes' }[k])).join(' + ')

interface ResumenDocumento {
  /** Con cuál de los cuatro ámbitos halló el servidor esta fila, cuánto se acerca y con qué otras formas buscó
   *  (2026-12-09): solo las trae la búsqueda avanzada. */
  modo?: ModoBandeja
  puntaje?: number
  tambien?: string[]
  id: number
  tipo: string
  tipo_nombre: string
  numero: number | null
  numero_completo: string
  estado: string
  origen: string
  asunto: string
  destinatario: string
  folios: number | null
  firmado_id: number | null
  recepciones: Recepcion[]
  destinatarios: string[]
  instituciones: string[]
  anexos: number
  transiciones: string[]
  /** Lo que le falta para enviar a revisión (2026-10-29, minimos.ts): se dice antes de intentarlo. */
  faltan?: string[]
  /** Enviado y con documento de respuesta: «Respondido» en verde bajo el asunto (AvisoPlazo). */
  atendido?: boolean
  procesado_por: string
  /** Quien lo procesó; sin encargo, «A mi cargo» lo cuenta suyo (2026-10-27). */
  procesado_por_id?: number | null
  // Ruta del oficio (generado → enviado → constancia → STD) y su check verde.
  tramite: Tramite
  // Quién tiene el documento en mano y cuántas observaciones/indicaciones
  // siguen abiertas (Edison 2026-09-04).
  responsable: string
  /** Quién tiene el encargo (lo envía la API; «A mi cargo» lo compara con la sesión). */
  responsable_id?: number | null
  comentarios_pendientes: number
  oculto: boolean
  /** Borrador que solo ven su autor y su responsable (2026-10-29, servicios/visibilidad.py). */
  privado?: boolean
  /** Con quién lo comparte su autor mientras es privado (2026-12-11): ids de cuentas. */
  privado_con?: number[]
  /** Sus etiquetas, ids del catálogo (2026-10-29). */
  etiquetas?: number[]
  /** Las automáticas (destinatario, siglas, provincia, actividad), con `apagada` si se apagaron. */
  etiquetas_auto?: EtiquetaAuto[]
  /** Esta cuenta puede volverlo privado (su autora, borrador sin número). */
  puede_privar?: boolean
  /** Sin nada escrito todavía (solo en «Mi área»: la bandeja no los lista). */
  vacio?: boolean
  actualizado_en: string
  // Fecha OFICIAL del documento (campos.fecha, ISO); la columna «Fecha» la
  // muestra. actualizado_en (última modificación) pasa al tooltip.
  fecha: string | null
  /** El plazo de respuesta de lo que pide (15 días hábiles; 7 la reiteración), o null si no lleva (2026-10-22). */
  plazo?: PlazoDoc | null
  /** Los que parecen el mismo documento hecho dos veces (servicios/duplicados.py, 2026-10-22). */
  parecidos?: { id: number; numero_completo: string; asunto: string; fecha: string; estado: string; parecido: number }[]
  /** Lo que su aviso tiene en el grupo de Telegram (2026-12-07); ausente: el chat no contestó y no se pinta marca. */
  copias_telegram?: CopiaTelegram[]
}

interface TipoDoc {
  codigo: string
  nombre: string
  serie?: string
  campos?: CampoEsquema[]
  /** Su PDF se hace fuera del editor (ISR, recibido): no se ofrece en «Nuevo documento». */
  externo?: boolean
}

// El ISR se numera y registra desde Semana de representación, que tiene sus datos y su
// PDF aprobado (Edison 2026-10-02); aquí solo se ve, se firma y se entrega.
const SOLO_DESDE_SU_MODULO = ['informe_sr']

type Estado = 'cargando' | 'error' | 'ok'

// De dónde salió el documento (va en el tooltip del número, no en un chip).
const ETIQUETA_ORIGEN: Record<string, string> = {
  qillqa: 'Plataforma',
  framework: 'Archivo (LaTeX)',
  manual: 'Elaborado fuera del sistema (PDF incorporado)',
}

// «Nuevo documento» es el paso 1 del proceso: fuera de un documento no hay
// avance que medir, así que la etapa se arma a mano y siempre está pendiente.
// Los pasos 2 a 7 se numeran ya dentro del documento (ver flujo.ts).
const PASO_NUEVO: Etapa = {
  clave: 'redactar',
  titulo: 'Redactar',
  accion: 'redactar',
  // 2026-10-06: ayuda acortada (los pasos numerados los explica GuiaFlujo).
  ayuda: 'Empiece aquí: cree y redacte el documento.',
  orden: 1,
  hecho: false,
  actual: true,
}

// La vista de la bandeja se conserva durante la SESIÓN del navegador
// (sessionStorage): al volver de un documento o de otra sección se restauran
// filtros, orden, página y posición sin reiniciar nada (regla Edison
// 2026-08-24). Una sesión NUEVA parte del predeterminado; orden/dirección/
// filas se siembran de localStorage (predeterminado de largo plazo).
const CLAVE_SS = 'qillqa_bandeja'
// «Mi área de trabajo» es esta misma bandeja con lo propio (2026-10-29): recuerda lo suyo aparte. La fija el
// componente al empezar cada render (hay una sola bandeja montada a la vez).
let claveSS = CLAVE_SS
const leerSS = (k: string): string | null => {
  try {
    return sessionStorage.getItem(`${claveSS}_${k}`)
  } catch {
    return null
  }
}
const guardarSS = (k: string, v: string): void => {
  try {
    sessionStorage.setItem(`${claveSS}_${k}`, v)
  } catch {
    /* modo privado / cuota llena: la continuidad es best-effort */
  }
}

// Columnas de la bandeja. El orden DEBE coincidir con el de las celdas del
// cuerpo. `texto` = admite recorte a 1/2/3 líneas; las demás llevan widgets.
// El admin ajusta ancho/líneas y los guarda como predeterminado de la entidad.
interface ColDef {
  key: string
  label: string
  texto: boolean
  align?: 'center' | 'right'
  /** El rol invitado (cuenta de consulta) no la ve: dato interno del equipo. */
  soloEquipo?: boolean
  /** Columna de la mecánica de la tabla (la casilla de selección): no se
   *  configura, no se redimensiona y no viaja al ajuste `bandeja_columnas`. */
  fija?: boolean
  anchoDef: number
  lineasDef: number
  /** Solo en «Mi área de trabajo» (2026-10-29). */
  soloArea?: boolean
}
const COLUMNAS: ColDef[] = [
  // «Mi área»: la cuenta sucesiva 1, 2, 3… (Edison 2026-10-29: «para saber cuántos documentos tengo»).
  { key: 'n', label: 'N.º', texto: false, align: 'center', soloArea: true, fija: true, anchoDef: 48, lineasDef: 1 },
  // Casilla para marcar documentos y descargar sus PDF de una vez
  // (Edison 2026-09-08). Va primera, como en cualquier lista con selección.
  { key: 'sel', label: '', texto: false, align: 'center', fija: true, anchoDef: 46, lineasDef: 1 },
  // SEGUIMIENTO entre las primeras (Edison 2026-10-01: «es una función
  // importante dentro del flujo de trabajo»): antes iba al final, tras la
  // fecha, mezclado con ocultar y eliminar. Fija como la casilla: siempre a la
  // vista, sin ancho configurable.
  { key: 'seguimiento', label: 'Seguimiento', texto: false, align: 'center', fija: true, anchoDef: 44, lineasDef: 1 },
  // QUIÉN LO HIZO, al principio y en poco (2026-10-22, Edison: «la columna de quién lo hizo debe estar en las primeras
  // partes, para que no se estén desplazando horizontalmente»; antes «Procesado por», 130 px casi al final): sus
  // iniciales, con el nombre al pasar el cursor. Fija como el seguimiento.
  { key: 'autor', label: 'Por', texto: false, align: 'center', soloEquipo: true, fija: true, anchoDef: 44, lineasDef: 1 },
  // Tipo en 2 líneas: «Oficio múltiple», «Memorando circular»… se acomodan
  // al ancho sin cortar ni ensanchar la columna (pedido 2026-08-24).
  { key: 'tipo', label: 'Tipo', texto: true, anchoDef: 110, lineasDef: 2 },
  { key: 'numero', label: 'N.º de documento', texto: true, anchoDef: 96, lineasDef: 1 },
  { key: 'asunto', label: 'Asunto', texto: true, anchoDef: 280, lineasDef: 2 },
  { key: 'destinatario', label: 'Destinatario', texto: true, anchoDef: 180, lineasDef: 2 },
  { key: 'institucion', label: 'Institución destino', texto: true, anchoDef: 150, lineasDef: 2 },
  { key: 'estado', label: 'Estado', texto: false, anchoDef: 120, lineasDef: 1 },
  { key: 'folios', label: 'Folios', texto: false, align: 'center', anchoDef: 68, lineasDef: 1 },
  { key: 'firmado', label: 'Firmado', texto: false, align: 'center', anchoDef: 76, lineasDef: 1 },
  { key: 'recepcion', label: 'Recepción', texto: false, align: 'center', anchoDef: 92, lineasDef: 1 },
  // Check verde del proceso documental completo: generado + enviado +
  // constancia de recepción + registrado en el STD del Congreso.
  { key: 'tramite', label: 'Trámite', texto: false, align: 'center', anchoDef: 80, lineasDef: 1 },
  // Check de registro en el STD del Congreso (Edison 2026-09-05): se ve de un
  // vistazo qué documento ya se cargó al sistema de trámite.
  { key: 'std', label: 'STD', texto: false, align: 'center', anchoDef: 64, lineasDef: 1 },
  { key: 'responsable', label: 'Responsable', texto: true, anchoDef: 130, lineasDef: 2 },
  { key: 'anexos', label: 'Anexos', texto: false, align: 'center', anchoDef: 72, lineasDef: 1 },
  { key: 'fecha', label: 'Fecha', texto: true, anchoDef: 100, lineasDef: 1 },
  // «Mi área de trabajo»: quién lo ve (el interruptor) y abrir en Formato Word (2026-10-29).
  { key: 'visible', label: 'Quién lo ve', texto: false, soloArea: true, fija: true, anchoDef: 132, lineasDef: 1 },
  { key: 'word', label: 'Word', texto: false, align: 'center', soloArea: true, fija: true, anchoDef: 64, lineasDef: 1 },
  { key: 'acciones', label: '', texto: false, align: 'right', anchoDef: 88, lineasDef: 1 },
]
// La mini bandeja de «Mi área» (Edison 2026-10-29: «solo una versión más resumida: quita algunas columnas y agrega las
// que necesitas»): lo necesario para seguir lo propio sin número.
// Las etiquetas automáticas que se ven en la fila de la bandeja (las demás, en Word y en el filtro; 2026-10-29).
const GRUPOS_AUTO_EN_BANDEJA = new Set(['Siglas', 'Actividad'])
const COLUMNAS_AREA = new Set(['n', 'tipo', 'asunto', 'destinatario', 'estado', 'fecha', 'visible', 'word', 'acciones'])

/** «07/12, 09:00» para el detalle de la marca de Telegram: la misma forma breve con que el chat dice las horas. */
const fechaDeCopia = (iso: string): string => {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const dos = (n: number) => String(n).padStart(2, '0')
  return `${dos(d.getDate())}/${dos(d.getMonth() + 1)}, ${dos(d.getHours())}:${dos(d.getMinutes())}`
}
const COLMAP: Record<string, ColDef> = Object.fromEntries(COLUMNAS.map((c) => [c.key, c]))
// Claves que SÍ se guardan como ajuste (las fijas no existen para el servidor).
const CLAVES_AJUSTABLES = COLUMNAS.filter((c) => !c.fija).map((c) => c.key)
function cuerpoColumnas(
  anchos: Record<string, number>,
  lineas: Record<string, number>,
): { anchos: Record<string, number>; lineas: Record<string, number> } {
  const soloAjustables = <T,>(o: Record<string, T>): Record<string, T> =>
    Object.fromEntries(Object.entries(o).filter(([k]) => CLAVES_AJUSTABLES.includes(k)))
  return { anchos: soloAjustables(anchos), lineas: soloAjustables(lineas) }
}
const ANCHOS_DEF: Record<string, number> = Object.fromEntries(COLUMNAS.map((c) => [c.key, c.anchoDef]))
const LINEAS_DEF: Record<string, number> = Object.fromEntries(COLUMNAS.map((c) => [c.key, c.lineasDef]))

/** Iniciales de un nombre («Renán Quispe Navarro» → «RQ»): la columna «Por». */
const iniciales = (nombre: string) =>
  nombre.split(/\s+/).filter((p) => p && /^[\p{L}]/u.test(p)).slice(0, 2).map((p) => p[0].toUpperCase()).join('')

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
/** Lo que una fila vale en una columna filtrable (2026-10-22): uno o varios valores; la fila pasa si alguno está elegido. */
function valoresDe(d: ResumenDocumento, clave: string): string[] {
  switch (clave) {
    case 'tipo': return [d.tipo_nombre]
    case 'destinatario': return d.destinatarios.length ? d.destinatarios : [d.destinatario || '(sin destinatario)']
    case 'institucion': return d.instituciones.length ? d.instituciones : ['(sin institución)']
    case 'estado': return [ETIQUETA_ESTADO[d.estado] ?? d.estado]
    case 'firmado': return [d.firmado_id ? 'Firmado' : 'Sin firmar']
    case 'recepcion': return [d.recepciones.length ? 'Con cargo de recepción' : 'Sin cargo']
    case 'tramite': return [d.tramite?.completo ? 'Completo' : 'En curso']
    case 'std': return [d.tramite?.std ? 'Registrado en el STD' : 'Sin registrar']
    case 'responsable': return [d.responsable || '(sin asignar)']
    case 'autor': return [d.procesado_por || '(sin dato)']
    case 'fecha': {
      const f = d.fecha ?? d.actualizado_en
      const m = /^(\d{4})-(\d{2})/.exec(f ?? '')
      return [m ? `${MESES[Number(m[2]) - 1]} de ${m[1]}` : '(sin fecha)']
    }
    default: return []
  }
}
const FILTRABLES = new Set(['tipo', 'destinatario', 'institucion', 'estado', 'firmado', 'recepcion', 'tramite', 'std', 'responsable', 'autor', 'fecha'])

/** El estado de la consulta `?estado=` solo vale si es un estado conocido. */
const estadoValido = (v: string | null): string | null =>
  v && v in ETIQUETA_ESTADO ? v : null

/** Fecha oficial (dd/mm/aaaa) o, sin ella, la de la última modificación. */
const fechaVisible = (doc: { fecha: string | null; actualizado_en: string }) =>
  doc.fecha && /^\d{4}-\d{2}-\d{2}/.test(doc.fecha)
    ? doc.fecha.slice(0, 10).split('-').reverse().join('/')
    : new Date(doc.actualizado_en).toLocaleDateString('es-PE')

// «A mi cargo»: el encargo o, sin él, quien lo procesó (encargo.ts, la misma regla del Formato Word).

/** Las etapas del trabajo, en el orden del flujo, con el nombre de lo que toca. */
const ETAPAS_BANDEJA: { estado: string; texto: string; ayuda: string }[] = [
  { estado: 'BORRADOR', texto: 'Borradores', ayuda: 'En redacción' },
  { estado: 'EN_REVISION', texto: 'En revisión', ayuda: 'Esperan revisión' },
  { estado: 'OBSERVADO', texto: 'Observados', ayuda: 'Hay que corregir' },
  { estado: 'APROBADO', texto: 'Por firmar', ayuda: 'Aprobados, esperan la firma' },
  { estado: 'FIRMADO', texto: 'Por enviar', ayuda: 'Firmados, falta enviarlos' },
  { estado: 'ENVIADO', texto: 'Enviados', ayuda: 'Salieron de la entidad' },
]

/**
 * La bandeja por etapas (Edison 2026-10-01: «hay mucha duplicidad»): Todos y cada etapa con su número, en una
 * línea, y «A mi cargo» con su menú. Fueron pestañas hasta el 2026-12-13; hoy son las teselas del mosaico, con las
 * mismas cuentas y los mismos manejadores. Sustituye al desplegable «Estado» de la barra (los estados poco comunes,
 * como Archivado, siguen en «Más filtros»).
 */
/** Lo que «A mi cargo» deja ver (2026-12-11): todo lo mío, o solo lo que me toca revisar o firmar. */
type Enfoque = 'todo' | 'revisar' | 'firmar'
const ESTADO_ENFOQUE: Record<Exclude<Enfoque, 'todo'>, string> = { revisar: 'EN_REVISION', firmar: 'APROBADO' }

function EtapasBandeja({ documentos, estado, soloMios, alElegir, alMios, alEnfocar, alPartir }: {
  documentos: ResumenDocumento[]; estado: string; soloMios: boolean; alElegir: (estado: string) => void; alMios: () => void
  /** Solo lo mío, y de eso lo que toca revisar o firmar: sale de la lista al avanzar. */
  alEnfocar: (e: Enfoque) => void
  /** Partir la pantalla: Tareas a un lado y, al otro, esta bandeja con lo que toca. Sin él, no se ofrece. */
  alPartir?: (e: Enfoque) => void
}) {
  const visibles = documentos.filter((d) => !d.oculto)
  const losMios = visibles.filter(esMio)
  // Con «A mi cargo» puesto, las etapas cuentan lo mío: la cifra de una tesela es la de las filas que deja su filtro.
  const base = soloMios ? losMios : visibles
  const n = (e: string) => base.filter((d) => d.estado === e).length
  const mios = losMios.length
  const porRevisar = losMios.filter((d) => d.estado === 'EN_REVISION').length
  const porFirmar = losMios.filter((d) => d.estado === 'APROBADO').length
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const enfoque: Enfoque | null = !soloMios ? null : estado === 'EN_REVISION' ? 'revisar' : estado === 'APROBADO' ? 'firmar' : 'todo'
  // Lo que toca, a la vista en el botón: no hay que abrirlo para saber si le encargaron algo.
  const toca = [porRevisar ? `${porRevisar} por revisar` : '', porFirmar ? `${porFirmar} por firmar` : ''].filter(Boolean).join(', ')
  const OPCIONES: { clave: Enfoque; texto: string; cuenta: number; ayuda: string }[] = [
    { clave: 'todo', texto: 'Todo lo que está a mi cargo', cuenta: mios, ayuda: 'Lo que le encargaron y lo que procesó' },
    { clave: 'revisar', texto: 'Por revisar', cuenta: porRevisar, ayuda: 'Salen de la lista al aprobarlos u observarlos' },
    { clave: 'firmar', texto: 'Por firmar', cuenta: porFirmar, ayuda: 'Salen de la lista al subir el firmado' },
  ]
  const total = base.length
  const fuera = estado !== 'TODOS' && !ETAPAS_BANDEJA.some((e) => e.estado === estado)
  // El menú de «A mi cargo» se ancla a su tesela.
  const refMios = useRef<HTMLDivElement>(null)
  return (
    <>
      {/* El resumen por etapa en TESELAS que filtran (mosaico, 2026-12-13): las mismas cuentas y los mismos manejadores de
          las pestañas de antes. La que manda, en tinta, es lo que está a cargo de quien mira (con lo que le toca revisar
          o firmar); la del filtro puesto lleva el anillo, y «Todos» lo quita. En el celular se deslizan de lado. */}
      <FilaTeselas etiqueta="Etapas del documento" sx={{ mb: { xs: 1.25, md: 1.5 } }}>
        {/* El doble de ancha: lo que le toca cabe en su línea y, en el celular, la tinta ocupa casi todo el ancho. */}
        <Box ref={refMios} sx={{ display: 'grid', minWidth: 0, gridColumn: 'span 2' }}>
          <Tesela tinta activa={soloMios} etiqueta="A mi cargo" icono={<PersonOutlineIcon />} n={mios} nota={toca || undefined} orden={0}
            titulo={toca ? `Le toca: ${toca}. Pulse para ver solo eso` : 'Los que le encargaron y, sin encargo, los que usted procesó'}
            alPulsar={() => setAncla(refMios.current)} />
        </Box>
        <Tesela etiqueta="Todos" n={total} titulo={soloMios ? 'Todo lo que está a su cargo, en cualquier etapa' : 'Todos los documentos'} orden={1} alPulsar={() => alElegir('TODOS')} />
        {ETAPAS_BANDEJA.map((e, i) => {
          const cuenta = n(e.estado)
          return (
            <Tesela key={e.estado} etiqueta={e.texto} n={cuenta} titulo={e.ayuda} orden={i + 2} activa={estado === e.estado}
              // El punto de color de la etapa, el mismo de las pestañas (tenue si no hay ninguno).
              icono={<Box component="span" sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: COLOR_ESTADO[e.estado] ?? PALETA.borrador, opacity: cuenta ? 1 : 0.4 }} />}
              alerta={e.estado === 'OBSERVADO' && cuenta > 0} parte={parteDe(cuenta, total)} alPulsar={() => alElegir(e.estado)} />
          )
        })}
        {/* Un estado poco común elegido en «Más filtros» (Archivado…): su tesela, con el anillo; un toque lo quita. */}
        {fuera && <Tesela etiqueta={ETIQUETA_ESTADO[estado] ?? estado} n={n(estado)} activa
          icono={<Box component="span" sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: COLOR_ESTADO[estado] ?? PALETA.borrador }} />} titulo="Quitar este filtro" parte={parteDe(n(estado), total)} alPulsar={() => alElegir(estado)} />}
      </FilaTeselas>
      <Menu anchorEl={ancla} open={Boolean(ancla)} onClose={() => setAncla(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }} transformOrigin={{ vertical: 'top', horizontal: 'left' }} slotProps={{ paper: { sx: { mt: 0.75 } } }}>
        {OPCIONES.map((o) => (
          <MenuItem key={o.clave} selected={enfoque === o.clave} onClick={() => { setAncla(null); alEnfocar(o.clave) }}>
            <ListItemText primary={o.texto} secondary={o.ayuda} />
            <Box component="span" sx={{ ml: 2, fontSize: 13, fontWeight: 600, color: o.cuenta ? 'text.primary' : 'text.disabled', fontVariantNumeric: 'tabular-nums' }}>{o.cuenta}</Box>
          </MenuItem>
        ))}
        {soloMios && <MenuItem onClick={() => { setAncla(null); alMios() }}><ListItemText primary="Ver todos los documentos" /></MenuItem>}
        {alPartir && <Divider />}
        {alPartir && (
          <MenuItem onClick={() => { setAncla(null); alPartir(porFirmar && !porRevisar ? 'firmar' : porRevisar && !porFirmar ? 'revisar' : enfoque ?? 'todo') }}>
            <ListItemIcon><VerticalSplitOutlinedIcon fontSize="small" /></ListItemIcon>
            <ListItemText primary="Trabajar enfocado" secondary="Parte la pantalla: sus tareas a un lado y, al otro, solo estos documentos" />
          </MenuItem>
        )}
      </Menu>
    </>
  )
}

/**
 * `area`: «Mi área de trabajo» (2026-10-29, Edison: «que sea como una versión resumida de la bandeja, con sus
 * botones»). La misma bandeja, con lo que la cuenta tiene en curso (sus documentos sin número, también los vacíos;
 * `GET /api/documentos/mis-borradores`), sin las etapas ni las otras vistas, y con quién ve cada uno a la mano.
 */
/** El buscador de la lista, ligero: una cápsula con velo y sin borde hasta que se escribe en él (mosaico, 2026-12-13). */
const SX_BUSCADOR = {
  '& .MuiOutlinedInput-root': { borderRadius: '999px', bgcolor: 'action.hover' },
  '& .MuiOutlinedInput-root:not(.Mui-focused):not(:hover) .MuiOutlinedInput-notchedOutline': { borderColor: 'transparent' },
} as const

/** Los nombres del orden de la bandeja, para el botón y su menú. */
const NOMBRE_ORDEN = { relevancia: 'Lo más parecido a lo buscado', reciente: 'Fecha de cambio', numero: 'N.° de documento', tipo: 'Tipo de documento' } as const

/** Las formas de ver la bandeja: valor, nombre, icono y qué muestra. */
const VISTAS_BANDEJA = [
  ['lista', 'Lista', ViewListOutlinedIcon, 'La tabla de siempre'],
  ['etapas', 'Por etapa', ViewKanbanOutlinedIcon, 'Un tablero por estado del documento'],
  ['seguimiento', 'Seguimiento', AltRouteOutlinedIcon, 'Qué le falta a cada uno: enviar, cargo de recepción, registro en el STD'],
  ['instituciones', 'Instituciones', AccountBalanceOutlinedIcon, 'Agrupados por la institución a la que van'],
  ['cronologia', 'Cronología', EventNoteOutlinedIcon, 'Por mes y semana de su fecha'],
] as const

export default function Bandeja({ area = false }: { area?: boolean } = {}) {
  claveSS = area ? 'qillqa_miarea' : CLAVE_SS
  // Datos cacheados de la sesión: se pintan AL INSTANTE al volver (evita el
  // parpadeo de recarga) y se refrescan en segundo plano (stale-while-revalidate).
  const [documentos, setDocumentos] = useState<ResumenDocumento[]>(() => {
    try {
      return JSON.parse(leerSS('datos') || '[]') as ResumenDocumento[]
    } catch {
      return []
    }
  })
  const [estado, setEstado] = useState<Estado>(() =>
    documentos.length ? 'ok' : 'cargando',
  )
  const [errorAccion, setErrorAccion] = useState('')
  const [avisoOk, setAvisoOk] = useState('')
  // Entrada doble de «Nuevo documento» (fase 9.5): el selector formulario/prompt, y de dónde
  // viene el pegado que el editor abrirá al crear ('skill' = caja vacía; un número = mensaje del chat).
  const [anclaNuevo, setAnclaNuevo] = useState<HTMLElement | null>(null)
  const [desdePrompt, setDesdePrompt] = useState<string>('')
  // `?pegar=<mid>` sin `nuevo`: un seguimiento del chat; se abre el documento que el bloque
  // nombra o, si no se halla, se avisa aquí con el texto a la mano.
  const [pegarSeg, setPegarSeg] = useState<{ mid: number; texto: string; numero: string } | null>(null)
  // «Pegar seguimiento» desde la bandeja (2026-11-12): cada bloque a su documento; `texto` ya pegado (del chat).
  const [repartir, setRepartir] = useState<{ texto?: string } | null>(null)
  // `?q=` (2026-11-13): «Documentos de esta persona» desde el Directorio llega con el buscador puesto; manda sobre el
  // filtro guardado en la sesión.
  const [filtro, setFiltro] = useState(() => new URLSearchParams(window.location.search).get('q') ?? leerSS('filtro') ?? '')
  // Las opciones del módulo llegan por la consulta de la URL (navegacion.ts):
  // `?estado=…`, `?nuevo=1`, `?incorporar=1`, `?avanzada=1` (Edison
  // 2026-10-01: «la barra superior debe ser contextual»). Cuando la URL trae
  // estado, manda sobre el filtro guardado en la sesión.
  const [consulta, setConsulta] = useSearchParams()
  // Otra pantalla pide buscar con la Bandeja ya abierta (un panel de la vista dividida): el filtro la sigue.
  const qPedida = consulta.get('q')
  // Una vez puesta en el buscador, la `q` sale de la dirección (2026-12-14, Edison: «cuando reinicié se regresa este
  // filtro»): la vista dividida recuerda la dirección de cada panel, y con `?q=` ahí el filtro volvía en cada recarga
  // aunque se hubiera borrado.
  useEffect(() => {
    if (!qPedida) return
    setFiltro(qPedida)
    setConsulta((previa) => { const n = new URLSearchParams(previa); n.delete('q'); return n }, { replace: true })
  }, [qPedida, setConsulta])
  const desdeMenu = Boolean((useLocation().state as { desdeMenu?: boolean } | null)?.desdeMenu)
  const paramEstado = estadoValido(consulta.get('estado'))
  const [filtroEstado, setFiltroEstado] = useState(
    () => paramEstado ?? (desdeMenu ? 'TODOS' : leerSS('estado_f') ?? 'TODOS'),
  )
  const [filtroTipo, setFiltroTipo] = useState(() => leerSS('tipo_f') ?? 'TODOS')
  // Filtro por etiquetas, de selección múltiple: los que tienen TODAS las elegidas (2026-10-29).
  const [filtroEtiquetas, setFiltroEtiquetas] = useState<ElegidaFiltro[]>(() => {
    try { return (JSON.parse(leerSS('etiquetas_f') || '[]') as ElegidaFiltro[]).filter((x) => Number.isInteger(x) || (typeof x === 'string' && x.startsWith('auto:'))) } catch { return [] }
  })
  const ponerFiltroEtiquetas = (ids: ElegidaFiltro[]) => { setFiltroEtiquetas(ids); guardarSS('etiquetas_f', JSON.stringify(ids)) }
  // En la fila de la bandeja, de las automáticas solo las siglas y la actividad (Edison 2026-10-29: «ocultar en la bandeja
  // las de tipo de destinatario y provincia»); siguen en Word y en el filtro.
  const enBandeja = (autos: EtiquetaAuto[] | undefined) => autos?.filter((a) => GRUPOS_AUTO_EN_BANDEJA.has(a.grupo))
  // Las automáticas que hay en la bandeja: las opciones del filtro junto a las puestas a mano.
  const automaticasBandeja = useMemo(() => autosDisponibles(documentos.map((d) => d.etiquetas_auto)), [documentos])
  // Búsqueda AVANZADA (server-side): incluye el CONTENIDO del documento y los
  // filtros que la fila no trae (año, destinatario, firma, vínculo). Cuando
  // `busqueda` no es null, la tabla muestra ESOS resultados (el servidor ya
  // filtró) en vez de la lista completa. Regla Edison 2026-09-01.
  const [modoBusqueda, setModoBusqueda] = useState(false)
  const [busqueda, setBusqueda] = useState<ResumenDocumento[] | null>(null)
  const [buscando, setBuscando] = useState(false)
  const [anio, setAnio] = useState('')
  const [destinatario, setDestinatario] = useState('')
  const [firma, setFirma] = useState('')
  const [vinculo, setVinculo] = useState('')
  // El orden/dirección ELEGIDOS se recuerdan durante la sesión y siembran el
  // predeterminado de la próxima (localStorage). Por omisión, por NÚMERO de mayor a
  // menor, igual en el celular y en la laptop (Edison 2026-10-06); las claves «2» dejan
  // atrás lo que cada equipo había guardado antes («reciente»).
  const [orden, setOrden] = useState<'reciente' | 'numero' | 'tipo'>(
    () =>
      (leerSS('orden2') as 'reciente' | 'numero' | 'tipo') ||
      (localStorage.getItem('qillqa_orden2') as 'reciente' | 'numero' | 'tipo') ||
      'numero',
  )
  const [ordenDir, setOrdenDir] = useState<'asc' | 'desc'>(
    () =>
      (leerSS('orden_dir2') as 'asc' | 'desc') ||
      (localStorage.getItem('qillqa_orden_dir2') as 'asc' | 'desc') ||
      'desc',
  )
  // Paginación (los documentos se acumulan): 10/20/50/100 por página.
  const [pagina, setPagina] = useState(() => Number(leerSS('pagina')) || 0)
  const [porPagina, setPorPagina] = useState(
    () => Number(leerSS('filas')) || Number(localStorage.getItem('qillqa_filas')) || 20,
  )
  const [tipos, setTipos] = useState<TipoDoc[]>([])
  const [menuNuevo, setMenuNuevo] = useState<null | HTMLElement>(null)
  const [dialogoIncorporar, setDialogoIncorporar] = useState(false)
  const [dialogoWord, setDialogoWord] = useState(false)
  const [menuEstado, setMenuEstado] = useState<{ el: HTMLElement; doc: ResumenDocumento } | null>(null)
  const [menuRecepcion, setMenuRecepcion] = useState<{ el: HTMLElement; doc: ResumenDocumento } | null>(null)
  // Cambio de estado CON comentario (Edison 2026-09-04): observar exige decir
  // qué corregir; devolver a borrador permite dejar la indicación del trabajo
  // y encargárselo a alguien. El resto de estados cambia directo, sin diálogo.
  const [dlgEstado, setDlgEstado] = useState<{ doc: ResumenDocumento; destino: string } | null>(null)
  const [comentario, setComentario] = useState('')
  const [encargadoA, setEncargadoA] = useState<number | ''>('')
  const [equipo, setEquipo] = useState<MiembroEquipo[]>([])
  // Registro en el STD desde la propia bandeja (sin abrir el documento).
  const [dlgStd, setDlgStd] = useState<ResumenDocumento | null>(null)
  // Seguimiento y gestión SIN abrir el documento (Edison 2026-09-05): ruta del
  // trámite, encargo a una persona y observaciones. Es el mismo panel del
  // editor, montado en un diálogo: una sola implementación para los dos sitios.
  const [dlgGestion, setDlgGestion] = useState<ResumenDocumento | null>(null)
  const [stdNumero, setStdNumero] = useState('')
  const [stdFecha, setStdFecha] = useState(() => new Date().toISOString().slice(0, 10))
  // Último documento abierto en la sesión: se resalta al volver a la lista.
  const [ultimoDoc] = useState<number | null>(() => Number(leerSS('ultimo')) || null)
  // Config de columnas (ancho px + líneas por columna). Parte del predeterminado
  // y se sobrescribe con lo que el admin guardó (GET al montar). Solo el admin la
  // edita; el resto de usuarios solo la aplica.
  const [anchos, setAnchos] = useState<Record<string, number>>(ANCHOS_DEF)
  const [lineas, setLineas] = useState<Record<string, number>>(LINEAS_DEF)
  const [dlgColumnas, setDlgColumnas] = useState(false)
  const [guardadoJson, setGuardadoJson] = useState('')
  const navegar = useNavigate()
  // Celular (< 600 px) y tableta (< 900 px): el diputado trabaja casi siempre
  // desde el celular (Edison 2026-10-01). En ambos la tabla se vuelve una
  // lista de tarjetas; en el celular, además, los filtros se pliegan.
  const tema = useTheme()
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const tarjetas = useMediaQuery(tema.breakpoints.down('md'))
  const [filtrosAbiertos, setFiltrosAbiertos] = useState(false)
  // Orden y vista, cada uno UN botón con su menú (Ley de Hick, 2026-11-12): una decisión a la vista en lugar de cinco iconos.
  const [menuOrden, setMenuOrden] = useState<HTMLElement | null>(null)
  const [menuVista, setMenuVista] = useState<HTMLElement | null>(null)
  // Menú ⋮ de una tarjeta: TODAS las acciones que la fila ofrece en la tabla.
  const [menuFila, setMenuFila] = useState<{ el: HTMLElement; doc: ResumenDocumento } | null>(null)
  // Documento cuya mesa de partes se consulta (ícono de «Institución destino» o menú ⋮).
  const [mesaDoc, setMesaDoc] = useState<number | null>(null)
  const [enviarDoc, setEnviarDoc] = useState<number | null>(null)
  // Folios desde la tarjeta (en la tabla se escriben en la propia celda).
  const [dlgFolios, setDlgFolios] = useState<ResumenDocumento | null>(null)
  const [foliosTexto, setFoliosTexto] = useState('')
  const refNuevo = useRef<HTMLDivElement>(null)

  // --- La consulta de la URL (opciones del módulo en el Marco) ----------
  /** Cambia claves de la consulta sin sumar pasos al historial. */
  const cambiarConsulta = useCallback(
    (cambios: Record<string, string | null>) =>
      setConsulta(
        (previa) => {
          const n = new URLSearchParams(previa)
          Object.entries(cambios).forEach(([k, v]) => (v === null ? n.delete(k) : n.set(k, v)))
          return n
        },
        { replace: true },
      ),
    [setConsulta],
  )

  // Al VOLVER de un documento sin `?estado=` se recupera el filtro guardado y
  // se escribe en la URL (la pestaña activa del Marco dice lo que se ve). Si
  // se llegó desde el menú («Gestión documental», «Bandeja»), se ven todos.
  useEffect(() => {
    if (!paramEstado && filtroEstado !== 'TODOS') cambiarConsulta({ estado: filtroEstado })
    // Solo al montar: después la URL es la que manda.
  }, [])

  // La URL cambió (una pestaña del Marco, atrás/adelante): el filtro la sigue.
  // «Bandeja» (sin parámetro) = todos los estados.
  // Se compara con el valor anterior (no con «primera pasada») para no
  // pisar el filtro restaurado si el efecto corre dos veces al montar.
  const estadoPrevio = useRef(paramEstado)
  useEffect(() => {
    if (estadoPrevio.current === paramEstado) return
    estadoPrevio.current = paramEstado
    setFiltroEstado(paramEstado ?? 'TODOS')
  }, [paramEstado])

  // El filtro cambiado a mano actualiza la URL («Todos» = sin parámetro).
  // «A mi cargo»: los documentos encargados a quien está en la sesión.
  // Viaja en la dirección (`?mios=1`): así la pantalla partida abre la bandeja ya con lo suyo (2026-12-11).
  const [soloMios, setSoloMiosEstado] = useState(() => consulta.get('mios') === '1')
  const ponerMios = (n: boolean) => { setSoloMiosEstado(n); cambiarConsulta({ mios: n ? '1' : null }) }
  /** Solo lo mío y, de eso, lo que toca. En UN cambio de la dirección: dos seguidos se pisan (el segundo no ve al primero). */
  const enfocar = (e: Enfoque) => {
    const v = e === 'todo' ? 'TODOS' : ESTADO_ENFOQUE[e]
    setSoloMiosEstado(true)
    setFiltroEstado(v)
    cambiarConsulta({ mios: '1', estado: v === 'TODOS' ? null : v })
  }
  // Filtros de cabecera (2026-10-22): columna → valores elegidos; se recuerdan en la sesión de la pestaña.
  const [filtrosCol, setFiltrosCol] = useState<Record<string, string[]>>(() => {
    // Solo los de columnas que siguen (la de «Plazo» se quitó el 2026-10-26): uno guardado de una columna que ya no
    // existe filtraría sin verse.
    try {
      const guardados = JSON.parse(leerSS('columnas_f') || '{}') as Record<string, string[]>
      return Object.fromEntries(Object.entries(guardados).filter(([k]) => FILTRABLES.has(k)))
    } catch { return {} }
  })
  const ponerFiltroCol = (clave: string, elegidos: string[]) => setFiltrosCol((f) => {
    const n = { ...f, [clave]: elegidos }
    if (!elegidos.length) delete n[clave]
    guardarSS('columnas_f', JSON.stringify(n))
    return n
  })
  const [menuAdmin, setMenuAdmin] = useState<HTMLElement | null>(null)
  const [papelera, setPapelera] = useState(false)
  const elegirEstado = (v: string) => {
    setFiltroEstado(v)
    cambiarConsulta({ estado: v === 'TODOS' ? null : v })
  }

  // `?nuevo=1`: abre la elección «formulario o prompt» anclada a su botón; con `&pegar=<mid>`
  // (del chat) se trae el bloque y, si dice el tipo documental, se crea el borrador de ese tipo
  // y el editor se abre con el pegado ya leído; si no lo dice, se pide el tipo.
  // `?incorporar=1`: abre el diálogo de incorporar. Las dos son acciones de
  // un solo uso: se ejecutan y la consulta se borra (replace).
  const pideNuevo = consulta.get('nuevo') === '1'
  const pideIncorporar = consulta.get('incorporar') === '1'
  const pidePegar = Number(consulta.get('pegar') ?? '') || 0
  const tiposRef = useRef<TipoDoc[]>([])
  tiposRef.current = tipos
  // `?nuevo=1&tipo=oficio`: «Hacer ahora» de un «Crear al volver» (sin servidor no se pudo crear, 2026-10-18).
  const tipoPedido = consulta.get('tipo') ?? ''
  useEffect(() => {
    if (!pideNuevo) return
    cambiarConsulta({ nuevo: null, pegar: null, tipo: null })
    if (tipoPedido && tiposRef.current.some((x) => x.codigo === tipoPedido && !x.externo)) {
      void nuevoDocumento(tipoPedido, '')
      return
    }
    if (!pidePegar) {
      if (refNuevo.current) setAnclaNuevo(refNuevo.current)
      return
    }
    textoDeMensaje(pidePegar)
      .then((texto) => {
        // La moción (2026-10-26) trae su propio formato (`tipo: mocion`, prompt 21): el tipo es el del bloque.
        const t = valorDelBloque(texto, 'tipo').toLowerCase() === 'mocion'
          ? 'mocion'
          : valorDelBloque(texto, 'tipo_documental').toLowerCase().replace(/\s+/g, '_')
        if (tiposRef.current.some((x) => x.codigo === t && !x.externo)) return nuevoDocumento(t, String(pidePegar))
        setDesdePrompt(String(pidePegar))
        if (refNuevo.current) setMenuNuevo(refNuevo.current)
      })
      .catch(() => {
        setErrorAccion('No se pudo traer el mensaje del chat; cree el documento y pegue el texto a mano.')
        setDesdePrompt('skill')
        if (refNuevo.current) setMenuNuevo(refNuevo.current)
      })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pideNuevo, pidePegar, cambiarConsulta])
  // `?pegar=<mid>` solo (seguimiento desde el chat): el bloque dice el documento; se abre con el
  // pegado precargado. Si no está en la bandeja, el aviso queda aquí con el texto para copiar.
  useEffect(() => {
    if (pideNuevo || !pidePegar) return
    cambiarConsulta({ pegar: null })
    textoDeMensaje(pidePegar)
      .then((texto) => setPegarSeg({ mid: pidePegar, texto, numero: valorDelBloque(texto, 'documento') }))
      .catch(() => setErrorAccion('No se pudo traer el mensaje del chat.'))
  }, [pideNuevo, pidePegar, cambiarConsulta])
  useEffect(() => {
    if (!pegarSeg || estado === 'cargando') return
    const n = pegarSeg.numero.trim().toLowerCase()
    const doc = n ? documentos.find((d) => d.numero_completo.toLowerCase() === n) ?? documentos.find((d) => d.numero_completo.toLowerCase().includes(n)) : undefined
    if (doc) {
      setPegarSeg(null)
      navegar(`/documentos/${doc.id}?pegar=${pegarSeg.mid}`)
      return
    }
    // Sin el documento por su número (2026-11-12): la ventana de la bandeja lo busca por su código o su asunto, o lo
    // deja elegir; con varios bloques, cada uno al suyo.
    setRepartir({ texto: pegarSeg.texto })
    setPegarSeg(null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pegarSeg, estado, documentos])
  useEffect(() => {
    if (!pideIncorporar) return
    setDialogoIncorporar(true)
    cambiarConsulta({ incorporar: null })
  }, [pideIncorporar, cambiarConsulta])

  // `?avanzada=1`: el panel de búsqueda avanzada se abre y la consulta se
  // queda mientras esté abierto (la pestaña del Marco sigue encendida); al
  // cerrarlo se quita. Abrirlo con «Más filtros» también la pone.
  // El estado del panel ES la consulta: una sola fuente, sin desfase posible.
  const panelAvanzado = consulta.get('avanzada') === '1'
  const alternarPanelAvanzado = () => cambiarConsulta({ avanzada: panelAvanzado ? null : '1' })

  // Mientras se busca, el orden es otro y no se recuerda: «Lo más parecido a lo buscado» (2026-12-09). Si se
  // guardara, la bandeja en reposo quedaría ordenada por un puntaje que ya no existe.
  const [ordenBuscando, setOrdenBuscando] = useState<Orden>('relevancia')
  const hayTexto = filtro.trim() !== ''
  const ordenVivo: Orden = hayTexto ? ordenBuscando : orden
  useEffect(() => {
    if (!hayTexto) setOrdenBuscando('relevancia')
  }, [hayTexto])
  const cambiarOrden = (v: Orden) => {
    if (hayTexto) {
      setOrdenBuscando(v)
      return
    }
    if (v === 'relevancia') return   // sin nada escrito no hay a qué parecerse
    setOrden(v)
    guardarSS('orden2', v)
    localStorage.setItem('qillqa_orden2', v)
  }
  const alternarDir = () => {
    setOrdenDir((d) => {
      const nuevo = d === 'asc' ? 'desc' : 'asc'
      guardarSS('orden_dir2', nuevo)
      localStorage.setItem('qillqa_orden_dir2', nuevo)
      return nuevo
    })
  }
  const esAdmin = localStorage.getItem('qillqa_rol') === 'administrador'
  // Mismo criterio que el backend (flujo.py::ve_autoria).
  const esEquipo = localStorage.getItem('qillqa_rol') !== 'invitado'

  // Abrir un documento recordándolo como «último abierto» de la sesión. `reemplazar`: desde el visor
  // rápido, cuya entrada del historial se sustituye (así «atrás» desde el documento vuelve a la bandeja).
  // «Reiterar» (2026-10-22): el borrador de la reiteración, redactado y al mismo destinatario, se abre para revisarlo.
  // Desde el 2026-10-26, antes de crearlo, el diálogo dice qué se va a crear (como «Pedir ampliación» de un recibido).
  const [reiterando, setReiterando] = useState<number | null>(null)
  const reiterarDoc = (doc: { id: number }) => setReiterando(doc.id)
  const abrir = (docId: number, reemplazar = false) => {
    guardarSS('ultimo', String(docId))
    // La ficha recorre con ‹ › la lista que se ve aquí (ordenBandeja.ts).
    navegar(`/documentos/${docId}`, { replace: reemplazar, state: DESDE_BANDEJA })
  }
  // TOCAR un documento (fila, tarjeta o ficha): se ve de inmediato en el visor rápido (Edison
  // 2026-10-19, desde el celular; ese mismo día pidió que también los borradores abran el visor). El
  // documento completo sigue a un toque largo, en el ⋮, en «Abrir documento» y en el propio visor.
  const [rapido, setRapido] = useState<number | null>(null)
  const tocar = (docId: number) => {
    const d = documentos.find((x) => x.id === docId)
    if (d && abreVisorRapido(d.estado)) {
      guardarSS('ultimo', String(docId))
      setRapido(docId)
    } else abrir(docId)
  }

  // Duplicar: su ventana (DialogoDuplicar, 2026-10-26) dice cuántas copias y si van sin destinatario; una sola se abre.
  const [duplicarDe, setDuplicarDe] = useState<ResumenDocumento | null>(null)
  const duplicar = (docId: number) => setDuplicarDe(documentos.find((d) => d.id === docId) ?? null)

  // --- Config de columnas (ancho/líneas, estilo Excel) -----------------
  const columnasVisibles = COLUMNAS.filter((c) => (!c.soloEquipo || esEquipo) && (area ? COLUMNAS_AREA.has(c.key) : !c.soloArea))
  // ¿Se pinta esta columna? Las celdas de la fila van en el mismo orden que las columnas.
  const ver = (key: string) => columnasVisibles.some((c) => c.key === key)
  const anchoTotal = columnasVisibles.reduce((s, c) => s + (anchos[c.key] ?? c.anchoDef), 0)

  // sx de recorte del contenido según el nº de líneas de la columna.
  const sxLineas = (key: string) => {
    const n = lineas[key] ?? COLMAP[key]?.lineasDef ?? 1
    return n <= 1
      ? { whiteSpace: 'nowrap' as const, overflow: 'hidden', textOverflow: 'ellipsis' }
      : {
          display: '-webkit-box',
          WebkitLineClamp: n,
          WebkitBoxOrient: 'vertical' as const,
          overflow: 'hidden',
        }
  }

  const setAncho = (key: string, px: number) =>
    setAnchos((a) => ({ ...a, [key]: Math.max(48, Math.min(900, Math.round(px) || 0)) }))
  const setLinea = (key: string, n: number) => setLineas((l) => ({ ...l, [key]: n }))
  const restablecerColumnas = () => {
    setAnchos(ANCHOS_DEF)
    setLineas(LINEAS_DEF)
  }

  // Arrastre del borde derecho del encabezado (estilo Excel). Solo admin.
  const iniciarRedim = (key: string) => (e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    const inicioX = e.clientX
    const inicioW = anchos[key] ?? COLMAP[key]?.anchoDef ?? 120
    const mover = (ev: MouseEvent) => setAncho(key, inicioW + (ev.clientX - inicioX))
    const soltar = () => {
      window.removeEventListener('mousemove', mover)
      window.removeEventListener('mouseup', soltar)
      document.body.style.userSelect = ''
      document.body.style.cursor = ''
    }
    document.body.style.userSelect = 'none'
    document.body.style.cursor = 'col-resize'
    window.addEventListener('mousemove', mover)
    window.addEventListener('mouseup', soltar)
  }

  // --- Selección múltiple para descargar varios PDF (Edison 2026-09-08) ---
  // Se guardan los ids: sobreviven al filtrado y a la paginación, así que se
  // puede marcar en una página, cambiar de página y seguir sumando.
  const [seleccion, setSeleccion] = useState<Set<number>>(new Set())
  // Otras formas de ver la bandeja (2026-10-05): la elección se recuerda en
  // este equipo; la lista sigue siendo la de siempre.
  const [vistaElegida, setVista] = useState<VistaBandeja>(() => {
    try {
      const v = localStorage.getItem('qillqa_bandeja_vista') as VistaBandeja | null
      return v && ['lista', 'etapas', 'seguimiento', 'instituciones', 'cronologia'].includes(v) ? v : 'lista'
    } catch {
      return 'lista'
    }
  })
  // En «Mi área», siempre la lista: es la bandeja resumida.
  const vista: VistaBandeja = area ? 'lista' : vistaElegida
  const cambiarVista = (v: VistaBandeja | null) => {
    if (!v) return
    setVista(v)
    try {
      localStorage.setItem('qillqa_bandeja_vista', v)
    } catch {
      /* solo esta vez */
    }
  }
  const [bajando, setBajando] = useState<{ hecho: number; total: number } | null>(null)
  // Qué versiones bajar de los seleccionados (2026-10-10) y comparar varios PDF a la vez.
  const [menuDescarga, setMenuDescarga] = useState<HTMLElement | null>(null)
  const [piezas, setPiezas] = useState<Set<Pieza>>(new Set<Pieza>(['pdf']))
  const [compartiendo, setCompartiendo] = useState(false)
  const [carpeta, setCarpeta] = useState<string>('')
  useEffect(() => {
    void carpetaGuardada().then((d) => setCarpeta(d?.name ?? ''))
  }, [])

  const alternar = (id: number) =>
    setSeleccion((s) => {
      const n = new Set(s)
      if (n.has(id)) n.delete(id)
      else n.add(id)
      return n
    })

  const elegirCarpetaDescargas = async () => {
    const dir = await elegirCarpeta()
    if (dir) {
      setCarpeta(dir.name)
      setAvisoOk(`Las descargas se guardarán en «${dir.name}».`)
    }
  }

  /** Baja el PDF de cada documento marcado. Con carpeta elegida se escriben
   *  todos ahí de una vez; sin ella, el navegador los manda a Descargas (y
   *  puede pedir permiso para varias descargas seguidas). */
  const descargarSeleccionados = async () => {
    const ids = [...seleccion]
    if (ids.length === 0) return
    // Cada documento aporta las versiones elegidas que tenga; el nombre lo pone el servidor.
    const tareas: { doc: ResumenDocumento | undefined; url: string }[] = []
    for (const id of ids) {
      const doc = documentos.find((d) => d.id === id)
      if (piezas.has('pdf')) tareas.push({ doc, url: `/api/documentos/${id}/pdf` })
      if (piezas.has('firmado') && doc?.firmado_id) tareas.push({ doc, url: `/api/documentos/${id}/adjuntos/${doc.firmado_id}` })
      if (piezas.has('cargos')) for (const r of doc?.recepciones ?? []) tareas.push({ doc, url: `/api/documentos/${id}/adjuntos/${r.id}` })
      if (piezas.has('expediente') && doc?.firmado_id) tareas.push({ doc, url: `/api/documentos/${id}/expediente` })
    }
    if (tareas.length === 0) {
      setErrorAccion('Ninguno de los seleccionados tiene las versiones elegidas.')
      return
    }
    let dir = await carpetaGuardada()
    if (!dir && puedeElegirCarpeta()) {
      dir = await elegirCarpeta()
      // Cancelar el selector cancela TODA la operación: preguntar destino
      // veinte veces seguidas, una por documento, sería peor que no hacer nada.
      if (!dir) return
      setCarpeta(dir.name)
    }
    // El permiso, ahora que dura el clic (2026-11-23): sin él, escribir en la carpeta fallaba con cada archivo y todo
    // salía «con error». Sin permiso, los archivos van a Descargas y el aviso dice cómo recuperar la carpeta.
    let sinPermiso = ''
    if (dir && !(await permisoCarpeta(dir))) {
      sinPermiso = dir.name
      dir = null
    }
    setBajando({ hecho: 0, total: tareas.length })
    const fallos: string[] = []
    let hecho = 0
    for (const t of tareas) {
      try {
        const archivo = await traerArchivo(t.url)
        if (dir) await escribirEn(dir, archivo.nombre, archivo.blob)
        else await guardarEn(archivo.blob, archivo.nombre)
      } catch {
        fallos.push(t.doc?.numero_completo ?? t.url)
      }
      hecho += 1
      setBajando({ hecho, total: tareas.length })
    }
    setBajando(null)
    const bien = tareas.length - fallos.length
    if (fallos.length === 0) {
      setAvisoOk(
        dir
          ? `${bien} archivo(s) guardados en «${dir.name}».`
          : sinPermiso
            ? `${bien} archivo(s) en Descargas: Chrome no dio permiso para «${sinPermiso}». Para volver a usarla, elíjala de nuevo como carpeta de descargas.`
            : `${bien} archivo(s) descargados.`,
      )
      setSeleccion(new Set())
    } else {
      setErrorAccion(
        `Se bajaron ${bien} de ${tareas.length}. Con error: ${[...new Set(fallos)].join(', ')}.`,
      )
    }
  }

  // Casilla de la cabecera: actúa sobre los documentos de la PÁGINA visible
  // (marcar 500 de golpe sin verlos sería una descarga a ciegas).
  const cabeceraSeleccion = () => {
    const idsPagina = paginados.map((d) => d.id)
    const marcados = idsPagina.filter((id) => seleccion.has(id)).length
    return (
      <Tooltip title={marcados === idsPagina.length && marcados > 0 ? 'Quitar la selección de esta página' : 'Seleccionar los de esta página'}>
        <Checkbox
          size="small"
          sx={{ p: 0.25 }}
          checked={idsPagina.length > 0 && marcados === idsPagina.length}
          indeterminate={marcados > 0 && marcados < idsPagina.length}
          onChange={(e) =>
            setSeleccion((sel) => {
              const n = new Set(sel)
              idsPagina.forEach((id) => (e.target.checked ? n.add(id) : n.delete(id)))
              return n
            })
          }
          inputProps={{ 'aria-label': 'Seleccionar los documentos de esta página' }}
        />
      </Tooltip>
    )
  }

  const guardarColumnas = async () => {
    const cuerpo = cuerpoColumnas(anchos, lineas)
    try {
      await api('/api/ajustes/bandeja-columnas', {
        method: 'PUT',
        body: JSON.stringify(cuerpo),
      })
      setGuardadoJson(JSON.stringify(cuerpo))
      setAvisoOk('Configuración de columnas guardada como predeterminada para todos.')
      setDlgColumnas(false)
    } catch (e) {
      setErrorAccion(e instanceof Error ? e.message : 'No se pudo guardar la configuración.')
    }
  }
  // Hay cambios sin guardar (para ofrecer «Guardar» tras arrastrar/editar).
  const hayCambiosColumnas =
    esAdmin && guardadoJson !== '' && JSON.stringify(cuerpoColumnas(anchos, lineas)) !== guardadoJson

  useEffect(() => {
    api<TipoDoc[]>('/api/tipos').then(setTipos).catch(() => {})
  }, [])

  // Config de columnas guardada por el admin (la aplican TODOS los usuarios).
  useEffect(() => {
    api<{ anchos?: Record<string, number>; lineas?: Record<string, number> }>(
      '/api/ajustes/bandeja-columnas',
    )
      .then((cfg) => {
        const a = { ...ANCHOS_DEF, ...(cfg.anchos || {}) }
        const l = { ...LINEAS_DEF, ...(cfg.lineas || {}) }
        setAnchos(a)
        setLineas(l)
        setGuardadoJson(JSON.stringify(cuerpoColumnas(a, l)))
      })
      .catch(() =>
        setGuardadoJson(JSON.stringify({ anchos: ANCHOS_DEF, lineas: LINEAS_DEF })),
      )
  }, [])

  // Se refresca en segundo plano; si ya hay datos cacheados NO se muestra el
  // spinner (continuidad visual). El resultado se cachea para la sesión.
  const hayDatos = useRef(documentos.length > 0)
  useEffect(() => {
    hayDatos.current = documentos.length > 0
  }, [documentos.length])

  // Nada se mueve bajo el dedo (2026-11-13, Edison desde el celular: «se abría una cosa y otra»): la lista nueva
  // no se aplica si es igual a la que hay (sin repintar ni reordenar), y mientras la persona toca o desplaza la
  // bandeja se espera a que pase 1,5 s quieta.
  const ultimaLista = useRef(leerSS('datos') ?? '')
  const ultimoToque = useRef(0)
  useEffect(() => {
    const marcar = () => { ultimoToque.current = Date.now() }
    window.addEventListener('pointerdown', marcar, { passive: true })
    window.addEventListener('scroll', marcar, { passive: true, capture: true })
    return () => {
      window.removeEventListener('pointerdown', marcar)
      window.removeEventListener('scroll', marcar, { capture: true })
    }
  }, [])
  const aplicarLista = useCallback((datos: ResumenDocumento[], texto: string) => {
    const quieta = Date.now() - ultimoToque.current
    if (hayDatos.current && quieta < 1500) {
      window.setTimeout(() => aplicarLista(datos, texto), 1500 - quieta + 50)
      return
    }
    ultimaLista.current = texto
    setDocumentos(datos)
    guardarSS('datos', texto)
  }, [])
  // `fresca`: del servidor, sin la copia del equipo ni lo leído hace un momento (otro panel acaba de cambiar algo).
  const cargar = useCallback((fresca?: unknown) => {
    if (!hayDatos.current) setEstado('cargando')
    api<ResumenDocumento[]>(area ? '/api/documentos/mis-borradores' : '/api/documentos', fresca === true ? viva() : undefined)
      .then((datos) => {
        const texto = JSON.stringify(datos)
        if (texto !== ultimaLista.current) aplicarLista(datos, texto)
        setEstado('ok')
      })
      .catch(() => {
        if (!hayDatos.current) setEstado('error')
      })
  }, [area, aplicarLista])

  useEffect(() => {
    cargar()
  }, [cargar])
  // Si la lista se mostró desde lo guardado en el equipo y del servidor llegó otra (api.ts de Qillqa, 2026-11-13).
  useEffect(() => {
    const oir = (e: Event) => { if (((e as CustomEvent<{ ruta?: string }>).detail?.ruta ?? '').startsWith('/api/documentos')) cargar() }
    window.addEventListener('qillqa:lectura-nueva', oir)
    return () => window.removeEventListener('qillqa:lectura-nueva', oir)
  }, [cargar])
  // La lista al día sin refrescar (2026-10-26): al volver a la pestaña, cada minuto mientras se ve y cuando otra
  // pestaña crea, guarda o duplica un documento (canalDocumentos.ts).
  useEffect(() => {
    const siVisible = () => { if (document.visibilityState === 'visible') cargar() }
    document.addEventListener('visibilitychange', siVisible)
    const reloj = window.setInterval(siVisible, 60_000)
    // Con la pantalla partida se trabaja en el panel de al lado: al volver a este, la lista se pone al día (lo revisado
    // o firmado ya no está). `focus` no salta al cambiar de pestaña del navegador sin tocar la página; para eso está arriba.
    window.addEventListener('focus', siVisible)
    const dejar = alCambiarDocumentos(() => cargar(true))
    return () => {
      document.removeEventListener('visibilitychange', siVisible)
      window.clearInterval(reloj)
      window.removeEventListener('focus', siVisible)
      dejar()
    }
  }, [cargar])

  // Persistir la vista durante la sesión (continuidad de navegación).
  useEffect(() => {
    guardarSS('filtro', filtro)
  }, [filtro])
  useEffect(() => {
    guardarSS('estado_f', filtroEstado)
  }, [filtroEstado])
  useEffect(() => {
    guardarSS('tipo_f', filtroTipo)
  }, [filtroTipo])
  useEffect(() => {
    guardarSS('pagina', String(pagina))
  }, [pagina])

  // Guardar la posición de scroll mientras se recorre la lista…
  useEffect(() => {
    const alHacerScroll = () => guardarSS('scroll', String(window.scrollY))
    window.addEventListener('scroll', alHacerScroll, { passive: true })
    return () => window.removeEventListener('scroll', alHacerScroll)
  }, [])

  // …y restaurarla UNA vez, cuando ya hay filas que dan altura a la página.
  const restaurado = useRef(false)
  useEffect(() => {
    if (restaurado.current || estado !== 'ok' || documentos.length === 0) return
    const y = Number(leerSS('scroll')) || 0
    if (y) requestAnimationFrame(() => window.scrollTo(0, y))
    restaurado.current = true
  }, [estado, documentos.length])

  const visibles = useMemo(() => {
    const t = filtro.trim().toLowerCase()
    const enBusqueda = busqueda !== null
    const filtrados = (busqueda ?? documentos).filter((d) => {
      if (!area && !pasaEtiquetas(d.etiquetas, filtroEtiquetas, d.etiquetas_auto)) return false
      // En modo búsqueda avanzada el SERVIDOR ya filtró (incluye el CONTENIDO
      // del documento, que la fila no trae): no re-filtrar aquí para no
      // descartar coincidencias de contenido.
      for (const [clave, elegidos] of Object.entries(filtrosCol)) {
        if (elegidos.length && !valoresDe(d, clave).some((v) => elegidos.includes(v))) return false
      }
      if (enBusqueda) return true
      if (filtroEstado !== 'TODOS' && d.estado !== filtroEstado) return false
      if (filtroTipo !== 'TODOS' && d.tipo !== filtroTipo) return false
      if (soloMios && !esMio(d)) return false
      if (!t) return true
      // «#125» o «borrador 125»: el identificador del borrador.
      const idBuscado = t.match(/^(?:#|borrador\s*#?)\s*(\d+)$/)?.[1]
      if (idBuscado) return d.numero == null && String(d.id) === idBuscado
      // Sin tildes, palabra por palabra (ordenBandeja.ts::coincideBusqueda, 2026-11-13).
      return coincideBusqueda(d, t, ETIQUETA_ESTADO[d.estado] ?? d.estado)
    })
    // Borradores primero, ocultos y archivados al final: ordenBandeja.ts (la ficha recorre el mismo orden).
    return ordenar(filtrados, ordenVivo, ordenDir)
  }, [busqueda, documentos, filtro, filtroEstado, filtroTipo, filtrosCol, ordenVivo, ordenDir, soloMios, filtroEtiquetas, area])
  // Lo que se ve, en su orden, para el ‹ › de la ficha (sin esperar a cargar: una lista vacía no pisa la anterior).
  useEffect(() => {
    if (estado === 'ok') guardarLista(visibles.map((d) => d.id), sessionStorage)
  }, [visibles, estado])
  // Los valores de cada columna filtrable, con cuántos documentos tiene cada uno (de la lista entera).
  const valoresColumna = useMemo(() => {
    const salida: Record<string, ValorColumna[]> = {}
    for (const clave of FILTRABLES) {
      const cuenta = new Map<string, number>()
      for (const d of busqueda ?? documentos) for (const v of new Set(valoresDe(d, clave))) cuenta.set(v, (cuenta.get(v) ?? 0) + 1)
      salida[clave] = [...cuenta].map(([valor, cantidad]) => ({ valor, cantidad }))
        .sort((a, b) => (clave === 'fecha' ? 0 : b.cantidad - a.cantidad) || a.valor.localeCompare(b.valor, 'es'))
    }
    return salida
  }, [busqueda, documentos])

  // Al cambiar filtros/orden se vuelve a la primera página, PERO no en el
  // primer render (ahí se restaura la página guardada de la sesión).
  const primeraPasada = useRef(true)
  useEffect(() => {
    if (primeraPasada.current) {
      primeraPasada.current = false
      return
    }
    setPagina(0)
  }, [filtro, filtroEstado, filtroTipo, ordenVivo, ordenDir, busqueda])

  // Su lugar en la lista que se ve (1, 2, 3…): la columna «N.º» de «Mi área».
  const posicion = useMemo(() => new Map(visibles.map((d, i) => [d.id, i + 1])), [visibles])
  const paginados = useMemo(
    () => visibles.slice(pagina * porPagina, (pagina + 1) * porPagina),
    [visibles, pagina, porPagina],
  )
  // La página con sus separadores: tramo (sin número / numerados), día y tipo dentro del día. Van por el orden
  // VIVO: buscando, el de relevancia no tiene días (con el de siempre se repetían los días entre resultados).
  const separados = useMemo(
    () => conSeparadores(paginados, (d) => claveDia(d, ordenVivo), (d) => seccionBandeja(d, ordenVivo), (d) => d.tipo_nombre),
    [paginados, ordenVivo],
  )
  // Cuántos trae cada tramo en TODA la lista (el encabezado de una página contaba solo los de esa página).
  const totalTramo = useMemo(() => {
    const cuenta: Record<string, number> = {}
    for (const d of visibles) {
      const s = seccionBandeja(d, ordenVivo)
      if (s) cuenta[s] = (cuenta[s] ?? 0) + 1
    }
    return cuenta
  }, [visibles, ordenVivo])
  // Saltar de los borradores a los numerados y de vuelta (2026-12-15, Edison: con 39 borradores «se demora en llegar
  // a los documentos numerados»): va a la página donde empieza el tramo y lo trae a la vista.
  const [irATramo, setIrATramo] = useState<{ clave: string; vez: number } | null>(null)
  const saltarATramo = (clave: string) => {
    const i = visibles.findIndex((d) => seccionBandeja(d, ordenVivo) === clave)
    if (i < 0) return
    setPagina(Math.floor(i / porPagina))
    setIrATramo({ clave, vez: Date.now() })
  }
  useEffect(() => {
    if (!irATramo) return
    document.getElementById(`tramo-${irATramo.clave}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    setIrATramo(null)
  }, [irATramo, paginados])

  // --- Búsqueda avanzada (server-side, incluye contenido + firma/vínculo) ---
  const runBusqueda = useCallback(async () => {
    const p = new URLSearchParams()
    if (filtro.trim()) p.set('q', filtro.trim())
    if (filtroTipo !== 'TODOS') p.set('tipo', filtroTipo)
    if (filtroEstado !== 'TODOS') p.set('estado', filtroEstado)
    if (anio.trim()) p.set('anio', anio.trim())
    if (destinatario.trim()) p.set('destinatario', destinatario.trim())
    if (firma) p.set('firma', firma)
    if (vinculo) p.set('vinculo', vinculo)
    setBuscando(true)
    try {
      const res = await api<ResumenDocumento[]>(
        `/api/documentos/buscar-avanzado?${p.toString()}`,
      )
      setBusqueda(res)
    } catch {
      setBusqueda([])
    } finally {
      setBuscando(false)
    }
  }, [filtro, filtroTipo, filtroEstado, anio, destinatario, firma, vinculo])

  // En modo búsqueda, re-consultar (con rebote) al cambiar cualquier criterio,
  // para que los resultados sigan a los controles.
  useEffect(() => {
    if (!modoBusqueda) return
    const h = setTimeout(runBusqueda, 300)
    return () => clearTimeout(h)
  }, [modoBusqueda, runBusqueda])

  const limpiarBusqueda = () => {
    setModoBusqueda(false)
    setBusqueda(null)
    setAnio('')
    setDestinatario('')
    setFirma('')
    setVinculo('')
  }

  // Ocultar/mostrar (solo admin): el documento oculto es invisible para los
  // demás roles y queda al final de la lista del admin. No elimina nada.
  const alternarOculto = async (doc: ResumenDocumento, e: React.MouseEvent) => {
    e.stopPropagation()
    try {
      await api(`/api/documentos/${doc.id}/oculto`, {
        method: 'PUT',
        body: JSON.stringify({ oculto: !doc.oculto }),
      })
      setAvisoOk(
        doc.oculto
          ? `${doc.numero_completo}: visible de nuevo para todos.`
          : `${doc.numero_completo}: oculto (solo administrador; va al final de la lista).`,
      )
      cargar()
    } catch (err) {
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo cambiar la visibilidad.')
    }
  }

  // Quién ve un borrador (2026-10-29, servicios/visibilidad.py): encendido, todos; apagado, solo su autor. Se cambia
  // aquí, en «Mi área» y en el documento; la fila se actualiza sin recargar la lista.
  const alternarPrivado = async (doc: ResumenDocumento, e: React.SyntheticEvent) => {
    e.stopPropagation()
    try {
      const r = await api<{ privado: boolean; oculto: boolean; privado_con?: number[] }>(`/api/documentos/${doc.id}/privado`, {
        method: 'PUT',
        body: JSON.stringify({ privado: !doc.privado }),
      })
      setDocumentos((ds) => ds.map((d) => (d.id === doc.id ? { ...d, privado: r.privado, oculto: r.oculto, privado_con: r.privado_con ?? [] } : d)))
      avisarCambioDocumentos()
      setAvisoOk(r.privado ? 'Solo usted lo ve. Al numerarlo o enviarlo a revisión, lo verán todos.' : 'Lo ven todos.')
    } catch (err) {
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo cambiar quién lo ve.')
    }
  }
  // Con quién (2026-12-11): la ventanita «Quién lo ve» (componentes/QuienLoVe.tsx) elige entre todos, solo su autor o su
  // autor y algunas personas. Se guarda el id y no la fila: la ventanita sigue a lo que el servidor va dejando.
  const [quienVe, setQuienVe] = useState<{ id: number; ancla: HTMLElement } | null>(null)
  const abrirQuienVe = (doc: ResumenDocumento, e: React.SyntheticEvent) => {
    e.stopPropagation()
    setQuienVe({ id: doc.id, ancla: e.currentTarget as HTMLElement })
  }
  const yo = miId()
  // Los nombres para decir con quién se comparte: el equipo se pide solo si alguna fila lo necesita.
  const [equipoVe, setEquipoVe] = useState<{ id: number; nombre_completo: string }[]>([])
  const hayCompartidos = documentos.some((d) => d.privado && d.privado_con?.length)
  useEffect(() => { if (hayCompartidos) void pedirEquipo().then(setEquipoVe) }, [hayCompartidos])
  const nombresEquipo = useMemo(() => new Map(equipoVe.map((m) => [m.id, m.nombre_completo])), [equipoVe])
  const docQuienVe = quienVe ? documentos.find((d) => d.id === quienVe.id) : undefined
  const rotuloVe = (doc: ResumenDocumento) => rotuloQuienLoVe(doc, yo)
  // La pastilla de la fila: «Solo usted» siempre que lo sea; en «Mi área», también «Todos», y se pulsa para cambiar.
  const pastillaVisibilidad = (doc: ResumenDocumento, sx: object, corta = false) => {
    if (!doc.privado && !(area && doc.puede_privar && doc.estado === 'BORRADOR')) return null
    // En la columna angosta del número de la tabla, «Solo usted» con su ojito, pequeño y sin recuadro: la pastilla se
    // cortaba («Solo …») y el ojo suelto no se entendía (Edison 2026-10-29).
    if (corta) {
      const texto = (
        <Box
          component="span"
          role={doc.puede_privar ? 'button' : undefined}
          onClick={doc.puede_privar ? (e: React.MouseEvent) => abrirQuienVe(doc, e) : undefined}
          sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.3, fontSize: 11, fontWeight: 600, lineHeight: 1, color: 'text.secondary', whiteSpace: 'nowrap', overflow: 'visible', cursor: doc.puede_privar ? 'pointer' : 'default', '&:hover': doc.puede_privar ? { color: 'text.primary' } : {}, ...sx }}
        >
          <VisibilityOffIcon sx={{ fontSize: 12 }} />
          {rotuloVe(doc)}
        </Box>
      )
      const con = detalleQuienLoVe(doc, nombresEquipo)
      return doc.puede_privar ? <Tooltip title={`${con || 'Solo usted lo ve.'} Pulse para elegir quién lo ve`}>{texto}</Tooltip> : con ? <Tooltip title={con}>{texto}</Tooltip> : texto
    }
    const chip = (
      <Chip
        size="small"
        label={rotuloVe(doc)}
        variant="outlined"
        icon={doc.privado ? <VisibilityOffIcon sx={{ fontSize: '14px !important' }} /> : <VisibilityIcon sx={{ fontSize: '14px !important' }} />}
        onClick={doc.puede_privar ? (e) => abrirQuienVe(doc, e) : undefined}
        // 24 px cuando se pulsa (WCAG 2.5.8, 2026-11-13: medía 20); de solo lectura conserva los 20.
        sx={{ height: doc.puede_privar ? 24 : 20, fontSize: 11, flexShrink: 0, ...sx }}
      />
    )
    return doc.puede_privar
      ? <Tooltip title={`${detalleQuienLoVe(doc, nombresEquipo)} Elegir quién lo ve`.trim()}>{chip}</Tooltip>
      : chip
  }

  // El IDENTIFICADOR del borrador (Edison 2026-10-29: «cuando tenemos varios en borrador y queremos que alguien revise
  // uno, no sabemos cómo indicárselo»): su n.º de registro, «#125», tenue junto a «S/N», sin columna nueva. Es único,
  // no cambia y nunca se confunde con el número oficial; se dice «el borrador 125» y se busca con «#125».
  const idBorrador = (doc: ResumenDocumento, sx: object = {}) => doc.numero != null ? null : (
    <Tooltip title={`Borrador #${doc.id}: dígalo así para que lo encuentren; se busca con «#${doc.id}»`}>
      <Box component="span" sx={{ display: 'inline-block', fontSize: 12, fontWeight: 600, lineHeight: 1.5, color: 'text.secondary', bgcolor: 'action.hover', borderRadius: 1, px: 0.6, fontVariantNumeric: 'tabular-nums', letterSpacing: 0.2, flexShrink: 0, ...sx }}>
        #{doc.id}
      </Box>
    </Tooltip>
  )
  // «Mi área»: el interruptor de quién lo ve y abrir en Formato Word, cada uno en su columna (2026-10-29).
  const interruptorVisibilidad = (doc: ResumenDocumento) => {
    const activo = doc.estado === 'BORRADOR' && (doc.puede_privar || doc.privado)
    if (!activo) return <Typography variant="caption" color="text.secondary">Todos</Typography>
    return (
      <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.25 }}>
        <Switch
          size="small"
          checked={!doc.privado}
          disabled={!doc.puede_privar}
          onChange={(e) => void alternarPrivado(doc, e)}
          inputProps={{ 'aria-label': doc.privado ? 'Mostrar a todos' : 'Solo yo' }}
        />
        {doc.puede_privar && doc.privado ? (
          <Tooltip title={`${detalleQuienLoVe(doc, nombresEquipo)} Elegir con quién lo comparte`.trim()}>
            <Box component="button" type="button" onClick={(e: React.MouseEvent) => abrirQuienVe(doc, e)}
              sx={{ border: 0, bgcolor: 'transparent', cursor: 'pointer', p: 0, minHeight: 24, fontFamily: 'inherit', fontSize: 12, color: 'text.secondary', whiteSpace: 'nowrap', textDecoration: 'underline dotted', textUnderlineOffset: 3, '&:hover': { color: 'text.primary' } }}>
              {rotuloVe(doc)}
            </Box>
          </Tooltip>
        ) : (
          <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>{rotuloVe(doc)}</Typography>
        )}
      </Box>
    )
  }
  const botonWord = (doc: ResumenDocumento) => (
    <Tooltip title="Abrir en Formato Word">
      <IconButton size="small" aria-label="Abrir en Formato Word" onClick={(e) => { e.stopPropagation(); navegar(`/documentos/word?doc=${doc.id}`) }}>
        <ArticleOutlinedIcon fontSize="small" />
      </IconButton>
    </Tooltip>
  )

  const eliminar = async (doc: ResumenDocumento, e: React.MouseEvent) => {
    e.stopPropagation()
    const etiqueta = doc.numero ? doc.numero_completo : 'este borrador'
    // A la papelera (2026-10-22): se recupera 30 días desde «⋮ › Papelera».
    if (!(await confirmar(`¿Eliminar ${etiqueta}? Va a la papelera: se puede restaurar durante 30 días.`, { aceptar: 'Eliminar', peligro: true })))
      return
    try {
      await api(`/api/documentos/${doc.id}`, { method: 'DELETE' })
      setDocumentos((prev) => prev.filter((x) => x.id !== doc.id))
    } catch (err) {
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo eliminar.')
    }
  }

  // El admin elimina cualquiera; la secretaría solo borradores sin número.
  const puedeEliminar = (doc: ResumenDocumento) =>
    esAdmin || (doc.numero === null && doc.origen === 'qillqa')

  // --- Acciones directas desde la bandeja (sin abrir el documento) ------
  const parar = (e: React.SyntheticEvent) => e.stopPropagation()

  // Estados que abren el diálogo: OBSERVADO exige el comentario (el servidor
  // lo rechaza sin él) y BORRADOR lo ofrece junto con el encargo.
  const PIDEN_COMENTARIO = ['OBSERVADO', 'OBSERVADO_ENVIADO', 'BORRADOR']

  const cambiarEstado = async (
    doc: ResumenDocumento,
    destino: string,
    texto = '',
    responsableId: number | null = null,
  ) => {
    setMenuEstado(null)
    try {
      await api(`/api/documentos/${doc.id}/estado`, {
        method: 'PUT',
        body: JSON.stringify({
          estado: destino,
          comentario: texto,
          responsable_id: responsableId,
        }),
      })
      setDlgEstado(null)
      setComentario('')
      setEncargadoA('')
      cargar()
    } catch (err) {
      if (esSinServidor(err)) {
        setDlgEstado(null)
        void ofrecerAlVolver('estado', `Cambiar el estado de ${doc.numero_completo || 'el borrador'} a «${ETIQUETA_ESTADO[destino] ?? destino}»`, `/documentos/${doc.id}`)
        return
      }
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo cambiar el estado.')
    }
  }

  // Punto de entrada desde el menú de estado: decide si hace falta diálogo.
  const pedirCambioEstado = (doc: ResumenDocumento, destino: string) => {
    setMenuEstado(null)
    // A revisión, siempre con revisor (Edison 2026-10-26): la misma ventana que en el documento. Antes, lo mínimo
    // (Edison 2026-10-29: «un oficio casi sin nada no puede llegar hasta revisión»).
    if (destino === 'EN_REVISION') {
      if (doc.faltan?.length) {
        setErrorAccion(avisoFaltan('enviar a revisión', doc.faltan))
        return
      }
      setRevisionDe(doc)
      return
    }
    if (PIDEN_COMENTARIO.includes(destino)) {
      setComentario('')
      setEncargadoA('')
      setDlgEstado({ doc, destino })
      if (equipo.length === 0) {
        api<MiembroEquipo[]>('/api/documentos/equipo').then(setEquipo).catch(() => setEquipo([]))
      }
      return
    }
    void cambiarEstado(doc, destino)
  }

  // Registro en el STD desde la bandeja (el servidor exige la constancia).
  const guardarStd = async () => {
    if (!dlgStd) return
    try {
      await api(`/api/documentos/${dlgStd.id}/std`, {
        method: 'PUT',
        body: JSON.stringify({ registrado: true, numero: stdNumero, fecha: stdFecha }),
      })
      setAvisoOk(`${dlgStd.numero_completo}: registrado en el STD del Congreso.`)
      setDlgStd(null)
      setStdNumero('')
      cargar()
    } catch (err) {
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo registrar en el STD.')
    }
  }

  const guardarFolios = async (doc: ResumenDocumento, valor: string) => {
    const folios = valor.trim() === '' ? null : Number(valor)
    if (folios !== null && (!Number.isInteger(folios) || folios < 0)) return
    if (folios === doc.folios) return
    setDocumentos((prev) => prev.map((x) => (x.id === doc.id ? { ...x, folios } : x)))
    try {
      await api(`/api/documentos/${doc.id}/folios`, {
        method: 'PUT',
        body: JSON.stringify({ folios }),
      })
    } catch (err) {
      setErrorAccion(err instanceof Error ? err.message : 'No se pudieron guardar los folios.')
      cargar()
    }
  }

  // El cargo elegido desde la bandeja pasa por la misma ventanita que en el documento (DialogoCargo):
  // por dónde se entregó, la fecha de recepción y el n.º de expediente (2026-10-26).
  const [revisionDe, setRevisionDe] = useState<ResumenDocumento | null>(null)
  const [cargoBandeja, setCargoBandeja] = useState<{ doc: ResumenDocumento; archivo: File; destinatario: string } | null>(null)
  const [subiendoCargo, setSubiendoCargo] = useState(false)
  const subirCargo = async (d: DatosCargo) => {
    if (!cargoBandeja) return
    const { doc, archivo } = cargoBandeja
    const fd = new FormData()
    fd.append('archivo', archivo)
    fd.append('categoria', d.copia ? 'recepcion_copia' : 'recepcion')
    if (d.etiqueta) fd.append('etiqueta', d.etiqueta)
    fd.append('fecha_recepcion', d.fecha_recepcion)
    fd.append('expediente', d.expediente)
    fd.append('medio', d.medio)
    setSubiendoCargo(true)
    try {
      const r = await subirArchivo<{ envio_automatico?: boolean }>(`/api/documentos/${doc.id}/adjuntos`, fd)
      if (r?.envio_automatico) {
        setAvisoOk(`${doc.numero_completo}: marcado como «Enviado» automáticamente (firmado + constancias completas).`)
      }
      setCargoBandeja(null)
      cargar()
    } catch (err) {
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo subir el cargo.')
    } finally {
      setSubiendoCargo(false)
    }
  }

  const subirDoc = (
    doc: ResumenDocumento,
    categoria: 'firmado' | 'recepcion',
    etiqueta = '',
  ) => {
    // Sin firmado no hay cargo (Edison 2026-10-26; el servidor lo exige igual).
    if (categoria === 'recepcion' && !doc.firmado_id) {
      setErrorAccion(`${doc.numero_completo}: primero suba el documento firmado; el cargo acredita que se entregó ese documento.`)
      return
    }
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = categoria === 'firmado' ? ACEPTA_FIRMADO : '.pdf,.jpg,.jpeg,.png'
    input.onchange = async () => {
      const file = input.files?.[0]
      if (!file) return
      if (categoria === 'recepcion') {
        const libre = doc.destinatarios.find((x) => !doc.recepciones.some((r) => r.etiqueta === x)) ?? ''
        setCargoBandeja({ doc, archivo: file, destinatario: etiqueta || (doc.destinatarios.length > 1 ? libre : '') })
        return
      }
      const fd = new FormData()
      fd.append('archivo', file)
      fd.append('categoria', categoria)
      if (etiqueta) fd.append('etiqueta', etiqueta)
      try {
        const ruta = `/api/documentos/${doc.id}/adjuntos`
        // El firmado pasa por la validación (firmados.ts); una constancia, no.
        const r = categoria === 'firmado'
          ? await subirFirmado<{ envio_automatico?: boolean }>(ruta, fd)
          : await subirArchivo<{ envio_automatico?: boolean }>(ruta, fd)
        if (r === null) return
        if (r?.envio_automatico) {
          setAvisoOk(
            `${doc.numero_completo}: marcado como «Enviado» automáticamente (firmado + constancias completas).`,
          )
        }
        cargar()
      } catch (err) {
        setErrorAccion(err instanceof Error ? err.message : 'No se pudo subir el archivo.')
      }
    }
    input.click()
  }

  // Barrido admin: reconoce «…[R].pdf» y «CONSTANCIA_DE_RECEPCION …» ya
  // existentes en las carpetas y autocompleta folios de docs antiguos.
  const reconocer = async () => {
    try {
      const r = await api<{ reconocidos: number; folios_autocompletados: number }>(
        '/api/documentos/reconocer-archivos',
        { method: 'POST' },
      )
      setErrorAccion('')
      void avisar(
        `Reconocidos ${r.reconocidos} archivo(s); folios autocompletados en ${r.folios_autocompletados} documento(s).`,
      )
      cargar()
    } catch (err) {
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo ejecutar el barrido.')
    }
  }

  // Sin nombre propio: el servidor manda el oficial (FIRM-…, CR-…), que es el que el sistema
  // reconoce al volver a subirlo (2026-10-10).
  const descargarDoc = (doc: ResumenDocumento, adjId: number, _etiqueta: string) => {
    descargarArchivo(`/api/documentos/${doc.id}/adjuntos/${adjId}`).catch((err) =>
      setErrorAccion(err instanceof Error ? err.message : 'No se pudo descargar el archivo.'),
    )
  }

  // Celda ✓/subir para el documento firmado (uno por documento). Sin número no hay firmado (el servidor responde 409).
  const celdaFirmado = (doc: ResumenDocumento) =>
    doc.numero == null && !doc.firmado_id ? null : doc.firmado_id ? (
      <Tooltip title="Descargar documento firmado">
        <IconButton size="small" color="success" onClick={(e) => { parar(e); descargarDoc(doc, doc.firmado_id!, 'firmado') }}>
          <CheckCircleIcon fontSize="small" />
        </IconButton>
      </Tooltip>
    ) : (
      <Tooltip title="Subir documento firmado (se renombra «…[R].pdf» solo)">
        <IconButton size="small" color="default" onClick={(e) => { parar(e); subirDoc(doc, 'firmado') }}>
          <UploadFileIcon fontSize="small" sx={{ opacity: 0.5 }} />
        </IconButton>
      </Tooltip>
    )

  // Celda de constancias de recepción: en oficios con VARIOS destinatarios
  // muestra el avance n/m y un menú por destinatario (seguimiento).
  const celdaRecepcion = (doc: ResumenDocumento) => {
    const multiple = doc.destinatarios.length > 1
    if (!multiple) {
      const ultima = doc.recepciones[doc.recepciones.length - 1]
      return ultima ? (
        <Tooltip title="Descargar constancia de recepción">
          <IconButton size="small" color="success" onClick={(e) => { parar(e); descargarDoc(doc, ultima.id, 'constancia de recepción') }}>
            <CheckCircleIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      ) : (
        <Tooltip title="Subir constancia de recepción (se renombra solo)">
          <IconButton size="small" color="default" onClick={(e) => { parar(e); subirDoc(doc, 'recepcion') }}>
            <UploadFileIcon fontSize="small" sx={{ opacity: 0.5 }} />
          </IconButton>
        </Tooltip>
      )
    }
    const n = conCargo(doc)
    const m = doc.destinatarios.length
    return (
      <Tooltip title="Constancias de recepción por destinatario">
        <Chip
          size="small"
          label={`${n}/${m}`}
          color={n >= m ? 'success' : n > 0 ? 'warning' : 'default'}
          variant={n > 0 ? 'filled' : 'outlined'}
          onClick={(e) => { parar(e); setMenuRecepcion({ el: e.currentTarget as HTMLElement, doc }) }}
          sx={{ cursor: 'pointer', minWidth: 52 }}
        />
      </Tooltip>
    )
  }

  // Celda «Destinatario»: una línea con elipsis; si hay varios destinatarios,
  // muestra el primero + «+N» y el detalle completo en el tooltip (para que la
  // fila no crezca a lo alto — pedido de Edison 2026-08-24).
  const celdaDestinatario = (doc: ResumenDocumento) => {
    const varios = doc.destinatarios.length > 1
    const principal = varios ? doc.destinatarios[0] : doc.destinatario
    const detalle = varios ? doc.destinatarios.join(' · ') : doc.destinatario
    return (
      <TableCell sx={{ overflow: 'hidden' }}>
        {principal ? (
          <Tooltip title={detalle} placement="top-start">
            <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.5, minWidth: 0 }}>
              <Box component="span" sx={{ ...sxLineas('destinatario'), minWidth: 0 }}>
                {principal}
              </Box>
              {varios && (
                <Chip
                  size="small"
                  label={`+${doc.destinatarios.length - 1}`}
                  sx={{ height: 18, fontSize: 11, flexShrink: 0, mt: '2px' }}
                />
              )}
            </Box>
          </Tooltip>
        ) : (
          '—'
        )}
      </TableCell>
    )
  }

  // Un solo formato (2026-10-08): el servidor ya entrega «Nombre (SIGLAS)» con el nombre del
  // directorio y en nombre propio; la celda muestra siempre el NOMBRE (las siglas, en el tooltip).
  const sinSiglas = (s: string): string => s.replace(/\s*\([^)]+\)\s*$/, '').trim() || s

  // Celda «Institución destino»: etiqueta con las siglas del primer órgano +
  // «+N» si hay varios; el/los nombre(s) completo(s) en el tooltip.
  const celdaInstitucion = (doc: ResumenDocumento) => {
    const insts = doc.instituciones ?? []
    if (insts.length === 0) {
      return <TableCell sx={{ overflow: 'hidden', color: 'text.disabled' }}>—</TableCell>
    }
    return (
      <TableCell sx={{ overflow: 'hidden' }}>
        <Tooltip title={insts.join(' · ')} placement="top-start">
          <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.5, minWidth: 0 }}>
            <Box
              sx={{
                ...sxLineas('institucion'),
                minWidth: 0,
                px: 0.75,
                py: '2px',
                borderRadius: 1,
                bgcolor: 'action.hover',
                color: 'primary.dark',
                fontWeight: 600,
                fontSize: 13,
              }}
            >
              {sinSiglas(insts[0])}
            </Box>
            {insts.length > 1 && (
              <Chip
                size="small"
                label={`+${insts.length - 1}`}
                sx={{ height: 18, fontSize: 11, flexShrink: 0, mt: '2px' }}
              />
            )}
            {doc.tramite?.ambito !== 'interno' && hayMesaDePartes() && <IconButton
              size="small"
              aria-label="Mesa de partes del destinatario"
              onClick={(e) => { e.stopPropagation(); setMesaDoc(doc.id) }}
              sx={{ p: 0.25, ml: 'auto', flexShrink: 0, color: 'text.secondary' }}
            >
              <InboxOutlinedIcon sx={{ fontSize: 17 }} />
            </IconButton>}
          </Box>
        </Tooltip>
      </TableCell>
    )
  }

  // Celda «Anexos»: nº de adjuntos genéricos (NO cuenta firmado ni recepción).
  const celdaAnexos = (doc: ResumenDocumento) => {
    const n = doc.anexos ?? 0
    return n > 0 ? (
      <Tooltip title={`${n} anexo(s) adjunto(s) — no cuenta el firmado ni las constancias`}>
        <Chip
          size="small"
          variant="outlined"
          icon={<AttachFileIcon />}
          label={n}
          sx={{ height: 22 }}
        />
      </Tooltip>
    ) : (
      <Box component="span" sx={{ color: 'text.disabled' }}>
        —
      </Box>
    )
  }

  const nuevoDocumento = async (tipo: string, pegar: string = desdePrompt) => {
    setMenuNuevo(null)
    setDesdePrompt('')
    try {
      const { id } = await api<{ id: number }>('/api/documentos', {
        method: 'POST',
        body: JSON.stringify({ tipo }),
      })
      if (pegar) {
        guardarSS('ultimo', String(id))
        navegar(`/documentos/${id}?pegar=${encodeURIComponent(pegar)}`)
      } else abrir(id)
    } catch (e) {
      // Sin servidor (2026-10-18): el id lo da el servidor, así que no se crea a ciegas; se ofrece
      // «Hacerlo al volver», que abre la bandeja con `?nuevo=1&tipo=…` y crea el documento.
      if (esSinServidor(e)) {
        const nombre = tipos.find((x) => x.codigo === tipo)?.nombre ?? 'documento'
        void ofrecerAlVolver('crear', `Crear ${nombre.toLowerCase()}`, `/documentos?nuevo=1&tipo=${encodeURIComponent(tipo)}`)
        return
      }
      setErrorAccion(e instanceof Error ? e.message : 'No se pudo crear el documento.')
    }
  }

  // Registro en el STD (la casilla STD de la tabla y el menú ⋮ de la tarjeta).
  const abrirStd = (doc: ResumenDocumento) => {
    setStdNumero(doc.tramite.std_numero || '')
    setDlgStd(doc)
  }

  // El chip del trámite: si solo falta el STD y ya se puede, abrir directo el
  // registro; en cualquier otro caso, el panel de seguimiento completo, que
  // dice qué falta y permite hacerlo desde aquí.
  const abrirTramite = (doc: ResumenDocumento) => {
    if (!doc.tramite.std && doc.tramite.constancia) abrirStd(doc)
    else setDlgGestion(doc)
  }

  const textoVacio =
    documentos.length === 0
      ? 'Aún no hay documentos. Cree el primero con «Nuevo documento».'
      : 'Ningún documento coincide con la búsqueda.'
  // Las cifras de la franja: las mismas cuentas de las teselas (lo que se ve, sin lo oculto).
  const cuentas = useMemo(() => {
    const v = documentos.filter((d) => !d.oculto)
    const n = (e: string) => v.filter((d) => d.estado === e).length
    return { total: v.length, observados: n('OBSERVADO'), porFirmar: n('APROBADO'), porEnviar: n('FIRMADO') }
  }, [documentos])

  // --- Lista de tarjetas (celular y tableta) ----------------------------
  // La fila de la tabla tiene 18 columnas: en 360 px no cabe ni girando el
  // teléfono. La tarjeta muestra lo que se mira de un vistazo (número, tipo,
  // asunto, destinatario, estado, fecha, firma, seguimiento, trámite) y deja
  // el resto de acciones de la fila en el menú ⋮, sin perder ninguna.
  // Cargando, sin servidor o sin nada que mostrar: la misma presencia en la tabla y en las tarjetas (mosaico, 2026-12-13).
  const avisoLista = (): React.ReactNode => {
    if (estado === 'cargando') {
      return <VacioFicha icono={<CircularProgress size={24} color="inherit" />} titulo="Cargando los documentos…" />
    }
    if (estado === 'error') {
      return (
        <VacioFicha icono={<InboxOutlinedIcon />} titulo="No se pudieron cargar los documentos."
          accion={<Button variant="outlined" color="inherit" size="small" onClick={cargar}>Reintentar</Button>} />
      )
    }
    if (visibles.length === 0) {
      return documentos.length === 0
        ? <VacioFicha icono={<InboxOutlinedIcon />} titulo="Aún no hay documentos" texto="Cree el primero con «Nuevo documento»." />
        : <VacioFicha icono={<SearchIcon />} titulo={textoVacio} />
    }
    return null
  }

  // Lo que aún no tiene número, en su propio tramo y con un fondo tenue (2026-11-17, Edison: los borradores y los
  // numerados repetían «Ayer» y se confundían). Solo en el orden por número, que es el que los pone arriba.
  const tramoSinNumero = (doc: ResumenDocumento) => seccionBandeja(doc, ordenVivo) === 'sin-numero'
  const FONDO_SIN_NUMERO = (t: Theme) => alpha(t.palette.text.primary, t.palette.mode === 'dark' ? 0.07 : 0.045)
  // La línea sutil que separa los días (2026-10-27): «Hoy», «Ayer», «jueves 22 de octubre» y un filete tenue.
  const lineaDia = (clave: string, i: number, enTarjetas = false, sinNumero = false) => {
    const linea = (
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: enTarjetas ? 0.5 : 1.5, pt: i === 0 ? 0.25 : 1, pb: 0.25, bgcolor: sinNumero ? FONDO_SIN_NUMERO : undefined }}>
        <Typography component="span" sx={{ fontSize: 11, fontWeight: 600, color: 'text.secondary', whiteSpace: 'nowrap' }}>{etiquetaDia(clave)}</Typography>
        <Box sx={{ flex: 1, borderTop: 1, borderColor: 'divider' }} />
      </Box>
    )
    return enTarjetas
      ? <Box key={`dia-${clave}-${i}`} sx={{ gridColumn: '1 / -1' }}>{linea}</Box>
      : <TableRow key={`dia-${clave}-${i}`}><TableCell colSpan={columnasVisibles.length} sx={{ p: 0, borderBottom: 'none' }}>{linea}</TableCell></TableRow>
  }
  const lineaSeccion = (clave: string, n: number, i: number, enTarjetas = false) => {
    const sin = clave === 'sin-numero'
    const otro = sin ? 'numerados' : 'sin-numero'
    const linea = (
      <Box id={`tramo-${clave}`} sx={{ display: 'flex', alignItems: 'center', gap: 1, px: enTarjetas ? 0.5 : 1.5, pt: i === 0 ? 0.5 : 1.5, pb: 0.25, bgcolor: sin ? FONDO_SIN_NUMERO : undefined, scrollMarginTop: 180 }}>
        <Typography component="span" sx={{ fontSize: 13, fontWeight: 700, whiteSpace: 'nowrap' }}>{TITULO_SECCION[clave] ?? clave}</Typography>
        <Typography component="span" sx={{ fontSize: 12, color: 'text.secondary', whiteSpace: 'nowrap' }}>
          {totalTramo[clave] ?? n}{sin && !celular ? ` · borradores y en trámite` : ''}
        </Typography>
        {totalTramo[otro] ? (
          <Button
            size="small"
            color="inherit"
            onClick={() => saltarATramo(otro)}
            endIcon={sin ? <ArrowDownwardIcon sx={{ fontSize: '16px !important' }} /> : <ArrowUpwardIcon sx={{ fontSize: '16px !important' }} />}
            sx={{ ml: 0.5, fontSize: 12, fontWeight: 500, color: 'text.secondary', minHeight: 0, py: 0.25, px: 1, textTransform: 'none', whiteSpace: 'nowrap' }}
          >
            {celular ? `${TITULO_SECCION[otro]} (${totalTramo[otro]})` : sin ? `Ir a los numerados (${totalTramo[otro]})` : `Ir a los sin número (${totalTramo[otro]})`}
          </Button>
        ) : null}
      </Box>
    )
    return enTarjetas
      ? <Box key={`sec-${clave}-${i}`} sx={{ gridColumn: '1 / -1' }}>{linea}</Box>
      : <TableRow key={`sec-${clave}-${i}`}><TableCell colSpan={columnasVisibles.length} sx={{ p: 0, borderBottom: 'none' }}>{linea}</TableCell></TableRow>
  }
  // El tipo dentro de cada día (2026-12-15): un rótulo menor, sin filete, bajo la línea del día.
  const lineaClase = (clave: string, n: number, i: number, enTarjetas = false, sinNumero = false) => {
    const linea = (
      <Box sx={{ px: enTarjetas ? 1.25 : 3, pt: 0.5, pb: 0.25, bgcolor: sinNumero ? FONDO_SIN_NUMERO : undefined }}>
        <Typography component="span" sx={{ fontSize: 11, fontWeight: 500, color: 'text.secondary' }}>{clave} · {n}</Typography>
      </Box>
    )
    return enTarjetas
      ? <Box key={`clase-${clave}-${i}`} sx={{ gridColumn: '1 / -1' }}>{linea}</Box>
      : <TableRow key={`clase-${clave}-${i}`}><TableCell colSpan={columnasVisibles.length} sx={{ p: 0, borderBottom: 'none' }}>{linea}</TableCell></TableRow>
  }
  const tarjeta = (doc: ResumenDocumento) => {
    const varios = doc.destinatarios.length > 1
    const principal = varios ? doc.destinatarios[0] : doc.destinatario
    const insts = doc.instituciones ?? []
    const marcado = seleccion.has(doc.id)
    const destino = [
      principal ? `${principal}${varios ? ` +${doc.destinatarios.length - 1}` : ''}` : '',
      insts.length ? `${sinSiglas(insts[0])}${insts.length > 1 ? ` +${insts.length - 1}` : ''}` : '',
    ]
      .filter(Boolean)
      .join(' · ')
    return (
      <Paper
        key={doc.id}
        component="article"
        variant="outlined"
        sx={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 0.25,
          py: 1,
          pl: 0.25,
          pr: 0.25,
          minWidth: 0,
          borderRadius: '16px',
          opacity: doc.oculto ? 0.6 : 1,
          borderColor: doc.id === ultimoDoc ? 'primary.main' : 'divider',
          borderLeftWidth: doc.id === ultimoDoc ? 3 : 1,
          // Opaca: el velo del borrador va sobre blanco, no sobre la luz del fondo (2026-11-25).
          bgcolor: 'background.paper',
          backgroundImage: (t: Theme) => { const velo = marcado ? t.palette.action.selected : tramoSinNumero(doc) ? FONDO_SIN_NUMERO(t) : ''; return velo ? `linear-gradient(${velo}, ${velo})` : 'none' },
        }}
      >
        {!area && (
          <Checkbox
            size="small"
            checked={marcado}
            onChange={() => alternar(doc.id)}
            inputProps={{ 'aria-label': `Seleccionar ${doc.numero_completo}` }}
            // Con ratón, la casilla aparece al pasar por la tarjeta o cuando ya se está eligiendo (2026-11-12, Ley de
            // Hick: un control menos que leer en cada tarjeta); en lo táctil sigue a la vista. Guarda su lugar.
            sx={seleccion.size ? undefined : { '@media (hover: hover) and (pointer: fine)': { opacity: 0, transition: 'opacity .15s', 'article:hover &, article:focus-within &': { opacity: 1 } } }}
          />
        )}
        {/* Solo el CUERPO de la tarjeta abre el documento (Edison 2026-10-19, con el cuadro rojo: número,
            tipo, asunto, destinatario y la línea del estado); la casilla, el ⋮, el seguimiento, el estado,
            el trámite y el clip hacen lo suyo y no abren nada. La pulsación larga, también solo aquí. */}
        <Box
          role="button"
          tabIndex={0}
          aria-label={`Abrir ${doc.numero_completo}`}
          // Entre paneles (2026-12-11): la tarjeta declara a dónde lleva; con eso se arrastra a otro panel, se abre
          // al lado con Alt + clic y, con los paneles enlazados, el clic la abre en el de al lado (qillqa: entrePaneles.ts).
          data-ruta={`/documentos/${doc.id}`}
          onClick={() => tocar(doc.id)}
          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); tocar(doc.id) } }}
          {...pulsacionLarga(abreVisorRapido(doc.estado) ? () => abrir(doc.id) : undefined)}
          // `touchAction: manipulation` (2026-12-14): en el celular, sin esto, un toque justo tras desplazar la lista se
          // consume para frenar la inercia (y añade el retardo del doble toque), y el documento «no abría».
          sx={{ ...SX_SIN_SELECCION, touchAction: 'manipulation', flex: 1, minWidth: 0, pt: 0.5, pl: area ? 1 : 0, cursor: 'pointer', borderRadius: 1, '&:active': { bgcolor: 'action.hover' } }}
        >
          <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75, minWidth: 0 }}>
            {/* «Mi área»: su lugar en la lista, 1, 2, 3… (2026-10-29). */}
            {area && <Typography component="span" sx={{ fontSize: 13, color: 'text.secondary', fontVariantNumeric: 'tabular-nums', flexShrink: 0 }}>{posicion.get(doc.id)}.</Typography>}
            <Typography component="span" sx={{ fontWeight: 700, fontSize: 16, flexShrink: 0 }}>
              {doc.numero != null ? `N.º ${String(doc.numero).padStart(4, '0')}` : 'S/N'}
            </Typography>
            {idBorrador(doc)}
            {/* El tipo, entero (2026-10-29: «Moción de orden del día» se cortaba). */}
            <Typography component="span" sx={{ fontSize: 13, color: 'text.secondary', minWidth: 0, lineHeight: 1.3 }}>
              {doc.tipo_nombre}
            </Typography>
            {doc.oculto && (
              <Chip size="small" label="Oculto" color="warning" variant="outlined" sx={{ height: 18, fontSize: 11, flexShrink: 0 }} />
            )}
            {/* Pegada a la derecha: las de todas las tarjetas quedan en una misma línea vertical (2026-10-29). */}
            {pastillaVisibilidad(doc, { ml: 'auto' })}
          </Box>
          <Typography
            sx={{
              fontSize: 14,
              lineHeight: 1.35,
              mt: 0.25,
              display: '-webkit-box',
              WebkitLineClamp: 2,
              WebkitBoxOrient: 'vertical',
              overflow: 'hidden',
              color: doc.asunto ? 'text.primary' : 'text.disabled',
            }}
          >
            {doc.asunto || '(sin asunto)'}
          </Typography>
          {/* El plazo que apremia, bajo el asunto como en la tabla (2026-10-26). */}
          <AvisoPlazo plazo={doc.plazo} atendido={doc.atendido} alReiterar={esEquipo ? () => reiterarDoc(doc) : undefined} />
          <MarcasEtiquetas ids={doc.etiquetas} autos={enBandeja(doc.etiquetas_auto)} />
          {destino && (
            <Typography sx={{ fontSize: 13, color: 'text.secondary', mt: 0.25, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflowWrap: 'anywhere' }}>
              {destino}
            </Typography>
          )}
          {/* Columnas fijas: estado y marcas | fecha | trámite. La fecha y el «n/4» del trámite
              caen en el mismo sitio en todas las tarjetas, aunque el estado mida distinto. */}
          <Box sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) auto 52px', alignItems: 'center', columnGap: 0.75, mt: 0.75 }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, minWidth: 0, overflow: 'hidden' }}>
              <Box component="span" onClick={parar} sx={{ display: 'inline-flex', flexShrink: 0 }}>
                <EstadoDocumento
                  estado={doc.estado}
                  tamano="sm"
                  onClick={doc.transiciones.length ? (e) => setMenuEstado({ el: e.currentTarget, doc }) : undefined}
                />
              </Box>
              {doc.anexos > 0 && (
                <Box component="span" onClick={parar} sx={{ display: 'inline-flex' }}>
                  <Chip size="small" variant="outlined" icon={<AttachFileIcon />} label={doc.anexos} sx={{ height: 22 }} />
                </Box>
              )}
              {/* ¿Su aviso sigue en el grupo de Telegram? (2026-12-07): en la línea de los datos, no en el título. */}
              <MarcaCopiaTelegram copias={doc.copias_telegram} fecha={fechaDeCopia} />
            </Box>
            {/* dd/mm/aa: el año completo no cabe con la letra grande del celular. */}
            <Typography component="span" noWrap sx={{ fontSize: 12, color: 'text.secondary', textAlign: 'right' }}>
              {fechaVisible(doc).replace(/\/(\d\d)(\d\d)$/, '/$2')}
            </Typography>
            <Box component="span" onClick={parar} sx={{ display: 'flex', justifyContent: 'center' }}>
              <ChipTramite t={doc.tramite} onClick={() => abrirTramite(doc)} />
            </Box>
          </Box>
          {/* Lo que falta tras la firma (antes un «✓ Firmado» que repetía el estado) y quién lo lleva. */}
          {(() => {
            const falta = ['FIRMADO', 'ENVIADO'].includes(doc.estado) ? faltaTramite(doc.tramite) : ''
            const linea = [falta, doc.responsable && `A cargo de ${doc.responsable}`].filter(Boolean).join(' · ')
            return linea ? (
              <Typography sx={{ fontSize: 12, color: 'text.secondary', mt: 0.5, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflowWrap: 'anywhere' }}>{linea}</Typography>
            ) : null
          })()}
        </Box>
        <Box onClick={parar} sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
          <IconButton
            onClick={(e) => setMenuFila({ el: e.currentTarget, doc })}
            aria-label={`Acciones de ${doc.numero_completo}`}
          >
            <MoreVertIcon />
          </IconButton>
          {/* Seguimiento a la vista también en la tarjeta: es la función que
              el diputado usa para observar de corrido. */}
          {/* En «Mi área», abrir en Formato Word en su lugar (el seguimiento sigue en el ⋮). */}
          {area ? botonWord(doc) : (
            <IconButton
              onClick={() => setDlgGestion(doc)}
              aria-label={`Seguimiento de ${doc.numero_completo}`}
            >
              <Badge
                badgeContent={doc.comentarios_pendientes}
                color="warning"
                sx={{ '& .MuiBadge-badge': { height: 16, minWidth: 16, fontSize: 11, px: 0.4 } }}
              >
                <FactCheckIcon
                  fontSize="small"
                  color={doc.comentarios_pendientes > 0 ? 'warning' : 'primary'}
                  sx={doc.comentarios_pendientes > 0 ? undefined : { opacity: 0.7 }}
                />
              </Badge>
            </IconButton>
          )}
        </Box>
      </Paper>
    )
  }

  // Menú ⋮ de la tarjeta: cada acción llama a la MISMA función que su celda
  // de la tabla (permisos incluidos: puedeEliminar, esAdmin, puede_std…).
  const menuDeFila = () => {
    const doc = menuFila?.doc
    const cerrar = () => setMenuFila(null)
    const items: React.ReactNode[] = []
    if (doc) {
      const subtitulo = (clave: string, texto: string) => (
        <ListSubheader key={`sub-${clave}`} sx={{ lineHeight: '30px', fontSize: 12, textTransform: 'uppercase', letterSpacing: 0.5 }}>
          {texto}
        </ListSubheader>
      )
      items.push(
        // ListSubheader (y no Box): el menú lo salta al enfocar con teclado.
        <ListSubheader key="cab" disableSticky sx={{ lineHeight: 1.4, pt: 0.5, pb: 1, maxWidth: 300 }}>
          <Typography sx={{ fontWeight: 700, fontSize: 14, color: 'text.primary' }}>{doc.numero_completo}</Typography>
          <Typography variant="caption" color="text.secondary" component="div">
            {ETIQUETA_ORIGEN[doc.origen] ?? 'Plataforma'}
            {esEquipo && doc.procesado_por ? ` · Procesado por ${doc.procesado_por}` : ''}
          </Typography>
        </ListSubheader>,
        <MenuItem key="abrir" onClick={() => { cerrar(); abrir(doc.id) }}>
          <ListItemIcon><OpenInNewIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Abrir el documento" />
        </MenuItem>,
        // Al lado (2026-12-11): en el otro panel de la vista dividida, o dividiendo la ventana (qillqa: entrePaneles.ts).
        <MenuItem key="al-lado" onClick={() => { cerrar(); window.dispatchEvent(new CustomEvent('qillqa:abrir-al-lado', { detail: { ruta: `/documentos/${doc.id}` } })) }}>
          <ListItemIcon><VerticalSplitOutlinedIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Abrir al lado" secondary="En el otro panel; también con Alt + clic o arrastrándolo" />
        </MenuItem>,
        ...(esEquipo && doc.origen !== 'manual' ? [
          <MenuItem key="duplicar" onClick={() => { cerrar(); void duplicar(doc.id) }}>
            <ListItemIcon><ContentCopyOutlinedIcon fontSize="small" /></ListItemIcon>
            <ListItemText primary="Duplicar…" secondary="Una o varias copias, para otros destinatarios" />
          </MenuItem>,
        ] : []),
        // «Enviar» con todas las vías (2026-10-31): mesa de partes, WhatsApp, correo o en físico; solo con número.
        ...(doc.tramite?.ambito !== 'interno' && doc.numero != null ? [
          <MenuItem key="enviar" onClick={() => { cerrar(); setEnviarDoc(doc.id) }}>
            <ListItemIcon><SendOutlinedIcon fontSize="small" /></ListItemIcon>
            <ListItemText primary="Enviar…" secondary="Mesa de partes, WhatsApp, correo o en físico" />
          </MenuItem>,
        ] : []),
        // Solo externos: lo interno del Congreso va por el STD, no por mesa de partes.
        ...(doc.tramite?.ambito !== 'interno' && hayMesaDePartes() ? [
          <MenuItem key="mesa" onClick={() => { cerrar(); setMesaDoc(doc.id) }}>
            <ListItemIcon><InboxOutlinedIcon fontSize="small" /></ListItemIcon>
            <ListItemText primary="Mesa de partes del destinatario" />
          </MenuItem>,
        ] : []),
        <MenuItem key="seguimiento" onClick={() => { cerrar(); setDlgGestion(doc) }}>
          <ListItemIcon><FactCheckIcon fontSize="small" color={doc.comentarios_pendientes > 0 ? 'warning' : undefined} /></ListItemIcon>
          <ListItemText
            primary="Seguimiento y observaciones"
            secondary={
              doc.comentarios_pendientes > 0
                ? `${doc.comentarios_pendientes} pendiente(s)`
                : doc.responsable
                  ? `A cargo de ${doc.responsable}`
                  : 'Encargar u observar'
            }
          />
        </MenuItem>,
      )
      if (doc.transiciones.length) {
        items.push(subtitulo('estado', `Estado: ${ETIQUETA_ESTADO[doc.estado] ?? doc.estado}`))
        doc.transiciones.forEach((destino) =>
          items.push(
            <MenuItem key={`est-${destino}`} onClick={() => { cerrar(); pedirCambioEstado(doc, destino) }}>
              <ListItemIcon><SwapHorizIcon fontSize="small" /></ListItemIcon>
              <ListItemText primary={`Pasar a «${ETIQUETA_ESTADO[destino] ?? destino}»`} secondary={destino === 'EN_REVISION' && doc.faltan?.length ? `Falta: ${enumerar(doc.faltan)}` : undefined} />
            </MenuItem>,
          ),
        )
      }
      items.push(subtitulo('archivos', 'Archivos'))
      if (doc.numero != null || doc.firmado_id) items.push(
        doc.firmado_id ? (
          <MenuItem key="firmado" onClick={() => { cerrar(); descargarDoc(doc, doc.firmado_id!, 'firmado') }}>
            <ListItemIcon><CheckCircleIcon fontSize="small" color="success" /></ListItemIcon>
            <ListItemText primary="Descargar el firmado" />
          </MenuItem>
        ) : (
          <MenuItem key="firmado" onClick={() => { cerrar(); subirDoc(doc, 'firmado') }}>
            <ListItemIcon><UploadFileIcon fontSize="small" /></ListItemIcon>
            <ListItemText primary="Subir el documento firmado" secondary="Se renombra «…[R].pdf» solo" />
          </MenuItem>
        ),
      )
      if (doc.destinatarios.length > 1) {
        const el = menuFila!.el
        items.push(
          <MenuItem key="recepcion" onClick={() => { cerrar(); setMenuRecepcion({ el, doc }) }}>
            <ListItemIcon><UploadFileIcon fontSize="small" /></ListItemIcon>
            <ListItemText
              primary="Constancias de recepción…"
              secondary={`${conCargo(doc)} de ${doc.destinatarios.length} destinatarios`}
            />
          </MenuItem>,
        )
      } else {
        const ultima = doc.recepciones[doc.recepciones.length - 1]
        items.push(
          ultima ? (
            <MenuItem key="recepcion" onClick={() => { cerrar(); descargarDoc(doc, ultima.id, 'constancia de recepción') }}>
              <ListItemIcon><CheckCircleIcon fontSize="small" color="success" /></ListItemIcon>
              <ListItemText primary="Descargar la constancia de recepción" />
            </MenuItem>
          ) : (
            <MenuItem key="recepcion" onClick={() => { cerrar(); subirDoc(doc, 'recepcion') }}>
              <ListItemIcon><UploadFileIcon fontSize="small" /></ListItemIcon>
              <ListItemText primary="Subir la constancia de recepción" />
            </MenuItem>
          ),
        )
      }
      items.push(
        <MenuItem
          key="folios"
          onClick={() => {
            cerrar()
            setFoliosTexto(doc.folios == null ? '' : String(doc.folios))
            setDlgFolios(doc)
          }}
        >
          <ListItemIcon><EditNoteIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Folios" secondary={doc.folios == null ? 'Sin registrar' : `${doc.folios}`} />
        </MenuItem>,
        subtitulo('tramite', 'Trámite'),
        <MenuItem key="tramite" onClick={() => { cerrar(); abrirTramite(doc) }}>
          <ListItemIcon><AssignmentTurnedInIcon fontSize="small" color={doc.tramite.completo ? 'success' : undefined} /></ListItemIcon>
          <ListItemText
            primary="Ruta del trámite"
            secondary={doc.tramite.completo ? 'Completo' : `${doc.tramite.hechos} de ${doc.tramite.total} pasos`}
          />
        </MenuItem>,
        doc.tramite.std ? (
          <MenuItem key="std" disabled>
            <ListItemIcon><CheckCircleIcon fontSize="small" color="success" /></ListItemIcon>
            <ListItemText
              primary="Registrado en el STD"
              secondary={[doc.tramite.std_numero && `Expediente ${doc.tramite.std_numero}`, doc.tramite.std_fecha].filter(Boolean).join(' · ') || undefined}
            />
          </MenuItem>
        ) : (
          <MenuItem key="std" disabled={!doc.tramite.puede_std} onClick={() => { cerrar(); abrirStd(doc) }}>
            <ListItemIcon><RadioButtonUncheckedIcon fontSize="small" /></ListItemIcon>
            <ListItemText
              primary="Registrar en el STD"
              secondary={doc.tramite.puede_std ? undefined : doc.tramite.motivo_std || 'Todavía no corresponde.'}
              secondaryTypographyProps={{ sx: { whiteSpace: 'normal' } }}
            />
          </MenuItem>
        ),
      )
      if (doc.puede_privar || (doc.privado && doc.estado === 'BORRADOR')) {
        items.push(
          <MenuItem key="privado" disabled={!doc.puede_privar} onClick={(e) => { cerrar(); void alternarPrivado(doc, e) }}>
            <ListItemIcon>{doc.privado ? <VisibilityIcon fontSize="small" /> : <VisibilityOffIcon fontSize="small" />}</ListItemIcon>
            <ListItemText
              primary={doc.privado ? 'Mostrar a todos' : 'Solo yo'}
              secondary={doc.privado ? 'Encender: lo verá todo el equipo' : 'Apagar: nadie más lo ve hasta numerarlo'}
            />
          </MenuItem>,
        )
        if (doc.puede_privar) {
          items.push(
            <MenuItem key="compartir" onClick={() => { const ancla = menuFila!.el; cerrar(); setQuienVe({ id: doc.id, ancla }) }}>
              <ListItemIcon><GroupAddOutlinedIcon fontSize="small" /></ListItemIcon>
              <ListItemText primary="Compartir con algunos" secondary="Solo las personas que marque lo ven y lo editan" />
            </MenuItem>,
          )
        }
      }
      if (esAdmin || puedeEliminar(doc)) items.push(<Divider key="div-admin" />)
      if (esAdmin) {
        items.push(
          <MenuItem key="oculto" onClick={(e) => { cerrar(); void alternarOculto(doc, e) }}>
            <ListItemIcon>
              {doc.oculto ? <VisibilityIcon fontSize="small" color="warning" /> : <VisibilityOffIcon fontSize="small" />}
            </ListItemIcon>
            <ListItemText
              primary={doc.oculto ? 'Mostrar de nuevo' : 'Ocultar'}
              secondary={doc.oculto ? 'Visible para todos los roles' : 'Solo lo verá el administrador'}
            />
          </MenuItem>,
        )
      }
      if (puedeEliminar(doc)) {
        items.push(
          <MenuItem key="eliminar" onClick={(e) => { cerrar(); void eliminar(doc, e) }} sx={{ color: 'error.main' }}>
            <ListItemIcon><DeleteOutlineIcon fontSize="small" color="error" /></ListItemIcon>
            <ListItemText primary="Eliminar" />
          </MenuItem>,
        )
      }
    }
    return (
      <Menu
        anchorEl={menuFila?.el ?? null}
        open={menuFila !== null}
        onClose={cerrar}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        PaperProps={{ sx: { maxWidth: 'calc(100vw - 24px)', minWidth: 260 } }}
      >
        {items}
      </Menu>
    )
  }

  // Con algo que mostrar: cargando, error y vacío los pinta `avisoLista` en lugar de la tabla.
  const cuerpoTabla = () => {
    const filaDe = (doc: ResumenDocumento) => (
      <TableRow
        key={doc.id}
        hover
        selected={doc.id === ultimoDoc}
        sx={{ cursor: 'pointer', opacity: doc.oculto ? 0.55 : 1, ...filaVelo, ...(tramoSinNumero(doc) ? { bgcolor: FONDO_SIN_NUMERO } : {}) }}
        // Entre paneles (2026-12-11): la fila declara su destino (Alt + clic y paneles enlazados); se arrastra por el
        // tipo o el número, no entera, porque lleva campos en los que se escribe.
        data-ruta={`/documentos/${doc.id}`}
        data-arrastre="no"
        onClick={() => tocar(doc.id)}
      >
        {ver('n') && (
          <TableCell align="center" sx={{ color: 'text.secondary', fontSize: 13, fontVariantNumeric: 'tabular-nums' }}>{posicion.get(doc.id)}</TableCell>
        )}
        {ver('sel') && (
          <TableCell align="center" onClick={parar} sx={{ px: 0.5 }}>
            <Checkbox
              size="small"
              sx={{ p: 0.25 }}
              checked={seleccion.has(doc.id)}
              onChange={() => alternar(doc.id)}
              inputProps={{ 'aria-label': `Seleccionar ${doc.numero_completo}` }}
            />
          </TableCell>
        )}
        {ver('seguimiento') && (
          <TableCell align="center" onClick={parar} sx={{ px: 0.25 }}>
            {/* Seguimiento y gestión: observar, encargar y registrar en el STD
                sin abrir el documento. Disponible para todos los roles —la API
                ya decide quién puede qué—, y es lo que le faltaba al diputado
                para observar de corrido desde la bandeja. Con observaciones
                pendientes se enciende y lleva el número. */}
            <Tooltip
              title={
                doc.comentarios_pendientes > 0
                  ? `Seguimiento · ${doc.comentarios_pendientes} pendiente(s): observaciones, encargo y ruta del trámite`
                  : 'Seguimiento: observaciones, encargo y ruta del trámite'
              }
            >
              <IconButton
                size="small"
                onClick={() => setDlgGestion(doc)}
                aria-label={`Seguimiento de ${doc.numero_completo}`}
              >
                <Badge
                  badgeContent={doc.comentarios_pendientes}
                  color="warning"
                  sx={{ '& .MuiBadge-badge': { height: 16, minWidth: 16, fontSize: 11, px: 0.4 } }}
                >
                  <FactCheckIcon
                    fontSize="small"
                    color={doc.comentarios_pendientes > 0 ? 'warning' : 'primary'}
                    sx={doc.comentarios_pendientes > 0 ? undefined : { opacity: 0.7 }}
                  />
                </Badge>
              </IconButton>
            </Tooltip>
          </TableCell>
        )}
        {esEquipo && ver('autor') && (
          <TableCell align="center" sx={{ px: 0.25 }}>
            {doc.procesado_por ? (
              <Tooltip title={`Procesado por ${doc.procesado_por}`} disableInteractive>
                <Box component="span" sx={{ display: 'inline-grid', placeItems: 'center', width: 26, height: 26, borderRadius: '50%', bgcolor: 'action.hover', color: 'text.secondary', fontSize: 11, fontWeight: 600, letterSpacing: 0.2 }}>
                  {iniciales(doc.procesado_por)}
                </Box>
              </Tooltip>
            ) : null}
          </TableCell>
        )}
        {ver('tipo') && (
          <TableCell data-ruta={`/documentos/${doc.id}`} sx={{ overflow: 'hidden' }}>
            {/* El tipo, entero: «Moción de orden del día» se cortaba (2026-10-29). */}
            <Box sx={{ whiteSpace: 'normal', lineHeight: 1.3 }}>{doc.tipo_nombre}</Box>
            {/* En la mini bandeja no hay columna de número: el identificador va bajo el tipo. */}
            {area && idBorrador(doc, { mt: 0.4 })}
          </TableCell>
        )}
        {ver('numero') && (
          <TableCell data-ruta={`/documentos/${doc.id}`} sx={{ overflow: 'hidden' }}>
            {/* El origen (Archivo/Plataforma) ya no ocupa un chip: va en el
                tooltip (pedido 2026-08-24: vista limpia, sin etiquetas). */}
            <Tooltip
              title={`${doc.numero_completo} · ${ETIQUETA_ORIGEN[doc.origen] ?? 'Plataforma'}`}
              placement="top-start"
            >
              {/* «S/N» y su «#125»: en una línea si caben, si no, uno bajo el otro (nunca cortados). */}
              <Box sx={doc.numero == null ? { display: 'flex', flexWrap: 'wrap', alignItems: 'center', columnGap: 0.5, rowGap: 0.25 } : sxLineas('numero')}>
                {doc.numero != null ? String(doc.numero).padStart(4, '0') : 'S/N'}
                {idBorrador(doc)}
              </Box>
            </Tooltip>
            {doc.oculto && (
              <Chip
                size="small"
                label="Oculto"
                color="warning"
                variant="outlined"
                sx={{ mt: 0.5, height: 18, fontSize: 11 }}
              />
            )}
            {pastillaVisibilidad(doc, { mt: 0.5 }, true)}
          </TableCell>
        )}
        {ver('asunto') && (
          <TableCell sx={{ overflow: 'hidden' }}>
            <Tooltip
              title={doc.asunto || ''}
              placement="top-start"
              disableHoverListener={!doc.asunto}
            >
              <Box sx={sxLineas('asunto')}>{doc.asunto || '(sin asunto)'}</Box>
            </Tooltip>
            {/* ¿Hecho dos veces? (2026-10-22): un aviso discreto; un clic abre el otro. */}
            {(doc.parecidos?.length ?? 0) > 0 && (
              <Tooltip title={`Parece el mismo documento que: ${doc.parecidos!.map((p) => `${p.numero_completo}${p.fecha ? ` (${String(p.fecha).slice(8, 10)}/${String(p.fecha).slice(5, 7)})` : ''}`).join('; ')}. Revise que no esté repetido.`}>
                <Box component="span" role="button" tabIndex={0} onClick={(e) => { e.stopPropagation(); abrir(doc.parecidos![0].id) }}
                  sx={{ display: 'inline-flex', alignItems: 'center', minHeight: 24, fontSize: 12, color: PALETA.aviso, cursor: 'pointer', '&:hover': { textDecoration: 'underline' } }}>
                  ¿Repetido?
                </Box>
              </Tooltip>
            )}
            {/* El plazo que apremia, en la misma fila (2026-10-26, Edison: «sutil, en las filas existentes»): «Venció hace
                N días hábiles · Reiterar» o «Vence en N días hábiles», bajo el asunto, donde se lee. */}
            <AvisoPlazo plazo={doc.plazo} atendido={doc.atendido} alReiterar={esEquipo ? () => reiterarDoc(doc) : undefined} />
            {/* La marca de Telegram ABRE la línea, en un hueco de ancho fijo (2026-12-08, Edison: «alinear
                verticalmente»): iba detrás de las etiquetas y cada fila la ponía en otro sitio —según midiera «CD» o
                «MINEDU»—, así que los aviones bailaban de fila en fila. Delante y con su ancho reservado, caen todos
                en la misma vertical, se lean o no etiquetas en esa fila. */}
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, flexWrap: 'wrap' }}>
              {doc.copias_telegram !== undefined && (
                <Box sx={{ width: 14, flex: '0 0 auto', display: 'flex', justifyContent: 'center' }}>
                  {/* ¿Su aviso sigue en el grupo de Telegram? (2026-12-07): punto, aro o rayita, y el detalle al pasar. */}
                  <MarcaCopiaTelegram copias={doc.copias_telegram} fecha={fechaDeCopia} />
                </Box>
              )}
              <MarcasEtiquetas ids={doc.etiquetas} autos={enBandeja(doc.etiquetas_auto)} sx={{ mt: 0 }} />
            </Box>
          </TableCell>
        )}
        {ver('destinatario') && celdaDestinatario(doc)}
        {ver('institucion') && celdaInstitucion(doc)}
        {ver('estado') && (
          <TableCell onClick={parar}>
            <EstadoDocumento
              estado={doc.estado}
              tamano="sm"
              onClick={doc.transiciones.length ? (e) => setMenuEstado({ el: e.currentTarget, doc }) : undefined}
            />
          </TableCell>
        )}
        {ver('folios') && (
          <TableCell align="center" onClick={parar}>
            <TextField
              key={`folios-${doc.id}-${doc.folios ?? ''}`}
              variant="standard"
              type="number"
              size="small"
              defaultValue={doc.folios ?? ''}
              onBlur={(e) => guardarFolios(doc, e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur() }}
              inputProps={{ min: 0, 'aria-label': 'Folios', style: { width: 40, textAlign: 'center' } }}
            />
          </TableCell>
        )}
        {ver('firmado') && <TableCell align="center">{celdaFirmado(doc)}</TableCell>}
        {ver('recepcion') && <TableCell align="center" onClick={parar}>{celdaRecepcion(doc)}</TableCell>}
        {ver('tramite') && (
          <TableCell align="center" onClick={parar}>
            <ChipTramite t={doc.tramite} onClick={() => abrirTramite(doc)} />
          </TableCell>
        )}
        {ver('std') && (
          <TableCell align="center" onClick={parar}>
            {doc.tramite.std ? (
              <Tooltip title={`Registrado en el STD${doc.tramite.std_numero ? ` — expediente ${doc.tramite.std_numero}` : ''}${doc.tramite.std_fecha ? ` (${doc.tramite.std_fecha})` : ''}`}>
                <CheckCircleIcon fontSize="small" color="success" />
              </Tooltip>
            ) : (
              <Tooltip title={doc.tramite.puede_std ? 'Pendiente de registrar en el STD. Clic para registrarlo.' : (doc.tramite.motivo_std || 'Todavía no corresponde registrarlo en el STD.')}>
                <span>
                  <IconButton
                    size="small"
                    disabled={!doc.tramite.puede_std}
                    onClick={() => abrirStd(doc)}
                    aria-label="Registrar en el STD"
                  >
                    <RadioButtonUncheckedIcon sx={{ fontSize: 18, opacity: 0.4 }} />
                  </IconButton>
                </span>
              </Tooltip>
            )}
          </TableCell>
        )}
        {ver('responsable') && (
          <TableCell sx={{ overflow: 'hidden', fontSize: 13 }} onClick={parar}>
            <Tooltip
              title={
                doc.comentarios_pendientes
                  ? `${doc.comentarios_pendientes} observación(es)/indicación(es) pendiente(s). `
                    + 'Clic para verlas y atenderlas.'
                  : 'Clic para encargar el documento o registrar una observación.'
              }
            >
              <Box
                onClick={() => setDlgGestion(doc)}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 0.5,
                  minWidth: 0,
                  cursor: 'pointer',
                }}
              >
                <Box sx={{ ...sxLineas('responsable'), color: doc.responsable ? 'text.primary' : 'text.disabled' }}>
                  {doc.responsable || '—'}
                </Box>
                {/* 2026-10-06: sin el chip con el conteo: lo repetía el seguimiento. */}
              </Box>
            </Tooltip>
          </TableCell>
        )}
        {ver('anexos') && <TableCell align="center">{celdaAnexos(doc)}</TableCell>}
        {ver('fecha') && (
          <TableCell sx={{ overflow: 'hidden' }}>
            <Tooltip title={`Última modificación: ${new Date(doc.actualizado_en).toLocaleString('es-PE')}`}>
              <Box sx={sxLineas('fecha')}>
                {fechaVisible(doc)}
              </Box>
            </Tooltip>
          </TableCell>
        )}
        {ver('visible') && (
          <TableCell onClick={parar} sx={{ whiteSpace: 'nowrap' }}>{interruptorVisibilidad(doc)}</TableCell>
        )}
        {ver('word') && (
          <TableCell align="center" onClick={parar}>{botonWord(doc)}</TableCell>
        )}
        {ver('acciones') && (
          <TableCell align="right" sx={{ whiteSpace: 'nowrap', px: 0.5 }}>
            {/* En «Mi área», el ojo de «Ocultar» se confundía con el interruptor de al lado: queda en el ⋮. */}
            {esAdmin && !area && (
              <Tooltip
                title={
                  doc.oculto
                    ? 'Mostrar de nuevo (visible para todos los roles)'
                    : 'Ocultar (solo lo verá el administrador, al final de la lista)'
                }
              >
                <IconButton
                  size="small"
                  onClick={(e) => alternarOculto(doc, e)}
                  aria-label={doc.oculto ? `Mostrar ${doc.numero_completo}` : `Ocultar ${doc.numero_completo}`}
                >
                  {doc.oculto ? (
                    <VisibilityIcon fontSize="small" color="warning" />
                  ) : (
                    <VisibilityOffIcon fontSize="small" sx={{ opacity: 0.45 }} />
                  )}
                </IconButton>
              </Tooltip>
            )}
            {puedeEliminar(doc) && (
              <Tooltip title="Eliminar">
                <IconButton
                  size="small"
                  color="error"
                  onClick={(e) => eliminar(doc, e)}
                  aria-label={`Eliminar ${doc.numero_completo}`}
                >
                  <DeleteOutlineIcon fontSize="small" />
                </IconButton>
              </Tooltip>
            )}
          </TableCell>
        )}
      </TableRow>
    )
    let tramo = ''
    return separados.map((x, i) => {
      if (x.tipo === 'seccion') {
        tramo = x.clave
        return lineaSeccion(x.clave, x.n, i)
      }
      if (x.tipo === 'clase') return lineaClase(x.clave, x.n, i, false, tramo === 'sin-numero')
      return x.tipo === 'dia' ? lineaDia(x.clave, i, false, tramo === 'sin-numero') : filaDe(x.fila)
    })
  }

  // --- Piezas de la barra de filtros ------------------------------------
  // Se arman una vez y se colocan distinto según el ancho: en el escritorio,
  // en una fila como siempre; en el celular, buscador a todo el ancho, «Nuevo
  // documento» a la mano y el resto plegado bajo «Filtros».
  const botonNuevo = (
    <Box
      ref={refNuevo}
      sx={{ display: 'inline-flex', flex: celular ? 1 : undefined, minWidth: 0, '& > span': { width: celular ? '100%' : undefined } }}
    >
      <BotonPaso
        paso={PASO_NUEVO}
        variant="contained"
        endIcon={<ArrowDropDownIcon />}
        fullWidth={celular}
        onClick={(e) => setAnclaNuevo(e.currentTarget)}
        sx={{ whiteSpace: 'nowrap' }}
      >
        {/* En el celular cabe en una línea junto a «Seguimiento» y «Filtros»; el título del módulo ya dice «Documentos». */}
        {celular ? 'Nuevo' : 'Nuevo documento'}
      </BotonPaso>
    </Box>
  )
  // Pegar el seguimiento de uno o varios documentos sin abrirlos (2026-11-12).
  const botonSeguimiento = (
    <Button variant="outlined" onClick={() => setRepartir({})} sx={{ flexShrink: 0, whiteSpace: 'nowrap' }}>
      {celular ? 'Seguimiento' : 'Pegar seguimiento'}
    </Button>
  )
  // El seguimiento del chat sin documento hallado: una línea y el texto a la mano.
  const avisoSeguimiento = pegarSeg && estado !== 'cargando' ? (
    <Alert
      severity="info"
      onClose={() => setPegarSeg(null)}
      sx={{ mb: 1.5, '& .MuiAlert-message': { minWidth: 0 } }}
      action={
        <Button color="inherit" size="small" onClick={() => void copiarTexto(pegarSeg.texto).then(() => setAvisoOk('Texto copiado.')).catch(() => setErrorAccion('No se pudo copiar.'))}>
          Copiar
        </Button>
      }
    >
      <Typography variant="body2" noWrap>Abra el documento{pegarSeg.numero ? ` ${pegarSeg.numero}` : ''} y pegue el seguimiento.</Typography>
    </Alert>
  ) : null
  const campoBuscar = (
    <TextField
      size="small"
      fullWidth={celular}
      placeholder={celular ? 'Buscar (Enter: en el contenido)' : 'Buscar… (Enter: también en el contenido)'}
      value={filtro}
      onChange={(e) => setFiltro(e.target.value)}
      onKeyDown={(e) => {
        if (e.key === 'Enter') setModoBusqueda(true)
      }}
      sx={{ ...(celular ? {} : { flexGrow: 1, flexBasis: 280, minWidth: 240 }), ...SX_BUSCADOR }}
      inputProps={{ enterKeyHint: 'search', 'aria-label': 'Buscar documentos' }}
      InputProps={{
        startAdornment: (
          <InputAdornment position="start">
            <SearchIcon fontSize="small" />
          </InputAdornment>
        ),
      }}
    />
  )
  const selectTipo = (
    <TextField
      select
      size="small"
      label="Tipo"
      value={filtroTipo}
      onChange={(e) => setFiltroTipo(e.target.value)}
      fullWidth={celular}
      sx={celular ? undefined : { width: 170 }}
    >
      <MenuItem value="TODOS">Todos los tipos</MenuItem>
      {tipos.map((t) => (
        <MenuItem key={t.codigo} value={t.codigo}>
          {t.nombre}
        </MenuItem>
      ))}
    </TextField>
  )
  const selectEstado = (
    <TextField
      select
      size="small"
      label="Estado"
      value={filtroEstado}
      onChange={(e) => elegirEstado(e.target.value)}
      fullWidth={celular}
      sx={celular ? undefined : { width: 160 }}
    >
      <MenuItem value="TODOS">Todos</MenuItem>
      {Object.entries(ETIQUETA_ESTADO).map(([valor, texto]) => (
        <MenuItem key={valor} value={valor}>
          {texto}
        </MenuItem>
      ))}
    </TextField>
  )
  const botonMasFiltros = (
    <Button
      size="small"
      variant="outlined"
      color="inherit"
      sx={panelAvanzado ? { borderColor: 'text.primary', bgcolor: 'action.selected' } : undefined}
      endIcon={<ArrowDropDownIcon />}
      onClick={alternarPanelAvanzado}
      aria-expanded={panelAvanzado}
    >
      Más filtros
    </Button>
  )
  // El orden, en un botón que dice cuál rige y hacia dónde (2026-11-12, docs del rediseño §Gestalt y Hick): antes un
  // selector y un icono suelto que se partían en dos líneas.
  const botonOrden = (
    <>
      <Button
        size="small"
        variant="outlined"
        color="inherit"
        startIcon={<SwapVertIcon sx={{ transform: ordenDir === 'desc' ? 'scaleY(-1)' : 'none' }} />}
        endIcon={<ArrowDropDownIcon />}
        onClick={(e) => setMenuOrden(e.currentTarget)}
        aria-label={`Ordenar: ${NOMBRE_ORDEN[ordenVivo]}, ${ordenDir === 'asc' ? 'ascendente' : 'descendente'}`}
        sx={{ flexShrink: 0, whiteSpace: 'nowrap', justifyContent: 'flex-start' }}
      >
        {NOMBRE_ORDEN[ordenVivo]}
      </Button>
      <Menu anchorEl={menuOrden} open={menuOrden !== null} onClose={() => setMenuOrden(null)}>
        {(Object.keys(NOMBRE_ORDEN) as (keyof typeof NOMBRE_ORDEN)[])
          // «Lo más parecido a lo buscado» solo se ofrece mientras hay algo escrito.
          .filter((k) => k !== 'relevancia' || hayTexto)
          .map((k) => (
            <MenuItem key={k} selected={ordenVivo === k} onClick={() => { cambiarOrden(k); setMenuOrden(null) }}>{NOMBRE_ORDEN[k]}</MenuItem>
          ))}
        <Divider />
        {(['desc', 'asc'] as const).map((d) => (
          <MenuItem key={d} selected={ordenDir === d} onClick={() => { if (ordenDir !== d) alternarDir(); setMenuOrden(null) }}>
            {d === 'desc' ? 'Descendente (lo último primero)' : 'Ascendente (lo primero primero)'}
          </MenuItem>
        ))}
      </Menu>
    </>
  )
  // El mismo «Actualizar» discreto de los demás módulos (BotonActualizar, 2026-10-18).
  const botonRefrescar = <BotonActualizar alActualizar={cargar} etiqueta="Actualizar documentos" />
  const botonReconocer = esAdmin && (
    <Tooltip title="Detectar firmados y constancias ya guardados; completar folios.">
      <Button size="small" startIcon={<TravelExploreIcon />} onClick={reconocer}>
        Reconocer archivos
      </Button>
    </Tooltip>
  )
  // Filtros activos: el botón «Filtros» plegado avisa con un punto.
  const nFiltros = (filtroTipo !== 'TODOS' ? 1 : 0) + (filtroEstado !== 'TODOS' ? 1 : 0) + (filtroEtiquetas.length ? 1 : 0)
  // Tipo, etiquetas y la búsqueda avanzada bajo UN botón (2026-11-12): tres decisiones menos a la vista; el número dice
  // cuántos filtros rigen aunque el panel esté cerrado.
  const botonFiltros = (
    <Button
      size="small"
      variant="outlined"
      color="inherit"
      startIcon={<TuneIcon />}
      endIcon={nFiltros ? <Box component="span" sx={{ fontSize: 12, fontWeight: 600, minWidth: 18, px: 0.5, borderRadius: 999, bgcolor: 'action.selected', textAlign: 'center' }}>{nFiltros}</Box> : undefined}
      onClick={() => setFiltrosAbiertos((v) => !v)}
      aria-expanded={filtrosAbiertos}
      aria-label={nFiltros ? `Filtros (${nFiltros} puestos)` : 'Filtros'}
      sx={{ flexShrink: 0, ...(filtrosAbiertos ? { borderColor: 'text.primary', bgcolor: 'action.selected' } : {}) }}
    >
      Filtros
    </Button>
  )

  // Selección para descargar. En la lista de tarjetas va DEBAJO y pegada al
  // borde inferior (sobre la barra del celular): quien marca bajando por la
  // lista la tiene siempre a la mano. En la tabla, flota abajo al centro.
  const barraSeleccion = seleccion.size > 0 && (
    <Paper
      variant="outlined"
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        flexWrap: 'wrap',
        px: 1.5,
        py: 1,
        mb: 1,
        bgcolor: 'background.paper',
        // En la tabla FLOTA abajo, al centro, apenas se marca algo (2026-12-11, Edison: «arriba salen las opciones,
        // pero subir hasta ahí toma tiempo; que aparezcan aquí, solo cuando seleccione»): no hay que volver al inicio
        // de la lista y la tabla no salta al aparecer.
        ...(!tarjetas && {
          position: 'fixed',
          bottom: 16,
          left: '50%',
          transform: 'translateX(-50%)',
          width: 'max-content',
          maxWidth: 'calc(100vw - 32px)',
          zIndex: 1100,
          mb: 0,
          boxShadow: 6,
          borderRadius: 3,
        }),
        ...(tarjetas && {
          position: 'sticky',
          bottom: { xs: 'calc(66px + env(safe-area-inset-bottom))', sm: 8 },
          zIndex: 2,
          mt: 1,
          boxShadow: 3,
        }),
      }}
    >
      <Typography variant="body2" sx={{ fontWeight: 600 }}>
        {seleccion.size} documento(s) seleccionado(s)
      </Typography>
      <Button
        size="small"
        variant="contained"
        startIcon={<DownloadIcon />}
        disabled={bajando !== null}
        onClick={() => void descargarSeleccionados()}
      >
        {bajando ? `Descargando ${bajando.hecho}/${bajando.total}…` : `Descargar ${textoPiezas(piezas)}`}
      </Button>
      <Button size="small" onClick={(e) => setMenuDescarga(e.currentTarget)} disabled={bajando !== null} endIcon={<ExpandMoreIcon />}>
        Qué bajar
      </Button>
      <Menu anchorEl={menuDescarga} open={menuDescarga !== null} onClose={() => setMenuDescarga(null)}>
        {([['pdf', 'Documento generado (sin firmar)'], ['firmado', 'Firmado'], ['cargos', 'Cargos de recepción'], ['expediente', 'Expediente (firmado + cargos en un PDF)']] as [Pieza, string][]).map(([k, t]) => (
          <MenuItem key={k} dense onClick={() => setPiezas((p) => { const n = new Set(p); if (n.has(k)) n.delete(k); else n.add(k); return n.size ? n : new Set<Pieza>(['pdf']) })}>
            <Checkbox size="small" checked={piezas.has(k)} sx={{ p: 0, mr: 1 }} />{t}
          </MenuItem>
        ))}
      </Menu>
      {/* La Mesa de revisión (2026-12-15): los marcados lado a lado, con su cotejo, su firmado, lo que cambió, el recibido y el evento. */}
      <Tooltip title={seleccion.size > 30 ? 'Marque hasta 30 documentos' : 'Revisar los marcados lado a lado, con su cotejo'}>
        <span>
          <Button size="small" startIcon={<CompareOutlinedIcon />} disabled={seleccion.size < 1 || seleccion.size > 30}
            onClick={() => navegar(`/documentos/revisar?ids=${[...seleccion].join(',')}`)}>
            Revisar
          </Button>
        </span>
      </Tooltip>
      {/* Compartir lo seleccionado (2026-11-17): WhatsApp, Telegram o correo, eligiendo qué va de cada uno. */}
      <Button size="small" startIcon={<IosShareOutlinedIcon />} onClick={() => setCompartiendo(true)}>
        Compartir
      </Button>
      {puedeElegirCarpeta() && (
        <Tooltip title="Carpeta donde se guardarán las descargas de este equipo (se recuerda para la próxima vez)">
          <Button size="small" startIcon={<FolderOpenIcon />} onClick={() => void elegirCarpetaDescargas()}>
            {carpeta ? `Carpeta: ${carpeta}` : 'Elegir carpeta…'}
          </Button>
        </Tooltip>
      )}
      <Box sx={{ flexGrow: 1 }} />
      <Button size="small" onClick={() => setSeleccion(new Set())} disabled={bajando !== null}>
        Quitar selección
      </Button>
    </Paper>
  )

  const paginacion = (
    <TablePagination
      component="div"
      count={visibles.length}
      page={pagina}
      onPageChange={(_, p) => setPagina(p)}
      rowsPerPage={porPagina}
      onRowsPerPageChange={(e) => {
        const n = Number(e.target.value)
        setPorPagina(n)
        setPagina(0)
        guardarSS('filas', String(n))
        localStorage.setItem('qillqa_filas', String(n))
      }}
      rowsPerPageOptions={[10, 20, 50, 100]}
      labelRowsPerPage={celular ? 'Filas:' : 'Por página:'}
      labelDisplayedRows={({ from, to, count }) => `${from}–${to} de ${count}`}
      sx={
        celular
          ? {
              '& .MuiTablePagination-toolbar': { flexWrap: 'wrap', justifyContent: 'flex-end', px: 1, minHeight: 48 },
              '& .MuiTablePagination-spacer': { display: 'none' },
              '& .MuiTablePagination-input': { mr: 1.5 },
              '& .MuiTablePagination-actions': { ml: 1 },
            }
          : undefined
      }
    />
  )

  // La lista va en tabla (con su ficha) salvo en tarjetas y en las otras vistas.
  const enTabla = !tarjetas && !(vista !== 'lista' && estado === 'ok')
  const sinTabla = estado !== 'ok' || documentos.length === 0

  return (
    <Marco modulo="documentos">
      <Container maxWidth="xl" sx={{ mt: { xs: 1.5, sm: 2.5 }, mb: 2, px: { xs: 1.5, sm: 2, md: 3 } }}>
        {/* Avisos que no deben desbordar en 360 px: la acción del aviso sin
            conexión baja bajo el texto y la ruta de pasos se desplaza dentro
            de su recuadro en lugar de empujar la página. */}
        <Box sx={{ '& .MuiAlert-root': { flexWrap: { xs: 'wrap', sm: 'nowrap' } } }}>
          <BarraSinConexion alAvisar={setAvisoOk} />
        </Box>
        <DialogoDuplicar
          documentoId={duplicarDe?.id ?? null}
          rotulo={duplicarDe?.numero_completo}
          alCerrar={() => setDuplicarDe(null)}
          alHecho={(ids) => {
            setDuplicarDe(null)
            if (ids.length === 1) abrir(ids[0])
            else {
              cargar()
              setAvisoOk(`Se crearon ${ids.length} borradores: complete cada uno con su destinatario.`)
            }
          }}
        />
        <DialogoRevision
          abierto={revisionDe !== null}
          alCerrar={() => setRevisionDe(null)}
          avisoDe={revisionDe?.id}
          alEnviar={async (quien, nota, aviso) => {
            if (!revisionDe) return false
            try {
              await api(`/api/documentos/${revisionDe.id}/estado`, { method: 'PUT', body: JSON.stringify({ estado: 'EN_REVISION', comentario: nota, responsable_id: quien, ...aviso }) })
              cargar()
              return true
            } catch (err) {
              setErrorAccion(err instanceof Error ? err.message : 'No se pudo enviar a revisión.')
              return false
            }
          }}
        />
        <DialogoCargo
          documentoId={String(cargoBandeja?.doc.id ?? '')}
          archivo={cargoBandeja?.archivo ?? null}
          destinatarios={cargoBandeja?.doc.destinatarios ?? []}
          destinatario={cargoBandeja?.destinatario ?? ''}
          subiendo={subiendoCargo}
          alSubir={(d) => void subirCargo(d)}
          alCancelar={() => setCargoBandeja(null)}
        />
        {/* LA FRANJA (mosaico, 2026-12-13): el nombre del módulo en grande, las cifras que la bandeja ya cuenta (cada una
            lleva a su etapa) y, a la derecha, lo que se HACE: «Nuevo documento», la única acción rellena de la pantalla. */}
        {area ? (
          <FranjaTitulo titulo="Mi área de trabajo" sx={{ mb: { xs: 1.25, md: 1.5 } }}
            contexto={(
              <Box title="Lo privado solo lo ve usted; al numerarlo o enviarlo a revisión, lo ven todos.">
                <LineaContexto partes={[
                  { n: documentos.length, texto: 'documentos sin número', uno: 'documento sin número', siempre: true },
                  { n: documentos.filter((d) => d.privado).length, texto: 'solo los ve usted', uno: 'solo lo ve usted' },
                ]} />
              </Box>
            )}>
            {botonNuevo}
            {/* La otra mitad del área (2026-10-30): la matriz de seguimiento, al pie. */}
            <Button size="small" color="inherit" endIcon={<ExpandMoreIcon />} sx={{ flexShrink: 0, textTransform: 'none', whiteSpace: 'nowrap' }}
              onClick={() => document.getElementById('seguimiento-envios')?.scrollIntoView({ behavior: 'smooth', block: 'start' })}>
              Seguimiento de envíos
            </Button>
          </FranjaTitulo>
        ) : (
          <FranjaTitulo titulo="Gestión documental" sx={{ mb: { xs: 1.25, md: 1.5 } }}
            vacio={estado === 'cargando' ? 'Cargando los documentos…' : estado === 'error' ? 'No se pudieron cargar los documentos.' : 'Aún no hay documentos.'}
            contexto={[
              { n: cuentas.total, texto: 'documentos', uno: 'documento' },
              { n: cuentas.observados, texto: 'observados', uno: 'observado', alerta: true, alPulsar: () => elegirEstado('OBSERVADO') },
              { n: cuentas.porFirmar, texto: 'por firmar', alPulsar: () => elegirEstado('APROBADO') },
              { n: cuentas.porEnviar, texto: 'por enviar', alPulsar: () => elegirEstado('FIRMADO') },
            ]}>
            {botonNuevo}
            {botonSeguimiento}
          </FranjaTitulo>
        )}
        {/* La bandeja por ETAPAS: cuánto hay en cada una y qué es mío; un
            toque filtra (Edison 2026-10-01: «hacer intuitiva la bandeja»). */}
        {!area && (
          <EtapasBandeja
            documentos={documentos}
            estado={filtroEstado}
            soloMios={soloMios}
            alElegir={(v) => elegirEstado(v === 'TODOS' || filtroEstado === v ? 'TODOS' : v)}
            alMios={() => ponerMios(!soloMios)}
            alEnfocar={enfocar}
            alPartir={servicio('pantalla.sePuedePartir')?.() ? (e) => {
              const destino = `/documentos?mios=1${e === 'todo' ? '' : `&estado=${ESTADO_ENFOQUE[e]}`}`
              // Ya en un panel, Tareas se abre al lado y esta bandeja se queda con lo que toca.
              if (servicio('pantalla.partir')?.('/tareas', destino) === 'lado') enfocar(e)
            } : undefined}
          />
        )}
        <Box sx={{ minWidth: 0, '& .MuiCollapse-wrapperInner > .MuiBox-root': { overflowX: 'auto' } }}>
        </Box>
        {avisoSeguimiento}
        <DialogoRepartirSeguimiento abierto={repartir !== null} textoInicial={repartir?.texto}
          documentos={documentos.filter((d) => d.numero !== null).map((d) => ({ id: d.id, numero_completo: d.numero_completo, asunto: d.asunto }))}
          alCerrar={() => setRepartir(null)} alAplicado={() => cargar()} />
        <DialogoPapelera abierto={papelera} alCerrar={() => setPapelera(false)} alRestaurado={(id) => { setPapelera(false); cargar(); abrir(id) }} />
        <ElegirEntrada
          ancla={anclaNuevo}
          alWord={() => navegar('/documentos/word?nuevo=1')}
          alCerrar={() => setAnclaNuevo(null)}
          tipo="documento-administrativo"
          alManual={() => { setDesdePrompt(''); if (refNuevo.current) setMenuNuevo(refNuevo.current) }}
          alPrompt={() => { setDesdePrompt('skill'); if (refNuevo.current) setMenuNuevo(refNuevo.current) }}
        />
        <Menu
          anchorEl={menuNuevo}
          open={menuNuevo !== null}
          onClose={() => { setMenuNuevo(null); setDesdePrompt('') }}
        >
          {tipos.filter((t) => !t.externo).map((t) => (
            <MenuItem key={t.codigo} onClick={() => nuevoDocumento(t.codigo)}>
              {t.nombre}
            </MenuItem>
          ))}
          <Divider />
          {/* Un Word con uno o varios oficios → N borradores con sus campos y cuerpo leídos (2026-10-18,
              fase 0 de «Formato Word»); se completan y numeran en el editor, uno por uno. */}
          <MenuItem
            onClick={() => {
              setMenuNuevo(null)
              setDialogoWord(true)
            }}
          >
            Desde un Word (uno o varios documentos)…
          </MenuItem>
          {/* Documentos hechos en Word (p. ej. con el sistema caído) que ya
              llevan número impreso: entran con su PDF, sin editor, y siguen
              el trámite desde ahí (Edison 2026-09-11). */}
          <MenuItem
            onClick={() => {
              setMenuNuevo(null)
              setDialogoIncorporar(true)
            }}
          >
            Incorporar documento elaborado fuera del sistema…
          </MenuItem>
        </Menu>
        <CargarWordDocumentos
          abierto={dialogoWord}
          tipos={tipos}
          alCerrar={() => setDialogoWord(false)}
          alAvisar={(tipo, texto) => (tipo === 'error' ? setErrorAccion(texto) : setAvisoOk(texto))}
          alCreados={(creados) => {
            cargar()
            if (creados.length === 1) abrir(creados[0].id)
          }}
        />
        <DialogoIncorporar
          abierto={dialogoIncorporar}
          tipos={tipos.filter((t) => !SOLO_DESDE_SU_MODULO.includes(t.codigo))}
          alCerrar={() => setDialogoIncorporar(false)}
          alIncorporado={(id) => {
            setDialogoIncorporar(false)
            abrir(id)
          }}
          alAvisar={(tipo, texto) => (tipo === 'error' ? setErrorAccion(texto) : setAvisoOk(texto))}
        />
        <AvisoSync />
        {!tarjetas && barraSeleccion}
        {/* LA LISTA EN SU FICHA (mosaico, 2026-12-13): la barra para encontrar, el conteo y la tabla densa de siempre, en
            una sola superficie de radio grande. `clip` y no `hidden`: las cabeceras y la franja de desplazamiento siguen a
            la página con `sticky`. En las otras vistas la ficha es solo la barra; en tarjetas (celular y tableta) no hay
            ficha de lista: cada documento es la suya. */}
        <Box sx={enTabla ? { ...FICHA, overflow: 'clip', ...entrada(2) } : undefined}>
          <Box sx={tarjetas ? { mb: 1 } : enTabla ? { px: { md: 2, lg: 2.5 }, pt: 1.75, pb: 1.25, borderBottom: '1px solid', borderColor: 'divider' } : { ...FICHA, px: { md: 2, lg: 2.5 }, pt: 1.75, pb: 1.25, mb: 1.5 }}>
            {/* La barra para ENCONTRAR, ligera y pegada a la lista (2026-12-13; lo que se HACE subió a la franja). En el
                celular: el buscador con «Filtros» y «Actualizar» en una línea, y lo demás plegado. */}
            {celular ? (
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                <Box sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
                  {campoBuscar}
                  {!area && botonFiltros}
                  {botonRefrescar}
                </Box>
                <Collapse in={filtrosAbiertos}>
                  <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 1, pt: 0.5 }}>
                    {selectTipo}
                    <Box sx={{ display: 'flex', alignItems: 'center' }}>
                      <FiltroEtiquetas elegidas={filtroEtiquetas} automaticas={automaticasBandeja} alCambiar={ponerFiltroEtiquetas} />
                    </Box>
                    <Box sx={{ gridColumn: '1 / -1', display: 'flex', alignItems: 'center', '& > .MuiButton-root': { flex: 1 } }}>
                      {botonOrden}
                    </Box>
                    <Box sx={{ gridColumn: '1 / -1', display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1 }}>
                      {botonMasFiltros}
                      {botonReconocer}
                    </Box>
                  </Box>
                </Collapse>
              </Box>
            ) : (
              <Box>
              <Box role="group" aria-label="Buscar, filtrar y ordenar" sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center', minWidth: 0 }}>
            {campoBuscar}
            {/* «Mi área», la mini bandeja (Edison 2026-10-29): nuevo, buscar y refrescar; nada más. */}
            {area ? botonRefrescar : <>
            {botonFiltros}
            {botonOrden}
            {botonRefrescar}
            </>}
            {/* Lo de menos uso, junto en un menú: la barra cabe en una línea. La papelera, para el equipo; lo demás,
                del administrador. */}
            {esEquipo && !area && (
              <>
                <Tooltip title={esAdmin ? 'Papelera y herramientas del administrador' : 'Papelera'}>
                  <IconButton size="small" onClick={(e) => setMenuAdmin(e.currentTarget)} aria-label="Más opciones de la bandeja">
                    <MoreVertIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
                <Menu anchorEl={menuAdmin} open={menuAdmin !== null} onClose={() => setMenuAdmin(null)}>
                  <MenuItem onClick={() => { setMenuAdmin(null); setPapelera(true) }}>
                    <ListItemIcon><RestoreFromTrashOutlinedIcon fontSize="small" /></ListItemIcon>
                    <ListItemText primary="Papelera" secondary="Lo eliminado de los últimos 30 días" />
                  </MenuItem>
                  {esAdmin && (
                  <MenuItem onClick={() => { setMenuAdmin(null); void reconocer() }}>
                    <ListItemIcon><TravelExploreIcon fontSize="small" /></ListItemIcon>
                    <ListItemText primary="Reconocer archivos" secondary="«…[R].pdf» y constancias ya existentes; autocompletar folios" />
                  </MenuItem>
                  )}
                  {esAdmin && !tarjetas && (
                    <MenuItem onClick={() => { setMenuAdmin(null); setDlgColumnas(true) }}>
                      <ListItemIcon><ViewColumnIcon fontSize="small" /></ListItemIcon>
                      <ListItemText primary="Columnas" secondary="Ancho y líneas de cada columna" />
                    </MenuItem>
                  )}
                </Menu>
              </>
            )}
            {hayCambiosColumnas && !tarjetas && !area && (
              <Tooltip title="Guardar el ancho y las líneas actuales como predeterminado para todos">
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<SaveIcon />}
                  onClick={guardarColumnas}
                >
                  Guardar columnas
                </Button>
              </Tooltip>
            )}
              </Box>
              {!area && (
                <Collapse in={filtrosAbiertos}>
                  <Box role="group" aria-label="Filtros" sx={{ display: 'flex', gap: 1.5, alignItems: 'center', flexWrap: 'wrap', pt: 1.5 }}>
                    {selectTipo}
                    <FiltroEtiquetas elegidas={filtroEtiquetas} automaticas={automaticasBandeja} alCambiar={ponerFiltroEtiquetas} />
                    {botonMasFiltros}
                  </Box>
                </Collapse>
              )}
              </Box>
            )}
            {panelAvanzado && (
              <Box
                sx={{
                  display: 'flex',
                  gap: { xs: 1.25, sm: 2 },
                  mt: 1.5,
                  flexWrap: 'wrap',
                  alignItems: 'center',
                  ...(celular && { p: 1.5, border: '1px solid', borderColor: 'divider', borderRadius: '16px', bgcolor: 'background.paper' }),
                }}
              >
                {celular && (
                  <Typography variant="subtitle2" sx={{ width: '100%' }}>
                    Búsqueda avanzada
                  </Typography>
                )}
                {/* Estado: los de las pestañas y los poco comunes (Archivado,
                    Observado posterior). */}
                <Box sx={{ width: { xs: '100%', sm: 190 } }}>{selectEstado}</Box>
                <TextField
                  size="small"
                  label="Año"
                  placeholder="2026"
                  value={anio}
                  onChange={(e) => setAnio(e.target.value)}
                  inputProps={{ inputMode: 'numeric' }}
                  sx={{ width: { xs: 'calc(35% - 6px)', sm: 110 } }}
                />
                <TextField
                  size="small"
                  label="Destinatario / institución"
                  value={destinatario}
                  onChange={(e) => setDestinatario(e.target.value)}
                  sx={{ width: { xs: 'calc(65% - 6px)', sm: 240 } }}
                />
                <TextField
                  select
                  size="small"
                  label="Firma"
                  value={firma}
                  onChange={(e) => setFirma(e.target.value)}
                  sx={{ width: { xs: 'calc(50% - 6px)', sm: 190 } }}
                >
                  <MenuItem value="">Todas</MenuItem>
                  <MenuItem value="firmado">Firmados</MenuItem>
                  <MenuItem value="pendiente">Pendientes de firma</MenuItem>
                </TextField>
                <TextField
                  select
                  size="small"
                  label="Vínculo"
                  value={vinculo}
                  onChange={(e) => setVinculo(e.target.value)}
                  sx={{ width: { xs: 'calc(50% - 6px)', sm: 170 } }}
                >
                  <MenuItem value="">Todos</MenuItem>
                  <MenuItem value="respondido">Respondidos</MenuItem>
                  <MenuItem value="relacionado">Relacionados</MenuItem>
                </TextField>
                <Button
                  size="small"
                  variant="outlined"
                  color="inherit"
                  startIcon={<SearchIcon />}
                  onClick={() => setModoBusqueda(true)}
                  disabled={buscando}
                  fullWidth={celular}
                >
                  Buscar en todo
                </Button>
                {/* 2026-10-06: quitada la nota bajo «Buscar en todo» (lo dice el campo de búsqueda). */}
                {celular && (
                  <Button size="small" onClick={alternarPanelAvanzado} sx={{ ml: 'auto' }}>
                    Cerrar
                  </Button>
                )}
              </Box>
            )}
            {modoBusqueda && (
              <Box sx={{ mt: 1.25, display: 'flex', gap: 2, alignItems: 'center', flexWrap: 'wrap' }}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>
                  {buscando
                    ? 'Buscando…'
                    : `Búsqueda avanzada: ${busqueda?.length ?? 0} resultado(s)`}
                </Typography>
                {!buscando && notaDeBusqueda(busqueda ?? [], filtro) && (
                  <Typography variant="body2" color={avisaLaBusqueda(busqueda ?? []) ? 'warning.main' : 'text.secondary'}>
                    {notaDeBusqueda(busqueda ?? [], filtro)}
                  </Typography>
                )}
                <Button size="small" onClick={limpiarBusqueda}>
                  Limpiar
                </Button>
              </Box>
            )}
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mt: 1, minHeight: 24 }}>
              {/* En las tarjetas no hay cabecera: la casilla de «toda la
                  página» se pone junto al conteo. */}
              {tarjetas && !area && estado === 'ok' && paginados.length > 0 && (
                <Box sx={{ ml: '3px' }}>{cabeceraSeleccion()}</Box>
              )}
              <Box sx={{ flex: 1, minWidth: 0, display: 'flex', alignItems: 'center', gap: 0.75, flexWrap: 'wrap' }}>
                <Typography variant="body2" color="text.secondary">
                  {estado === 'ok' && `${visibles.length} de ${documentos.length} documento(s)`}
                </Typography>
                {!area && <GuiaFlujo />}
                {/* Los filtros de cabecera a la vista en todas las vistas (en Por etapa o Seguimiento no hay cabeceras):
                    uno por columna, con su ✕. */}
                {/* «A mi cargo» puesto: un filtro a la vista, que se quita de un toque (antes, la ✕ de su pastilla). */}
                {!area && soloMios && (
                  <Chip size="small" variant="outlined" label="A mi cargo" onDelete={() => ponerMios(false)} sx={{ height: 22, fontSize: 12 }} />
                )}
                {Object.entries(filtrosCol).map(([clave, elegidos]) => (
                  <Chip
                    key={clave}
                    size="small"
                    variant="outlined"
                    label={`${clave === 'autor' ? 'Procesado por' : COLMAP[clave]?.label ?? clave}: ${elegidos.length > 2 ? `${elegidos.slice(0, 2).join(', ')} +${elegidos.length - 2}` : elegidos.join(', ')}`}
                    onDelete={() => ponerFiltroCol(clave, [])}
                    sx={{ height: 22, fontSize: 12, maxWidth: 320 }}
                  />
                ))}
              </Box>
              {/* La forma de ver, UN botón con su nombre (2026-11-12): antes cinco iconos sin rótulo bajo 1200 px, que había que
                  reconocer o probar; el menú dice qué muestra cada una. */}
              {!area && (() => {
                const actual = VISTAS_BANDEJA.find(([v]) => v === vista) ?? VISTAS_BANDEJA[0]
                const IconoActual = actual[2]
                return (
                  <>
                    <Button size="small" color="inherit" startIcon={<IconoActual />} endIcon={<ArrowDropDownIcon />}
                      onClick={(e) => setMenuVista(e.currentTarget)} aria-label={`Vista: ${actual[1]}`}
                      sx={{ flexShrink: 0, color: 'text.secondary', whiteSpace: 'nowrap' }}>
                      {actual[1]}
                    </Button>
                    <Menu anchorEl={menuVista} open={menuVista !== null} onClose={() => setMenuVista(null)}
                      anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}>
                      {VISTAS_BANDEJA.map(([v, t, Icono, ayuda]) => (
                        <MenuItem key={v} selected={vista === v} onClick={() => { cambiarVista(v); setMenuVista(null) }} sx={{ alignItems: 'flex-start', maxWidth: 360, whiteSpace: 'normal' }}>
                          <ListItemIcon sx={{ mt: 0.25 }}><Icono fontSize="small" /></ListItemIcon>
                          <ListItemText primary={t} secondary={ayuda} />
                        </MenuItem>
                      ))}
                    </Menu>
                  </>
                )
              })()}
            </Box>
          </Box>
            {vista !== 'lista' && estado === 'ok' ? (
              <VistasBandeja vista={vista} documentos={visibles} alAbrir={tocar} alAbrirCompleto={abrir} sigla={sinSiglas} />
            ) : tarjetas ? (
              <>
                {avisoLista() ?? (
                  <Box
                    component="section"
                    aria-label="Documentos"
                    sx={{ display: 'grid', gridTemplateColumns: { xs: 'minmax(0, 1fr)', sm: 'repeat(2, minmax(0, 1fr))' }, gap: 1 }}
                  >
                    {separados.map((x, i) =>
                      x.tipo === 'seccion' ? lineaSeccion(x.clave, x.n, i, true)
                        : x.tipo === 'clase' ? lineaClase(x.clave, x.n, i, true)
                          : x.tipo === 'dia' ? lineaDia(x.clave, i, true) : tarjeta(x.fila))}
                  </Box>
                )}
                {barraSeleccion}
                {visibles.length > 0 && (
                  <Paper variant="outlined" sx={{ mt: 1, borderRadius: '16px' }}>
                    {paginacion}
                  </Paper>
                )}
                {menuDeFila()}
              </>
            ) : (
              <>
                {/* Barra horizontal arriba y flechas a los lados (2026-11-09, Edison: sin ratón ni tres dedos, bajar hasta el pie
                    para correr la tabla demora el trabajo): TablaDesplazable de Tiqsi. La página se desplaza en vertical. */}
                {/* Cargando, con error o sin ningún documento, el aviso ocupa el lugar de la tabla. Si son los filtros los que
                    no dejan nada, las cabeceras siguen (con sus filtros de columna a la mano) y el aviso va debajo. */}
                {sinTabla ? avisoLista() : (
                <TablaDesplazable soloHorizontal etiqueta="Documentos de la bandeja">
                <Table sx={{ tableLayout: 'fixed', minWidth: anchoTotal }}>
                  <colgroup>
                    {columnasVisibles.map((col) => (
                      <col key={col.key} style={{ width: `${anchos[col.key] ?? col.anchoDef}px` }} />
                    ))}
                  </colgroup>
                  <TableHead>
                    <TableRow>
                      {columnasVisibles.map((col) => (
                        <TableCell
                          key={col.key}
                          align={col.align}
                          sx={{
                            position: 'relative',
                            // La cabecera puede partirse en 2 líneas («N.º de
                            // documento», «Institución destino»): aprovecha el
                            // ancho sin ensanchar la columna.
                            whiteSpace: 'normal',
                            lineHeight: 1.25,
                            overflow: 'hidden',
                            userSelect: 'none',
                            pr: esAdmin && !col.fija ? 1.5 : undefined,
                            px: col.fija ? 0.25 : undefined,
                          }}
                        >
                          {col.key === 'sel' ? (
                            cabeceraSeleccion()
                          ) : col.key === 'seguimiento' ? (
                            <Tooltip title="Seguimiento: observaciones, encargo y ruta del trámite">
                              <FactCheckIcon sx={{ fontSize: 18, verticalAlign: 'middle', opacity: 0.6 }} aria-label="Seguimiento" />
                            </Tooltip>
                          ) : col.key === 'autor' ? (
                            <Box component="span" sx={{ display: 'inline-flex', alignItems: 'center' }}>
                              <FiltroColumna titulo="Procesado por" valores={valoresColumna.autor ?? []} elegidos={filtrosCol.autor ?? []} alCambiar={(v) => ponerFiltroCol('autor', v)} />
                            </Box>
                          ) : (
                            <>
                              {col.label}
                              {FILTRABLES.has(col.key) && (
                                <FiltroColumna titulo={col.label} valores={valoresColumna[col.key] ?? []} elegidos={filtrosCol[col.key] ?? []} alCambiar={(v) => ponerFiltroCol(col.key, v)} />
                              )}
                            </>
                          )}
                          {esAdmin && !col.fija && (
                            <Tooltip title="Arrastra para ajustar el ancho">
                              <Box
                                onMouseDown={iniciarRedim(col.key)}
                                onClick={(e) => e.stopPropagation()}
                                sx={{
                                  position: 'absolute',
                                  top: 0,
                                  right: 0,
                                  height: '100%',
                                  width: '10px',
                                  cursor: 'col-resize',
                                  '&:hover': { bgcolor: 'primary.main', opacity: 0.35 },
                                }}
                              />
                            </Tooltip>
                          )}
                        </TableCell>
                      ))}
                    </TableRow>
                  </TableHead>
                  <TableBody>{cuerpoTabla()}</TableBody>
                </Table>
                </TablaDesplazable>
                )}
                {!sinTabla && visibles.length === 0 && avisoLista()}
                {!sinTabla && paginacion}
              </>
            )}
        </Box>
        <Menu
          anchorEl={menuEstado?.el ?? null}
          open={menuEstado !== null}
          onClose={() => setMenuEstado(null)}
        >
          {(menuEstado?.doc.transiciones ?? []).map((destino) => (
            <MenuItem key={destino} onClick={() => pedirCambioEstado(menuEstado!.doc, destino)}>
              <ListItemText primary={`Pasar a «${ETIQUETA_ESTADO[destino] ?? destino}»`} secondary={destino === 'EN_REVISION' && menuEstado?.doc.faltan?.length ? `Falta: ${enumerar(menuEstado.doc.faltan)}` : undefined} />
            </MenuItem>
          ))}
        </Menu>
        <Menu
          anchorEl={menuRecepcion?.el ?? null}
          open={menuRecepcion !== null}
          onClose={() => setMenuRecepcion(null)}
        >
          {(menuRecepcion?.doc.destinatarios ?? []).map((dest) => {
            const doc = menuRecepcion!.doc
            const constancia = doc.recepciones.find((r) => r.etiqueta === dest)
            return (
              <MenuItem
                key={dest}
                onClick={() => {
                  setMenuRecepcion(null)
                  if (constancia) descargarDoc(doc, constancia.id, `constancia - ${dest}`)
                  else subirDoc(doc, 'recepcion', dest)
                }}
              >
                {constancia ? (
                  <CheckCircleIcon fontSize="small" color="success" sx={{ mr: 1 }} />
                ) : (
                  <UploadFileIcon fontSize="small" sx={{ mr: 1, opacity: 0.5 }} />
                )}
                {dest}
              </MenuItem>
            )
          })}
          {(menuRecepcion?.doc.recepciones ?? [])
            .filter((r) => !menuRecepcion!.doc.destinatarios.includes(r.etiqueta))
            .map((r) => (
              <MenuItem
                key={`extra-${r.id}`}
                onClick={() => {
                  setMenuRecepcion(null)
                  descargarDoc(menuRecepcion!.doc, r.id, r.etiqueta || 'constancia')
                }}
              >
                <CheckCircleIcon fontSize="small" color="success" sx={{ mr: 1 }} />
                {r.etiqueta || 'Constancia (sin destinatario)'}
              </MenuItem>
            ))}
        </Menu>
        {/* La mitad de abajo de «Mi área»: documentos y contactos lado a lado, para relacionarlos (2026-10-30). */}
        {area && <EspacioSeguimiento alAbrir={(id) => abrir(id)} alCambiar={() => cargar(true)} />}
      </Container>
      {/* «Quién lo ve» de un borrador: todos, solo su autor o algunos (2026-12-11). */}
      {docQuienVe && (
        <QuienLoVe doc={docQuienVe} ancla={quienVe?.ancla ?? null} alCerrar={() => setQuienVe(null)}
          alFallar={(m) => setErrorAccion(m)}
          alCambiar={(r) => {
            setDocumentos((ds) => ds.map((d) => (d.id === docQuienVe.id ? { ...d, privado: r.privado, oculto: r.oculto, privado_con: r.privado_con } : d)))
            avisarCambioDocumentos()
          }} />
      )}
      <Snackbar
        open={errorAccion !== ''}
        autoHideDuration={5000}
        onClose={() => setErrorAccion('')}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
        sx={{ bottom: { xs: 'calc(74px + env(safe-area-inset-bottom))', sm: 24 } }}
      >
        <Alert severity="error" onClose={() => setErrorAccion('')}>
          {errorAccion}
        </Alert>
      </Snackbar>
      <Snackbar
        open={avisoOk !== ''}
        autoHideDuration={6000}
        onClose={() => setAvisoOk('')}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
        sx={{ bottom: { xs: 'calc(74px + env(safe-area-inset-bottom))', sm: 24 } }}
      >
        <Alert severity="success" onClose={() => setAvisoOk('')}>
          {avisoOk}
        </Alert>
      </Snackbar>

      {/* Cambio de estado con comentario. Observar EXIGE la observación: sin
          ella, el responsable no sabe qué corregir (regla de la entidad, y el
          servidor la hace cumplir con 409). Al devolver a borrador el
          comentario es la indicación del trabajo, y se puede encargar. */}
      <Dialog open={dlgEstado !== null} onClose={() => setDlgEstado(null)} maxWidth="sm" fullWidth fullScreen={celular}>
        <DialogTitle>
          {dlgEstado?.destino === 'BORRADOR'
            ? 'Devolver a borrador'
            : 'Observar el documento'}
        </DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {dlgEstado?.destino === 'BORRADOR'
              ? 'Indique el trabajo y, si corresponde, a quién.'
              : 'Indique qué corregir.'}
          </Typography>
          <TextField
            autoFocus
            fullWidth
            multiline
            minRows={3}
            label={
              dlgEstado?.destino === 'BORRADOR'
                ? 'Indicación del trabajo'
                : 'Observación (obligatoria)'
            }
            value={comentario}
            onChange={(e) => setComentario(e.target.value)}
            sx={{ mb: 2 }}
          />
          <TextField
            select
            fullWidth
            size="small"
            label="Encargar a (opcional)"
            value={encargadoA}
            onChange={(e) => setEncargadoA(e.target.value === '' ? '' : Number(e.target.value))}
          >
            <MenuItem value="">— dejar como está —</MenuItem>
            {equipo.map((m) => (
              <MenuItem key={m.id} value={m.id}>
                {m.nombre_completo} ({m.rol})
              </MenuItem>
            ))}
          </TextField>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDlgEstado(null)}>Cancelar</Button>
          <Button
            variant="contained"
            disabled={
              dlgEstado?.destino !== 'BORRADOR' && comentario.trim().length < 5
            }
            onClick={() =>
              dlgEstado &&
              cambiarEstado(
                dlgEstado.doc,
                dlgEstado.destino,
                comentario,
                encargadoA === '' ? null : encargadoA,
              )
            }
          >
            {dlgEstado?.destino === 'BORRADOR' ? 'Devolver' : 'Observar'}
          </Button>
        </DialogActions>
      </Dialog>

      {/* Registro en el STD del Congreso: último paso de la ruta del oficio. */}
      {/* Panel de seguimiento en diálogo: el MISMO componente del editor, para
          que la bandeja no tenga una copia que se desincronice. */}
      <Dialog
        open={dlgGestion !== null}
        onClose={() => {
          setDlgGestion(null)
          cargar()
        }}
        maxWidth="sm"
        fullWidth
        fullScreen={celular}
      >
        <DialogTitle sx={{ pb: 0.5 }}>
          {dlgGestion?.numero_completo}
          <Typography variant="body2" color="text.secondary">
            {dlgGestion?.asunto}
          </Typography>
        </DialogTitle>
        <DialogContent sx={{ pt: 1 }}>
          {dlgGestion && (
            <PanelSeguimiento
              key={dlgGestion.id}
              documentoId={dlgGestion.id}
              tramite={dlgGestion.tramite}
              responsable={dlgGestion.responsable}
            />
          )}
        </DialogContent>
      </Dialog>

      <Dialog open={dlgStd !== null} onClose={() => setDlgStd(null)} maxWidth="xs" fullWidth fullScreen={celular}>
        <DialogTitle>Registrar en el STD del Congreso</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {dlgStd?.numero_completo}. Anote el número de expediente que devolvió
            Mesa de Partes / Oficialía Mayor al registrar el cargo.
          </Typography>
          <TextField
            autoFocus
            fullWidth
            size="small"
            label="N.º de expediente STD"
            value={stdNumero}
            onChange={(e) => setStdNumero(e.target.value)}
            sx={{ mb: 2 }}
          />
          <TextField
            fullWidth
            size="small"
            type="date"
            label="Fecha de registro"
            InputLabelProps={{ shrink: true }}
            value={stdFecha}
            onChange={(e) => setStdFecha(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDlgStd(null)}>Cancelar</Button>
          <Button variant="contained" onClick={guardarStd}>
            Guardar
          </Button>
        </DialogActions>
      </Dialog>

      {/* Folios desde la tarjeta: la misma guardarFolios de la celda. */}
      <Dialog open={dlgFolios !== null} onClose={() => setDlgFolios(null)} maxWidth="xs" fullWidth>
        <DialogTitle>Folios</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {dlgFolios?.numero_completo}
          </Typography>
          <TextField
            autoFocus
            fullWidth
            size="small"
            type="number"
            label="Número de folios"
            value={foliosTexto}
            onChange={(e) => setFoliosTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && dlgFolios) {
                void guardarFolios(dlgFolios, foliosTexto)
                setDlgFolios(null)
              }
            }}
            inputProps={{ min: 0, inputMode: 'numeric' }}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDlgFolios(null)}>Cancelar</Button>
          <Button
            variant="contained"
            onClick={() => {
              if (dlgFolios) void guardarFolios(dlgFolios, foliosTexto)
              setDlgFolios(null)
            }}
          >
            Guardar
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={dlgColumnas} onClose={() => setDlgColumnas(false)} maxWidth="sm" fullWidth fullScreen={celular}>
        <DialogTitle>Configuración de columnas</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }} title="«Guardar como predeterminado» fija la vista para todos los usuarios.">
            Ajuste el ancho y las líneas de cada columna, o arrastre el borde de su encabezado.
          </Typography>
          {columnasVisibles.filter((c) => !c.fija).map((col) => (
            <Box key={col.key} sx={{ display: 'flex', alignItems: 'center', gap: 2, mb: 1.5, flexWrap: 'wrap' }}>
              <Typography sx={{ width: { xs: '100%', sm: 150 }, flexShrink: 0 }}>
                {col.label || '(acciones)'}
              </Typography>
              <TextField
                type="number"
                size="small"
                label="Ancho (px)"
                value={anchos[col.key] ?? col.anchoDef}
                onChange={(e) => setAncho(col.key, Number(e.target.value))}
                sx={{ width: 120 }}
                inputProps={{ min: 48, max: 900 }}
              />
              {col.texto ? (
                <TextField
                  select
                  size="small"
                  label="Líneas"
                  value={lineas[col.key] ?? col.lineasDef}
                  onChange={(e) => setLinea(col.key, Number(e.target.value))}
                  sx={{ width: 100 }}
                >
                  <MenuItem value={1}>1</MenuItem>
                  <MenuItem value={2}>2</MenuItem>
                  <MenuItem value={3}>3</MenuItem>
                </TextField>
              ) : (
                <Box sx={{ width: 100 }} />
              )}
            </Box>
          ))}
        </DialogContent>
        <DialogActions>
          <Button onClick={restablecerColumnas} color="inherit">
            Restablecer
          </Button>
          <Box sx={{ flexGrow: 1 }} />
          <Button variant="contained" startIcon={<SaveIcon />} onClick={guardarColumnas}>
            Guardar como predeterminado
          </Button>
        </DialogActions>
      </Dialog>
      <DialogoMesaDePartes documentoId={mesaDoc} alCerrar={() => setMesaDoc(null)} />
      <DialogoEnviar documentoId={enviarDoc} alCerrar={() => setEnviarDoc(null)} alCambiar={() => cargar(true)} />
      <DialogoCompartir
        abierto={compartiendo}
        alCerrar={() => setCompartiendo(false)}
        documentos={[...seleccion].map((id) => documentos.find((d) => d.id === id)).filter((d): d is ResumenDocumento => Boolean(d))
          .map((d) => ({ id: d.id, rotulo: d.numero_completo, asunto: d.asunto, destinatario: d.destinatario, estado: d.estado }))}
      />
      <DialogoReiterar
        documentoId={reiterando}
        alCerrar={() => setReiterando(null)}
        alCreado={(id) => {
          setReiterando(null)
          void avisar('Reiteración creada: revísela y numérela como cualquier oficio.')
          abrir(id)
        }}
      />
      {rapido !== null && (
        <VisorRapido
          documentos={visibles}
          id={rapido}
          alCambiar={(id) => {
            guardarSS('ultimo', String(id))
            setRapido(id)
          }}
          alCerrar={() => setRapido(null)}
          alAbrir={(id) => {
            setRapido(null)
            abrir(id, true)
          }}
        />
      )}
    </Marco>
  )
}
