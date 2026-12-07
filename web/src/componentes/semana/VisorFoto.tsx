/**
 * VISOR de las fotos de la semana (2026-10-06): la foto grande y, al lado (debajo
 * en el celular), lo que el informe usa de ella —pie, actividad, estado, si va
 * en el informe, la franja del recorte en las verticales— y sus relaciones con
 * pedidos e instituciones. ←/→ pasan de foto (dentro de lo que se estaba viendo),
 * Esc cierra. Cada cambio se guarda solo (los textos, al salir del campo) por el
 * lote de una foto, que no pisa las demás claves.
 *
 * No reutiliza el visor de la Fototeca: aquel edita la ficha de la Fototeca
 * (título, personas, álbum…) y este, la fila de la semana que lee el generador.
 */
import { useEffect, useMemo, useState } from 'react'
import { useEntidades } from './entidades'
import Dialog from '@mui/material/Dialog'
import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import Typography from '@mui/material/Typography'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import Autocomplete from '@mui/material/Autocomplete'
import Chip from '@mui/material/Chip'
import Button from '@mui/material/Button'
import Switch from '@mui/material/Switch'
import FormControlLabel from '@mui/material/FormControlLabel'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import CircularProgress from '@mui/material/CircularProgress'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import CloseIcon from '@mui/icons-material/Close'
import ChevronLeftIcon from '@mui/icons-material/ChevronLeft'
import ChevronRightIcon from '@mui/icons-material/ChevronRight'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import PhotoLibraryOutlinedIcon from '@mui/icons-material/PhotoLibraryOutlined'
import SwapHorizIcon from '@mui/icons-material/SwapHoriz'
import ButtonBase from '@mui/material/ButtonBase'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import Miniatura from './MiniaturaFoto'
import { Link as EnlaceRuta } from 'react-router'
import { type Datos, type SemanaDetalle, type Vocabularios, lista, texto } from './modelo'
import { type Lote, actividadesOrdenadas, porMomento, aFotoS, rutaMiniatura, rutaVista } from './fotosSemana'
import { Desplazable, PALETA } from '@qillqa/tiqsi'
import { traerImagen } from '../qillqasqa/apoyo'

const ESTADOS: [string, string][] = [['publica', 'Pública'], ['reservada', 'Reservada'], ['revisar', 'Por revisar']]

/** Dónde cae la franja que se conserva (0 arriba o a la izquierda, 1 abajo o a la derecha): los tres nombres de
 *  siempre o el número que deja el arrastre (lib/fotos.py::fraccion del generador lee lo mismo). */
export function fraccionRecorte(v: unknown): number {
  const t = texto(v)
  if (t === 'arriba' || t === 'izquierda') return 0
  if (t === 'abajo' || t === 'derecha') return 1
  const n = Number(t)
  return t !== '' && Number.isFinite(n) ? Math.min(1, Math.max(0, n)) : 0.5
}

/** La foto con el recorte 3:2 de la galería a la vista: lo que queda fuera, oscurecido. Desde el 2026-10-22 (Edison:
 *  «que el recorte me dé más autonomía: no solo tres opciones; poder arrastrarlo, sin reducir el tamaño, para mayor
 *  precisión») la franja clara se arrastra con el dedo o el ratón: el tamaño no cambia, solo su lugar. En las
 *  verticales se mueve de arriba abajo; en las apaisadas más anchas que 3:2, de un lado a otro. */
function Imagen({ semanaId, codigo, datos, alMover }: { semanaId: number; codigo: string; datos: Datos; alMover?: (eje: 'y' | 'x', f: number) => void }) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    let vivo = true
    setUrl('')
    // La miniatura (ya en memoria) mientras llega la vista de 1600 px.
    traerImagen(rutaMiniatura(semanaId, codigo)).then((u) => vivo && setUrl((x) => x || u)).catch(() => {})
    traerImagen(rutaVista(semanaId, codigo)).then((u) => vivo && setUrl(u)).catch(() => {})
    return () => {
      vivo = false
    }
  }, [semanaId, codigo])
  const ancho = Number(datos.ancho) || 0
  const alto = Number(datos.alto) || 0
  const proporcion = ancho && alto ? ancho / alto : 0
  // Qué eje se recorta para llegar a 3:2 y qué parte de él se conserva.
  const eje: 'y' | 'x' | null = !proporcion ? null : proporcion < 1.5 ? 'y' : proporcion > 1.5 + 0.01 ? 'x' : null
  const franja = eje === 'y' ? Math.min(1, (2 / 3) * proporcion) : eje === 'x' ? Math.min(1, 1.5 / proporcion) : 1
  const guardada = fraccionRecorte(eje === 'x' ? datos.recorte_x : datos.recorte)
  const [arrastre, setArrastre] = useState<{ desde: number; inicio: number; f: number } | null>(null)
  const f = arrastre ? arrastre.f : guardada
  const libre = 1 - franja
  const inicio = libre * f
  if (!url) return <CircularProgress sx={{ color: '#fff' }} />
  const puedeMover = Boolean(alMover && eje && franja < 1)
  const tamano = (el: HTMLElement) => (eje === 'y' ? el.getBoundingClientRect().height : el.getBoundingClientRect().width)
  const punto = (e: React.PointerEvent) => (eje === 'y' ? e.clientY : e.clientX)
  const velo = { position: 'absolute', bgcolor: 'rgba(0,0,0,.5)', pointerEvents: 'none' } as const
  return (
    <Box sx={{ position: 'relative', maxWidth: '100%', maxHeight: '100%', aspectRatio: proporcion ? `${ancho} / ${alto}` : undefined, height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <img src={url} alt={texto(datos.pie) || codigo} draggable={false} style={{ maxWidth: '100%', maxHeight: '100%', objectFit: 'contain', display: 'block' }} />
      {eje && franja < 1 && (
        <>
          {eje === 'y' ? (
            <>
              <Box title="Fuera del recorte de la galería" sx={{ ...velo, left: 0, right: 0, top: 0, height: `${inicio * 100}%` }} />
              <Box title="Fuera del recorte de la galería" sx={{ ...velo, left: 0, right: 0, bottom: 0, height: `${(libre - inicio) * 100}%` }} />
            </>
          ) : (
            <>
              <Box title="Fuera del recorte de la galería" sx={{ ...velo, top: 0, bottom: 0, left: 0, width: `${inicio * 100}%` }} />
              <Box title="Fuera del recorte de la galería" sx={{ ...velo, top: 0, bottom: 0, right: 0, width: `${(libre - inicio) * 100}%` }} />
            </>
          )}
          {puedeMover && (
            <Box
              role="slider"
              aria-label="Mover el recorte"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(f * 100)}
              tabIndex={0}
              title="Arrastre para mover el recorte"
              onPointerDown={(e) => {
                e.preventDefault()
                ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
                setArrastre({ desde: punto(e), inicio: f, f })
              }}
              onPointerMove={(e) => {
                if (!arrastre) return
                const total = tamano(e.currentTarget.parentElement as HTMLElement)
                const delta = libre > 0 && total > 0 ? (punto(e) - arrastre.desde) / (total * libre) : 0
                setArrastre({ ...arrastre, f: Math.min(1, Math.max(0, arrastre.inicio + delta)) })
              }}
              onPointerUp={() => {
                if (!arrastre) return
                const final = Math.round(arrastre.f * 1000) / 1000
                setArrastre(null)
                if (final !== guardada) alMover?.(eje!, final)
              }}
              onPointerCancel={() => setArrastre(null)}
              onKeyDown={(e) => {
                const paso = e.shiftKey ? 0.1 : 0.02
                const mas = eje === 'y' ? e.key === 'ArrowDown' : e.key === 'ArrowRight'
                const menos = eje === 'y' ? e.key === 'ArrowUp' : e.key === 'ArrowLeft'
                if (!mas && !menos) return
                e.preventDefault()
                e.stopPropagation()
                alMover?.(eje!, Math.round(Math.min(1, Math.max(0, guardada + (mas ? paso : -paso))) * 1000) / 1000)
              }}
              sx={{
                position: 'absolute', touchAction: 'none', cursor: eje === 'y' ? 'ns-resize' : 'ew-resize',
                outline: '2px solid rgba(255,255,255,.85)', outlineOffset: -2, borderRadius: 0.5,
                ...(eje === 'y' ? { left: 0, right: 0, top: `${inicio * 100}%`, height: `${franja * 100}%` } : { top: 0, bottom: 0, left: `${inicio * 100}%`, width: `${franja * 100}%` }),
                '&:focus-visible': { outlineColor: PALETA.dorado },
              }}
            />
          )}
        </>
      )}
    </Box>
  )
}

interface Props {
  s: SemanaDetalle
  voc: Vocabularios
  /** Las fotos que se estaban viendo al abrir (←/→ recorre estas). */
  codigos: string[]
  indice: number | null
  alCambiarIndice: (i: number | null) => void
  cambiar: (codigos: string[], lote: Lote) => Promise<void>
  quitar: (codigo: string) => Promise<void>
  /** Poner otra foto en el lugar de esta en el informe (2026-10-22). */
  reemplazar?: (antes: string, despues: string) => Promise<void>
}

export default function VisorFoto({ s, voc, codigos, indice, alCambiarIndice, cambiar, quitar, reemplazar }: Props) {
  const [eligiendo, setEligiendo] = useState(false)
  const tema = useTheme()
  const angosta = useMediaQuery(tema.breakpoints.down('md'))
  const codigo = indice !== null ? codigos[indice] : null
  const fila = codigo ? s.fotos.find((f) => f.codigo === codigo) : undefined
  const d = fila?.datos ?? {}
  const [pie, setPie] = useState('')
  const [obs, setObs] = useState('')
  useEffect(() => {
    setPie(texto(d.pie))
    setObs(texto(d.observaciones))
  }, [codigo, d.pie, d.observaciones]) // eslint-disable-line react-hooks/exhaustive-deps

  const actividades = useMemo(() => actividadesOrdenadas(s), [s])
  const opcionesPedido = useMemo(() => s.pedidos.map((p) => p.codigo), [s.pedidos])
  const textoPedido = useMemo(() => Object.fromEntries(s.pedidos.map((p) => [p.codigo, texto(p.datos.pedido)])), [s.pedidos])
  const instituciones = useMemo(() => [...new Set(s.pedidos.flatMap((p) => lista(p.datos.entidades)))].sort(), [s.pedidos])
  // Y las del Directorio al escribir (2026-11-12, entidades.ts).
  const entidades = useEntidades(instituciones)
  // Los pedidos de la actividad de la foto se proponen primero.
  const deSuActividad = useMemo(() => new Set(s.pedidos.filter((p) => p.datos.actividad === d.actividad).map((p) => p.codigo)), [s.pedidos, d.actividad])
  const pedidosOrdenados = useMemo(() => [...opcionesPedido].sort((a, b) => Number(deSuActividad.has(b)) - Number(deSuActividad.has(a)) || a.localeCompare(b)), [opcionesPedido, deSuActividad])

  // ←/→ entre fotos (salvo escribiendo en un campo).
  useEffect(() => {
    if (indice === null) return
    const tecla = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (t.closest('input, textarea, [contenteditable="true"], [role="combobox"]')) return
      if (e.key === 'ArrowLeft' && indice > 0) alCambiarIndice(indice - 1)
      if (e.key === 'ArrowRight' && indice < codigos.length - 1) alCambiarIndice(indice + 1)
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [indice, codigos.length, alCambiarIndice])

  if (indice === null || !codigo || !fila) return null
  const uno = (cambios: Datos) => cambiar([codigo], { cambios })
  const vertical = d.orientacion === 'vertical'
  const fototecaId = d.fototeca_id

  return (
    <Dialog open fullScreen={angosta} maxWidth={false} onClose={() => alCambiarIndice(null)}
      PaperProps={{ sx: { width: { md: '96vw' }, height: { md: '92vh' }, maxWidth: 1700, bgcolor: '#141110', display: 'flex', flexDirection: { xs: 'column', md: 'row' }, overflow: { xs: 'auto', md: 'hidden' } } }}>
      <Box sx={{ position: 'relative', flex: { md: 1 }, minWidth: 0, minHeight: { xs: '52vh', md: 0 }, height: { xs: '52vh', md: 'auto' }, display: 'flex', alignItems: 'center', justifyContent: 'center', p: { xs: 1, md: 2 } }}>
        <Imagen semanaId={s.id} codigo={codigo} datos={d} alMover={(eje, f) => void uno(eje === 'y' ? { recorte: String(f) } : { recorte_x: String(f) })} />
        <IconButton aria-label="Anterior" disabled={indice === 0} onClick={() => alCambiarIndice(indice - 1)}
          sx={{ position: 'absolute', left: 8, top: '50%', transform: 'translateY(-50%)', color: '#fff', bgcolor: 'rgba(0,0,0,.35)', '&:hover': { bgcolor: 'rgba(0,0,0,.55)' }, '&.Mui-disabled': { display: 'none' } }}>
          <ChevronLeftIcon />
        </IconButton>
        <IconButton aria-label="Siguiente" disabled={indice >= codigos.length - 1} onClick={() => alCambiarIndice(indice + 1)}
          sx={{ position: 'absolute', right: 8, top: '50%', transform: 'translateY(-50%)', color: '#fff', bgcolor: 'rgba(0,0,0,.35)', '&:hover': { bgcolor: 'rgba(0,0,0,.55)' }, '&.Mui-disabled': { display: 'none' } }}>
          <ChevronRightIcon />
        </IconButton>
        {/* 2026-10-06: sin el código; ya lo dice el título «Foto F-xxx» del panel. */}
        <Typography sx={{ position: 'absolute', left: 12, top: 10, color: 'rgba(255,255,255,.85)', fontSize: 13 }}>
          {indice + 1} de {codigos.length}
        </Typography>
        {angosta && (
          <IconButton aria-label="Cerrar" onClick={() => alCambiarIndice(null)} sx={{ position: 'absolute', right: 6, top: 4, color: '#fff' }}>
            <CloseIcon />
          </IconButton>
        )}
      </Box>
      <Desplazable sx={{ width: { md: 360 }, flexShrink: 0, bgcolor: 'background.paper', minHeight: { xs: 'auto', md: 0 } }} sxContenido={{ p: 2, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Box sx={{ display: 'flex', alignItems: 'center' }}>
          <Typography sx={{ fontWeight: 700, flex: 1 }}>Foto {codigo}</Typography>
          {!angosta && <IconButton aria-label="Cerrar" onClick={() => alCambiarIndice(null)}><CloseIcon /></IconButton>}
        </Box>
        <TextField label="Pie de foto" size="small" multiline maxRows={3} value={pie} onChange={(e) => setPie(e.target.value)}
          onBlur={() => pie !== texto(d.pie) && void uno({ pie })} helperText="Actividad y lugar, sin nombres de personas." />
        <TextField select size="small" label="Actividad" value={texto(d.actividad)} onChange={(e) => void uno({ actividad: e.target.value || null })}>
          <MenuItem value="">Sin actividad</MenuItem>
          {actividades.map((a) => <MenuItem key={a.codigo} value={a.codigo}>{a.codigo} · {texto(a.datos.titulo).slice(0, 60)}</MenuItem>)}
        </TextField>
        <Box>
          <Typography variant="caption" color="text.secondary">Estado</Typography>
          <ToggleButtonGroup exclusive fullWidth size="small" value={texto(d.estado)} onChange={(_, v) => v && void uno({ estado: v })}>
            {ESTADOS.map(([v, e]) => <ToggleButton key={v} value={v} sx={{ textTransform: 'none' }}>{e}</ToggleButton>)}
          </ToggleButtonGroup>
        </Box>
        <FormControlLabel
          control={<Switch checked={d.estado === 'publica' && Boolean(d.seleccion)} disabled={d.estado === 'reservada'}
            onChange={(e) => void uno({ seleccion: e.target.checked })} />}
          // 2026-10-06: una sola etiqueta; el interruptor desactivado y el estado «reservada» ya lo dicen.
          label="Va en el informe"
        />
        {reemplazar && d.estado === 'publica' && Boolean(d.seleccion) && (
          <Button size="small" variant="outlined" startIcon={<SwapHorizIcon />} onClick={() => setEligiendo(true)} sx={{ alignSelf: 'flex-start' }}>
            Reemplazar por otra foto
          </Button>
        )}
        {vertical && (
          <Box>
            <Typography variant="caption" color="text.secondary">Recorte 3:2 en la galería: arrastre la franja clara sobre la foto, o elija</Typography>
            <ToggleButtonGroup exclusive fullWidth size="small" value={['arriba', 'centro', 'abajo'].includes(texto(d.recorte)) || !texto(d.recorte) ? texto(d.recorte) || 'centro' : null} onChange={(_, v) => v && void uno({ recorte: v })}>
              {['arriba', 'centro', 'abajo'].map((x) => <ToggleButton key={x} value={x} sx={{ textTransform: 'none' }}>{x}</ToggleButton>)}
            </ToggleButtonGroup>
          </Box>
        )}
        <TextField select size="small" label="Tipo" value={texto(d.tipo)} onChange={(e) => void uno({ tipo: e.target.value })}>
          {voc.tipos_foto.map((t) => <MenuItem key={t} value={t}>{t}</MenuItem>)}
        </TextField>
        <Autocomplete multiple size="small" options={pedidosOrdenados} value={lista(d.pedidos)}
          onChange={(_, v) => void uno({ pedidos: v })}
          groupBy={(o) => (deSuActividad.has(o) ? 'De su actividad' : 'Otros pedidos')}
          getOptionLabel={(o) => `${o} · ${(textoPedido[o] ?? '').slice(0, 70)}`}
          renderTags={(v, props) => v.map((x, i) => <Chip size="small" label={x} title={textoPedido[x]} {...props({ index: i })} key={x} />)}
          renderInput={(p) => <TextField {...p} label="Pedidos que muestra" />} />
        <Autocomplete multiple freeSolo size="small" options={entidades.opciones} value={lista(d.instituciones)}
          onInputChange={(_, v, motivo) => { if (motivo === 'input') entidades.buscar(v) }}
          onChange={(_, v) => void uno({ instituciones: v.map((x) => x.trim()).filter(Boolean) })}
          renderTags={(v, props) => v.map((x, i) => <Chip size="small" label={x} {...props({ index: i })} key={x} />)}
          renderInput={(p) => <TextField {...p} label="Instituciones" helperText="Las de los pedidos de la semana o del Directorio; o escriba otra." />} />
        <TextField label="Observaciones internas" size="small" multiline minRows={2} value={obs} onChange={(e) => setObs(e.target.value)}
          onBlur={() => obs !== texto(d.observaciones) && void uno({ observaciones: obs || null })} helperText="Consentimiento, menores, dudas…" />
        <Typography variant="caption" color="text.secondary">
          {texto(d.origen)}{d.ancho ? ` · ${texto(d.ancho)}×${texto(d.alto)} px` : ''}
        </Typography>
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mt: 'auto' }}>
          {fototecaId ? (
            <Button size="small" component={EnlaceRuta} to={`/fototeca?vinculo=semana:${s.id}`} startIcon={<PhotoLibraryOutlinedIcon />}>En la Fototeca</Button>
          ) : (
            <Button size="small" startIcon={<PhotoLibraryOutlinedIcon />} onClick={() => void cambiar([codigo], { fototeca: true })}>Pasar a la Fototeca</Button>
          )}
          <Box sx={{ flex: 1 }} />
          <Button size="small" sx={{ color: PALETA.error }} startIcon={<DeleteOutlineIcon />} onClick={() => void quitar(codigo)}>Quitar</Button>
        </Box>
      </Desplazable>
      {/* Elegir la que entra: las de su misma actividad (y las aún sin actividad), por fecha y hora; no las reservadas. */}
      <Dialog open={eligiendo} onClose={() => setEligiendo(false)} fullWidth maxWidth="md" fullScreen={angosta}>
        <DialogTitle sx={{ pb: 1 }}>¿Qué foto va en lugar de {codigo}?</DialogTitle>
        <DialogContent dividers>
          {(() => {
            const candidatas = s.fotos.map(aFotoS)
              .filter((f) => f.codigo !== codigo && f.datos.estado !== 'reservada' && !(f.datos.estado === 'publica' && f.datos.seleccion)
                && (!f.actividad || f.actividad === texto(d.actividad)))
              .sort((a, b) => Number(Boolean(b.actividad)) - Number(Boolean(a.actividad)) || porMomento(a, b))
            if (!candidatas.length) return <Typography color="text.secondary">No hay otras fotos de esta actividad fuera del informe.</Typography>
            return (
              <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', gap: 1 }}>
                {candidatas.map((f) => (
                  <ButtonBase key={f.codigo} onClick={() => { setEligiendo(false); void reemplazar?.(codigo, f.codigo) }}
                    sx={{ display: 'block', borderRadius: 1.5, overflow: 'hidden', border: '1px solid', borderColor: 'divider', textAlign: 'left', '&:hover': { borderColor: PALETA.bordeFuerte, boxShadow: PALETA.sombra } }}>
                    <Box sx={{ aspectRatio: '3 / 2' }}><Miniatura semanaId={s.id} codigo={f.codigo} /></Box>
                    <Typography variant="caption" sx={{ display: 'block', px: 0.75, py: 0.25 }} noWrap>
                      {f.codigo}{f.actividad ? '' : ' · sin actividad'}{f.datos.estado === 'revisar' ? ' · por revisar' : ''}
                    </Typography>
                  </ButtonBase>
                ))}
              </Box>
            )
          })()}
        </DialogContent>
      </Dialog>
    </Dialog>
  )
}
