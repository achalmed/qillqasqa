/**
 * EL ESTADO DE UN DOCUMENTO — la etiqueta, IGUAL en la bandeja, la barra del editor, la vista heredada y el panel de
 * seguimiento: un punto del color del estado + el nombre, sobre un fondo apenas teñido (Edison 2026-09-05: «el estado
 * también debe seguir el mismo lenguaje que la numeración»). Nada de bloques de color sólido con texto blanco: el color
 * señala, no grita. Sobre la barra oscura invierte (punto de color, texto blanco). Es de Gestión documental (Qillqasqa
 * Q6b-2c, 2026-10-21; antes vivía en `componentes/Estilo.tsx`, con el lenguaje visual común que ahora da Tiqsi web).
 */
import Box from '@mui/material/Box'
import Tooltip from '@mui/material/Tooltip'
import { PALETA } from '@qillqa/tiqsi'
import { COLOR_ESTADO, DESCRIPCION_ESTADO, ETIQUETA_ESTADO } from '../estados'

/** Etiqueta de estado: punto de color + nombre, fondo teñido. */
export function EstadoDocumento({
  estado,
  sobreOscuro = false,
  onClick,
  prefijo,
  tamano = 'md',
}: {
  estado: string
  sobreOscuro?: boolean
  onClick?: (e: React.MouseEvent<HTMLElement>) => void
  /** Texto antes del nombre («Estado:»), en gris. */
  prefijo?: string
  tamano?: 'sm' | 'md'
}) {
  const color = COLOR_ESTADO[estado] ?? PALETA.textoTenue
  const texto = ETIQUETA_ESTADO[estado] ?? estado
  // Ley de Fitts (WCAG 2.5.8, 2026-11-12): pulsable, nunca menos de 24 px de alto; la chica solo cuando es un rótulo.
  const alto = tamano === 'sm' && !onClick ? 20 : 24
  return (
    <Tooltip title={DESCRIPCION_ESTADO[estado] ?? ''}>
      <Box
        component={onClick ? 'button' : 'span'}
        onClick={onClick}
        aria-label={`Estado: ${texto}`}
        sx={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 0.75,
          height: alto,
          px: 1.25,
          borderRadius: alto / 2,
          border: 'none',
          font: 'inherit',
          fontSize: tamano === 'sm' ? 12 : 13,
          fontWeight: 600,
          letterSpacing: '0.01em',
          lineHeight: 1,
          whiteSpace: 'nowrap',
          cursor: onClick ? 'pointer' : 'default',
          color: sobreOscuro ? '#fff' : color,
          bgcolor: sobreOscuro ? 'rgba(255,255,255,.12)' : `${color}14`,
          transition: 'background-color .15s',
          '&:hover': onClick
            ? { bgcolor: sobreOscuro ? 'rgba(255,255,255,.22)' : `${color}26` }
            : undefined,
        }}
      >
        <Box
          component="span"
          sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: color, flex: '0 0 auto' }}
        />
        {prefijo && (
          <Box component="span" sx={{ fontWeight: 400, opacity: 0.75 }}>
            {prefijo}
          </Box>
        )}
        {texto}
      </Box>
    </Tooltip>
  )
}
