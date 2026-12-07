/**
 * EL MARGEN DE LA GUÍA: lo que hay que tener en cuenta al escribir una parte, al COSTADO del texto y no encima
 * (Edison, 2026-12-02, sobre la pantalla del articulado del PL-2026-010: «mejorar visualmente toda esta información y
 * ver la forma de ubicarla en otro lugar para que no ocupe espacio; puede ser como la que hace las observaciones de
 * gestión documental, ese formato podemos adoptar aquí» · «mira, ya ni deja ver el editor, reorganizar visualmente
 * por favor»).
 *
 * Antes esto eran dos bloques sobre el cuadro de escritura: tres líneas de dependencias y un panel de cuatro
 * renglones de prosa con el botón del verificador. Con un articulado de 2 249 palabras quedaban DOS ARTÍCULOS a la
 * vista. Aquí se adopta el formato del margen de revisión de Gestión documental
 * (`qillqa/frontend/src/componentes/revision/MargenRevision.tsx`): una tira sobre el relleno derecho reservado, con
 * marcas de 24 px que se abren al pasar el puntero y se fijan con un clic, y una tarjeta que puede montarse sobre la
 * vista del PDF. Cuesta ancho y CERO ALTO: el texto no pierde ni una línea.
 *
 * Lo que no se esconde: las restricciones del gasto siguen a la vista en una sola línea tenue, en su forma más corta
 * («ni órgano, ni plaza, ni oficina · vigencia al día siguiente · no toca carrera pública»). La frase entera, de qué
 * parte sale, los plazos y el verificador están en su tarjeta, a un toque.
 */
import { useMemo, useRef, useState, type ReactNode } from 'react'
import AccountTreeIcon from '@mui/icons-material/AccountTree'
import Box from '@mui/material/Box'
import Popover from '@mui/material/Popover'
import RuleIcon from '@mui/icons-material/Rule'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { alpha, type SxProps, type Theme } from '@mui/material/styles'
import { PALETA } from '@qillqa/tiqsi'
import GuiaDeLaFormula from './GuiaDeLaFormula'
import { Dato, LETRA, Seccion } from './fichaTaller'
import { plazosDe, restriccionesDe, resumenDelGasto } from '../restriccionesDelGasto'
import type { ParteConTexto } from '../restriccionesDelGasto'
import type { Dependencias } from '../ordenDeEscritura'

/** Lo que el margen necesita de una parte para nombrarla y abrirla. */
interface ParteNombrada { clave: string; titulo: string; palabras?: number }

/** El ancho de la tira, como en el margen de revisión: la marca y su aire. */
const ANCHO = 34

type Cual = 'gasto' | 'alimenta'

/** Otra parte del proyecto, en su línea: un toque la abre. Se dice si todavía está vacía. */
function EnlaceParte({ titulo, vacia, alIr }: { titulo: string; vacia?: boolean; alIr: () => void }) {
  return (
    <Box role="button" onClick={alIr} title={`Abrir «${titulo}»`}
      sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75, px: 0.75, py: 0.4, mx: -0.75, borderRadius: 1.5,
        cursor: 'pointer', minHeight: { xs: 40, lg: 0 }, '&:hover': { bgcolor: 'action.hover' } }}>
      <Typography sx={{ fontSize: LETRA.nota, lineHeight: 1.5, color: 'text.primary', flex: 1, minWidth: 0 }}>
        {titulo}{vacia ? <Box component="span" sx={{ color: PALETA.textoTenue }}> · vacía</Box> : null}
      </Typography>
      <Typography aria-hidden sx={{ fontSize: LETRA.mini, color: PALETA.textoTenue, flexShrink: 0 }}>›</Typography>
    </Box>
  )
}

/** Lo que alimenta a esta parte y que no es otra parte, sino una pieza del Taller: no se abre desde aquí. */
function PiezaQueAlimenta({ nombre }: { nombre: string }) {
  return (
    <Typography sx={{ fontSize: LETRA.nota, lineHeight: 1.5, color: 'text.secondary', px: 0.75, py: 0.4 }}>
      {nombre} <Box component="span" sx={{ fontSize: LETRA.mini, color: PALETA.textoTenue }}>· pieza del Taller</Box>
    </Typography>
  )
}

export default function MargenDeLaGuia({ pid, partes, clave, grupo, dep, alIrParte, sx, children }: {
  pid: number
  /** Las partes del proyecto con su texto: de ahí se leen las restricciones y los plazos. */
  partes: (ParteConTexto & ParteNombrada)[]
  /** La parte que se está escribiendo. */
  clave: string
  /** Su grupo: el gasto y la técnica legislativa solo atan a la fórmula legal. */
  grupo: string
  dep: Dependencias<ParteNombrada>
  alIrParte: (clave: string) => void
  /** El sitio que ocupaba el cuadro del editor: la cadena flex de las tres columnas pasa por aquí. */
  sx?: SxProps<Theme>
  children: ReactNode
}) {
  const [abierta, abrir] = useState<{ cual: Cual; en: HTMLElement } | null>(null)
  // Abierta con el puntero (se cierra al salir) o FIJADA con un clic (se queda), igual que en Gestión documental.
  const [fijada, setFijada] = useState(false)
  const cierre = useRef(0)
  const marcas = useRef<Record<string, HTMLElement | null>>({})

  // Leer el texto de hasta cuatro partes en cada pintado se nota en la máquina (lección del editor de piezas): se
  // rehace solo cuando la página vuelve a leer el proyecto, que es cuando el texto puede haber cambiado.
  const { restricciones, plazos } = useMemo(
    () => ({ restricciones: restriccionesDe(partes), plazos: plazosDe(partes) }), [partes])
  const cortas = resumenDelGasto(restricciones)

  const deLaFormula = grupo === 'formula' && clave !== 'titulo'
  const hayDep = dep.alimentan.length > 0 || dep.piezas.length > 0 || dep.alimentaA.length > 0 || Boolean(dep.obliga)
  const cuales: { cual: Cual; icono: ReactNode; titulo: string }[] = [
    ...(deLaFormula ? [{
      cual: 'gasto' as Cual, icono: <RuleIcon sx={{ fontSize: 15 }} />,
      titulo: 'Lo que el gasto ya decidió, los plazos que hay que repetir y la revisión de técnica legislativa',
    }] : []),
    ...(hayDep ? [{
      cual: 'alimenta' as Cual, icono: <AccountTreeIcon sx={{ fontSize: 15 }} />,
      titulo: 'Qué alimenta a esta parte, a qué alimenta ella y qué queda obligada a honrar',
    }] : []),
  ]

  const quedarse = () => window.clearTimeout(cierre.current)
  // Un respiro antes de cerrar: el puntero cruza el hueco entre la marca y la tarjeta sin perderla.
  const irse = () => {
    if (fijada) return
    quedarse()
    cierre.current = window.setTimeout(() => abrir(null), 220)
  }
  const asomar = (cual: Cual) => {
    const en = marcas.current[cual]
    if (!en) return
    quedarse()
    abrir((previa) => (previa && previa.cual === cual ? previa : { cual, en }))
  }
  const fijar = (cual: Cual, en: HTMLElement) => { quedarse(); abrir({ cual, en }); setFijada(true) }

  return (
    <Box sx={{ position: 'relative', ...(cuales.length ? { pr: `${ANCHO}px` } : {}), ...sx }}>
      {/* A LA VISTA mientras se escribe: las restricciones en su forma más corta, en una línea. Toda la línea abre
          la tarjeta, donde está cada frase entera y de qué parte sale. */}
      {deLaFormula && cortas.length > 0 && (
        <Box role="button" aria-label="Lo que el gasto ya decidió, entero"
          onClick={(e) => fijar('gasto', e.currentTarget)}
          onMouseEnter={() => asomar('gasto')} onMouseLeave={irse}
          sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75, px: 0.5, py: { xs: 0.5, lg: 0.25 }, mb: 0.25,
            borderRadius: 1, cursor: 'pointer', minHeight: { xs: 44, lg: 0 }, '&:hover': { bgcolor: 'action.hover' } }}>
          <Typography sx={{ fontSize: 10.5, fontWeight: 700, letterSpacing: 0.5, textTransform: 'uppercase', color: 'text.disabled', flexShrink: 0 }}>
            El gasto
          </Typography>
          <Typography sx={{ fontSize: 12.5, lineHeight: 1.4, color: 'text.secondary', minWidth: 0,
            display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: { xs: 2, lg: 1 }, overflow: 'hidden' }}>
            {cortas.join(' · ')}
          </Typography>
        </Box>
      )}
      {children}
      {/* LA TIRA: fuera del flujo, sobre el relleno reservado. No mueve el texto ni le quita alto. */}
      {cuales.length > 0 && (
        <Box sx={{ position: 'absolute', top: 0, right: 0, display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 0.5 }}>
          {cuales.map((m) => (
            <Tooltip key={m.cual} placement="left" title={abierta?.cual === m.cual ? '' : m.titulo}>
              <Box component="button" aria-label={m.titulo} data-qinti=""
                ref={(el: HTMLElement | null) => { marcas.current[m.cual] = el }}
                onMouseEnter={() => asomar(m.cual)} onMouseLeave={irse} onFocus={() => asomar(m.cual)}
                onClick={(e) => { e.stopPropagation(); fijar(m.cual, e.currentTarget) }}
                sx={{
                  display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 0.25,
                  height: { xs: 44, lg: 24 }, minWidth: { xs: 32, lg: 28 }, px: 0.5, border: 0, borderRadius: 1,
                  cursor: 'pointer', lineHeight: 1,
                  // Tinta, no alarma: esto no es una observación que haya que atender, es la guía de lo que se escribe.
                  color: 'text.secondary', bgcolor: alpha(PALETA.primario, 0.10),
                  transition: 'background-color .12s ease',
                  '&:hover, &:focus-visible': { bgcolor: alpha(PALETA.primario, 0.2), color: 'text.primary' },
                }}>
                {m.icono}
              </Box>
            </Tooltip>
          ))}
        </Box>
      )}
      {/* LA TARJETA se abre al costado y puede quedar sobre la vista del PDF (el acuerdo del margen de revisión,
          2026-11-28: «no importa si tapa al pdf»). Dentro de la columna taparía justo el texto que acompaña. */}
      {/* `keepMounted`: la revisión de técnica legislativa se pide a mano y vive en el estado de su tarjeta. Si la
          tarjeta se desmontara al apartar el puntero, el informe se perdería y habría que volver a pedirlo. */}
      <Popover keepMounted open={Boolean(abierta)} anchorEl={abierta?.en}
        onClose={() => { quedarse(); abrir(null); setFijada(false) }}
        anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'left' }}
        disableAutoFocus={!fijada} disableEnforceFocus={!fijada} disableRestoreFocus={!fijada} hideBackdrop={!fijada}
        sx={fijada ? undefined : { pointerEvents: 'none' }}
        slotProps={{ paper: {
          onMouseEnter: quedarse,
          onMouseLeave: irse,
          sx: { ml: 1, p: 1.25, width: 392, maxWidth: '86vw', maxHeight: '64vh', overflowY: 'auto',
            borderRadius: 2.5, boxShadow: 3, pointerEvents: 'auto' },
        } }}>
        {deLaFormula && (
          <Box sx={{ display: abierta?.cual === 'gasto' ? 'block' : 'none' }}>
            <GuiaDeLaFormula pid={pid} partes={partes} clave={clave} restricciones={restricciones} plazos={plazos}
              alIrParte={(c) => { abrir(null); setFijada(false); alIrParte(c) }} />
          </Box>
        )}
        {hayDep && (
          <Box sx={{ display: abierta?.cual === 'alimenta' ? 'block' : 'none' }}>
            {/* 2026-12-03 (Edison: «también mejorar visualmente»): eran dos frases con los nombres pegados por
                puntos medios, donde no se veía dónde acababa uno y empezaba el otro. Ahora cada parte es una línea
                que se abre, con la misma voz de las demás fichas del Taller. */}
            <Seccion primera titulo="Qué alimenta a qué" de="orden de escritura">
              {(dep.alimentan.length > 0 || dep.piezas.length > 0) && (
                <Dato entrada="La alimenta" ancho={88}>
                  {dep.alimentan.map((y) => (
                    <EnlaceParte key={y.clave} titulo={y.titulo} vacia={!y.palabras}
                      alIr={() => { abrir(null); setFijada(false); alIrParte(y.clave) }} />
                  ))}
                  {dep.piezas.map((x) => <PiezaQueAlimenta key={x} nombre={x} />)}
                </Dato>
              )}
              {dep.alimentaA.length > 0 && (
                <Dato entrada="Alimenta a" ancho={88}>
                  {dep.alimentaA.map((y) => (
                    <EnlaceParte key={y.clave} titulo={y.titulo}
                      alIr={() => { abrir(null); setFijada(false); alIrParte(y.clave) }} />
                  ))}
                </Dato>
              )}
              {dep.obliga && (
                <Dato entrada="Obliga a honrar" ancho={88}>
                  <Typography sx={{ fontSize: LETRA.nota, lineHeight: 1.6, color: 'text.primary', px: 0.75 }}>{dep.obliga}.</Typography>
                </Dato>
              )}
            </Seccion>
          </Box>
        )}
      </Popover>
    </Box>
  )
}
