/**
 * DÓNDE ESTUVO LA SEMANA (2026-12-13): un punto por provincia, con el área proporcional a sus actividades, y la lista
 * ordenada al costado. Pasar por un punto resalta su fila (y al revés); tocar uno deja a la vista solo las actividades de
 * esa provincia, y volver a tocarlo las devuelve todas.
 *
 * No es un mapa con su forma: la casa solo tiene la geometría de los departamentos (el Observatorio), no la de las
 * provincias, así que los puntos van en una rejilla, de más a menos. Lo que no trae provincia (lo que llega de la agenda
 * solo con su lugar) va en un punto punteado, «Sin provincia»: así los puntos suman siempre el total de actividades.
 *
 * En el celular, la lista primero.
 */
import { useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Typography from '@mui/material/Typography'
import { CURVA, Cuenta, DURA, PALETA, entrada } from '@qillqa/tiqsi'
import { SIN_PROVINCIA, type ProvinciaSemana } from './avance'

const QUIETO = '@media (prefers-reduced-motion: reduce)'
/** Diámetro del punto: el área sigue al número de actividades (entre 24 px, el mínimo que se toca, y 72 px). */
const diametro = (n: number, max: number) => Math.round(24 + 48 * Math.sqrt(n / Math.max(1, max)))
const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`

export default function MapaProvincias({ provincias, elegida, alElegir }: {
  provincias: ProvinciaSemana[]
  /** La clave de la provincia que filtra (null = todas). */
  elegida: string | null
  alElegir: (clave: string | null) => void
}) {
  const [sobre, setSobre] = useState<string | null>(null)
  const total = provincias.reduce((n, p) => n + p.n, 0)
  if (!total) return null
  const max = Math.max(...provincias.map((p) => p.n))
  const conNombre = provincias.filter((p) => p.clave !== SIN_PROVINCIA).length
  const viva = sobre ?? elegida
  const alternar = (clave: string) => alElegir(elegida === clave ? null : clave)
  const eventos = (clave: string) => ({
    onMouseEnter: () => setSobre(clave), onMouseLeave: () => setSobre(null),
    onFocus: () => setSobre(clave), onBlur: () => setSobre(null),
    onClick: () => alternar(clave),
    'aria-pressed': elegida === clave,
  })
  return (
    <Box component="section" aria-label="Dónde estuvo la semana"
      sx={{ mb: 3, p: { xs: 1.5, sm: 2 }, borderRadius: 2.5, border: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', ...entrada(1) }}>
      <Box sx={{ display: 'flex', alignItems: 'baseline', columnGap: 1, flexWrap: 'wrap', mb: 1.5 }}>
        <Typography component="h3" sx={{ fontSize: 14, fontWeight: 600, m: 0 }}>Dónde estuvo</Typography>
        <Typography component="span" sx={{ fontSize: 12, color: 'text.secondary', flex: 1, minWidth: 0 }}>
          {plural(total, 'actividad', 'actividades')}{conNombre ? ` en ${plural(conNombre, 'provincia', 'provincias')}` : ''}
        </Typography>
        {elegida !== null && <Button size="small" color="inherit" onClick={() => alElegir(null)} sx={{ minHeight: 24, py: 0, fontSize: 13 }}>Ver todas</Button>}
      </Box>
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: 'minmax(0, 5fr) minmax(0, 6fr)' }, gap: { xs: 2, md: 3 }, alignItems: 'center' }}>
        {/* Los puntos: de más a menos, sobre una trama tenue. */}
        <Box role="group" aria-label="Provincias, por número de actividades"
          sx={{
            order: { xs: 2, md: 1 }, display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'center', gap: 2, p: 2, minHeight: 120, borderRadius: 2,
            backgroundImage: `radial-gradient(${PALETA.borde} 1px, transparent 1px)`, backgroundSize: '16px 16px', backgroundPosition: 'center',
          }}>
          {provincias.map((p) => {
            const d = diametro(p.n, max)
            const sin = p.clave === SIN_PROVINCIA
            const activa = viva === p.clave
            const apagada = viva !== null && !activa
            return (
              <ButtonBase key={p.clave} {...eventos(p.clave)} title={`${p.nombre}: ${plural(p.n, 'actividad', 'actividades')}`}
                sx={{ flexDirection: 'column', gap: 0.5, borderRadius: 2, p: 0.5, minWidth: 56, opacity: apagada ? 0.4 : 1, transition: `opacity ${DURA.paso}ms`, [QUIETO]: { transition: 'none' } }}>
                <Box sx={{
                  width: d, height: d, borderRadius: '50%', display: 'grid', placeItems: 'center', boxSizing: 'border-box',
                  bgcolor: sin ? 'background.paper' : 'text.primary', color: sin ? 'text.secondary' : 'background.paper',
                  border: sin ? `1.5px dashed ${PALETA.apagado}` : 'none',
                  boxShadow: activa ? `0 0 0 3px ${PALETA.fondo}, 0 0 0 4.5px ${PALETA.texto}` : 'none',
                  '@keyframes punto-crece': { from: { transform: 'scale(.4)', opacity: 0 } },
                  animation: `punto-crece ${DURA.entrada}ms ${CURVA} both`,
                  transition: `box-shadow ${DURA.paso}ms, transform ${DURA.paso}ms`, transform: activa ? 'scale(1.06)' : 'none',
                  [QUIETO]: { animation: 'none', transition: 'none', transform: 'none' },
                }}>
                  <Typography component="span" sx={{ fontSize: d >= 40 ? 14 : 12, fontWeight: 700, lineHeight: 1, fontVariantNumeric: 'tabular-nums' }}>{p.n}</Typography>
                </Box>
                <Typography component="span" sx={{ fontSize: 12, lineHeight: 1.2, color: activa ? 'text.primary' : 'text.secondary', fontWeight: activa ? 600 : 400, maxWidth: 96, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.nombre}</Typography>
              </ButtonBase>
            )
          })}
        </Box>
        {/* La lista ordenada: nombre, su barra y la cifra; los distritos, en una línea tenue. */}
        <Box component="ol" sx={{ order: { xs: 1, md: 2 }, listStyle: 'none', m: 0, p: 0, minWidth: 0 }}>
          {provincias.map((p, i) => {
            const sin = p.clave === SIN_PROVINCIA
            const activa = viva === p.clave
            return (
              <Box component="li" key={p.clave} sx={{ borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
                <ButtonBase {...eventos(p.clave)}
                  sx={{ display: 'grid', gridTemplateColumns: '20px minmax(0, 1fr) auto', columnGap: 1, alignItems: 'center', width: '100%', textAlign: 'left', px: 1, py: 0.75, minHeight: 44, borderRadius: 1.5,
                    bgcolor: activa ? 'action.hover' : 'transparent', transition: `background-color ${DURA.paso}ms` }}>
                  <Typography component="span" sx={{ fontSize: 12, color: 'text.disabled', fontVariantNumeric: 'tabular-nums' }}>{sin ? '' : i + 1}</Typography>
                  <Box sx={{ minWidth: 0 }}>
                    <Typography component="span" noWrap sx={{ display: 'block', fontSize: 14, fontWeight: elegida === p.clave ? 600 : 400, color: sin ? 'text.secondary' : 'text.primary' }}>{p.nombre}</Typography>
                    {(p.distritos.length > 0 || sin) && (
                      <Typography component="span" noWrap sx={{ display: 'block', fontSize: 12, color: 'text.secondary' }}>
                        {sin ? 'Complete la provincia en cada actividad' : p.distritos.join(', ')}
                      </Typography>
                    )}
                    <Box aria-hidden sx={{ mt: 0.5, height: 3, borderRadius: 2, bgcolor: PALETA.superficieMedia, overflow: 'hidden' }}>
                      <Box sx={{
                        height: '100%', width: `${(100 * p.n) / max}%`, borderRadius: 2, bgcolor: sin ? PALETA.apagado : 'text.primary', transformOrigin: 'left center',
                        '@keyframes barra-crece': { from: { transform: 'scaleX(0)' } }, animation: `barra-crece ${DURA.cuenta}ms ${CURVA} both`,
                        [QUIETO]: { animation: 'none' },
                      }} />
                    </Box>
                  </Box>
                  <Typography component="span" sx={{ fontSize: 14, fontWeight: 600, minWidth: 24, textAlign: 'right' }}><Cuenta n={p.n} /></Typography>
                </ButtonBase>
              </Box>
            )
          })}
        </Box>
      </Box>
    </Box>
  )
}
