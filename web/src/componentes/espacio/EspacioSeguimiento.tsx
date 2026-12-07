/**
 * ESPACIO DE SEGUIMIENTO (2026-10-30), la mitad de abajo de «Mi área de trabajo». Edison: «no debe ser una bandeja
 * más sino un espacio donde pueda interactuar, organizar, relacionar y editar información; un split de documentos y
 * contactos donde pueda mover los datos fácilmente: se envió un documento a una organización sin el nombre del
 * destinatario y yo lo relaciono con el contacto correcto; relacionar entre documentos y entre contactos; agregar,
 * quitar y editar etiquetas; con todos los documentos o solo con los míos».
 *
 * Documentos a la izquierda (cada uno con sus destinatarios), contactos a la derecha (por organización). Se relaciona
 * de dos maneras, que hacen lo mismo:
 * - ARRASTRANDO: un contacto (o los marcados) sobre un destinatario o un documento; un documento sobre un contacto o
 *   sobre otro documento (relacionado / responde a); contactos sobre una organización (pasan a ella).
 * - TOCANDO (también en el celular): «Relacionar» en un destinatario y luego el contacto; o marcar contactos,
 *   «Relacionar con un documento» y luego el destinatario.
 * Tocar un contacto muestra sus documentos; tocar un documento, sus contactos. Lo de la API: `GET /api/matriz`,
 * `PUT /api/matriz/vinculo`, las relaciones y etiquetas de cada documento y `POST /api/directorio/personas/masivo`.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useTheme } from '@mui/material/styles'
import useMediaQuery from '@mui/material/useMediaQuery'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Divider from '@mui/material/Divider'
import IconButton from '@mui/material/IconButton'
import ListItemText from '@mui/material/ListItemText'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Snackbar from '@mui/material/Snackbar'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import RefreshIcon from '@mui/icons-material/Refresh'
import { PALETA, api } from '@qillqa/tiqsi'
import { alCambiarDocumentos, avisarCambioDocumentos } from '../../canalDocumentos'
import { ETIQUETA_ESTADO } from '../../estados'
import {
  destinoPara, documentosDe, numeroCorto, recibidoPor, vinculoNuevo,
  type ContactoMatriz, type DatosMatriz, type DocEspacio, type FilaMatriz, type Relacion,
} from '../../espacio'
import { MenuEtiquetasDocumento } from '../Etiquetas'
import { DialogoEditarContactos, DialogoElegirContactos, MenuEtiquetasLote, type CambioContactos } from './Dialogos'
import PanelContactos from './PanelContactos'
import PanelDocumentos from './PanelDocumentos'

export type Arrastre = { tipo: 'contactos'; ids: number[] } | { tipo: 'documento'; id: number } | null
export type Armado = { tipo: 'destino'; fila: FilaMatriz } | { tipo: 'contactos'; ids: number[] } | { tipo: 'documento'; id: number } | null
export type Foco = { tipo: 'contacto'; id: number } | { tipo: 'documento'; id: number } | null
type Punto = { x: number; y: number }

// Lo que se cambia desde aquí sin escribir un motivo (devolver u observar lo piden; eso, desde el documento).
const SIN_MOTIVO = new Set(['EN_REVISION', 'APROBADO', 'FIRMADO', 'ENVIADO', 'ARCHIVADO'])

export interface Acciones {
  abrir: (id: number) => void
  vincular: (fila: FilaMatriz, ids: number[]) => void
  quitarContacto: (fila: FilaMatriz, id: number) => void
  elegirContactos: (fila: FilaMatriz) => void
  soltarContactos: (doc: DocEspacio, ids: number[], p: Punto) => void
  soltarDocumentoEnDoc: (origen: number, destino: DocEspacio, p: Punto) => void
  soltarDocumentoEnContacto: (docId: number, c: ContactoMatriz, p: Punto) => void
  quitarRelacion: (r: Relacion) => void
  menuEstado: (el: HTMLElement, docs: DocEspacio[]) => void
  menuEtiquetas: (el: HTMLElement, docs: DocEspacio[]) => void
  editarContactos: (ids: number[]) => void
  cambiarContactos: (ids: number[], cambio: CambioContactos & { destacar?: boolean }, texto: string) => void
  moverAOrganizacion: (ids: number[], nombre: string, siglas: string) => void
}

export interface Ctx {
  datos: DatosMatriz
  documentos: DocEspacio[]
  contactoPorId: Map<number, ContactoMatriz>
  docPorId: Map<number, DocEspacio>
  recibido: Map<number, FilaMatriz[]>
  arrastre: Arrastre
  setArrastre: (a: Arrastre) => void
  armado: Armado
  setArmado: (a: Armado) => void
  foco: Foco
  setFoco: (f: Foco) => void
  angosto: boolean
  acciones: Acciones
}

const CLAVE_SPLIT = 'qillqa_espacio_split'
const leerSplit = (): number => {
  try {
    const n = Number(localStorage.getItem(CLAVE_SPLIT))
    return n >= 30 && n <= 70 ? n : 52
  } catch {
    return 52
  }
}

export default function EspacioSeguimiento({ alAbrir, alCambiar }: {
  /** Abre el documento (el mismo camino que la bandeja). */
  alAbrir: (documentoId: number) => void
  /** Algo cambió desde aquí (estado, etiquetas): la bandeja de arriba vuelve a leer. */
  alCambiar?: () => void
}) {
  const tema = useTheme()
  const angosto = useMediaQuery(tema.breakpoints.down('md'))
  const [datos, setDatos] = useState<DatosMatriz | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState<{ texto: string; deshacer?: () => void } | null>(null)
  const [arrastre, setArrastre] = useState<Arrastre>(null)
  const [armado, setArmadoCrudo] = useState<Armado>(null)
  const [foco, setFoco] = useState<Foco>(null)
  const [lado, setLado] = useState<'documentos' | 'contactos'>('documentos')
  const [split, setSplit] = useState(leerSplit)
  const contenedor = useRef<HTMLDivElement | null>(null)
  // Menús y diálogos que se abren desde cualquiera de los dos lados.
  const [menuDestino, setMenuDestino] = useState<{ p: Punto; doc: DocEspacio; ids: number[] } | null>(null)
  const [menuRelacion, setMenuRelacion] = useState<{ p: Punto; origen: number; destino: DocEspacio } | null>(null)
  const [menuEstado, setMenuEstado] = useState<{ el: HTMLElement; docs: DocEspacio[] } | null>(null)
  const [menuEtiquetas, setMenuEtiquetas] = useState<{ el: HTMLElement; docs: DocEspacio[] } | null>(null)
  const [eligiendo, setEligiendo] = useState<FilaMatriz | null>(null)
  const [editando, setEditando] = useState<number[] | null>(null)

  const cargar = useCallback(async () => {
    setCargando(true)
    try {
      setDatos(await api<DatosMatriz>('/api/matriz'))
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo leer el seguimiento.')
    } finally {
      setCargando(false)
    }
  }, [])
  useEffect(() => { void cargar() }, [cargar])
  useEffect(() => alCambiarDocumentos(() => void cargar()), [cargar])

  const huboCambio = (documentos = false) => {
    if (documentos) {
      avisarCambioDocumentos()
      alCambiar?.()
    }
    void cargar()
  }
  const fallo = (e: unknown, texto: string) => setError(e instanceof Error ? e.message : texto)

  // En el celular se ve un lado a la vez: relacionar tocando pasa al otro lado.
  const setArmado = (a: Armado) => {
    setArmadoCrudo(a)
    if (angosto && a) setLado(a.tipo === 'destino' ? 'contactos' : 'documentos')
  }

  const documentos = useMemo(() => documentosDe(datos?.filas ?? []), [datos])
  const contactoPorId = useMemo(() => new Map((datos?.contactos ?? []).map((c) => [c.id, c])), [datos])
  const docPorId = useMemo(() => new Map(documentos.map((d) => [d.id, d])), [documentos])
  const recibido = useMemo(() => recibidoPor(datos?.filas ?? []), [datos])

  // --- Acciones -------------------------------------------------------------------------------------------------------
  const guardarVinculo = async (fila: FilaMatriz, personas: number[]) => {
    await api('/api/matriz/vinculo', { method: 'PUT', body: JSON.stringify({ documento_id: fila.documento_id, clave: fila.clave, personas }) })
  }
  const nombres = (ids: number[]) => ids.map((i) => contactoPorId.get(i)?.nombre ?? '').filter(Boolean).join(', ')

  const vincular = async (fila: FilaMatriz, ids: number[], exactos = false) => {
    const antes = fila.vinculado_a_mano ? fila.personas : []
    const nuevos = exactos ? ids : vinculoNuevo(fila, ids)
    try {
      await guardarVinculo(fila, nuevos)
      setArmadoCrudo(null)
      setAviso({
        texto: nuevos.length ? `${fila.tipo_nombre} ${numeroCorto(fila)}: ${nombres(nuevos)}.` : 'Se quitó el vínculo.',
        deshacer: () => void guardarVinculo(fila, antes).then(() => cargar(), (e) => fallo(e, 'No se pudo deshacer.')),
      })
      void cargar()
    } catch (e) {
      fallo(e, 'No se pudo relacionar.')
    }
  }

  const relacionarDocs = async (origen: number, destino: number, tipo: 'relacionado' | 'responde') => {
    setMenuRelacion(null)
    setArmadoCrudo(null)
    try {
      await api(`/api/documentos/${origen}/relaciones`, { method: 'POST', body: JSON.stringify({ destino_id: destino, tipo, nota: '' }) })
      const a = docPorId.get(origen), b = docPorId.get(destino)
      setAviso({ texto: `${a ? numeroCorto(a) : ''} ${tipo === 'responde' ? 'responde a' : 'relacionado con'} ${b ? numeroCorto(b) : ''}.` })
      huboCambio(true)
    } catch (e) {
      fallo(e, 'No se pudo relacionar.')
    }
  }

  const cambiarContactos = async (ids: number[], cambio: CambioContactos & { destacar?: boolean }, texto: string, deshacer?: () => void) => {
    if (!ids.length || !Object.keys(cambio).length) return
    try {
      const r = await api<{ cambian: number }>('/api/directorio/personas/masivo', { method: 'POST', body: JSON.stringify({ ids, ...cambio, simular: false }) })
      setAviso({ texto: r.cambian ? texto : 'No había nada que cambiar.', deshacer })
      void cargar()
    } catch (e) {
      fallo(e, 'No se pudo guardar en Contactos.')
    }
  }

  const acciones: Acciones = {
    abrir: alAbrir,
    vincular: (fila, ids) => void vincular(fila, ids),
    quitarContacto: (fila, id) => void vincular(fila, fila.personas.filter((x) => x !== id), true),
    elegirContactos: (fila) => setEligiendo(fila),
    soltarContactos: (doc, ids, p) => {
      const destino = destinoPara(doc, ids.length === 1 ? contactoPorId.get(ids[0]) ?? null : null)
      if (destino) void vincular(destino, ids)
      else setMenuDestino({ p, doc, ids })
    },
    soltarDocumentoEnDoc: (origen, destino, p) => {
      if (origen !== destino.id) setMenuRelacion({ p, origen, destino })
    },
    soltarDocumentoEnContacto: (docId, c, p) => {
      const doc = docPorId.get(docId)
      if (!doc) return
      const destino = destinoPara(doc, c)
      if (destino) void vincular(destino, [c.id])
      else setMenuDestino({ p, doc, ids: [c.id] })
    },
    quitarRelacion: (r) => {
      void api(`/api/documentos/${r.origen_id}/relaciones/${r.id}`, { method: 'DELETE' })
        .then(() => {
          setAviso({ texto: 'Se quitó la relación.', deshacer: () => void relacionarDocs(r.origen_id, r.destino_id, r.tipo) })
          huboCambio(true)
        }, (e) => fallo(e, 'No se pudo quitar la relación.'))
    },
    menuEstado: (el, docs) => setMenuEstado({ el, docs }),
    menuEtiquetas: (el, docs) => setMenuEtiquetas({ el, docs }),
    editarContactos: (ids) => setEditando(ids),
    cambiarContactos: (ids, cambio, texto) => void cambiarContactos(ids, cambio, texto),
    moverAOrganizacion: (ids, nombre, siglas) => {
      const mover = ids.filter((i) => {
        const c = contactoPorId.get(i)
        return c && (c.organizacion !== nombre || c.siglas !== siglas)
      })
      if (!mover.length) return
      // Deshacer: cada uno vuelve a la organización que tenía.
      const antes = new Map<string, number[]>()
      mover.forEach((i) => {
        const c = contactoPorId.get(i)!
        const k = JSON.stringify([c.organizacion, c.siglas])
        antes.set(k, [...(antes.get(k) ?? []), i])
      })
      const deshacer = () => {
        void Promise.all([...antes].map(([k, grupo]) => {
          const [o, s] = JSON.parse(k) as [string, string]
          return api('/api/directorio/personas/masivo', { method: 'POST', body: JSON.stringify({ ids: grupo, organizacion: o, organizacion_siglas: s, simular: false }) })
        })).then(() => cargar(), (e) => fallo(e, 'No se pudo deshacer.'))
      }
      void cambiarContactos(mover, { organizacion: nombre, organizacion_siglas: siglas },
        `${mover.length === 1 ? nombres(mover) : `${mover.length} contactos`} ahora en ${siglas || nombre}.`, deshacer)
    },
  }

  const cambiarEstado = async (docs: DocEspacio[], destino: string) => {
    setMenuEstado(null)
    const aplicables = docs.filter((d) => d.transiciones.includes(destino))
    const fallidos: string[] = []
    for (const d of aplicables) {
      try {
        await api(`/api/documentos/${d.id}/estado`, { method: 'PUT', body: JSON.stringify({ estado: destino, comentario: '' }) })
      } catch (e) {
        fallidos.push(`${numeroCorto(d)}: ${e instanceof Error ? e.message : 'no se pudo'}`)
      }
    }
    if (fallidos.length) setError(fallidos.join(' · '))
    else setAviso({ texto: `${aplicables.length === 1 ? numeroCorto(aplicables[0]) : `${aplicables.length} documentos`} pasaron a «${ETIQUETA_ESTADO[destino] ?? destino}».` })
    huboCambio(true)
  }

  const etiquetarLote = async (docs: DocEspacio[], etiqueta: number, poner: boolean) => {
    try {
      for (const d of docs) {
        const nuevas = poner ? [...new Set([...d.etiquetas, etiqueta])] : d.etiquetas.filter((x) => x !== etiqueta)
        if (nuevas.length !== d.etiquetas.length) {
          await api(`/api/documentos/${d.id}/etiquetas`, { method: 'PUT', body: JSON.stringify({ etiquetas: nuevas }) })
        }
      }
      setMenuEtiquetas((m) => (m ? { ...m, docs: m.docs.map((d) => ({ ...d, etiquetas: poner ? [...new Set([...d.etiquetas, etiqueta])] : d.etiquetas.filter((x) => x !== etiqueta) })) } : m))
      huboCambio(true)
    } catch (e) {
      fallo(e, 'No se pudieron guardar las etiquetas.')
    }
  }

  // --- El divisor del split -------------------------------------------------------------------------------------------
  const arrastrarDivisor = (e: React.PointerEvent) => {
    const caja = contenedor.current?.getBoundingClientRect()
    if (!caja) return
    e.preventDefault()
    const mover = (ev: PointerEvent) => {
      const n = Math.min(70, Math.max(30, ((ev.clientX - caja.left) / caja.width) * 100))
      setSplit(n)
    }
    const soltar = () => {
      window.removeEventListener('pointermove', mover)
      window.removeEventListener('pointerup', soltar)
      setSplit((n) => {
        try { localStorage.setItem(CLAVE_SPLIT, String(Math.round(n))) } catch { /* sin almacenamiento: dura la visita */ }
        return n
      })
    }
    window.addEventListener('pointermove', mover)
    window.addEventListener('pointerup', soltar)
  }

  const ctx: Ctx | null = datos ? {
    datos, documentos, contactoPorId, docPorId, recibido, arrastre, setArrastre, armado, setArmado, foco, setFoco, angosto, acciones,
  } : null

  const panel = (hijo: ReactNode) => (
    <Box sx={{ border: 1, borderColor: 'divider', borderRadius: 2, bgcolor: 'background.paper', overflow: 'hidden', display: 'flex', flexDirection: 'column',
      height: { md: 'calc(100dvh - 150px)' }, minHeight: { md: 520 }, minWidth: 0 }}>
      {hijo}
    </Box>
  )

  const estadosPosibles = menuEstado
    ? [...new Set(menuEstado.docs.flatMap((d) => d.transiciones))].filter((t) => SIN_MOTIVO.has(t))
    : []

  return (
    <Box component="section" id="seguimiento-envios" aria-label="Seguimiento de envíos" sx={{ mt: 3, pt: 2.5, borderTop: 1, borderColor: 'divider', scrollMarginTop: 64 }}>
      <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1, mb: 1.25 }}>
        <Box sx={{ flexGrow: 1, minWidth: 0 }}>
          <Typography component="h2" sx={{ fontWeight: 600, fontSize: { xs: 16, sm: 20 } }}>Seguimiento de envíos</Typography>
          <Typography variant="body2" color="text.secondary">
            {angosto ? 'Toque «Relacionar» en un destinatario y luego el contacto.'
              : 'Arrastre un contacto sobre un destinatario, o un documento sobre otro. También puede tocar «Relacionar».'}
          </Typography>
        </Box>
        <Tooltip title="Volver a leer">
          <span><IconButton aria-label="Volver a leer" onClick={() => void cargar()} disabled={cargando}>
            {cargando ? <CircularProgress size={18} /> : <RefreshIcon fontSize="small" />}
          </IconButton></span>
        </Tooltip>
      </Box>

      {!ctx ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          {cargando ? <CircularProgress size={26} /> : <Typography variant="body2" color="text.secondary">{error || 'Sin datos.'}</Typography>}
        </Box>
      ) : angosto ? (
        <>
          <ToggleButtonGroup size="small" exclusive fullWidth value={lado} onChange={(_, v) => v && setLado(v)} sx={{ mb: 1.25 }}>
            <ToggleButton value="documentos" sx={{ textTransform: 'none' }}>Documentos</ToggleButton>
            <ToggleButton value="contactos" sx={{ textTransform: 'none' }}>Contactos</ToggleButton>
          </ToggleButtonGroup>
          {panel(lado === 'documentos' ? <PanelDocumentos ctx={ctx} alVerContactos={() => setLado('contactos')} />
            : <PanelContactos ctx={ctx} alVerDocumentos={() => setLado('documentos')} />)}
        </>
      ) : (
        <Box ref={contenedor} sx={{ display: 'flex', alignItems: 'stretch', minWidth: 0 }}>
          <Box sx={{ width: `${split}%`, minWidth: 0 }}>{panel(<PanelDocumentos ctx={ctx} />)}</Box>
          <Box role="separator" aria-orientation="vertical" aria-label="Cambiar el ancho de los lados" onPointerDown={arrastrarDivisor}
            onDoubleClick={() => { setSplit(52); try { localStorage.removeItem(CLAVE_SPLIT) } catch { /* nada */ } }}
            sx={{ width: 14, flexShrink: 0, cursor: 'col-resize', display: 'flex', alignItems: 'center', justifyContent: 'center',
              '&:hover > span, &:active > span': { bgcolor: 'text.secondary' } }}>
            <Box component="span" sx={{ width: 3, height: 40, borderRadius: 2, bgcolor: 'divider', transition: 'background-color .15s' }} />
          </Box>
          <Box sx={{ flex: 1, minWidth: 0 }}>{panel(<PanelContactos ctx={ctx} />)}</Box>
        </Box>
      )}

      {/* Un contacto soltado sobre un documento de varios destinatarios: ¿a cuál? */}
      <Menu open={menuDestino !== null} onClose={() => setMenuDestino(null)} anchorReference="anchorPosition"
        anchorPosition={menuDestino ? { top: menuDestino.p.y, left: menuDestino.p.x } : undefined}>
        <MenuItem disabled dense><ListItemText primary={`¿A qué destinatario de ${menuDestino ? numeroCorto(menuDestino.doc) : ''}?`} /></MenuItem>
        <Divider />
        {menuDestino?.doc.destinos.map((f) => (
          <MenuItem key={f.id} onClick={() => { const m = menuDestino; setMenuDestino(null); void vincular(f, m.ids) }}>
            <ListItemText primary={f.destinatario || 'A la organización'} secondary={[f.siglas || f.organizacion, f.personas.length ? `con ${nombres(f.personas)}` : ''].filter(Boolean).join(' · ')} />
          </MenuItem>
        ))}
      </Menu>

      {/* Un documento soltado sobre otro. */}
      <Menu open={menuRelacion !== null} onClose={() => setMenuRelacion(null)} anchorReference="anchorPosition"
        anchorPosition={menuRelacion ? { top: menuRelacion.p.y, left: menuRelacion.p.x } : undefined}>
        {menuRelacion && (() => {
          const a = docPorId.get(menuRelacion.origen)
          const b = menuRelacion.destino
          return [
            <MenuItem key="rel" onClick={() => void relacionarDocs(menuRelacion.origen, b.id, 'relacionado')}>
              {`${a ? numeroCorto(a) : ''} relacionado con ${numeroCorto(b)}`}
            </MenuItem>,
            <MenuItem key="res" onClick={() => void relacionarDocs(menuRelacion.origen, b.id, 'responde')}>
              {`${a ? numeroCorto(a) : ''} responde a ${numeroCorto(b)}`}
            </MenuItem>,
            <MenuItem key="res2" onClick={() => void relacionarDocs(b.id, menuRelacion.origen, 'responde')}>
              {`${numeroCorto(b)} responde a ${a ? numeroCorto(a) : ''}`}
            </MenuItem>,
          ]
        })()}
      </Menu>

      <Menu anchorEl={menuEstado?.el ?? null} open={menuEstado !== null} onClose={() => setMenuEstado(null)}>
        <MenuItem disabled dense>
          <ListItemText primary={menuEstado?.docs.length === 1 ? `Estado: ${ETIQUETA_ESTADO[menuEstado.docs[0].estado] ?? ''}` : `${menuEstado?.docs.length ?? 0} documentos`} />
        </MenuItem>
        <Divider />
        {estadosPosibles.map((t) => (
          <MenuItem key={t} onClick={() => void cambiarEstado(menuEstado!.docs, t)}>Pasar a «{ETIQUETA_ESTADO[t] ?? t}»</MenuItem>
        ))}
        {menuEstado && !estadosPosibles.length && <MenuItem dense disabled>Nada que cambiar desde aquí</MenuItem>}
        {menuEstado?.docs.length === 1 && (
          <MenuItem onClick={() => { const d = menuEstado.docs[0]; setMenuEstado(null); alAbrir(d.id) }}>Abrir (cargo, firma, observar)</MenuItem>
        )}
      </Menu>

      {menuEtiquetas && menuEtiquetas.docs.length === 1 && (
        <MenuEtiquetasDocumento ancla={menuEtiquetas.el} documentoId={menuEtiquetas.docs[0].id} ids={menuEtiquetas.docs[0].etiquetas}
          alCerrar={() => { setMenuEtiquetas(null); huboCambio(true) }}
          alCambiar={(ids) => setMenuEtiquetas((m) => (m ? { ...m, docs: [{ ...m.docs[0], etiquetas: ids }] } : m))} />
      )}
      {menuEtiquetas && menuEtiquetas.docs.length > 1 && (
        <MenuEtiquetasLote ancla={menuEtiquetas.el} documentos={menuEtiquetas.docs} alCerrar={() => setMenuEtiquetas(null)}
          alCambiar={(e, poner) => void etiquetarLote(menuEtiquetas.docs, e, poner)} />
      )}

      <DialogoElegirContactos fila={eligiendo} contactos={datos?.contactos ?? []} alCerrar={() => setEligiendo(null)}
        alElegir={(ids) => { const f = eligiendo; setEligiendo(null); if (f) void vincular(f, ids, true) }} />
      <DialogoEditarContactos ids={editando} contactos={datos?.contactos ?? []} alCerrar={() => setEditando(null)}
        alGuardar={(cambio) => {
          const ids = editando ?? []
          setEditando(null)
          void cambiarContactos(ids, cambio, ids.length === 1 ? `Se guardó ${nombres(ids)}.` : `Se guardaron ${ids.length} contactos.`)
        }} />

      <Snackbar open={aviso !== null} autoHideDuration={6000} onClose={() => setAviso(null)} message={aviso?.texto}
        action={aviso?.deshacer ? <Button color="inherit" size="small" onClick={() => { aviso.deshacer?.(); setAviso(null) }}>Deshacer</Button> : undefined} />
      <Snackbar open={error !== ''} autoHideDuration={7000} onClose={() => setError('')} message={error}
        ContentProps={{ sx: { bgcolor: PALETA.error, color: '#fff' } }} />
    </Box>
  )
}
