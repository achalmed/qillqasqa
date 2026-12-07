/**
 * HOJAS (2026-11-19; Edison: «modo Word, sin formularios, para que el usuario se sienta libre de tomar sus apuntes, sus
 * notas, generar oralizaciones… no tiene nada de trámite documentario ni firma»). El mismo espacio del Formato Word
 * (`EspacioWord`): a la izquierda sus hojas y las compartidas, al centro la hoja activa sobre el papel, arriba la barra de
 * formato. Sin número, estado, destinatario ni firma: se escribe y, cuando se quiere, sale el PDF con el papel del
 * despacho (membrete, pie y marca de agua). Ver qillqasqa/servicios/hojas.py.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router'
import type { Editor } from '@tiptap/react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Snackbar from '@mui/material/Snackbar'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined'
import EditNoteOutlinedIcon from '@mui/icons-material/EditNoteOutlined'
import GroupOutlinedIcon from '@mui/icons-material/GroupOutlined'
import LockOutlinedIcon from '@mui/icons-material/LockOutlined'
import PrintOutlinedIcon from '@mui/icons-material/PrintOutlined'
import SaveIcon from '@mui/icons-material/Save'
import EspacioWord from '../componentes/word/EspacioWord'
import SeccionHoja, { type HojaDatos, type ManejadorHoja } from '../componentes/word/SeccionHoja'
import type { NotaResumen, SeccionResumen } from '../componentes/word/PanelEstructura'
import type { ControlReferencias } from '../extensiones/AutocompletarReferencias'
import { SEPARADOR, type ItemMenu } from '../componentes/word/menus'
import { api } from '@qillqa/tiqsi'
import { apiPdf, descargarPdf } from '../componentes/qillqasqa/apoyo'

type Aviso = { tipo: 'success' | 'info' | 'warning' | 'error'; texto: string }

const iguales = (a: HojaDatos, b: HojaDatos) =>
  a.titulo === b.titulo && a.nombre === b.nombre && a.version === b.version && a.compartida === b.compartida
  && a.imprimir_titulo === b.imprimir_titulo && a.palabras === b.palabras

export default function Hojas() {
  const { id } = useParams()
  const activoId = id ? Number(id) : null
  const [busqueda, setBusqueda] = useSearchParams()
  const navegar = useNavigate()
  const [lista, setLista] = useState<HojaDatos[] | null>(null)
  const [hoja, setHoja] = useState<HojaDatos | null>(null)
  const [sucios, setSucios] = useState<Record<number, boolean>>({})
  const [notas, setNotas] = useState<NotaResumen[]>([])
  const [editor, setEditor] = useState<Editor | null>(null)
  const control = useRef<ControlReferencias | null>(null)
  const manejador = useRef<ManejadorHoja | null>(null)
  const [anchoHoja, setAnchoHoja] = useState(794)
  const [aviso, setAviso] = useState<Aviso | null>(null)
  const [quitar, setQuitar] = useState<HojaDatos | null>(null)
  const [error, setError] = useState('')
  const avisar = useCallback((tipo: Aviso['tipo'], texto: string) => setAviso({ tipo, texto }), [])
  const fallo = (e: unknown, texto: string) => avisar('error', e instanceof Error ? e.message : texto)

  const cargarLista = useCallback(async () => {
    try {
      const l = await api<HojaDatos[]>('/api/hojas')
      setLista(l)
      return l
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudieron leer las hojas.')
      return null
    }
  }, [])
  const cargarHoja = useCallback(async () => {
    if (activoId == null) { setHoja(null); return }
    try {
      setHoja(await api<HojaDatos>(`/api/hojas/${activoId}`))
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo abrir la hoja.')
      navegar('/hojas', { replace: true })
    }
  }, [activoId, avisar, navegar])
  useEffect(() => { void cargarLista() }, [cargarLista])
  useEffect(() => { void cargarHoja() }, [cargarHoja])

  const nueva = useCallback(async () => {
    try {
      await manejador.current?.guardar()
      const h = await api<HojaDatos>('/api/hojas', { method: 'POST', body: JSON.stringify({}) })
      setLista((l) => [h, ...(l ?? [])])
      navegar(`/hojas/${h.id}`)
    } catch (e) {
      fallo(e, 'No se pudo crear la hoja.')
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [navegar])
  // «Nueva hoja» del menú del módulo (/hojas?nueva=1); sin hoja abierta, la más reciente.
  useEffect(() => {
    if (busqueda.get('nueva')) {
      setBusqueda({}, { replace: true })
      void nueva()
      return
    }
    if (activoId == null && lista?.length) navegar(`/hojas/${lista[0].id}`, { replace: true })
  }, [busqueda, setBusqueda, nueva, activoId, lista, navegar])

  // Lo que la hoja cuenta: su nombre y versión en la lista, si tiene algo sin guardar y sus notas al pie.
  const alCambio = useCallback((h: HojaDatos, sucio: boolean, n: NotaResumen[]) => {
    setLista((l) => {
      if (!l) return l
      const i = l.findIndex((x) => x.id === h.id)
      if (i < 0 || iguales(l[i], h)) return l
      const copia = l.slice()
      copia[i] = { ...l[i], ...h, cuerpo: undefined }
      return copia
    })
    setHoja((x) => (x && x.id === h.id && !iguales(x, h) ? { ...x, ...h, cuerpo: x.cuerpo } : x))
    setSucios((s) => (s[h.id] === sucio ? s : { ...s, [h.id]: sucio }))
    setNotas(n)
  }, [])
  const alEditor = useCallback((e: Editor | null, c?: ControlReferencias) => { if (c) control.current = c; setEditor(e) }, [])

  const imprimir = () => {
    if (!hoja) return
    void (async () => {
      await manejador.current?.guardar()
      avisar('info', 'Armando el PDF con el papel de la entidad…')
      await api(`/api/hojas/${hoja.id}/pdf`, { method: 'POST' })
      window.open(await apiPdf(`/api/hojas/${hoja.id}/pdf`), '_blank', 'noopener')
      setAviso(null)
    })().catch((e) => fallo(e, 'No se pudo armar el PDF.'))
  }
  const descargar = () => {
    if (!hoja) return
    void (async () => {
      await manejador.current?.guardar()
      await api(`/api/hojas/${hoja.id}/pdf`, { method: 'POST' })
      await descargarPdf(`/api/hojas/${hoja.id}/pdf`, hoja.nombre)
    })().catch((e) => fallo(e, 'No se pudo descargar el PDF.'))
  }
  const duplicar = (h: HojaDatos) => {
    void (async () => {
      await manejador.current?.guardar()
      const c = await api<HojaDatos>(`/api/hojas/${h.id}/duplicar`, { method: 'POST' })
      setLista((l) => [c, ...(l ?? [])])
      navegar(`/hojas/${c.id}`)
      avisar('success', 'Hoja duplicada.')
    })().catch((e) => fallo(e, 'No se pudo duplicar.'))
  }
  const compartir = (h: HojaDatos) => {
    void (async () => {
      if (h.id === hoja?.id && manejador.current) await manejador.current.cambiar({ compartida: !h.compartida })
      avisar('success', h.compartida ? 'Ahora solo usted la ve.' : 'El equipo ya la ve y la puede editar.')
      await cargarLista()
    })().catch((e) => fallo(e, 'No se pudo cambiar quién la ve.'))
  }
  const confirmarQuitar = async () => {
    const h = quitar
    setQuitar(null)
    if (!h) return
    try {
      await api(`/api/hojas/${h.id}`, { method: 'DELETE' })
      const l = (await cargarLista()) ?? []
      if (h.id === activoId) navegar(l.length ? `/hojas/${l[0].id}` : '/hojas', { replace: true })
      avisar('success', `Se quitó «${h.nombre}».`)
    } catch (e) {
      fallo(e, 'No se pudo quitar la hoja.')
    }
  }

  const menuDe = (h: HojaDatos): ItemMenu[] => [
    { texto: 'Duplicar', icono: <ContentCopyIcon fontSize="small" />, accion: () => duplicar(h) },
    ...(h.mia ? [
      h.compartida
        ? { texto: 'Dejar de compartir (solo usted)', icono: <LockOutlinedIcon fontSize="small" />, deshabilitado: h.id !== hoja?.id, accion: () => compartir(h) }
        : { texto: 'Compartir con el equipo', icono: <GroupOutlinedIcon fontSize="small" />, deshabilitado: h.id !== hoja?.id, accion: () => compartir(h) },
      { texto: 'Quitar', icono: <DeleteOutlineIcon fontSize="small" />, accion: () => setQuitar(h) },
    ] : []),
  ]
  const archivo: ItemMenu[] = [
    { texto: 'Nueva hoja', icono: <AddIcon fontSize="small" />, accion: () => void nueva() },
    { texto: 'Guardar', icono: <SaveIcon fontSize="small" />, deshabilitado: !hoja || !sucios[hoja.id], accion: () => void manejador.current?.guardar() },
    SEPARADOR,
    { texto: 'Ver o imprimir el PDF (papel de la entidad)', icono: <PrintOutlinedIcon fontSize="small" />, deshabilitado: !hoja, accion: imprimir },
    { texto: 'Descargar el PDF', icono: <DownloadOutlinedIcon fontSize="small" />, deshabilitado: !hoja, accion: descargar },
    ...(hoja ? [SEPARADOR, ...menuDe(hoja)] : []),
  ]

  const secciones: SeccionResumen[] = (lista ?? []).map((h) => ({
    id: h.id, tipoNombre: 'Hoja', rotulo: h.compartida ? (h.mia ? 'Compartida' : 'Del equipo') : 'Solo usted',
    campos: { asunto: h.nombre }, estado: '', numero: null, sucio: Boolean(sucios[h.id]), sinEstado: true,
    persona: h.mia ? undefined : h.dueno, ajeno: !h.mia, dia: (h.actualizada_en ?? '').slice(0, 10) || undefined,
  }))

  if (error) return <Box sx={{ p: 4 }}><Alert severity="error">{error}</Alert></Box>
  if (!lista) return <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}><CircularProgress /></Box>
  return (
    <EspacioWord
      modulo="hojas"
      titulo="Hojas"
      volver="/"
      archivo={archivo}
      alImprimir={hoja ? imprimir : undefined}
      icono={<EditNoteOutlinedIcon sx={{ fontSize: { xs: 28, md: 36 } }} />}
      editorActivo={editor}
      controlActivo={control.current}
      secciones={secciones}
      activo={activoId}
      notas={notas}
      alIr={(k) => { if (k !== activoId) navegar(`/hojas/${k}`) }}
      alNota={(pos) => manejador.current?.irANota(pos)}
      alNuevo={() => void nueva()}
      rotuloLista="Hojas"
      textoNuevo="Nueva hoja"
      menuSeccion={(s) => { const h = lista.find((x) => x.id === s.id); return h ? menuDe(h) : [] }}
      alAncho={setAnchoHoja}
      alAviso={(tipo, texto) => avisar(tipo, texto)}
      vacio={(
        <Box sx={{ p: 4, textAlign: 'center', maxWidth: 520, mx: 'auto' }}>
          <EditNoteOutlinedIcon sx={{ fontSize: 48, color: 'text.secondary' }} />
          <Typography variant="h6" sx={{ mt: 1 }}>Escriba lo que necesite</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1, mb: 2 }}>
            Notas, apuntes, oralizaciones o lo que haga falta, sin formularios ni trámite. Cuando quiera, sale en PDF con el
            papel de la entidad: membrete, pie y marca de agua.
          </Typography>
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => void nueva()}>Nueva hoja</Button>
        </Box>
      )}
    >
      {hoja && hoja.id === activoId && (
        <SeccionHoja key={hoja.id} ref={manejador} hoja={hoja} anchoHoja={anchoHoja} alEditor={alEditor} alCambio={alCambio} alRecargar={cargarHoja} alAviso={avisar} />
      )}
      {lista.length > 0 && activoId != null && (!hoja || hoja.id !== activoId) && (
        <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}><CircularProgress /></Box>
      )}
      <Dialog open={quitar !== null} onClose={() => setQuitar(null)} maxWidth="xs" fullWidth>
        <DialogTitle>¿Quitar «{quitar?.nombre}»?</DialogTitle>
        <DialogContent><Typography variant="body2">La hoja deja de verse en la lista{quitar?.compartida ? ' y el equipo tampoco la verá' : ''}.</Typography></DialogContent>
        <DialogActions>
          <Button onClick={() => setQuitar(null)}>Cancelar</Button>
          <Button color="error" onClick={() => void confirmarQuitar()}>Quitar</Button>
        </DialogActions>
      </Dialog>
      <Snackbar open={aviso !== null} autoHideDuration={6000} onClose={() => setAviso(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        {aviso ? <Alert severity={aviso.tipo} variant="filled" onClose={() => setAviso(null)} sx={{ maxWidth: 'calc(100vw - 32px)' }}>{aviso.texto}</Alert> : undefined}
      </Snackbar>
    </EspacioWord>
  )
}
