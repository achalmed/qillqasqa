// IR A UN DOCUMENTO POR SU NÚMERO (2026-12-11, Edison: «escribir el número de documento o el número de borrador y
// cambiarme rápidamente a él»). La lupa junto al título de la ficha abre un cuadrito: «281» va al documento con ese
// número oficial (primero entre los del mismo tipo que el abierto) y «#623», al borrador con ese identificador. Es el
// mismo criterio del visor rápido de la bandeja (`buscarSalto`), sobre la bandeja por omisión. Antes de salir se guarda
// lo escrito, como con las flechas de anterior y siguiente (CambiarDocumento.tsx).
import { useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import InputBase from '@mui/material/InputBase'
import Popover from '@mui/material/Popover'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import ManageSearchIcon from '@mui/icons-material/ManageSearch'
import { buscarSalto } from '../visorRapido'
import { bandejaPorOmision } from './CambiarDocumento'

export default function SaltoDocumento({ id, antes }: {
  id: number
  /** Antes de salir (guardar lo escrito); false se queda. */
  antes?: () => Promise<boolean>
}) {
  const navegar = useNavigate()
  const ubicacion = useLocation()
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const [texto, setTexto] = useState('')
  const [nota, setNota] = useState('')
  const yendo = useRef(false)
  const cerrar = () => { setAncla(null); setTexto(''); setNota('') }
  const ir = async () => {
    if (yendo.current || !texto.trim()) return
    yendo.current = true
    try {
      const filas = await bandejaPorOmision()
      const d = buscarSalto(texto, filas, filas.find((f) => f.id === id) ?? null)
      if (!d) { setNota(/^#?\s*\d+$/.test(texto.trim()) ? 'No hay un documento con ese número.' : 'Escriba un número, o # y el del borrador.'); return }
      if (d.id === id) { cerrar(); return }
      if (antes && !(await antes())) { setNota('No se pudo guardar lo escrito; sigue aquí.'); return }
      cerrar()
      navegar(`/documentos/${d.id}`, { replace: true, state: ubicacion.state })
    } catch {
      setNota('No se pudo leer la bandeja.')
    } finally {
      yendo.current = false
    }
  }
  return (
    <>
      <Tooltip title="Ir a un documento por su número o el # del borrador">
        <IconButton size="small" color="inherit" onClick={(e) => setAncla(e.currentTarget)} aria-label="Ir a un documento por su número" sx={{ ml: 0.25, flexShrink: 0 }}>
          <ManageSearchIcon fontSize="small" />
        </IconButton>
      </Tooltip>
      <Popover open={ancla !== null} anchorEl={ancla} onClose={cerrar} anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }}
        slotProps={{ paper: { sx: { p: 1.25, width: 240 } } }}>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>Ir a N.° o #</Typography>
        <Box sx={{ border: 1, borderColor: nota ? 'error.main' : 'divider', borderRadius: 1.5, px: 1 }}>
          <InputBase autoFocus fullWidth value={texto} placeholder="281, o #623 si es borrador"
            onChange={(e) => { setTexto(e.target.value); setNota('') }}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void ir() } }}
            inputProps={{ 'aria-label': 'Número del documento o # del borrador', inputMode: 'text', autoComplete: 'off' }}
            sx={{ fontSize: 14, py: 0.25 }} />
        </Box>
        <Typography variant="caption" sx={{ display: 'block', mt: 0.5, color: nota ? 'error.main' : 'text.disabled' }}>{nota || 'Intro para ir.'}</Typography>
      </Popover>
    </>
  )
}
