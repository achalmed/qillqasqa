/**
 * Los módulos web de Qillqasqa (fase 10.2b Q6b-3 del contrato de Tiqsi, 2026-10-21): Gestión documental, Proyectos de
 * ley, la Semana de representación y las Hojas (2026-11-19), con sus pantallas, sus rutas y cómo entran al menú del anfitrión. Qillqa arma con
 * esto sus entradas en el menú (navegacion.ts) y sus rutas (App.tsx); la página de Qillqasqa SOLA (src/qillqasqa_sola.tsx),
 * su cáscara mínima. Los ids, las rutas y la API no cambian: solo de dónde salen.
 */
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined'
import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined'
import NoteAddOutlinedIcon from '@mui/icons-material/NoteAddOutlined'
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined'
import ManageSearchOutlinedIcon from '@mui/icons-material/ManageSearchOutlined'
import QueryStatsOutlinedIcon from '@mui/icons-material/QueryStatsOutlined'
import CloudSyncOutlinedIcon from '@mui/icons-material/CloudSyncOutlined'
import AccountTreeOutlinedIcon from '@mui/icons-material/AccountTreeOutlined'
import FormatListBulletedIcon from '@mui/icons-material/FormatListBulleted'
import ChecklistOutlinedIcon from '@mui/icons-material/ChecklistOutlined'
import AddCircleOutlineIcon from '@mui/icons-material/AddCircleOutline'
import CampaignOutlinedIcon from '@mui/icons-material/CampaignOutlined'
import DateRangeOutlinedIcon from '@mui/icons-material/DateRangeOutlined'
import MapOutlinedIcon from '@mui/icons-material/MapOutlined'
import WorkOutlineIcon from '@mui/icons-material/WorkOutline'
import EditNoteOutlinedIcon from '@mui/icons-material/EditNoteOutlined'
import { definirModuloWeb } from '@qillqa/tiqsi'

export const DOCUMENTOS = definirModuloWeb({
  id: 'documentos',
  nombre: 'Gestión documental',
  corto: 'Documentos',
  ruta: '/documentos',
  icono: DescriptionOutlinedIcon,
  descripcion: 'Oficios, memorandos, informes: redactar, numerar, firmar, enviar y archivar.',
  opciones: [
    { etiqueta: 'Bandeja', ruta: '/documentos', icono: InboxOutlinedIcon, ayuda: 'Todos los documentos de la entidad' },
    { etiqueta: 'Mi área de trabajo', ruta: '/documentos/mi-area', icono: WorkOutlineIcon, ayuda: 'Sus borradores y quién los ve' },
    { etiqueta: 'Nuevo documento', ruta: '/documentos?nuevo=1', icono: NoteAddOutlinedIcon, accion: true, ayuda: 'Redactar un documento nuevo con número oficial' },
    { etiqueta: 'Incorporar', ruta: '/documentos?incorporar=1', icono: UploadFileOutlinedIcon, accion: true, ayuda: 'Registrar un documento hecho fuera del sistema (con su PDF)' },
    { etiqueta: 'Búsqueda avanzada', ruta: '/documentos?avanzada=1', icono: ManageSearchOutlinedIcon, ayuda: 'Buscar también en el contenido, por año, destinatario o firma' },
    { etiqueta: 'Estadísticas', ruta: '/estadisticas', icono: QueryStatsOutlinedIcon, ayuda: 'Producción documental, tiempos y estados' },
    { etiqueta: 'Sincronizar', ruta: '/sincronizar', icono: CloudSyncOutlinedIcon, ayuda: 'Copiar los documentos a este dispositivo' },
  ],
  cargar: () => import('../../paginas/Bandeja'),
  // La puerta de firma (2026-12-11): la laptop que firma entra con un código temporal, sin sesión ni marco.
  publicas: [{ ruta: '/firma/*', cargar: () => import('../../paginas/PuertaFirma') }],
  pantallas: [
    // Formato Word (2026-10-19): varios documentos en un espacio de trabajo, cada uno con su registro.
    { ruta: '/documentos/word', cargar: () => import('../../paginas/FormatoWord') },
    // Mi área de trabajo (2026-10-29): los borradores propios y quién los ve.
    { ruta: '/documentos/mi-area', cargar: () => import('../../paginas/MiArea') },
    { ruta: '/documentos/revisar', cargar: () => import('../../paginas/MesaRevision') },
    { ruta: '/documentos/:id', cargar: () => import('../../paginas/AbrirDocumento') },
    { ruta: '/estadisticas', cargar: () => import('../../paginas/Estadisticas') },
    { ruta: '/sincronizar', cargar: () => import('../../paginas/Sincronizar') },
  ],
})

export const PROYECTOS = definirModuloWeb({
  id: 'proyectos',
  nombre: 'Proyectos de ley',
  corto: 'Proyectos',
  ruta: '/proyectos',
  icono: AccountTreeOutlinedIcon,
  descripcion: 'Proyectos de ley por fases: equipo, tareas, redacción en colaboración, fuentes y firma.',
  opciones: [
    { etiqueta: 'Todos los proyectos', ruta: '/proyectos', icono: FormatListBulletedIcon },
    { etiqueta: 'Mis tareas', ruta: '/proyectos?ver=mias', icono: ChecklistOutlinedIcon, ayuda: 'Las tareas y partes que tiene a su cargo' },
    { etiqueta: 'Nuevo proyecto', ruta: '/proyectos?nuevo=1', icono: AddCircleOutlineIcon, accion: true, ayuda: 'Crear un proyecto de ley con sus fases y partes' },
  ],
  cargar: () => import('../../paginas/Proyectos'),
  pantallas: [
    { ruta: '/proyectos/:id', cargar: () => import('../../paginas/Proyecto') },
    // Formato Word del proyecto (2026-10-19): todas sus partes como un documento largo.
    { ruta: '/proyectos/:id/word', cargar: () => import('../../paginas/ProyectoWord') },
  ],
})

export const REPRESENTACION = definirModuloWeb({
  id: 'representacion',
  nombre: 'Semana de representación',
  corto: 'Semanas',
  ruta: '/informes',
  icono: CampaignOutlinedIcon,
  descripcion: 'Registrar cada semana (actividades, pedidos, fotos) y generar su informe desde esos datos.',
  opciones: [
    { etiqueta: 'Semanas', ruta: '/informes', icono: DateRangeOutlinedIcon, ayuda: 'Cada semana y su informe' },
    { etiqueta: 'Nueva semana', ruta: '/informes?nuevo=1', icono: AddCircleOutlineIcon, accion: true, ayuda: 'Registrar una semana: actividades, pedidos, fotos y su informe' },
    { etiqueta: 'Territorio y pedidos', ruta: '/informes?ver=territorio', icono: MapOutlinedIcon, ayuda: 'Provincias recorridas y pedidos registrados, de todas las semanas' },
  ],
  cargar: () => import('../../paginas/InformesSR'),
  pantallas: [{ ruta: '/informes/:id', cargar: () => import('../../paginas/SemanaSR') }],
})

// Las hojas (2026-11-19; Edison: «modo Word, sin formularios… no tiene nada de trámite documentario ni firma»): escribir
// libre y sacar el PDF con el papel de la entidad. Un módulo aparte de Gestión documental.
export const HOJAS = definirModuloWeb({
  id: 'hojas',
  nombre: 'Hojas',
  corto: 'Hojas',
  ruta: '/hojas',
  icono: EditNoteOutlinedIcon,
  descripcion: 'Notas, apuntes y oralizaciones en modo Word, con el papel de la entidad; sin formularios ni trámite.',
  opciones: [
    { etiqueta: 'Mis hojas', ruta: '/hojas', icono: EditNoteOutlinedIcon, ayuda: 'Sus hojas y las que el equipo compartió' },
    { etiqueta: 'Nueva hoja', ruta: '/hojas?nueva=1', icono: AddCircleOutlineIcon, accion: true, ayuda: 'Una hoja en blanco con el papel de la entidad' },
  ],
  cargar: () => import('../../paginas/Hojas'),
  pantallas: [{ ruta: '/hojas/:id', cargar: () => import('../../paginas/Hojas') }],
})

/** Los cuatro, en el orden en que los monta el anfitrión. */
export const QILLQASQA = [DOCUMENTOS, PROYECTOS, REPRESENTACION, HOJAS]
