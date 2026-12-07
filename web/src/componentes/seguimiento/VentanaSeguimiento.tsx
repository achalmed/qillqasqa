/**
 * LA VENTANA DEL SEGUIMIENTO COMPLETO, tipo Zen Browser (2026-11-12; se llamó «laboratorio» hasta el 2026-11-14, Edison:
 * «no debe decir laboratorio»): encima del documento, grande, con el fondo
 * atenuado y desenfocado, una barra arriba con su pestaña y el número del documento, y cerrar con Esc o un clic fuera;
 * en el celular, a pantalla completa. Es el mismo marco que la ventana del Directorio del destinatario (Vistazo.tsx de
 * Qillqa), donde el laboratorio también va como pestaña «Seguimiento».
 */
import type { ReactNode } from 'react'
import Box from '@mui/material/Box'
import Dialog from '@mui/material/Dialog'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import type { Theme } from '@mui/material/styles'
import CloseIcon from '@mui/icons-material/Close'
import TimelineOutlinedIcon from '@mui/icons-material/TimelineOutlined'
import { PALETA } from '@qillqa/tiqsi'
import LaboratorioSeguimiento from './LaboratorioSeguimiento'

export default function VentanaSeguimiento({ abierta, documentoId, numero, plazo, alCerrar }: {
  abierta: boolean
  documentoId: number | string
  /** El número del documento, para la barra. */
  numero?: string
  /** El plazo de respuesta con sus ajustes (activar, apagar, días, la regla; PlazoSeguimiento), o null. */
  plazo?: ReactNode
  alCerrar: () => void
}) {
  const celular = useMediaQuery((t: Theme) => t.breakpoints.down('sm'))
  return (
    <Dialog open={abierta} onClose={alCerrar} maxWidth={false} fullScreen={celular} aria-label="Seguimiento completo"
      slotProps={{ backdrop: { sx: { backdropFilter: 'blur(3px)', bgcolor: 'rgba(0, 0, 0, 0.32)' } } }}
      PaperProps={{ sx: { bgcolor: PALETA.fondo, ...(celular ? {} : { width: 'min(1180px, 94vw)', height: '90vh', maxHeight: '90vh', borderRadius: 3 }), display: 'flex', flexDirection: 'column', overflow: 'hidden' } }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: { xs: 1, sm: 1.5 }, py: 1, borderBottom: '1px solid', borderColor: 'divider', bgcolor: 'background.paper' }}>
        <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, px: 1.25, py: 0.4, borderRadius: 5, border: '1px solid', borderColor: 'text.primary', fontSize: 13, fontWeight: 600, '& svg': { fontSize: 16 } }}>
          <TimelineOutlinedIcon />Seguimiento completo
        </Box>
        <Typography variant="body2" color="text.secondary" noWrap sx={{ flex: 1, minWidth: 0 }}>{numero}</Typography>
        <Tooltip title="Cerrar (Esc)">
          <IconButton size="small" onClick={alCerrar} aria-label="Cerrar"><CloseIcon fontSize="small" /></IconButton>
        </Tooltip>
      </Box>
      <Box sx={{ flex: 1, minHeight: 0, overflowY: 'auto', p: { xs: 1.5, sm: 2.5 } }}>
        {abierta && <LaboratorioSeguimiento documentoId={documentoId} plazo={plazo} />}
      </Box>
    </Dialog>
  )
}
