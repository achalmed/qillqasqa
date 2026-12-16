/**
 * La Mesa de revisión (2026-12-15). Edison: revisar, comparar y confirmar varios oficios antes de firmarlos y enviarlos
 * sin pedirle al asistente que muestre los PDF en el chat. Sucede a «Comparar» de la bandeja (VisorComparar, 2026-10-10).
 *
 * Una columna por documento. En una pantalla ancha van lado a lado (tres, o cuatro desde 1536 px) con la lista de todos
 * a la izquierda (una ListaCatalogo con el cotejo de cada uno); en una mediana, en pestañas; en el celular, uno a la vez
 * y se pasa deslizando. Cada columna elige qué mirar (mesaRevision.ts, `piezasDe`): el cotejo, el PDF, el firmado, lo
 * que cambió desde la versión anterior (el comparador de versiones de siempre), los cargos, el recibido al que
 * responde (su escaneo) y los eventos de la agenda. «Al lado» abre esa pieza en la columna vecina.
 *
 * Los datos: GET /api/documentos/{id}/revision (servicios/cotejo.py). Los PDF, por el visor de Tiqsi.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import Link from '@mui/material/Link'
import ListSubheader from '@mui/material/ListSubheader'
import MenuItem from '@mui/material/MenuItem'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline'
import CloseIcon from '@mui/icons-material/Close'
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline'
import RemoveIcon from '@mui/icons-material/Remove'
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked'
import VerticalSplitOutlinedIcon from '@mui/icons-material/VerticalSplitOutlined'
import { api, ListaCatalogo, PALETA, VisorPdf } from '@qillqa/tiqsi'
import { CambiosEntreVersiones, type LadoComparado } from './ComparadorVersiones'
import {
  alLado, columna, cuandoEvento, piezasDe, resumenCotejo, ROTULO_ESTADO, traer,
  type Columna, type EstadoPunto, type EventoRevision, type Revision,
} from '../mesaRevision'

type Datos = Record<number, Revision | 'error' | undefined>

const COLOR: Record<EstadoPunto, string> = { bien: 'success.main', revisar: 'warning.main', falta: 'error.main', no_aplica: 'text.disabled' }

function IconoEstado({ estado }: { estado: EstadoPunto }) {
  const sx = { fontSize: 18, color: COLOR[estado], flexShrink: 0, mt: '1px' }
  if (estado === 'bien') return <CheckCircleOutlineIcon sx={sx} />
  if (estado === 'revisar') return <ErrorOutlineIcon sx={sx} />
  if (estado === 'falta') return <RadioButtonUncheckedIcon sx={sx} />
  return <RemoveIcon sx={sx} />
}

/** El aviso que no se puede pasar por alto: el firmado no es la versión vigente. */
function AvisoFirmado({ r }: { r: Revision }) {
  const c = r.cotejo_firmado
  if (!c || c.estado !== 'distinto') return null
  return (
    <Alert severity="warning" sx={{ mb: 1 }}>
      {c.motivo}
      {c.faltan.length > 0 && <Box sx={{ mt: 0.5 }}>Solo en el vigente: «{c.faltan.join(' ')}»</Box>}
      {c.sobran.length > 0 && <Box>Solo en el firmado: «{c.sobran.join(' ')}»</Box>}
    </Alert>
  )
}

function VistaCotejo({ r }: { r: Revision }) {
  return (
    <Box sx={{ p: 1.5, overflow: 'auto', height: '100%' }}>
      <AvisoFirmado r={r} />
      {r.puntos.map((p) => (
        <Box key={p.clave} sx={{ display: 'flex', gap: 1, py: 1, borderBottom: '1px solid', borderColor: 'divider' }}>
          <IconoEstado estado={p.estado} />
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>
              {p.titulo}
              <Typography component="span" variant="caption" sx={{ color: COLOR[p.estado], ml: 1, fontWeight: 400 }}>{ROTULO_ESTADO[p.estado]}</Typography>
            </Typography>
            {p.detalle && <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: 'anywhere' }}>{p.detalle}</Typography>}
          </Box>
        </Box>
      ))}
    </Box>
  )
}

function VistaCambios({ id, versiones }: { id: number; versiones: number }) {
  const [lados, setLados] = useState<[LadoComparado, LadoComparado] | null | 'sin'>(null)
  useEffect(() => {
    let vivo = true
    setLados(null)
    if (versiones < 2) { setLados('sin'); return }
    type V = { numero_version: number; creado_en: string; usuario: string; campos: Record<string, unknown>; cuerpo: unknown }
    api<{ numero_version: number }[]>(`/api/documentos/${id}/versiones`)
      .then(async (lista) => {
        if (lista.length < 2) return 'sin' as const
        const [d, a] = await Promise.all([lista[0], lista[1]].map((v) => api<V>(`/api/documentos/${id}/versiones/${v.numero_version}`)))
        const etiqueta = (v: V) => `v${v.numero_version} · ${new Date(v.creado_en).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' })}${v.usuario ? ` · ${v.usuario}` : ''}`
        return [{ etiqueta: etiqueta(a), campos: a.campos, cuerpo: a.cuerpo }, { etiqueta: etiqueta(d), campos: d.campos, cuerpo: d.cuerpo }] as [LadoComparado, LadoComparado]
      })
      .then((x) => { if (vivo) setLados(x) })
      .catch(() => { if (vivo) setLados('sin') })
    return () => { vivo = false }
  }, [id, versiones])
  if (lados === 'sin') return <Typography variant="body2" color="text.secondary" sx={{ p: 1.5 }}>Aún no hay una versión anterior con qué compararlo.</Typography>
  return (
    <Box sx={{ p: 1.5, overflow: 'auto', height: '100%' }}>
      {lados && <Typography variant="caption" color="text.secondary" component="p" sx={{ mb: 1 }}>De {lados[0].etiqueta} a {lados[1].etiqueta}</Typography>}
      <CambiosEntreVersiones antes={lados ? lados[0] : null} despues={lados ? lados[1] : null} unaColumna />
    </Box>
  )
}

function VistaEvento({ e, presentes, alAgregar }: { e: EventoRevision; presentes: number[]; alAgregar: (ids: number[]) => void }) {
  const otros = e.documentos.filter((d) => !presentes.includes(d))
  const fila = (rotulo: string, valor: string) => (
    <Box sx={{ display: 'flex', gap: 1, py: 0.75, borderBottom: '1px solid', borderColor: 'divider' }}>
      <Typography variant="body2" color="text.secondary" sx={{ width: 72, flexShrink: 0 }}>{rotulo}</Typography>
      <Typography variant="body2" sx={{ minWidth: 0, overflowWrap: 'anywhere' }}>{valor || '—'}</Typography>
    </Box>
  )
  return (
    <Box sx={{ p: 1.5, overflow: 'auto', height: '100%' }}>
      <Typography variant="body1" sx={{ fontWeight: 600, mb: 1 }}>{e.titulo || 'Evento'}</Typography>
      {fila('Cuándo', cuandoEvento(e))}
      {fila('Lugar', e.lugar)}
      {fila('Modalidad', e.modalidad)}
      {fila('Estado', e.estado)}
      <Box sx={{ display: 'flex', gap: 1, mt: 1.5, flexWrap: 'wrap' }}>
        <Button size="small" href={`/agenda?abrir=${e.id}${e.inicio ? `&fecha=${e.inicio.slice(0, 10)}` : ''}`} target="_blank">Abrir en la agenda</Button>
        {otros.length > 0 && (
          <Button size="small" onClick={() => alAgregar(otros)}>
            Traer {otros.length === 1 ? 'el otro documento' : `los otros ${otros.length} documentos`} del evento
          </Button>
        )}
      </Box>
    </Box>
  )
}

/** Una columna: un documento y la pieza que se mira. */
function ColumnaRevision({ col, r, presentes, conLado, alVista, alLadoDe, alQuitar, alAgregar, cargar = true }: {
  col: Columna
  r: Revision | 'error' | undefined
  presentes: number[]
  conLado: boolean
  alVista: (vista: string) => void
  alLadoDe?: (vista: string) => void
  alQuitar?: () => void
  alAgregar: (ids: number[]) => void
  /** Sin cargar (el celular, lejos de la que se ve): la cabecera sí, el PDF no. */
  cargar?: boolean
}) {
  const piezas = useMemo(() => (r && r !== 'error' ? piezasDe(r) : []), [r])
  const pieza = piezas.find((p) => p.clave === col.vista) ?? piezas.find((p) => p.clave === 'pdf')
  const marco = { display: 'flex', flexDirection: 'column', minWidth: 0, minHeight: 0, height: '100%', border: '1px solid', borderColor: 'divider', borderRadius: '10px', overflow: 'hidden', bgcolor: 'background.paper' } as const
  if (r === undefined) return <Box sx={{ ...marco, alignItems: 'center', justifyContent: 'center' }}><CircularProgress size={24} /></Box>
  if (r === 'error') return <Box sx={{ ...marco, p: 2 }}><Typography variant="body2" color="text.secondary">No se pudo abrir el documento {col.doc}.</Typography></Box>
  const recibido = col.vista.startsWith('recibido:') ? r.recibidos.find((f) => `recibido:${f.id}` === col.vista) : undefined
  const evento = col.vista.startsWith('evento:') ? r.eventos.find((e) => `evento:${e.id}` === col.vista) : undefined
  const grupos = [['documento', 'Este documento'], ['relacionado', 'Relacionados']] as const
  return (
    <Box sx={marco}>
      <Box sx={{ px: 1.5, pt: 1, pb: 0.75, borderBottom: '1px solid', borderColor: 'divider' }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Typography variant="body2" noWrap sx={{ fontWeight: 600, flex: 1, minWidth: 0 }} title={r.documento.asunto}>{r.documento.numero_completo}</Typography>
          {alQuitar && <Tooltip title="Quitar de la vista"><IconButton size="small" onClick={alQuitar} aria-label="Quitar de la vista"><CloseIcon fontSize="small" /></IconButton></Tooltip>}
        </Box>
        <Typography variant="caption" color="text.secondary" noWrap component="p">{r.documento.asunto || r.documento.tipo_nombre}</Typography>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mt: 0.75 }}>
          <TextField select size="small" value={pieza?.clave ?? 'pdf'} onChange={(e) => alVista(e.target.value)} sx={{ flex: 1, minWidth: 0, '& .MuiInputBase-input': { py: 0.5, fontSize: 13 } }}
            SelectProps={{ MenuProps: { slotProps: { paper: { sx: { maxHeight: 420 } } } } }}>
            {grupos.flatMap(([g, rotulo]) => {
              const de = piezas.filter((p) => p.grupo === g)
              return de.length ? [<ListSubheader key={g} sx={{ lineHeight: '28px', fontSize: 12 }}>{rotulo}</ListSubheader>, ...de.map((p) => <MenuItem key={p.clave} value={p.clave} dense>{p.texto}</MenuItem>)] : []
            })}
          </TextField>
          {conLado && alLadoDe && piezas.length > 1 && (
            <Tooltip title="Abrir otra pieza de este documento al lado">
              <IconButton size="small" aria-label="Abrir al lado" onClick={() => alLadoDe(col.vista === 'pdf' ? (r.recibidos[0] ? `recibido:${r.recibidos[0].id}` : r.firmado_id ? 'firmado' : 'cotejo') : 'pdf')}>
                <VerticalSplitOutlinedIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          )}
        </Box>
        <Link component="button" variant="caption" underline="hover" onClick={() => alVista('cotejo')}
          sx={{ mt: 0.5, display: 'flex', alignItems: 'center', gap: 0.5, color: COLOR[r.resumen], textAlign: 'left' }}>
          <IconoEstado estado={r.resumen} />{resumenCotejo(r.puntos)}
        </Link>
      </Box>
      <Box sx={{ flex: 1, minHeight: 0 }}>
        {!cargar ? null
          : col.vista === 'cotejo' ? <VistaCotejo r={r} />
          : col.vista === 'cambios' ? <VistaCambios id={r.documento.id} versiones={r.versiones} />
          : evento ? <VistaEvento e={evento} presentes={presentes} alAgregar={alAgregar} />
          : (
            <Box sx={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
              {col.vista === 'firmado' && <Box sx={{ px: 1, pt: 1 }}><AvisoFirmado r={r} /></Box>}
              {recibido && (
                <Typography variant="caption" color="text.secondary" component="p" sx={{ px: 1.5, py: 0.75, borderBottom: '1px solid', borderColor: 'divider' }}>
                  De {[recibido.remitente, recibido.remitente_cargo].filter(Boolean).join(', ') || 'sin remitente'}
                  {recibido.fecha ? ` · ${recibido.fecha}` : ''}{recibido.asunto ? ` · ${recibido.asunto}` : ''}
                </Typography>
              )}
              <Box sx={{ flex: 1, minHeight: 0 }}>
                {pieza?.pdf
                  ? <VisorPdf ruta={pieza.pdf} version={pieza.clave} alto="100%" />
                  : <Typography variant="body2" color="text.secondary" sx={{ p: 1.5 }}>Esta pieza no tiene PDF.</Typography>}
              </Box>
            </Box>
          )}
      </Box>
    </Box>
  )
}

export default function MesaRevision({ ids: iniciales, alCerrar }: { ids: number[]; alCerrar: () => void }) {
  const tema = useTheme()
  const xl = useMediaQuery('(min-width:1536px)')
  const ancha = useMediaQuery(tema.breakpoints.up('lg'))
  const mediana = useMediaQuery(tema.breakpoints.up('md'))
  const modo: 'columnas' | 'pestanas' | 'deslizar' = ancha ? 'columnas' : mediana ? 'pestanas' : 'deslizar'
  const maximo = xl ? 4 : 3

  const [ids, setIds] = useState<number[]>(iniciales)
  const [datos, setDatos] = useState<Datos>({})
  const [columnas, setColumnas] = useState<Columna[]>(() => iniciales.slice(0, maximo).map((d) => columna(d)))
  // Fuera de las columnas (pestañas o celular): qué documento se ve y qué pieza de cada uno.
  const [actual, setActual] = useState(0)
  const [vistaDe, setVistaDe] = useState<Record<number, string>>({})

  useEffect(() => {
    for (const id of ids) {
      if (datos[id] !== undefined) continue
      api<Revision>(`/api/documentos/${id}/revision`)
        .then((r) => setDatos((d) => ({ ...d, [id]: r })))
        .catch(() => setDatos((d) => ({ ...d, [id]: 'error' })))
    }
    // Solo cuando cambian los documentos: los datos que llegan no vuelven a pedir nada.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids])

  // Si la pantalla crece (o se abrió angosta), se llenan las columnas libres con los que esperan en la lista.
  useEffect(() => {
    setColumnas((c) => ids.reduce((acc, id) => (acc.length < maximo && !acc.some((x) => x.doc === id) ? [...acc, columna(id)] : acc), c))
    // Solo al cambiar el máximo: quitar una columna a mano no la vuelve a traer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [maximo])

  const agregar = useCallback((nuevos: number[]) => {
    setIds((v) => [...v, ...nuevos.filter((n) => !v.includes(n))])
    setColumnas((c) => nuevos.reduce((acc, n) => traer(acc, n, maximo), c))
  }, [maximo])

  const items = ids.map((id) => {
    const r = datos[id]
    const listo = r && r !== 'error' ? r : null
    return {
      clave: String(id),
      titulo: listo ? listo.documento.numero_completo : `Documento ${id}`,
      // El número es largo: va solo en la línea de arriba, y el cotejo con el asunto debajo (sin dato a la derecha).
      descripcion: listo ? `${resumenCotejo(listo.puntos)} · ${listo.documento.asunto}` : r === 'error' ? 'No se pudo abrir' : 'Cargando…',
      activo: modo === 'columnas' ? columnas.some((c) => c.doc === id) : ids[actual] === id,
    }
  })

  const deslizable = useRef<HTMLDivElement>(null)
  const alDeslizar = () => {
    const el = deslizable.current
    if (el) setActual(Math.round(el.scrollLeft / Math.max(el.clientWidth, 1)))
  }

  const columnaSola = (i: number, cargar = true) => {
    const doc = ids[i]
    const col: Columna = { clave: `s${doc}`, doc, vista: vistaDe[doc] ?? 'pdf' }
    return (
      <ColumnaRevision col={col} r={datos[doc]} presentes={ids} conLado={false} cargar={cargar}
        alVista={(v) => setVistaDe((x) => ({ ...x, [doc]: v }))} alAgregar={agregar} />
    )
  }

  return (
    <Dialog open fullScreen onClose={alCerrar}>
      <DialogTitle sx={{ display: 'flex', alignItems: 'baseline', gap: 1 }}>
        Mesa de revisión
        <Typography component="span" variant="body2" color="text.secondary">
          {modo === 'deslizar' && ids.length > 1 ? `${actual + 1} de ${ids.length}` : `${ids.length} ${ids.length === 1 ? 'documento' : 'documentos'}`}
        </Typography>
      </DialogTitle>
      <Box sx={{ flex: 1, minHeight: 0, display: 'flex', bgcolor: PALETA.superficieTenue }}>
        {modo === 'columnas' && ids.length > 1 && (
          <Box sx={{ width: 280, flexShrink: 0, overflow: 'auto', p: 1, borderRight: '1px solid', borderColor: 'divider', bgcolor: 'background.paper' }}>
            <ListaCatalogo compacto items={items} buscar={ids.length > 8}
              alElegir={(it) => setColumnas((c) => traer(c, Number(it.clave), maximo))} />
          </Box>
        )}
        {modo === 'columnas' && (
          <Box sx={{ flex: 1, minWidth: 0, p: 1, display: 'grid', gap: 1, gridTemplateColumns: `repeat(${Math.max(Math.min(columnas.length, maximo), 1)}, minmax(0, 1fr))` }}>
            {columnas.slice(0, maximo).map((c, i) => (
              <ColumnaRevision key={c.clave} col={c} r={datos[c.doc]} presentes={ids} conLado
                alVista={(v) => setColumnas((cs) => cs.map((x) => (x.clave === c.clave ? { ...x, vista: v } : x)))}
                alLadoDe={(v) => setColumnas((cs) => alLado(cs, i, columna(c.doc, v), maximo))}
                alQuitar={columnas.length > 1 ? () => setColumnas((cs) => cs.filter((x) => x.clave !== c.clave)) : undefined}
                alAgregar={agregar} />
            ))}
          </Box>
        )}
        {modo === 'pestanas' && (
          <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
            {ids.length > 1 && (
              <Tabs value={Math.min(actual, ids.length - 1)} onChange={(_, v) => setActual(v)} variant="scrollable" scrollButtons="auto"
                sx={{ bgcolor: 'background.paper', borderBottom: '1px solid', borderColor: 'divider', minHeight: 40 }}>
                {items.map((it) => <Tab key={it.clave} label={it.titulo} sx={{ minHeight: 40, textTransform: 'none' }} />)}
              </Tabs>
            )}
            <Box sx={{ flex: 1, minHeight: 0, p: 1 }}>{columnaSola(Math.min(actual, ids.length - 1))}</Box>
          </Box>
        )}
        {modo === 'deslizar' && (
          <Box ref={deslizable} onScroll={alDeslizar}
            sx={{ flex: 1, minWidth: 0, display: 'flex', overflowX: 'auto', overflowY: 'hidden', scrollSnapType: 'x mandatory', scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' } }}>
            {ids.map((id, i) => (
              <Box key={id} sx={{ flex: '0 0 100%', scrollSnapAlign: 'start', minWidth: 0, p: 0.5 }}>
                {columnaSola(i, Math.abs(i - actual) <= 1)}
              </Box>
            ))}
          </Box>
        )}
      </Box>
    </Dialog>
  )
}
