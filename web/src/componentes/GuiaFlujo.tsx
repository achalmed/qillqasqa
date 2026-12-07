/**
 * GUÍA DEL PROCESO: los pasos del trámite, en orden, de un vistazo.
 *
 * Pedido de Edison (2026-09-05): «que cuando alguien ingrese al sistema sepa
 * desde dónde comenzar y cuál es el siguiente paso». La misma numeración que
 * llevan los botones (ver BotonPaso.tsx), aquí puesta en fila para leer el
 * proceso completo:
 *
 *   1 Redactar → 2 Enviar a revisión → 3 Generar oficial → 4 Firmar →
 *   5 Enviar → 6 Cargo de recepción → 7 Registrar en el STD
 *
 * Dos usos:
 *   · En la BANDEJA, sin documento: la guía general, en un botón junto al conteo,
 *     para el que entra por primera vez o no se acuerda del orden.
 *   · Dentro de un DOCUMENTO: la misma fila pero con su avance real — lo
 *     hecho atenuado y con check, y resaltado el paso que toca ahora.
 *
 * Los pasos los define el backend (`servicios/tramite.py::ETAPAS`), no este
 * archivo: cambiar el proceso es cambiar un solo lugar.
 */
import { useEffect, useState } from 'react'
import Button from '@mui/material/Button'
import Popover from '@mui/material/Popover'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import RouteIcon from '@mui/icons-material/Route'
import type { Etapa } from '../flujo'
import { RutaPasos } from './Paso'
import { PALETA, api } from '@qillqa/tiqsi'

/** Compatibilidad: la fila de pasos ES la ruta única (componentes/Paso.tsx). */
export function FilaPasos({ etapas }: { etapas: Etapa[]; compacto?: boolean }) {
  return <RutaPasos etapas={etapas} orientacion={false} />
}

/**
 * Guía general para la bandeja (sin documento): un botón discreto junto al conteo que abre la ruta en una ventanita
 * (2026-10-22, Edison: «hay muchos encabezados que ocupan mucho espacio»; antes era una franja de todo el ancho).
 */
export default function GuiaFlujo() {
  const [etapas, setEtapas] = useState<Etapa[]>([])
  const [ancla, setAncla] = useState<HTMLElement | null>(null)

  useEffect(() => {
    api<Etapa[]>('/api/tipos/etapas')
      .then(setEtapas)
      .catch(() => setEtapas([]))
  }, [])

  if (etapas.length === 0) return null

  return (
    <>
      <Tooltip title="Los pasos de un documento, en orden">
        <Button size="small" color="inherit" startIcon={<RouteIcon fontSize="small" />} onClick={(e) => setAncla(e.currentTarget)}
          sx={{ color: 'text.secondary', textTransform: 'none', fontSize: 13, px: 1, minWidth: 0, flexShrink: 0 }}>
          Ruta
        </Button>
      </Tooltip>
      <Popover open={ancla !== null} anchorEl={ancla} onClose={() => setAncla(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }} slotProps={{ paper: { sx: { p: 1.5, maxWidth: 920, borderRadius: 2.5, bgcolor: PALETA.superficieTenue } } }}>
        <Typography variant="caption" sx={{ fontWeight: 700, color: 'text.secondary', display: 'block', mb: 1 }}>Ruta del documento</Typography>
        <RutaPasos etapas={etapas} orientacion={false} />
        <Typography variant="caption" color="text.disabled" sx={{ display: 'block', mt: 1 }}>
          Cada botón lleva el número de su paso.
        </Typography>
      </Popover>
    </>
  )
}
