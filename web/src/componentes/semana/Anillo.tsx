/**
 * EL ANILLO DE AVANCE de la Semana (2026-12-13): cuánto de algo está hecho, en tinta. Se dibuja al entrar (el arco crece
 * desde cero) y, si el dato cambia, se alarga o se acorta con una transición. Sin color: lo completo se distingue por el
 * visto del centro, no por un verde. Quien pide «reducir movimiento» lo ve ya dibujado.
 *
 *   · `Anillo`: solo el dibujo, con lo que vaya en su centro (una cifra, un visto).
 *   · `AnilloCifra`: el anillo con su cifra dentro, su nombre y una línea tenue al costado; si lleva a una sección, es un
 *     botón.
 */
import type { ReactNode } from 'react'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { CURVA, Cuenta, DURA, PALETA } from '@qillqa/tiqsi'

const QUIETO = '@media (prefers-reduced-motion: reduce)'

export function Anillo({ parte, total, tamano = 40, grosor = 4, children, titulo }: {
  parte: number
  total: number
  tamano?: number
  grosor?: number
  children?: ReactNode
  /** Lo que dice el anillo a quien no lo ve («3 de 5 pasos»). */
  titulo?: string
}) {
  const p = total > 0 ? Math.min(1, Math.max(0, parte / total)) : 0
  const r = (tamano - grosor) / 2
  return (
    <Box role="img" aria-label={titulo} sx={{ position: 'relative', width: tamano, height: tamano, flexShrink: 0, display: 'grid', placeItems: 'center' }}>
      <Box component="svg" viewBox={`0 0 ${tamano} ${tamano}`} aria-hidden
        sx={{
          position: 'absolute', inset: 0, width: '100%', height: '100%', transform: 'rotate(-90deg)',
          '@keyframes anillo-dibuja': { from: { strokeDashoffset: 100 } },
          '& .anillo-arco': { animation: `anillo-dibuja ${DURA.cuenta}ms ${CURVA} both`, transition: `stroke-dashoffset ${DURA.cuenta}ms ${CURVA}` },
          [QUIETO]: { '& .anillo-arco': { animation: 'none', transition: 'none' } },
        }}>
        <circle cx={tamano / 2} cy={tamano / 2} r={r} fill="none" stroke={PALETA.superficieMedia} strokeWidth={grosor} />
        {p > 0 && (
          <circle className="anillo-arco" cx={tamano / 2} cy={tamano / 2} r={r} fill="none" stroke="currentColor" strokeWidth={grosor}
            strokeLinecap="round" pathLength={100} strokeDasharray="100" strokeDashoffset={100 - p * 100} />
        )}
      </Box>
      <Box component="span" sx={{ position: 'relative', display: 'grid', placeItems: 'center', lineHeight: 1 }}>{children}</Box>
    </Box>
  )
}

export function AnilloCifra({ n, parte, total, nombre, detalle, ayuda, alPulsar }: {
  /** La cifra del centro (la de la sección). */
  n: number
  /** Lo que el arco cuenta: `parte` de `total`. */
  parte: number
  total: number
  nombre: string
  detalle: string
  ayuda?: string
  alPulsar?: () => void
}) {
  const cuerpo = (
    <ButtonBase onClick={alPulsar} disabled={!alPulsar} focusRipple
      sx={{
        flexDirection: { xs: 'column', sm: 'row' }, justifyContent: { xs: 'center', sm: 'flex-start' }, textAlign: { xs: 'center', sm: 'left' }, gap: { xs: 0.5, sm: 1.25 }, px: { xs: 0.5, sm: 1 }, py: 0.75, borderRadius: 2, minWidth: 0, width: '100%', color: 'text.primary',
        '&.Mui-disabled': { color: 'text.primary' }, '&:hover': { bgcolor: 'action.hover' }, transition: `background-color ${DURA.paso}ms`,
      }}>
      <Anillo parte={parte} total={total} tamano={44}>
        <Typography component="span" sx={{ fontSize: n > 99 ? 12 : 14, fontWeight: 700, lineHeight: 1, fontVariantNumeric: 'tabular-nums' }}><Cuenta n={n} /></Typography>
      </Anillo>
      <Box sx={{ minWidth: 0, maxWidth: '100%' }}>
        <Typography component="span" sx={{ display: 'block', fontSize: 13, fontWeight: 600, lineHeight: 1.3 }}>{nombre}</Typography>
        <Typography component="span" noWrap sx={{ display: 'block', fontSize: 12, lineHeight: 1.3, color: 'text.secondary' }}>{detalle}</Typography>
      </Box>
    </ButtonBase>
  )
  if (!ayuda) return cuerpo
  return (
    <Tooltip title={ayuda} describeChild enterTouchDelay={600} disableInteractive>
      <Box component="span" sx={{ display: 'flex', minWidth: 0 }}>{cuerpo}</Box>
    </Tooltip>
  )
}
