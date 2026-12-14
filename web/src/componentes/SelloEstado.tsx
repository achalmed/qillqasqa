/**
 * EL SELLO DE ESTADO del visor de la ficha (Edison 2026-12-13): «Borrador», «Firmado», «Enviado»… de un vistazo, como
 * el sello de tinta de una mesa de partes. Es una marca de la PANTALLA, en la esquina de arriba del visor, a la altura
 * de sus fichas: fuera de la hoja, así que no tapa el PDF ni sus controles, y el PDF no se toca. En tinta; solo lo
 * observado lleva color. Qué sello toca lo decide `selloDe` (lineaPasos.ts).
 */
import Box from '@mui/material/Box'
import { CURVA, DURA, PALETA } from '@qillqa/tiqsi'
import type { Sello } from '../lineaPasos'

export default function SelloEstado({ sello }: { sello: Sello }) {
  return (
    <Box
      // Al cambiar el texto se monta de nuevo: el sello «cae» otra vez cuando el estado cambia.
      key={sello.texto}
      component="span"
      role="img"
      aria-label={`Estado: ${sello.texto}. ${sello.ayuda}`}
      title={sello.ayuda}
      sx={{
        ml: 'auto',
        mr: 0.5,
        flex: '0 0 auto',
        display: 'inline-flex',
        alignItems: 'center',
        height: 20,
        px: 1,
        border: '1.5px solid',
        borderColor: 'currentColor',
        borderRadius: 0.75,
        color: sello.tono === 'aviso' ? PALETA.aviso : 'text.primary',
        fontSize: 11,
        fontWeight: 700,
        letterSpacing: '0.14em',
        lineHeight: 1,
        textTransform: 'uppercase',
        whiteSpace: 'nowrap',
        userSelect: 'none',
        cursor: 'default',
        opacity: 0.8,
        transform: 'rotate(-3deg)',
        '@keyframes sello-cae': { from: { opacity: 0, transform: 'rotate(-3deg) scale(1.18)' }, to: { opacity: 0.8, transform: 'rotate(-3deg) scale(1)' } },
        animation: `sello-cae ${DURA.entrada}ms ${CURVA} both`,
        '@media (prefers-reduced-motion: reduce)': { animation: 'none' },
      }}
    >
      {sello.texto}
    </Box>
  )
}
