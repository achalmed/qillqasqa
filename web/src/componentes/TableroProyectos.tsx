/**
 * EL TABLERO DE LOS PROYECTOS DE LEY (2026-12-13): el camino entero de izquierda a derecha, una columna por etapa con
 * su cuenta. Las etapas sin proyectos no se esconden: se pliegan a un riel angosto con su nombre de canto, así el
 * camino se ve completo sin gastar pantalla, y siguen siendo destino al arrastrar.
 *
 * Una tarjeta se arrastra a otra etapa para cambiar el estado del proyecto (el mismo `PATCH /api/proyectos/{id}` del
 * selector «Estado» de la ficha). Solo se marcan las columnas a las que puede pasar (`etapasProyecto.ts`): presentar no
 * se hace arrastrando. Quien usa el tablero avisa con «Deshacer». Como en la Mesa de Partes, se arrastra solo con
 * puntero fino; con el dedo, cada tarjeta trae «⋮ Mover a…», y las columnas se recorren de lado.
 */
import { useState, type DragEvent, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import IconButton from '@mui/material/IconButton'
import ListSubheader from '@mui/material/ListSubheader'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import { CURVA, DURA, PALETA, entrada, imagenInclinada } from '@qillqa/tiqsi'
import { ETIQUETA_ESTADO_PROYECTO } from './qillqasqa/publico'
import { haceCuanto } from './qillqasqa/apoyo'
import { ETAPAS_TABLERO, destinosDe, motivoDeNoMover, tramoDe } from '../etapasProyecto'

const TIPO = 'text/x-proyecto-de-ley'
const QUIETO = '@media (prefers-reduced-motion: reduce)'

export interface FilaTablero {
  id: number; codigo: string; titulo: string; estado: string; numero_oficial: string; responsable: string; actualizado_en: string
  /** El avance del texto, de 0 a 100. */
  texto: number
  tareasAbiertas: number
}

/** El punto de una etapa, en neutros: hueco mientras está en el despacho, en tinta ya en el Congreso; solo lo aprobado
 *  lleva color. */
export function PuntoEtapa({ estado, tam = 8 }: { estado: string; tam?: number }) {
  const t = tramoDe(estado)
  const color = t === 'ley' ? PALETA.exito : t === 'congreso' ? 'text.primary' : PALETA.apagado
  return <Box component="span" aria-hidden sx={{ width: tam, height: tam, borderRadius: '50%', flexShrink: 0, boxSizing: 'border-box', border: '1.5px solid', borderColor: color, bgcolor: t === 'despacho' ? 'transparent' : color }} />
}

function Tarjeta({ f, orden, tinta, arrastrable, arrastrada, destinos, alAbrir, alMover, alEmpezar, alTerminar }: {
  f: FilaTablero; orden: number; arrastrable: boolean; arrastrada: boolean; destinos: string[]
  /** La pieza en tinta del tablero: el proyecto que se movió último. */
  tinta?: boolean
  alAbrir: () => void; alMover: (d: string) => void; alEmpezar: () => void; alTerminar: () => void
}) {
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const quien = f.responsable.split(/\s+/).slice(0, 2).join(' ')
  const tenue = tinta ? { color: 'inherit', opacity: 0.72 } : { color: 'text.secondary' }
  return (
    // La entrada va en la caja de fuera: su animación deja fijos la opacidad y el desplazamiento, y dentro la tarjeta
    // tiene que poder atenuarse al arrastrarla y levantarse al pasar el cursor.
    <Box sx={entrada(orden)}>
      <Box
        data-proyecto={f.id}
        draggable={arrastrable && destinos.length > 0}
        onDragStart={(ev) => {
          ev.dataTransfer.setData(TIPO, String(f.id))
          ev.dataTransfer.effectAllowed = 'move'
          imagenInclinada(ev)
          alEmpezar()
        }}
        onDragEnd={alTerminar}
        sx={{
          position: 'relative', borderRadius: '16px', border: '1px solid',
          ...(tinta ? { bgcolor: 'text.primary', color: 'background.paper', borderColor: 'transparent' } : { bgcolor: 'background.paper', borderColor: 'divider' }),
          opacity: arrastrada ? 0.35 : 1, cursor: arrastrable && destinos.length > 0 ? 'grab' : 'default',
          transition: `box-shadow ${DURA.paso}ms, border-color ${DURA.paso}ms, transform ${DURA.paso}ms, opacity ${DURA.toque}ms`,
          '&:hover': { boxShadow: PALETA.sombra, borderColor: tinta ? 'transparent' : PALETA.bordeFuerte, transform: 'translateY(-2px)' },
          '&:active': { transform: 'none' },
          [QUIETO]: { transition: 'none', '&:hover': { transform: 'none' } },
        }}
      >
        <ButtonBase onClick={alAbrir} focusRipple title={tinta ? 'El último que se movió' : undefined}
          sx={{ display: 'block', width: '100%', textAlign: 'left', borderRadius: '16px', pl: 1.75, pr: destinos.length ? 4.5 : 1.75, py: 1.5, cursor: 'inherit' }}>
          <Typography component="div" sx={{ fontSize: 12, lineHeight: 1.35, ...tenue, fontVariantNumeric: 'tabular-nums', display: 'flex', gap: 0.75, flexWrap: 'wrap' }}>
            <span>{f.codigo}</span>
            {f.numero_oficial && <><Box component="span" sx={{ opacity: 0.5 }}>·</Box><Box component="span" sx={{ color: tinta ? 'inherit' : 'text.primary', fontWeight: 600 }}>N.º {f.numero_oficial}</Box></>}
          </Typography>
          <Typography sx={{ mt: 0.5, fontSize: 14, fontWeight: 600, lineHeight: 1.4, display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden', overflowWrap: 'anywhere' }}>
            {f.titulo}
          </Typography>
          {/* Quién lo lleva y lo último que pasó, en una línea tenue. */}
          <Typography sx={{ mt: 0.75, fontSize: 12, lineHeight: 1.4, ...tenue, overflowWrap: 'anywhere' }}>
            {[quien, `movido ${haceCuanto(f.actualizado_en)}`, f.tareasAbiertas > 0 ? `${f.tareasAbiertas} ${f.tareasAbiertas === 1 ? 'tarea abierta' : 'tareas abiertas'}` : ''].filter(Boolean).join(' · ')}
          </Typography>
          {/* El avance del texto: una barra fina en tinta y su cifra. */}
          <Box sx={{ mt: 1, display: 'flex', alignItems: 'center', gap: 1 }} title={`Texto: ${f.texto} % (una parte escrita cuenta la mitad; aprobada, entera)`}>
            <Box sx={{ flex: 1, height: 4, borderRadius: 2, bgcolor: 'rgba(127, 127, 127, .3)', overflow: 'hidden' }}>
              <Box sx={{ height: '100%', width: `${Math.max(0, Math.min(100, f.texto))}%`, borderRadius: 2, bgcolor: 'currentColor', opacity: tinta ? 1 : 0.7, transition: `width ${DURA.entrada}ms ${CURVA}`, [QUIETO]: { transition: 'none' } }} />
            </Box>
            <Typography component="span" sx={{ fontSize: 12, lineHeight: 1, ...tenue, fontVariantNumeric: 'tabular-nums' }}>{f.texto} %</Typography>
          </Box>
        </ButtonBase>
        {destinos.length > 0 && (
          <>
            <IconButton size="small" aria-label={`Mover ${f.codigo} a otra etapa`} onClick={(ev) => setAncla(ev.currentTarget)}
              sx={{ position: 'absolute', top: 6, right: 6, width: 28, height: 28, color: tinta ? 'inherit' : 'text.secondary', '@media (pointer: coarse)': { width: 40, height: 40, top: 0, right: 0 } }}>
              <MoreVertIcon sx={{ fontSize: 18 }} />
            </IconButton>
            <Menu anchorEl={ancla} open={ancla !== null} onClose={() => setAncla(null)} slotProps={{ paper: { sx: { borderRadius: 2.5, minWidth: 220 } } }}>
              <ListSubheader sx={{ lineHeight: '32px', fontSize: 12, bgcolor: 'transparent' }}>Mover a</ListSubheader>
              {destinos.map((d) => (
                <MenuItem key={d} dense onClick={() => { setAncla(null); alMover(d) }} sx={{ gap: 1 }}>
                  <PuntoEtapa estado={d} />{ETIQUETA_ESTADO_PROYECTO[d] ?? d}
                </MenuItem>
              ))}
            </Menu>
          </>
        )}
      </Box>
    </Box>
  )
}

type EstadoColumna = 'reposo' | 'destino' | 'sobre' | 'cerrada'

function Columna({ etapa, n, plegada, estado, motivo, children, ...zona }: {
  etapa: string; n: number; plegada: boolean; estado: EstadoColumna; motivo?: string; children?: ReactNode
  onDragOver?: (e: DragEvent) => void; onDragLeave?: (e: DragEvent) => void; onDrop?: (e: DragEvent) => void
}) {
  const nombre = ETIQUETA_ESTADO_PROYECTO[etapa] ?? etapa
  const marca = {
    bgcolor: estado === 'sobre' ? PALETA.velo : `color-mix(in srgb, ${PALETA.superficieTenue} 74%, transparent)`,
    border: '1px solid', borderStyle: estado === 'destino' ? 'dashed' : 'solid',
    borderColor: estado === 'sobre' || estado === 'destino' ? PALETA.bordeFuerte : 'divider',
    opacity: estado === 'cerrada' ? 0.45 : 1,
    transition: `background-color ${DURA.toque}ms, border-color ${DURA.toque}ms, opacity ${DURA.toque}ms`,
    [QUIETO]: { transition: 'none' },
  } as const
  if (plegada) {
    return (
      <Box {...zona} role="group" aria-label={`${nombre}: sin proyectos`} title={motivo || `${nombre}: sin proyectos`} data-columna={etapa}
        sx={{ flex: '0 0 36px', minHeight: 168, scrollSnapAlign: 'start', borderRadius: '16px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 1, py: 1.25, ...marca }}>
        <PuntoEtapa estado={etapa} />
        <Typography sx={{ writingMode: 'vertical-rl', transform: 'rotate(180deg)', fontSize: 13, fontWeight: estado === 'sobre' ? 600 : 400, lineHeight: 1, color: estado === 'sobre' ? 'text.primary' : 'text.secondary', whiteSpace: 'nowrap' }}>
          {nombre}
        </Typography>
      </Box>
    )
  }
  return (
    <Box {...zona} role="group" aria-label={`${nombre}: ${n} ${n === 1 ? 'proyecto' : 'proyectos'}`} title={motivo || undefined} data-columna={etapa}
      sx={{ flex: { xs: '0 0 86%', sm: '1 1 248px' }, maxWidth: { sm: 360 }, minWidth: { sm: 208 }, scrollSnapAlign: 'start', borderRadius: '20px', display: 'flex', flexDirection: 'column', ...marca }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, pl: 1.75, pr: 1.25, pt: 1.25, pb: 1 }}>
        <PuntoEtapa estado={etapa} />
        <Typography sx={{ fontWeight: 600, fontSize: 14, flex: 1, minWidth: 0 }} noWrap>{nombre}</Typography>
        <Typography component="span" sx={{ fontSize: 12, fontWeight: 600, fontVariantNumeric: 'tabular-nums', minWidth: 24, height: 24, px: 0.75, borderRadius: 999, display: 'grid', placeItems: 'center', bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider' }}>{n}</Typography>
      </Box>
      <Box sx={{ display: 'grid', gap: 1, px: 1, pb: 1.25, alignContent: 'start', flex: 1 }}>{children}</Box>
    </Box>
  )
}

export default function TableroProyectos({ filas, destacado, soloLectura, alAbrir, alMover }: {
  /** Los proyectos de la lista, con sus filtros. */
  filas: FilaTablero[]
  /** El proyecto cuya tarjeta va en tinta (la única pieza en tinta de la pantalla). */
  destacado?: number
  soloLectura: boolean
  alAbrir: (f: FilaTablero) => void
  alMover: (f: FilaTablero, destino: string) => void
}) {
  const fino = useMediaQuery('(pointer: fine)', { noSsr: true })
  const arrastrable = !soloLectura && fino
  // El que se está arrastrando y la columna sobre la que pasa.
  const [arrastrado, setArrastrado] = useState<FilaTablero | null>(null)
  const [sobre, setSobre] = useState<string | null>(null)
  const terminar = () => { setArrastrado(null); setSobre(null) }
  let orden = 0
  return (
    <Box role="region" aria-label="Proyectos por etapa" sx={{
      display: 'flex', gap: 1, alignItems: 'stretch', overflowX: 'auto', pb: 1,
      scrollSnapType: { xs: 'x proximity', sm: 'none' }, scrollbarWidth: 'thin',
    }}>
      {ETAPAS_TABLERO.map((c) => {
        const suyas = filas.filter((f) => f.estado === c)
        const motivo = arrastrado ? motivoDeNoMover(arrastrado.estado, c) : ''
        const estado: EstadoColumna = !arrastrado || arrastrado.estado === c ? 'reposo' : motivo ? 'cerrada' : sobre === c ? 'sobre' : 'destino'
        return (
          <Columna key={c} etapa={c} n={suyas.length} plegada={suyas.length === 0} estado={estado} motivo={estado === 'cerrada' ? motivo : undefined}
            onDragOver={(ev) => {
              if (!arrastrable || !arrastrado || motivo) return
              ev.preventDefault()
              ev.dataTransfer.dropEffect = 'move'
              if (sobre !== c) setSobre(c)
            }}
            onDragLeave={(ev) => { if (!(ev.currentTarget as HTMLElement).contains(ev.relatedTarget as Node | null)) setSobre((s) => (s === c ? null : s)) }}
            onDrop={(ev) => {
              ev.preventDefault()
              ev.stopPropagation()   // la página entera recibe archivos soltados: esto no es un archivo
              const f = filas.find((x) => x.id === Number(ev.dataTransfer.getData(TIPO)))
              terminar()
              if (f && !motivoDeNoMover(f.estado, c)) alMover(f, c)
            }}>
            {suyas.map((f) => (
              <Tarjeta key={f.id} f={f} orden={orden++} tinta={f.id === destacado} arrastrable={arrastrable} arrastrada={arrastrado?.id === f.id}
                destinos={soloLectura ? [] : destinosDe(f.estado)} alAbrir={() => alAbrir(f)} alMover={(d) => alMover(f, d)}
                alEmpezar={() => setArrastrado(f)} alTerminar={terminar} />
            ))}
          </Columna>
        )
      })}
    </Box>
  )
}
