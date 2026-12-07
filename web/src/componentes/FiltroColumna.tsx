/**
 * FiltroColumna — el filtro de una cabecera de la bandeja, como en una hoja de cálculo (2026-10-22, Edison: «la
 * cabecera de las columnas debe tener la capacidad de hacer filtros»). Un embudo discreto junto al rótulo; al pulsarlo,
 * la lista de valores de esa columna con cuántos documentos tiene cada uno, un buscador y «Limpiar». Con un filtro
 * puesto, el embudo queda en el color de acento: se sabe de un vistazo qué columna está filtrando.
 */
import { useMemo, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import IconButton from '@mui/material/IconButton'
import InputBase from '@mui/material/InputBase'
import Popover from '@mui/material/Popover'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import FilterListIcon from '@mui/icons-material/FilterList'

export type ValorColumna = { valor: string; cantidad: number }

const sinTildes = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

export default function FiltroColumna({ titulo, valores, elegidos, alCambiar }: {
  titulo: string
  valores: ValorColumna[]
  elegidos: string[]
  alCambiar: (elegidos: string[]) => void
}) {
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const [busca, setBusca] = useState('')
  const lista = useMemo(() => {
    const b = sinTildes(busca.trim())
    return b ? valores.filter((v) => sinTildes(v.valor).includes(b)) : valores
  }, [valores, busca])
  const activo = elegidos.length > 0
  const alternar = (v: string) => alCambiar(elegidos.includes(v) ? elegidos.filter((x) => x !== v) : [...elegidos, v])
  return (
    <>
      <Tooltip title={activo ? `Filtrando ${titulo.toLowerCase()}: ${elegidos.join(', ')}` : `Filtrar por ${titulo.toLowerCase()}`} disableInteractive>
        <IconButton
          size="small"
          aria-label={`Filtrar por ${titulo}`}
          onClick={(e) => { e.stopPropagation(); setAncla(e.currentTarget) }}
          sx={{ p: 0.25, ml: 0.25, verticalAlign: 'middle', color: activo ? 'primary.main' : 'text.disabled', opacity: activo ? 1 : 0.7, '&:hover': { opacity: 1 } }}
        >
          <FilterListIcon sx={{ fontSize: 16 }} />
        </IconButton>
      </Tooltip>
      <Popover
        open={ancla !== null}
        anchorEl={ancla}
        onClose={() => { setAncla(null); setBusca('') }}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
        slotProps={{ paper: { sx: { width: 280, borderRadius: 2.5 } } }}
        onClick={(e) => e.stopPropagation()}
      >
        <Box sx={{ px: 1.5, pt: 1.25, pb: 0.75 }}>
          <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 600, letterSpacing: 0.3 }}>{titulo}</Typography>
          {valores.length > 8 && (
            <InputBase
              autoFocus
              fullWidth
              placeholder="Buscar…"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              sx={{ mt: 0.5, px: 1, py: 0.25, fontSize: 14, borderRadius: 1.5, bgcolor: 'action.hover' }}
            />
          )}
        </Box>
        <Box sx={{ maxHeight: 320, overflowY: 'auto', pb: 0.5 }}>
          {lista.map((v) => (
            <Box
              key={v.valor}
              component="label"
              sx={{ display: 'flex', alignItems: 'center', gap: 0.5, px: 1, py: 0.125, cursor: 'pointer', '&:hover': { bgcolor: 'action.hover' } }}
            >
              <Checkbox size="small" checked={elegidos.includes(v.valor)} onChange={() => alternar(v.valor)} sx={{ p: 0.5 }} />
              <Typography variant="body2" sx={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{v.valor}</Typography>
              <Typography variant="caption" color="text.secondary">{v.cantidad}</Typography>
            </Box>
          ))}
          {lista.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ px: 1.5, py: 1 }}>Sin coincidencias.</Typography>}
        </Box>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', px: 1, py: 0.5, borderTop: 1, borderColor: 'divider' }}>
          <Button size="small" disabled={!activo} onClick={() => alCambiar([])}>Limpiar</Button>
          <Button size="small" onClick={() => { setAncla(null); setBusca('') }}>Listo</Button>
        </Box>
      </Popover>
    </>
  )
}
