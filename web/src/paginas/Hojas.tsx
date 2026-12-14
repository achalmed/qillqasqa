/**
 * HOJAS (2026-11-19; Edison: «modo Word, sin formularios, para que el usuario se sienta libre de tomar sus apuntes, sus
 * notas, generar oralizaciones… no tiene nada de trámite documentario ni firma»). El mismo espacio del Formato Word
 * (`EspacioWord`): a la izquierda sus hojas y las compartidas, al centro la hoja activa sobre el papel, arriba la barra de
 * formato. Sin número, estado, destinatario ni firma: se escribe y, cuando se quiere, sale el PDF con el papel del
 * despacho (membrete, pie y marca de agua). Ver qillqasqa/servicios/hojas.py.
 *
 * Formatos y papel (2026-12-07, tras rehacer a mano un texto sustitutorio): «Nueva hoja» abre la lista de formatos
 * (texto sustitutorio, oralización, ayuda memoria, en blanco), que nacen con el nombre del titular y la firma con su aire;
 * «Papel del PDF» elige entre el de la Cámara (por omisión), el del Congreso con los datos de la entidad y sin membrete;
 * «Insertar» suma la firma del titular y el gráfico con sus datos.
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
import DrawOutlinedIcon from '@mui/icons-material/DrawOutlined'
import EditNoteOutlinedIcon from '@mui/icons-material/EditNoteOutlined'
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined'
import GroupOutlinedIcon from '@mui/icons-material/GroupOutlined'
import LockOutlinedIcon from '@mui/icons-material/LockOutlined'
import PictureAsPdfOutlinedIcon from '@mui/icons-material/PictureAsPdfOutlined'
import PrintOutlinedIcon from '@mui/icons-material/PrintOutlined'
import SaveIcon from '@mui/icons-material/Save'
import EspacioWord from '../componentes/word/EspacioWord'
import VistaPdfHoja from '../componentes/word/VistaPdfHoja'
import SeccionHoja, { esApaisado, type HojaDatos, type ManejadorHoja, type PapelHoja } from '../componentes/word/SeccionHoja'
import type { NotaResumen, SeccionResumen } from '../componentes/word/PanelEstructura'
import type { ControlReferencias } from '../extensiones/AutocompletarReferencias'
import { SEPARADOR, type ItemMenu } from '../componentes/word/menus'
import { ListaCatalogo, api, BotonRecoger, PestanaPanel, VacioFicha } from '@qillqa/tiqsi'
import NotasAdhesivas from '@qillqa/tiqsi/adhesivas'
import { apiPdf, descargarPdf } from '../componentes/qillqasqa/apoyo'

type Aviso = { tipo: 'success' | 'info' | 'warning' | 'error'; texto: string }
/** Con qué nace una hoja y en qué papel sale (`GET /api/hojas/formatos`; servicios/hojas_formatos.py, 2026-12-07). */
interface Formatos {
  formatos: { clave: string; nombre: string; descripcion: string }[]
  papeles: PapelHoja[]
  papel_por_omision: string
  firma: { nombre: string; cargo: string; lugar: string; bloque: object[] }
}

const iguales = (a: HojaDatos, b: HojaDatos) =>
  a.titulo === b.titulo && a.nombre === b.nombre && a.version === b.version && a.compartida === b.compartida
  && a.imprimir_titulo === b.imprimir_titulo && a.palabras === b.palabras && a.papel === b.papel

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
  const [formatos, setFormatos] = useState<Formatos | null>(null)
  /** Ya se preguntó por los formatos (con o sin respuesta): «Nueva hoja» del menú del módulo espera a saberlo. */
  const [formatosListos, setFormatosListos] = useState(false)
  const [eligiendo, setEligiendo] = useState(false)
  useEffect(() => {
    api<Formatos>('/api/hojas/formatos').then(setFormatos).catch(() => setFormatos(null)).finally(() => setFormatosListos(true))
  }, [])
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

  // «Nueva hoja» abre la lista de formatos (2026-12-07, Edison: «esos formatos debemos tener listos en el módulo Hojas»);
  // sin la lista (servidor viejo), nace en blanco como antes.
  const nueva = useCallback(async () => {
    if (formatos?.formatos.length) { setEligiendo(true); return }
    await crear('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [formatos])
  const crear = async (formato: string) => {
    setEligiendo(false)
    try {
      await manejador.current?.guardar()
      const h = await api<HojaDatos>('/api/hojas', { method: 'POST', body: JSON.stringify(formato ? { formato } : {}) })
      setLista((l) => [h, ...(l ?? [])])
      navegar(`/hojas/${h.id}`)
    } catch (e) {
      fallo(e, 'No se pudo crear la hoja.')
    }
  }
  // «Nueva hoja» del menú del módulo (/hojas?nueva=1); sin hoja abierta, la más reciente.
  useEffect(() => {
    if (busqueda.get('nueva')) {
      if (!formatosListos) return
      setBusqueda({}, { replace: true })
      void nueva()
      return
    }
    if (activoId == null && lista?.length) navegar(`/hojas/${lista[0].id}`, { replace: true })
  }, [busqueda, setBusqueda, nueva, activoId, lista, navegar, formatosListos])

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

  // La vista PDF a la derecha (2026-12-11, VistaPdfHoja.tsx): puesta de entrada; se recuerda si se oculta.
  // Tres vistas (2026-12-13, Edison: «poder ocultar, para uno solo que me convenga»): la hoja y el PDF, solo la hoja o
  // solo el PDF. Con solo el PDF la hoja sigue montada (se guarda igual), sin pintarse.
  const [vista, setVista] = useState<'ambos' | 'hoja' | 'pdf'>(() => {
    try { const v = localStorage.getItem('qillqa_hojas_pdf'); return v === 'no' ? 'hoja' : v === 'solo' ? 'pdf' : 'ambos' } catch { return 'ambos' }
  })
  const ponerVista = (v: 'ambos' | 'hoja' | 'pdf') => {
    setVista(v)
    try { localStorage.setItem('qillqa_hojas_pdf', v === 'hoja' ? 'no' : v === 'pdf' ? 'solo' : 'si') } catch { /* sin almacenamiento */ }
  }
  const vistaPdf = vista !== 'hoja'
  const alternarVistaPdf = () => ponerVista(vistaPdf ? 'hoja' : 'ambos')
  const alternarSoloPdf = () => ponerVista(vista === 'pdf' ? 'ambos' : 'pdf')
  // Su ancho, del de la ventana: lo que queda junto a la hoja, sin pasar de lo que el PDF aprovecha.
  const [anchoPdf, setAnchoPdf] = useState(() => Math.min(720, Math.max(380, Math.round(window.innerWidth * 0.34))))
  useEffect(() => {
    const f = () => setAnchoPdf(Math.min(720, Math.max(380, Math.round(window.innerWidth * 0.34))))
    window.addEventListener('resize', f)
    return () => window.removeEventListener('resize', f)
  }, [])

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
    { texto: 'Nueva hoja…', icono: <AddIcon fontSize="small" />, accion: () => void nueva() },
    { texto: 'Guardar', icono: <SaveIcon fontSize="small" />, deshabilitado: !hoja || !sucios[hoja.id], accion: () => void manejador.current?.guardar() },
    SEPARADOR,
    { texto: 'Vista PDF a la derecha', icono: <PictureAsPdfOutlinedIcon fontSize="small" />, activo: vistaPdf, accion: alternarVistaPdf },
    { texto: 'Solo el PDF (ocultar la hoja)', activo: vista === 'pdf', accion: alternarSoloPdf },
    { texto: 'Ver o imprimir el PDF', icono: <PrintOutlinedIcon fontSize="small" />, deshabilitado: !hoja, accion: imprimir },
    ...(formatos && hoja ? [{
      texto: 'Papel del PDF', icono: <DescriptionOutlinedIcon fontSize="small" />, deshabilitado: !hoja.editable,
      hijos: formatos.papeles.map((x) => ({ texto: x.nombre, activo: hoja.papel === x.clave, accion: () => void manejador.current?.cambiar({ papel: x.clave }) })),
    }] : []),
    { texto: 'Descargar el PDF', icono: <DownloadOutlinedIcon fontSize="small" />, deshabilitado: !hoja, accion: descargar },
    ...(hoja ? [SEPARADOR, ...menuDe(hoja)] : []),
  ]

  const secciones: SeccionResumen[] = (lista ?? []).map((h) => ({
    id: h.id, tipoNombre: 'Hoja', rotulo: h.compartida ? (h.mia ? 'Compartida' : 'Del equipo') : 'Solo usted',
    campos: { asunto: h.nombre }, estado: '', numero: null, sucio: Boolean(sucios[h.id]), sinEstado: true,
    persona: h.mia ? undefined : h.dueno, ajeno: !h.mia, dia: (h.actualizada_en ?? '').slice(0, 10) || undefined,
  }))

  if (error) return <Box sx={{ p: 4 }}><Alert severity="error">{error}</Alert></Box>
  // Cargando y sin hojas, con la presencia del mosaico (2026-12-13): el ícono en su ficha, una línea y una acción.
  if (!lista) return <VacioFicha icono={<CircularProgress size={24} color="inherit" />} titulo="Abriendo sus hojas…" sx={{ mt: 4 }} />
  return (
    <EspacioWord
      modulo="hojas"
      titulo="Hojas"
      volver="/"
      archivo={archivo}
      // Las notas adhesivas de la hoja abierta (2026-12-13): un icono con su número en la barra; las guarda el anfitrión.
      acciones={hoja && hoja.id === activoId ? <NotasAdhesivas key={hoja.id} entidad={`hoja:${hoja.id}`} variante="icono" rotulo={hoja.nombre} /> : undefined}
      grafico
      insertar={formatos ? [{ texto: `Firma (${formatos.firma.nombre})`, icono: <DrawOutlinedIcon fontSize="small" />, deshabilitado: !editor || !hoja?.editable,
        accion: () => { editor?.chain().focus().insertContent(formatos.firma.bloque).run() } }] : []}
      alImprimir={hoja ? imprimir : undefined}
      panelDerecho={vistaPdf && hoja && hoja.id === activoId
        ? <VistaPdfHoja key={hoja.id} hojaId={hoja.id} nombre={hoja.nombre} alDia={hoja.pdf_al_dia} huella={`${hoja.version}|${hoja.papel ?? ''}|${hoja.imprimir_titulo ? 1 : 0}`} sucio={Boolean(sucios[hoja.id])} />
        : undefined}
      soloDerecho={vista === 'pdf'}
      // Las mismas flechas de la ficha del documento, sobre el borde entre la hoja y el PDF (2026-12-13, Edison: «aquí no
      // habías implementado»): cada una oculta el lado hacia el que apunta; con solo el PDF, la pestaña que devuelve la hoja.
      divisorDerecho={vista === 'pdf'
        ? <PestanaPanel flotante={false} lado="izquierda" rotulo="Mostrar la hoja" alPulsar={alternarSoloPdf} />
        : <>
            <BotonRecoger lado="izquierda" rotulo="Ocultar la hoja: solo el PDF" alPulsar={alternarSoloPdf} />
            <BotonRecoger lado="derecha" rotulo="Ocultar la vista PDF" alPulsar={alternarVistaPdf} />
          </>}
      alMostrarDerecho={hoja && hoja.id === activoId ? alternarVistaPdf : undefined}
      rotuloDerecho="Mostrar la vista PDF"
      anchoDerecho={anchoPdf}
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
      anchoPagina={esApaisado(formatos?.papeles, hoja?.papel) ? 1123 : 794}
      alAviso={(tipo, texto) => avisar(tipo, texto)}
      vacio={(
        <VacioFicha icono={<EditNoteOutlinedIcon />} titulo="Escriba lo que necesite" sx={{ maxWidth: 520, mx: 'auto' }}
          texto="Un texto sustitutorio, una oralización, una ayuda memoria o lo que haga falta, sin formularios ni trámite. Sale en PDF con el papel de la Cámara, o el que elija."
          accion={<Button variant="contained" startIcon={<AddIcon />} onClick={() => void nueva()}>Nueva hoja</Button>} />
      )}
    >
      {hoja && hoja.id === activoId && (
        <SeccionHoja key={hoja.id} ref={manejador} hoja={hoja} anchoHoja={anchoHoja} alEditor={alEditor} alCambio={alCambio} alRecargar={cargarHoja} alAviso={avisar} papeles={formatos?.papeles} />
      )}
      {lista.length > 0 && activoId != null && (!hoja || hoja.id !== activoId) && (
        <VacioFicha icono={<CircularProgress size={24} color="inherit" />} titulo="Abriendo la hoja…" sx={{ mt: 4 }} />
      )}
      <Dialog open={eligiendo} onClose={() => setEligiendo(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Nueva hoja</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
            Nace con su texto, el nombre de quien firma y el espacio para firmar. Sale en papel de la Cámara; se cambia en «Papel».
          </Typography>
          <ListaCatalogo buscar={false} items={(formatos?.formatos ?? []).map((x) => ({ clave: x.clave, titulo: x.nombre, descripcion: x.descripcion }))}
            alElegir={(item) => void crear(item.clave)} />
        </DialogContent>
        <DialogActions><Button onClick={() => setEligiendo(false)}>Cancelar</Button></DialogActions>
      </Dialog>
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
