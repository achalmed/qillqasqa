/**
 * LA VOZ VISUAL DE LAS FICHAS DEL TALLER (2026-12-03): las piezas con que se pintan el sustento de un componente,
 * la guía de la fórmula legal y las dependencias entre partes, que son tres respuestas a la misma pregunta —«por qué
 * esto dice lo que dice»— y hasta hoy se veían de tres maneras distintas.
 *
 * Edison, pantalla por pantalla: «está muy abrumador y no da ganas de leer», «también mejorar visualmente». El
 * remedio no es recortar lo que se dice, sino darle jerarquía: una entrada corta a la izquierda y el texto al lado,
 * secciones que empiezan con su raya, lo accesorio al pie en su bloque y nada en un gris que no se pueda leer.
 *
 * Las medidas salen de la escala de diseño del anfitrión (`qillqa/frontend/src/diseno.ts`), que un módulo no importa:
 * letra 11-16, espacio en la rejilla de 4, contraste de 1.4.3 y el renglón atado a unos 72-84 caracteres.
 */
import type { ReactNode } from 'react'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { PALETA } from '@qillqa/tiqsi'

/** La escala de letra del anfitrión, copiada como en `Paso.tsx`. */
export const LETRA = { mini: 11, pequeno: 12, nota: 13, base: 14, destacado: 16 } as const

/** El rótulo de una sección y, al otro extremo, de dónde sale lo que viene. */
export function RotuloFicha({ titulo, de, accion }: { titulo: string; de?: string; accion?: ReactNode }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1, mb: 1 }}>
      <Typography sx={{ fontSize: LETRA.mini, fontWeight: 700, letterSpacing: 0.6, textTransform: 'uppercase', color: 'text.secondary', flex: 1, minWidth: 0 }}>
        {titulo}
      </Typography>
      {de && <Typography sx={{ fontSize: LETRA.mini, color: PALETA.textoTenue, flexShrink: 0 }}>{de}</Typography>}
      {accion}
    </Box>
  )
}

/** Una sección: su raya, su rótulo y lo que trae. La primera de una ficha va sin raya (`primera`). */
export function Seccion({ titulo, de, accion, primera = false, children }: {
  titulo: string; de?: string; accion?: ReactNode; primera?: boolean; children: ReactNode
}) {
  return (
    <Box sx={primera ? { mt: 0 } : { mt: 3, pt: 1.5, borderTop: '1px solid', borderColor: PALETA.borde }}>
      <RotuloFicha titulo={titulo} de={de} accion={accion} />
      {children}
    </Box>
  )
}

/** Una cosa de la ficha: su entrada corta a la izquierda y el texto al lado (en pantalla angosta, encima). */
export function Dato({ entrada, ancho = 104, children }: { entrada: string; ancho?: number; children: ReactNode }) {
  return (
    <Box sx={{ display: 'grid', gap: { xs: 0.25, sm: 1.5 }, gridTemplateColumns: { xs: '1fr', sm: `${ancho}px minmax(0, 1fr)` }, mb: 1.5 }}>
      <Typography sx={{ fontSize: LETRA.mini, fontWeight: 600, letterSpacing: 0.4, textTransform: 'uppercase', color: PALETA.textoTenue, mt: { sm: 0.3 } }}>
        {entrada}
      </Typography>
      <Box sx={{ fontSize: LETRA.nota, lineHeight: 1.6, color: 'text.primary', maxWidth: '72ch' }}>{children}</Box>
    </Box>
  )
}

/** Un renglón que lleva a otro sitio: su texto y, al final, de dónde sale. Toda la fila es el objetivo. */
export function FilaFicha({ texto, titulo, de, alIr }: { texto: ReactNode; titulo?: string; de?: string; alIr: () => void }) {
  return (
    <Box role="button" onClick={alIr} title={titulo}
      sx={{ display: 'flex', alignItems: 'baseline', gap: 1, px: 0.75, py: 0.6, borderRadius: 1.5, cursor: 'pointer',
        minHeight: { xs: 44, lg: 0 }, '&:hover': { bgcolor: 'action.hover' } }}>
      <Typography component="div" sx={{ fontSize: LETRA.nota, lineHeight: 1.5, color: 'text.primary', flex: 1, minWidth: 0 }}>{texto}</Typography>
      {de && <Typography sx={{ fontSize: LETRA.mini, color: PALETA.textoTenue, whiteSpace: 'nowrap', flexShrink: 0 }}>{de} ›</Typography>}
    </Box>
  )
}

/** Lo accesorio, al pie y en su bloque: un aviso por línea, no un párrafo gris claro. */
export function AlPie({ titulo, frases, children }: { titulo: string; frases?: string[]; children?: ReactNode }) {
  if (!frases?.length && !children) return null
  return (
    <Box sx={{ mt: 2.5, borderRadius: 2, bgcolor: PALETA.superficieTenue, px: 1.5, py: 1.25 }}>
      <Typography sx={{ fontSize: LETRA.mini, fontWeight: 700, letterSpacing: 0.6, textTransform: 'uppercase', color: 'text.secondary' }}>
        {titulo}
      </Typography>
      {(frases ?? []).map((f) => (
        <Typography key={f} sx={{ fontSize: LETRA.pequeno, lineHeight: 1.5, color: 'text.secondary', mt: 0.5, pl: 1.25, textIndent: -10, maxWidth: '84ch' }}>
          · {f}
        </Typography>
      ))}
      {children}
    </Box>
  )
}
