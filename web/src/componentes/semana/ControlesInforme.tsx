/**
 * Las piezas con que el editor del informe muestra y controla LO AUTOMÁTICO del PDF (2026-11-12; Edison: «no tengo el
 * control total de la información que se muestra en el PDF»). Lo que el generador escribe solo (lib/control.py del
 * generador, GET /api/semanas/{id}/automaticos) se ve aquí tal cual saldrá, y se puede reescribir o quitar:
 *
 *   - `TituloParte`: el título de la parte como sale en el PDF; el lápiz lo cambia (informe.yaml → titulos).
 *   - `TextoAutomatico`: un texto que se calcula (el párrafo del balance, el registro fotográfico): «Reescribir» lo pasa
 *     a un texto propio, «Usar el automático» vuelve, «Quitar del PDF» lo saca (informe.yaml → ocultar).
 *   - `ListaAutomatica`: una lista que sale de los datos (la ruta día por día, los pedidos urgentes): se ve y se quita;
 *     su contenido se cambia donde nace (lo dice `origen`).
 *   - `Origen`: una línea tenue «Viene de … · Cambiar» para lo que se edita en otra pestaña o en el perfil.
 *
 * Sin pastillas ni cajas de colores: texto tenue para lo automático y botones de texto, como el resto del editor.
 */
import type { ReactNode } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import EditOutlinedIcon from '@mui/icons-material/EditOutlined'
import { pedirTexto } from '@qillqa/tiqsi'
import { PALETA } from '@qillqa/tiqsi'
import EditorTextoInforme from './EditorTextoInforme'

/** El título de una parte, como sale en el PDF, con su lápiz. `auto` es el de siempre; `propio`, el cambiado. */
export function TituloParte({ auto, propio, alCambiar, nivel = 'parte', pagina }: {
  auto: string
  propio?: string
  alCambiar?: (v: string | null) => void
  nivel?: 'parte' | 'sub'
  /** Una línea tenue a la derecha (p. ej. «página 3» o «automático»). */
  pagina?: ReactNode
}) {
  const titulo = (propio ?? '').trim() || auto
  const cambiar = async () => {
    if (!alCambiar) return
    const v = await pedirTexto('Título como sale en el PDF (vacío: el de siempre).', { inicial: titulo, etiqueta: 'Título', aceptar: 'Cambiar' })
    if (v === null) return
    alCambiar(v.trim() && v.trim() !== auto ? v.trim() : null)
  }
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mb: nivel === 'parte' ? 1 : 0.5, minWidth: 0 }}>
      <Typography component={nivel === 'parte' ? 'h2' : 'h3'} sx={{ fontSize: nivel === 'parte' ? 20 : 14, fontWeight: 600, lineHeight: 1.3, minWidth: 0 }}>
        {titulo}
      </Typography>
      {alCambiar && (
        <Tooltip title={titulo !== auto ? `Cambiar el título (el de siempre: «${auto}»)` : 'Cambiar el título'}>
          <IconButton size="small" onClick={() => void cambiar()} aria-label={`Cambiar el título «${titulo}»`} sx={{ color: 'text.secondary', p: 0.5 }}>
            <EditOutlinedIcon sx={{ fontSize: 16 }} />
          </IconButton>
        </Tooltip>
      )}
      {titulo !== auto && alCambiar && (
        <Button size="small" onClick={() => alCambiar(null)} sx={{ py: 0, minHeight: 24, fontSize: 12, textTransform: 'none', color: 'text.secondary' }}>
          Usar «{auto}»
        </Button>
      )}
      <Box sx={{ flex: 1 }} />
      {pagina && <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>{pagina}</Typography>}
    </Box>
  )
}

/** Botones de texto pequeños, alineados a la derecha de un rótulo. */
function Acciones({ children }: { children: ReactNode }) {
  return <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', '& .MuiButton-root': { py: 0, minHeight: 24, fontSize: 13, textTransform: 'none' } }}>{children}</Box>
}

function Rotulo({ texto, estado, acciones }: { texto: string; estado: string; acciones: ReactNode }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', mb: 0.5 }}>
      <Typography sx={{ fontSize: 13, fontWeight: 600, color: 'text.secondary' }}>{texto}</Typography>
      <Typography sx={{ fontSize: 12, color: 'text.disabled' }}>{estado}</Typography>
      <Box sx={{ flex: 1 }} />
      <Acciones>{acciones}</Acciones>
    </Box>
  )
}

/** Lo automático, a la vista: tenue, sin caja de color, con una raya fina que no es una barra (un borde completo). */
function Vista({ children, oculto }: { children: ReactNode; oculto?: boolean }) {
  return (
    <Box sx={{ px: 1.5, py: 1, borderRadius: 1.5, border: '1px dashed', borderColor: 'divider', bgcolor: PALETA.superficieTenue,
      color: oculto ? 'text.disabled' : 'text.secondary', textDecoration: oculto ? 'line-through' : 'none', fontSize: 14, lineHeight: 1.55 }}>
      {children}
    </Box>
  )
}

/** Un texto que el generador calcula y que se puede reescribir o quitar. */
export function TextoAutomatico({ clave, etiqueta, auto, propio, oculto, alPropio, alOcultar, sinCalcular }: {
  clave: string
  etiqueta: string
  /** Lo que sale si no se cambia (de automaticos.json); vacío antes del primer borrador. */
  auto?: string
  propio?: string
  oculto: boolean
  alPropio: (v: string | null) => void
  alOcultar: (oculto: boolean) => void
  /** Qué decir cuando todavía no hay borrador (el texto se calcula al generar). */
  sinCalcular?: string
}) {
  const conPropio = (propio ?? '') !== ''
  const estado = oculto ? 'quitado del PDF' : conPropio ? 'texto propio' : 'automático'
  return (
    <Box>
      <Rotulo texto={etiqueta} estado={estado} acciones={<>
        {!oculto && !conPropio && <Button onClick={() => alPropio(auto || ' ')}>Reescribir</Button>}
        {!oculto && conPropio && <Button color="inherit" onClick={() => alPropio(null)}>Usar el automático</Button>}
        <Button color="inherit" onClick={() => alOcultar(!oculto)}>{oculto ? 'Volver a ponerlo' : 'Quitar del PDF'}</Button>
      </>} />
      {conPropio && !oculto ? (
        <EditorTextoInforme clave={clave} etiqueta="" valor={propio ?? ''} alCambiar={(v) => alPropio(v.trim() ? v : ' ')} minimo={64} />
      ) : (
        <Vista oculto={oculto}>{auto || sinCalcular || 'Se calcula al guardar el borrador.'}</Vista>
      )}
    </Box>
  )
}

/** Una lista que sale de los datos: se ve como saldrá y se quita; su contenido se cambia donde nace. */
export function ListaAutomatica({ etiqueta, oculto, alOcultar, origen, vacia, children }: {
  etiqueta: string
  oculto: boolean
  alOcultar: (oculto: boolean) => void
  origen?: ReactNode
  vacia?: string
  children?: ReactNode
}) {
  return (
    <Box>
      <Rotulo texto={etiqueta} estado={oculto ? 'quitada del PDF' : 'automática'} acciones={
        <Button color="inherit" onClick={() => alOcultar(!oculto)}>{oculto ? 'Volver a ponerla' : 'Quitar del PDF'}</Button>
      } />
      <Vista oculto={oculto}>{children || vacia || 'Se arma al guardar el borrador.'}</Vista>
      {origen}
    </Box>
  )
}

/** De dónde viene un dato que no se escribe aquí, y dónde se cambia. */
export function Origen({ children, accion, alPulsar }: { children: ReactNode; accion?: string; alPulsar?: () => void }) {
  return (
    <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.5, display: 'flex', alignItems: 'center', gap: 0.5, flexWrap: 'wrap' }}>
      {children}
      {accion && alPulsar && (
        <Button size="small" onClick={alPulsar} sx={{ py: 0, minHeight: 24, minWidth: 0, fontSize: 12, textTransform: 'none' }}>{accion}</Button>
      )}
    </Typography>
  )
}
