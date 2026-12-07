/**
 * FORMATO WORD — el espacio de trabajo (2026-10-19; fase 2 de docs/plataforma/formato-word.md).
 *
 * La segunda modalidad de Gestión documental, pedida por Edison: redactar «como en Word», varios
 * oficios en un mismo espacio, sin formulario por documento. No es otro editor: cada sección es un
 * documento real del sistema (`SeccionWord`, con el editor TipTap del formulario y su guardado), así
 * que registro, numeración, revisión, firma y seguimiento siguen siendo los de siempre, uno por uno.
 * Qué documentos tiene abierto cada cuenta lo recuerda `/api/ajustes/espacio-word` (celular y
 * escritorio ven lo mismo). Arriba, pegada, la barra de formato e insertar de la sección activa y el
 * estilo de párrafo; a la izquierda (o en una hoja inferior en el celular), la estructura: secciones y
 * notas al pie. «Añadir»: un documento nuevo, varios desde un Word (fase 0), el resultado de un prompt
 * (fase 4) o un borrador que ya existe.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import type { Editor } from '@tiptap/react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined'
import Dialog from '@mui/material/Dialog'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Divider from '@mui/material/Divider'
import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Snackbar from '@mui/material/Snackbar'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import SaveIcon from '@mui/icons-material/Save'
import NoteAddOutlinedIcon from '@mui/icons-material/NoteAddOutlined'
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined'
import ContentPasteGoOutlinedIcon from '@mui/icons-material/ContentPasteGoOutlined'
import FolderOpenOutlinedIcon from '@mui/icons-material/FolderOpenOutlined'
import PrintOutlinedIcon from '@mui/icons-material/PrintOutlined'
import HistoryIcon from '@mui/icons-material/History'
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined'
import CloseIcon from '@mui/icons-material/Close'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import CargarWordDocumentos from '../componentes/CargarWordDocumentos'
import PegarDocumento from '../componentes/PegarDocumento'
import SeccionWord, { type ContenidoInicial, type ManejadorSeccion } from '../componentes/word/SeccionWord'
import EspacioWord from '../componentes/word/EspacioWord'
import ComentariosWord from '../componentes/word/ComentariosWord'
import CajonActividad from '../componentes/CajonActividad'
import type { NotaResumen, SeccionResumen } from '../componentes/word/PanelEstructura'
import type { ControlReferencias } from '../extensiones/AutocompletarReferencias'
import { companerosEnWord, conDocumento, editableEnWord, sinDocumento } from '../componentes/word/modelo'
import { esMio, type ConEncargo } from '../encargo'
import { claveDia } from '../diasBandeja'
import { alCambiarDocumentos } from '../canalDocumentos'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import { SEPARADOR, type ItemMenu } from '../componentes/word/menus'
import type { FormatoHoja } from '../componentes/word/BarraWord'
import { api } from '@qillqa/tiqsi'
import { apiPdf, descargarDirecto, haceCuanto } from '../componentes/qillqasqa/apoyo'
import Tooltip from '@mui/material/Tooltip'
import { FiltroEtiquetas } from '../componentes/Etiquetas'
import { autosDisponibles, pasaEtiquetas, type ElegidaFiltro, type EtiquetaAuto } from '../etiquetas'

interface Espacio { documentos: number[]; activo: number | null }
interface TipoDoc { codigo: string; nombre: string; externo?: boolean }
interface Borrador extends ConEncargo {
  etiquetas?: number[]
  etiquetas_auto?: EtiquetaAuto[]
  id: number; tipo_nombre: string; numero: number | null; origen: string; asunto: string; destinatario: string; estado: string; actualizado_en: string; fecha: string | null }

/** Los filtros de la lista del espacio (2026-10-27): de quién, qué tipo y en qué etapa. Se recuerdan. */
interface FiltroWord { quien: 'mios' | 'todos'; tipo: string; etapa: '' | 'BORRADOR' | 'revision' | 'APROBADO'; etiquetas: ElegidaFiltro[] }
const CLAVE_FILTRO = 'qillqa_word_filtro'
const ETAPAS: { valor: FiltroWord['etapa']; texto: string }[] = [
  { valor: '', texto: 'Toda etapa' }, { valor: 'BORRADOR', texto: 'Borradores' }, { valor: 'revision', texto: 'En revisión u observados' }, { valor: 'APROBADO', texto: 'Por firmar' },
]
const leerFiltro = (): FiltroWord => { try { return { quien: 'todos', tipo: '', etapa: '', etiquetas: [], ...JSON.parse(localStorage.getItem(CLAVE_FILTRO) ?? '{}') } } catch { return { quien: 'todos', tipo: '', etapa: '', etiquetas: [] } } }
/** «A cargo de X» o «Procesado por X»: lo que la hoja y la lista dicen de cada documento. */
const personaDe = (f: Borrador | undefined): string => (f?.responsable ? f.responsable : f?.procesado_por ? `Procesado por ${f.procesado_por}` : '')
function pasaFiltro(f: Borrador | undefined, filtro: FiltroWord): boolean {
  if (!f) return true  // aún sin datos: se muestra
  if (filtro.quien === 'mios' && !esMio(f)) return false
  if (filtro.tipo && f.tipo_nombre !== filtro.tipo) return false
  // Las etiquetas: todas las elegidas a la vez (Semana de representación y Urgente; 2026-10-29).
  if (!pasaEtiquetas(f.etiquetas, filtro.etiquetas ?? [], f.etiquetas_auto)) return false
  if (filtro.etapa === 'revision') return f.estado === 'EN_REVISION' || f.estado === 'OBSERVADO'
  return !filtro.etapa || f.estado === filtro.etapa
}

// Los que la persona quitó del espacio: abrir otro documento no los vuelve a traer solos (sí «Traer mis documentos»).
const CLAVE_QUITADOS = 'qillqa_word_quitados'
const leerQuitados = (): number[] => { try { return (JSON.parse(localStorage.getItem(CLAVE_QUITADOS) ?? '[]') as number[]).filter(Number.isInteger) } catch { return [] } }
const ponerQuitados = (f: (q: number[]) => number[]) => { try { localStorage.setItem(CLAVE_QUITADOS, JSON.stringify(f(leerQuitados()).slice(-300))) } catch { /* sin almacenamiento */ } }

export default function FormatoWord() {
  const [consulta, setConsulta] = useSearchParams()
  const [espacio, setEspacio] = useState<Espacio | null>(null)
  const espacioRef = useRef(espacio)
  espacioRef.current = espacio
  const [tipos, setTipos] = useState<TipoDoc[]>([])
  const [resumenes, setResumenes] = useState<Record<number, SeccionResumen>>({})
  const [notas, setNotas] = useState<Record<number, NotaResumen[]>>({})
  const [iniciales, setIniciales] = useState<Record<number, ContenidoInicial>>({})
  const [menuAnadir, setMenuAnadir] = useState<HTMLElement | null>(null)
  const [menuTipos, setMenuTipos] = useState<{ ancla: HTMLElement; para: 'nuevo' | 'pegar' } | null>(null)
  const [dialogoWord, setDialogoWord] = useState(false)
  const [pegarTipo, setPegarTipo] = useState<string | null>(null)
  const [abrirExistente, setAbrirExistente] = useState(false)
  const [aviso, setAviso] = useState<{ tipo: 'success' | 'info' | 'warning' | 'error'; texto: string } | null>(null)
  const [historialDe, setHistorialDe] = useState<number | null>(null)
  const [editores, setEditores] = useState<Record<number, Editor | null>>({})
  const controles = useRef<Record<number, ControlReferencias | undefined>>({})
  const manejadores = useRef<Record<number, ManejadorSeccion | null>>({})
  const refsSecciones = useRef<Record<number, (m: ManejadorSeccion | null) => void>>({})
  const refDe = (id: number) => (refsSecciones.current[id] ??= (m) => { manejadores.current[id] = m })
  const [anchoHoja, setAnchoHoja] = useState(794)

  // El espacio de esta cuenta y los tipos redactables.
  useEffect(() => {
    // Solo la primera vez: una lectura que llega tarde no pisa lo que ya se sumó (el documento abierto y los suyos).
    api<Espacio>('/api/ajustes/espacio-word').then((e) => setEspacio((x) => x ?? { documentos: e.documentos ?? [], activo: e.activo ?? null })).catch(() => setEspacio((x) => x ?? { documentos: [], activo: null }))
    api<TipoDoc[]>('/api/tipos').then((t) => setTipos(t.filter((x) => !x.externo))).catch(() => {})
  }, [])
  // `?doc=N` trae un documento al espacio (desde la bandeja); `?nuevo=1` abre «Añadir» de entrada.
  useEffect(() => {
    if (!espacio) return
    const doc = Number(consulta.get('doc') ?? '') || 0
    if (doc) {
      setEspacio((e) => (e ? conDocumento(e, doc) : e))
      void traerMios(doc, false)
      window.setTimeout(() => manejadores.current[doc]?.desplazar(), 700)
      setConsulta((c) => { const n = new URLSearchParams(c); n.delete('doc'); return n }, { replace: true })
    }
    // «Nuevo documento › Formato Word» (2026-10-22: el comentario lo prometía y no se hacía): la lista de tipos abierta,
    // junto al «Añadir» que está a la vista (el del espacio vacío o el de la lista de documentos).
    if (consulta.get('nuevo') === '1') {
      setConsulta((c) => { const n = new URLSearchParams(c); n.delete('nuevo'); return n }, { replace: true })
      window.setTimeout(() => {
        const boton = [...document.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Añadir' && b.offsetParent !== null)
        if (boton) setMenuTipos({ ancla: boton as HTMLElement, para: 'nuevo' })
      }, 300)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [espacio !== null, consulta])
  // Se recuerda en el servidor en cuanto cambia (sin bloquear la escritura). Lo pendiente sale igual al dejar la
  // página (antes se perdía si se salía en menos de 600 ms: el espacio no recordaba el documento recién añadido).
  const primeraVez = useRef(true)
  const espacioPendiente = useRef<string | null>(null)
  const enviarEspacio = useCallback((saliendo = false) => {
    const cuerpo = espacioPendiente.current
    if (cuerpo === null) return
    espacioPendiente.current = null
    void api('/api/ajustes/espacio-word', { method: 'PUT', body: cuerpo, keepalive: saliendo }).catch(() => {})
  }, [])
  useEffect(() => {
    if (!espacio) return
    if (primeraVez.current) { primeraVez.current = false; return }
    espacioPendiente.current = JSON.stringify(espacio)
    const t = window.setTimeout(() => enviarEspacio(), 600)
    return () => window.clearTimeout(t)
  }, [espacio, enviarEspacio])
  useEffect(() => {
    const alSalir = () => enviarEspacio(true)
    window.addEventListener('pagehide', alSalir)
    return () => { window.removeEventListener('pagehide', alSalir); alSalir() }
  }, [enviarEspacio])
  const activo = espacio?.activo ?? null
  const editorActivo = activo != null ? editores[activo] ?? null : null
  const alEditor = useCallback((id: number, e: Editor | null, control?: ControlReferencias) => { if (control) controles.current[id] = control; setEditores((x) => (x[id] === e ? x : { ...x, [id]: e })) }, [])
  const alActivar = useCallback((id: number) => setEspacio((e) => (e && e.activo !== id ? { ...e, activo: id } : e)), [])
  const alCambio = useCallback((r: SeccionResumen, n: NotaResumen[]) => {
    setResumenes((x) => ({ ...x, [r.id]: r }))
    setNotas((x) => ({ ...x, [r.id]: n }))
  }, [])
  const quitar = useCallback((id: number) => {
    ponerQuitados((q) => [...q.filter((x) => x !== id), id])
    void manejadores.current[id]?.guardar()
    setEspacio((e) => (e ? sinDocumento(e, id) : e))
    setResumenes((x) => { const n = { ...x }; delete n[id]; return n })
  }, [])
  const anadir = (id: number, inicial?: ContenidoInicial) => {
    ponerQuitados((q) => q.filter((x) => x !== id))
    if (inicial) setIniciales((x) => ({ ...x, [id]: inicial }))
    setEspacio((e) => (e ? conDocumento(e, id) : e))
    window.setTimeout(() => manejadores.current[id]?.desplazar(), 400)
  }
  // Los demás documentos a cargo de la persona que aún se editan (borradores y numerados sin firmar), debajo del que
  // se abrió (2026-10-27, Edison: «7 borradores más… verlos en un solo Word, navegar y editar desde un solo lugar»).
  // Al abrir desde la bandeja se saltan los que quitó; desde el menú vuelven todos.
  async function traerMios(actual: number | null, conQuitados: boolean) {
    try {
      const lista = await leerFichas()
      if (!lista) return
      const ids = companerosEnWord(lista, esMio, [...(espacioRef.current?.documentos ?? []), ...(actual ? [actual] : [])], conQuitados ? [] : leerQuitados())
      if (ids.length) setEspacio((e) => (e ? { documentos: [...e.documentos, ...ids.filter((x) => !e.documentos.includes(x))].slice(-60), activo: e.activo } : e))
      if (conQuitados) ponerQuitados(() => [])
      if (ids.length) setAviso({ tipo: 'info', texto: `Debajo, ${ids.length === 1 ? 'otro documento' : `otros ${ids.length} documentos`} a su cargo.` })
      else if (conQuitados) setAviso({ tipo: 'info', texto: 'No hay más documentos a su cargo por editar.' })
    } catch { /* sin lista: el espacio sigue con lo que tiene */ }
  }
  // Lo que la bandeja sabe de cada documento (quién lo tiene, su etapa, su día): para el dueño, los filtros y los días.
  const [fichas, setFichas] = useState<Record<number, Borrador>>({})
  const leerFichas = useCallback(async (): Promise<Borrador[] | null> => {
    try {
      const lista = await api<Borrador[]>('/api/documentos')
      setFichas(Object.fromEntries(lista.map((d) => [d.id, d])))
      return lista
    } catch { return null }
  }, [])
  useEffect(() => { void leerFichas(); return alCambiarDocumentos(() => void leerFichas()) }, [leerFichas])
  const [filtro, setFiltro] = useState<FiltroWord>(leerFiltro)
  const ponerFiltro = (cambio: Partial<FiltroWord>) => setFiltro((f) => { const n = { ...f, ...cambio }; try { localStorage.setItem(CLAVE_FILTRO, JSON.stringify(n)) } catch { /* sin almacenamiento */ } return n })
  const crear = async (tipo: string, inicial?: ContenidoInicial) => {
    try {
      const { id } = await api<{ id: number }>('/api/documentos', { method: 'POST', body: JSON.stringify({ tipo }) })
      anadir(id, inicial)
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo crear el documento.' })
    }
  }
  const guardarTodo = async () => {
    const pendientes = Object.values(manejadores.current).filter((m): m is ManejadorSeccion => Boolean(m?.sucio))
    const resultados = await Promise.all(pendientes.map((m) => m.guardar()))
    setAviso(resultados.every(Boolean) ? { tipo: 'success', texto: pendientes.length ? 'Todo guardado.' : 'No había cambios por guardar.' } : { tipo: 'warning', texto: 'Algo no se pudo guardar; revise las secciones marcadas.' })
  }
  const irA = (id: number) => { alActivar(id); manejadores.current[id]?.desplazar() }
  const irANota = (pos: number) => { if (activo != null) manejadores.current[activo]?.irANota(pos) }

  // Lo que se ve: los del filtro, agrupados por día como en la bandeja; dentro del día, lo último trabajado arriba.
  const diaDe = (id: number) => (fichas[id] ? claveDia(fichas[id], 'numero') : '')
  const visibles = (espacio?.documentos ?? []).filter((id) => pasaFiltro(fichas[id], filtro))
    .map((id, i) => ({ id, i })).sort((a, b) => diaDe(b.id).localeCompare(diaDe(a.id))
      || (fichas[b.id]?.actualizado_en ?? '').localeCompare(fichas[a.id]?.actualizado_en ?? '') || a.i - b.i).map((x) => x.id)
  const tiposPresentes = [...new Set((espacio?.documentos ?? []).map((id) => fichas[id]?.tipo_nombre).filter((t): t is string => Boolean(t)))].sort((a, b) => a.localeCompare(b, 'es'))
  const ocultos = (espacio?.documentos.length ?? 0) - visibles.length
  const secciones: SeccionResumen[] = visibles.map((id) => ({
    ...(resumenes[id] ?? { id, tipoNombre: '', campos: {}, estado: '', numero: null, sucio: false, cargando: true }),
    persona: personaDe(fichas[id]) || undefined, ajeno: fichas[id] ? !esMio(fichas[id]) : false, dia: diaDe(id) || undefined,
  }))
  const filtrosLista = (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 0.5, px: 1.5, pb: 0.75 }}>
      <ToggleButtonGroup size="small" exclusive value={filtro.quien} onChange={(_, v) => { if (v) ponerFiltro({ quien: v }) }} aria-label="De quién"
        sx={{ '& .MuiToggleButton-root': { py: 0.1, px: 1, fontSize: 12, textTransform: 'none' } }}>
        <ToggleButton value="mios">Míos</ToggleButton>
        <ToggleButton value="todos">Todos</ToggleButton>
      </ToggleButtonGroup>
      <TextField select size="small" variant="standard" value={filtro.tipo} onChange={(e) => ponerFiltro({ tipo: e.target.value })} inputProps={{ 'aria-label': 'Tipo de documento' }}
        SelectProps={{ displayEmpty: true, disableUnderline: true } as object} sx={{ '& .MuiSelect-select': { fontSize: 12, py: 0.25 } }}>
        <MenuItem value="">Todo tipo</MenuItem>
        {tiposPresentes.map((t) => <MenuItem key={t} value={t}>{t}</MenuItem>)}
      </TextField>
      <TextField select size="small" variant="standard" value={filtro.etapa} onChange={(e) => ponerFiltro({ etapa: e.target.value as FiltroWord['etapa'] })} inputProps={{ 'aria-label': 'Etapa' }}
        SelectProps={{ displayEmpty: true, disableUnderline: true } as object} sx={{ '& .MuiSelect-select': { fontSize: 12, py: 0.25 } }}>
        {ETAPAS.map((x) => <MenuItem key={x.valor} value={x.valor}>{x.texto}</MenuItem>)}
      </TextField>
      <FiltroEtiquetas tamano="chico" elegidas={filtro.etiquetas ?? []} automaticas={autosDisponibles((espacio?.documentos ?? []).map((id) => fichas[id]?.etiquetas_auto))} alCambiar={(etiquetas) => ponerFiltro({ etiquetas })} />
      {ocultos > 0 && <Typography variant="caption" color="text.secondary" sx={{ width: '100%' }}>{ocultos} oculto{ocultos === 1 ? '' : 's'} por el filtro</Typography>}
    </Box>
  )
  const haySucio = secciones.some((s) => s.sucio)
  const elegirTipo = (codigo: string) => {
    const para = menuTipos?.para
    setMenuTipos(null)
    if (para === 'nuevo') void crear(codigo)
    else if (para === 'pegar') setPegarTipo(codigo)
  }
  // Lo que la BarraWord (título, menús y píldora, 2026-10-19) necesita del documento activo.
  const navegar = useNavigate()
  const fallo = (e: unknown, texto: string) => setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : texto })
  const imprimir = activo != null ? () => {
    const id = activo
    void (manejadores.current[id]?.guardar() ?? Promise.resolve(true)).then(() => apiPdf(`/api/documentos/${id}/pdf`)).then((url) => { window.open(url, '_blank', 'noopener') }).catch((e) => fallo(e, 'No se pudo abrir el PDF.'))
  } : undefined
  const descargar = (ruta: string) => { void descargarDirecto(ruta).catch((e) => fallo(e, 'No se pudo exportar.')) }
  const resumenActivo = activo != null ? resumenes[activo] : undefined
  const formato: FormatoHoja | null = activo != null && resumenActivo && !resumenActivo.cargando && editorActivo?.isEditable
    ? {
      tamano: resumenActivo.campos.fmt_tamano ?? '',
      interlineado: resumenActivo.campos.fmt_interlineado ?? '',
      alTamano: (v) => manejadores.current[activo]?.ponerCampo?.('fmt_tamano', v),
      alInterlineado: (v) => manejadores.current[activo]?.ponerCampo?.('fmt_interlineado', v),
    }
    : null
  const ultimaActiva = resumenActivo?.ultimaEdicion
  // Generar el oficial desde Word (2026-11-14): se guarda lo escrito y se numera en el formulario, que ya tiene la
  // revisión de destinatario, asunto, fecha y copias (`?al_volver=numerar`); nada se numera desde aquí.
  const generarActivo = activo != null && resumenActivo && !resumenActivo.cargando && resumenActivo.numero == null
    && resumenActivo.puedeNumerar !== false && resumenActivo.estado !== 'ARCHIVADO'
    ? () => {
      const id = activo
      void (manejadores.current[id]?.guardar() ?? Promise.resolve(true)).then((ok) => {
        if (ok) navegar(`/documentos/${id}?modalidad=formulario&al_volver=numerar`)
      })
    }
    : undefined
  const porTipo = (para: 'nuevo' | 'pegar'): ItemMenu[] => tipos.map((t) => ({ texto: t.nombre, accion: () => { if (para === 'nuevo') void crear(t.codigo); else setPegarTipo(t.codigo) } }))
  const archivo: ItemMenu[] = [
    { texto: 'Documento nuevo', icono: <NoteAddOutlinedIcon fontSize="small" />, hijos: porTipo('nuevo'), deshabilitado: tipos.length === 0 },
    { texto: 'Desde un Word (uno o varios)…', icono: <UploadFileOutlinedIcon fontSize="small" />, accion: () => setDialogoWord(true) },
    { texto: 'Pegar el resultado de un prompt', icono: <ContentPasteGoOutlinedIcon fontSize="small" />, hijos: porTipo('pegar'), deshabilitado: tipos.length === 0 },
    { texto: 'Traer un borrador que ya existe…', icono: <FolderOpenOutlinedIcon fontSize="small" />, accion: () => setAbrirExistente(true) },
    { texto: 'Traer todos los míos por editar', icono: <FolderOpenOutlinedIcon fontSize="small" />, accion: () => void traerMios(null, true) },
    SEPARADOR,
    { texto: 'Guardar todo', icono: <SaveIcon fontSize="small" />, deshabilitado: !haySucio, accion: () => void guardarTodo() },
    { texto: 'Ver o imprimir el PDF', icono: <PrintOutlinedIcon fontSize="small" />, deshabilitado: !imprimir, accion: imprimir },
    { texto: 'Historial y versiones', icono: <HistoryIcon fontSize="small" />, deshabilitado: activo == null, accion: () => { if (activo != null) setHistorialDe(activo) } },
    { texto: 'Descargar', icono: <DownloadOutlinedIcon fontSize="small" />, deshabilitado: activo == null, hijos: [
      { texto: 'Word (.docx): copia de trabajo', accion: () => descargar(`/api/documentos/${activo}/docx`) },
      { texto: 'Markdown (.md): para un prompt o el chat', accion: () => descargar(`/api/documentos/${activo}/md`) },
    ] },
    { texto: 'Volver al formulario (trámite, numeración, firma)', icono: <ArticleOutlinedIcon fontSize="small" />, deshabilitado: activo == null, accion: () => navegar(`/documentos/${activo}?modalidad=formulario`) },
    { texto: 'Generar oficial (asignar el número)…', icono: <ArticleOutlinedIcon fontSize="small" />, deshabilitado: !generarActivo, accion: generarActivo },
    SEPARADOR,
    { texto: 'Quitar del espacio (sigue en la bandeja)', icono: <CloseIcon fontSize="small" />, deshabilitado: activo == null, accion: () => { if (activo != null) quitar(activo) } },
    { texto: 'Volver a la bandeja', icono: <ArrowBackIcon fontSize="small" />, accion: () => navegar('/documentos') },
  ]

  return (
    <EspacioWord
      modulo="documentos"
      titulo="Formato Word"
      volver="/documentos"
      archivo={archivo}
      formato={formato}
      // Volver al formulario a la vista (Edison 2026-10-26: «pasar de Word a formulario y viceversa»); antes solo
      // estaba en el menú Archivo.
      // «Última edición» y «Generar oficial» del documento activo, como en el formulario (2026-11-14: quien abre los
      // borradores en Word no tenía ninguno de los dos y creía que era un permiso de Edison).
      acciones={activo != null ? (
        <>
          {ultimaActiva?.en && (
            <Tooltip title={`Ver versiones y qué cambió (${new Date(ultimaActiva.en).toLocaleString('es-PE')})`}>
              <Button size="small" color="inherit" startIcon={<HistoryIcon fontSize="small" />} onClick={() => setHistorialDe(activo)}
                sx={{ textTransform: 'none', whiteSpace: 'nowrap', minWidth: 0, color: 'text.secondary', fontWeight: 400 }}>
                <Box component="span" sx={{ display: { xs: 'none', md: 'inline' } }}>
                  Última edición{ultimaActiva.por ? `: ${ultimaActiva.por}` : ''}, {haceCuanto(ultimaActiva.en)}
                </Box>
              </Button>
            </Tooltip>
          )}
          <Button size="small" color="inherit" startIcon={<ArticleOutlinedIcon fontSize="small" />} onClick={() => navegar(`/documentos/${activo}?modalidad=formulario`)}
            sx={{ textTransform: 'none', whiteSpace: 'nowrap' }}>
            Formulario
          </Button>
          {generarActivo && (
            <Tooltip title="Asigna el número oficial en el formulario, tras revisar destinatario, asunto, fecha y copias. Es irreversible.">
              <Button size="small" variant="contained" onClick={generarActivo} sx={{ textTransform: 'none', whiteSpace: 'nowrap', ml: 0.5 }}>
                Generar oficial
              </Button>
            </Tooltip>
          )}
        </>
      ) : undefined}
      alImprimir={imprimir}
      alHistorial={activo != null ? () => setHistorialDe(activo) : undefined}
      enlaceCompartir={activo != null ? `${window.location.origin}/documentos/${activo}` : undefined}
      alAviso={(tipo, texto) => setAviso({ tipo, texto })}
      editorActivo={editorActivo}
      controlActivo={activo != null ? controles.current[activo] ?? null : null}
      contextoReferencias="documento"
      secciones={secciones}
      activo={activo}
      notas={activo != null ? notas[activo] ?? [] : []}
      alIr={irA}
      alNota={irANota}
      alNuevo={(a) => setMenuAnadir(a)}
      filtrosLista={filtrosLista}
      panelExtra={activo != null ? <ComentariosWord documentoId={activo} editor={editorActivo} alAviso={(tipo, texto) => setAviso({ tipo, texto })} /> : null}
      alAncho={setAnchoHoja}
      vacio={espacio && (ocultos > 0 ? (
        <Typography variant="body2" color="text.secondary" sx={{ textAlign: 'center', py: 6 }}>Ningún documento con este filtro.</Typography>
      ) : (
        <Box sx={{ maxWidth: 520, mx: 'auto', textAlign: 'center', py: 6 }}>
          <Typography variant="h6" sx={{ mb: 1 }}>Redacte como en Word</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>Varios oficios en un mismo espacio, cada uno con su registro y su número.</Typography>
          <Button variant="contained" startIcon={<AddIcon />} onClick={(e) => setMenuAnadir(e.currentTarget)}>Añadir</Button>
        </Box>
      ))}
    >
      {visibles.map((id, i) => (
        <SeccionWord
          key={id}
          ref={refDe(id)}
          id={id}
          indice={i}
          total={visibles.length}
          persona={personaDe(fichas[id]) || undefined}
          ajeno={fichas[id] ? !esMio(fichas[id]) : false}
          anchoHoja={anchoHoja}
          activo={id === activo}
          inicial={iniciales[id]}
          alActivar={alActivar}
          alEditor={alEditor}
          alCambio={alCambio}
          alQuitar={quitar}
          alHistorial={setHistorialDe}
          alAviso={(tipo, texto) => setAviso({ tipo, texto })}
        />
      ))}
      {/* El historial y las versiones del documento activo: el mismo cajón del formulario. */}
      {historialDe != null && (
        <CajonActividad
          documentoId={String(historialDe)}
          abierto
          alCerrar={() => setHistorialDe(null)}
          incluirVersiones
          alRestaurar={() => { void manejadores.current[historialDe]?.recargar(); setAviso({ tipo: 'success', texto: 'Versión restaurada.' }) }}
        />
      )}
      <Menu anchorEl={menuAnadir} open={menuAnadir !== null} onClose={() => setMenuAnadir(null)}>
        <MenuItem onClick={(e) => { setMenuTipos({ ancla: e.currentTarget, para: 'nuevo' }); setMenuAnadir(null) }}>Documento nuevo…</MenuItem>
        <MenuItem onClick={() => { setMenuAnadir(null); setDialogoWord(true) }}>Desde un Word (uno o varios)…</MenuItem>
        <MenuItem onClick={(e) => { setMenuTipos({ ancla: e.currentTarget, para: 'pegar' }); setMenuAnadir(null) }}>Pegar el resultado de un prompt…</MenuItem>
        <Divider />
        <MenuItem onClick={() => { setMenuAnadir(null); setAbrirExistente(true) }}>Un borrador que ya existe…</MenuItem>
      </Menu>
      <Menu anchorEl={menuTipos?.ancla ?? null} open={menuTipos !== null} onClose={() => setMenuTipos(null)}>
        {tipos.map((t) => <MenuItem key={t.codigo} onClick={() => elegirTipo(t.codigo)}>{t.nombre}</MenuItem>)}
      </Menu>
      <CargarWordDocumentos abierto={dialogoWord} tipos={tipos} alCerrar={() => setDialogoWord(false)} alCreados={(creados) => creados.forEach((c) => anadir(c.id))} alAvisar={(tipo, texto) => setAviso({ tipo: tipo === 'ok' ? 'success' : 'error', texto })} />
      {pegarTipo && (
        <PegarDocumento
          abierto
          tipo={pegarTipo}
          campos={{}}
          cuerpoTexto=""
          alCerrar={() => setPegarTipo(null)}
          alAplicar={(campos, cuerpo) => { const t = pegarTipo; setPegarTipo(null); void crear(t, { campos, cuerpoHtml: typeof cuerpo === 'string' ? cuerpo : null }) }}
        />
      )}
      <DialogoBorradores abierto={abrirExistente} excluir={espacio?.documentos ?? []} alCerrar={() => setAbrirExistente(false)} alElegir={(id) => { setAbrirExistente(false); anadir(id) }} />
      <Snackbar open={aviso !== null} autoHideDuration={6000} onClose={() => setAviso(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        {aviso ? <Alert severity={aviso.tipo} variant="filled" onClose={() => setAviso(null)} sx={{ maxWidth: 'calc(100vw - 32px)' }}>{aviso.texto}</Alert> : undefined}
      </Snackbar>
    </EspacioWord>
  )
}

/** Los borradores del sistema que aún no están en el espacio, para traer uno. */
function DialogoBorradores({ abierto, excluir, alCerrar, alElegir }: { abierto: boolean; excluir: number[]; alCerrar: () => void; alElegir: (id: number) => void }) {
  const [lista, setLista] = useState<Borrador[]>([])
  const [q, setQ] = useState('')
  useEffect(() => {
    if (!abierto) return
    api<Borrador[]>('/api/documentos').then((d) => setLista(d.filter((x) => editableEnWord(x)))).catch(() => setLista([]))
  }, [abierto])
  const n = q.trim().toLowerCase()
  const visibles = useMemo(() => lista.filter((x) => !excluir.includes(x.id) && (!n || `${x.asunto} ${x.destinatario} ${x.tipo_nombre}`.toLowerCase().includes(n))).slice(0, 40), [lista, excluir, n])
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle>Traer un documento por editar</DialogTitle>
      <DialogContent dividers sx={{ p: 1 }}>
        <TextField size="small" fullWidth autoFocus placeholder="Buscar por asunto o destinatario" value={q} onChange={(e) => setQ(e.target.value)} sx={{ mb: 1 }} />
        <List dense disablePadding>
          {visibles.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ p: 1 }}>No hay documentos por editar fuera del espacio.</Typography>}
          {visibles.map((x) => (
            <ListItemButton key={x.id} onClick={() => alElegir(x.id)}>
              <ListItemText primary={x.asunto || 'Sin asunto'} secondary={`${x.tipo_nombre}${x.destinatario ? ` · ${x.destinatario}` : ''}`} />
            </ListItemButton>
          ))}
        </List>
      </DialogContent>
    </Dialog>
  )
}
