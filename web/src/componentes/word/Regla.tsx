/**
 * La REGLA del Formato Word (2026-10-19): una marca por centímetro al ancho de la hoja, con los
 * márgenes laterales del documento sombreados (los de `fmt_margenes`, que es lo que el PDF usa).
 * Solo informa: los márgenes se cambian en el panel Formato del formulario, para que un ajuste tenga
 * un único lugar (regla «todo conectado»).
 */
import { Fragment } from 'react'
import Box from '@mui/material/Box'
import { A4, marcasRegla, margenCm, PX_POR_CM } from './modelo'
import { PALETA } from '@qillqa/tiqsi'

export default function Regla({ campos, escala, papel }: {
  campos: Record<string, string> | undefined
  escala: number
  /** Una página que no es el A4 vertical (la hoja apaisada): su ancho y su margen lateral, en cm. */
  papel?: { anchoCm: number; margenCm: number }
}) {
  const anchoCm = papel?.anchoCm ?? A4.ancho
  const margenDe = papel?.margenCm ?? margenCm(campos)
  const marcas = papel
    ? Array.from({ length: Math.floor(anchoCm) + 1 }, (_, cm) => ({ cm, x: Math.round(cm * PX_POR_CM * escala), margen: cm < margenDe || cm > anchoCm - margenDe }))
    : marcasRegla(campos, escala)
  const ancho = Math.round(anchoCm * PX_POR_CM * escala)
  const margen = Math.round(margenDe * PX_POR_CM * escala)
  return (
    <Box aria-label={`Regla: márgenes de ${margenDe} cm`} sx={{ position: 'relative', width: ancho, height: 18, mx: 'auto', bgcolor: PALETA.superficieMedia, borderRadius: '3px 3px 0 0', overflow: 'hidden', userSelect: 'none' }}>
      <Box sx={{ position: 'absolute', left: margen, right: margen, top: 0, bottom: 0, bgcolor: 'background.paper' }} />
      {/* La cifra va al lado de su raya, no dentro: dentro, su fondo era la raya de 1 px (2026-11-13; 11 px, la escala). */}
      {marcas.map((m) => (
        <Fragment key={m.cm}>
          <Box sx={{ position: 'absolute', left: m.x, top: m.cm % 5 === 0 ? 4 : 10, bottom: 0, width: '1px', bgcolor: m.margen ? PALETA.apagado : PALETA.textoTenue }} />
          {m.cm % 5 === 0 && m.cm > 0 && m.cm < anchoCm && escala > 0.55 && (
            <Box component="span" sx={{ position: 'absolute', left: m.x + 3, top: 1, fontSize: 11, color: PALETA.textoTenue, lineHeight: 1 }}>{m.cm}</Box>
          )}
        </Fragment>
      ))}
    </Box>
  )
}
