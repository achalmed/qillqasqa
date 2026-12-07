/**
 * La PORTADA del informe, elegida viéndola (2026-11-11; Edison: «la elección de portadas en el módulo de la semana
 * debe mostrarme todos los estilos visuales»). Una cuadrícula por grupo con la miniatura de cada portada (la de siempre
 * y los estilos visuales del catálogo de escritura, compuestos con los colores del marco) y su descripción en una
 * línea tenue; la elegida lleva anillo. Si el estilo admite otras composiciones, se elige debajo.
 *
 * Guarda `informe.portada` = {estilo, composicion}; `actual` (o sin la clave) es la portada de siempre. El generador
 * la compone (generadores/informe-sr: lib/datos.py portada()) y la vista previa de al lado la muestra al guardar.
 *
 * La FOTO de portada (2026-11-12, Edison: «algunas plantillas no reconocen la imagen de portada»): solo algunas
 * composiciones la llevan. Con foto y sin composición elegida a mano, el generador usa la del estilo que la lleva
 * (`composicion_con_foto`); aquí cada estilo dice si lleva la foto y la lista marca las composiciones que la llevan.
 */
import { useEffect, useRef, useState } from 'react'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { PALETA } from '@qillqa/tiqsi'
import { traerImagen } from '../qillqasqa/apoyo'
import type { PortadaOpcion } from './modelo'

export interface PortadaElegida {
  estilo: string
  composicion?: string
}

/** Lo guardado en `informe.portada`, venga como texto («geometrico») o como objeto. */
export const portadaDe = (v: unknown): PortadaElegida => {
  if (typeof v === 'string' && v) return { estilo: v }
  if (v && typeof v === 'object' && typeof (v as PortadaElegida).estilo === 'string') return v as PortadaElegida
  return { estilo: 'actual' }
}

function Miniatura({ estilo, etiqueta }: { estilo: string; etiqueta: string }) {
  const caja = useRef<HTMLDivElement>(null)
  const [url, setUrl] = useState('')
  const [visible, setVisible] = useState(false)
  useEffect(() => {
    const el = caja.current
    if (!el) return
    const obs = new IntersectionObserver(([e]) => e.isIntersecting && setVisible(true), { rootMargin: '300px' })
    obs.observe(el)
    return () => obs.disconnect()
  }, [])
  useEffect(() => {
    if (!visible) return
    let vivo = true
    traerImagen(`/api/semanas/portadas/${estilo}/miniatura`).then((u) => vivo && setUrl(u)).catch(() => {})
    return () => {
      vivo = false
    }
  }, [visible, estilo])
  return (
    <Box ref={caja} sx={{ width: '100%', aspectRatio: '210 / 297', bgcolor: PALETA.superficieMedia, borderRadius: 0.5, overflow: 'hidden' }}>
      {url && <img src={url} alt={etiqueta} draggable={false} style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />}
    </Box>
  )
}

/** La composición que sale: la elegida a mano o, con foto, la del estilo que la lleva (como lib/datos.py portada()). */
export const composicionEfectiva = (p: PortadaOpcion | undefined, elegida: PortadaElegida, hayFoto: boolean) =>
  elegida.composicion || (hayFoto && p?.composicion_con_foto ? p.composicion_con_foto : p?.composicion ?? '')

/** ¿La portada de este estilo lleva la foto? La de siempre, sí. */
const llevaFoto = (p: PortadaOpcion, composicion: string) =>
  p.valor === 'actual' || Boolean(p.composiciones.find((c) => c.valor === composicion)?.admite_foto)

export default function SelectorPortada({ portadas, valor, alCambiar, hayFoto = false }: {
  portadas: PortadaOpcion[]
  valor: unknown
  alCambiar: (v: PortadaElegida) => void
  /** La semana tiene foto de portada (elegida o la primera horizontal). */
  hayFoto?: boolean
}) {
  const elegida = portadaDe(valor)
  const actual = portadas.find((p) => p.valor === elegida.estilo) ?? portadas[0]
  const efectiva = composicionEfectiva(actual, elegida, hayFoto)
  const grupos = portadas.reduce<[string, PortadaOpcion[]][]>((acc, p) => {
    const g = acc.find(([n]) => n === p.grupo)
    if (g) g[1].push(p)
    else acc.push([p.grupo, [p]])
    return acc
  }, [])
  if (!portadas.length) return null
  return (
    <Box sx={{ mb: 2 }}>
      <Typography variant="body2" sx={{ fontWeight: 600 }}>Estilo de la portada</Typography>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
        {actual ? `${actual.etiqueta} · ${actual.descripcion}` : ''}
      </Typography>
      {grupos.map(([grupo, lista]) => (
        <Box key={grupo} sx={{ mb: 1.5 }}>
          <Typography sx={{ fontSize: 12, color: 'text.secondary', mb: 0.5 }}>{grupo}</Typography>
          {/* En el celular, una fila que se desliza de lado (once portadas en columna serían varias pantallas). */}
          <Box sx={{ display: { xs: 'flex', sm: 'grid' }, overflowX: { xs: 'auto', sm: 'visible' }, gap: 1, pb: { xs: 0.5, sm: 0 },
            gridTemplateColumns: 'repeat(auto-fill, minmax(96px, 1fr))', '& > *': { flex: { xs: '0 0 84px', sm: 'initial' } } }}>
            {lista.map((p) => {
              const activa = p.valor === elegida.estilo
              return (
                <ButtonBase key={p.valor} onClick={() => alCambiar({ estilo: p.valor })} title={p.descripcion}
                  aria-pressed={activa}
                  sx={{ display: 'flex', flexDirection: 'column', alignItems: 'stretch', textAlign: 'left', borderRadius: 1, p: 0.5,
                    outline: activa ? `2px solid ${PALETA.texto}` : '1px solid transparent', outlineOffset: 1,
                    '&:hover': { bgcolor: PALETA.superficieMedia } }}>
                  <Miniatura estilo={p.valor} etiqueta={p.etiqueta} />
                  <Typography sx={{ fontSize: 12, fontWeight: activa ? 600 : 400, mt: 0.5, lineHeight: 1.25 }}>{p.etiqueta}</Typography>
                  {hayFoto && (
                    <Typography sx={{ fontSize: 11, color: 'text.disabled', lineHeight: 1.2 }}>
                      {llevaFoto(p, composicionEfectiva(p, activa ? elegida : { estilo: p.valor }, hayFoto)) ? 'con la foto' : 'sin foto'}
                    </Typography>
                  )}
                </ButtonBase>
              )
            })}
          </Box>
        </Box>
      ))}
      {actual && actual.composiciones.length > 1 && (
        <TextField select size="small" label="Composición" sx={{ minWidth: 240, mt: 0.5 }}
          value={efectiva}
          // La que saldría sola no se guarda (sigue al estado de la foto); otra, sí: elegida a mano manda.
          onChange={(e) => alCambiar({ estilo: actual.valor, composicion: e.target.value === composicionEfectiva(actual, { estilo: actual.valor }, hayFoto) ? undefined : e.target.value })}
          helperText={hayFoto && !llevaFoto(actual, efectiva) ? 'Esta disposición no lleva la foto de portada.' : 'La disposición de la portada; los colores y el texto no cambian.'}>
          {actual.composiciones.map((c) => <MenuItem key={c.valor} value={c.valor}>{c.etiqueta}{c.admite_foto ? ' · lleva la foto' : ''}</MenuItem>)}
        </TextField>
      )}
    </Box>
  )
}
