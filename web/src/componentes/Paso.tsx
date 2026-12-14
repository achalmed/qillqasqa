/**
 * UN SOLO LENGUAJE VISUAL para los pasos del trámite (Edison 2026-09-05:
 * «casi siete formas diferentes de numerar»; «sutil, elegante y funcional»,
 * inspirado en el diseño corporativo de IBM).
 *
 * Tres piezas, y ninguna otra en todo el sistema:
 *
 *   · `NumeroPaso`  — el círculo de un paso, con su estado. Es EL MISMO
 *                     dibujo en los botones de la barra, en la ruta del
 *                     trámite y en las secciones de archivos.
 *                       pendiente : borde gris, número gris
 *                       actual    : relleno color de la casa, número blanco
 *                       hecho     : borde color de la casa, check
 *                       opcional  : borde punteado
 *   · `SubNumero`   — el «1.2» de los campos y secciones del formulario: un
 *                     rótulo pequeño, en cifras tabulares, gris. Igual dentro
 *                     de la etiqueta de un campo que en el título de una
 *                     sección. `Rotulo` lo pega al texto.
 *   · `RutaPasos`   — el indicador de progreso lineal (estilo Carbon de IBM):
 *                     círculos unidos por una línea fina, etiqueta debajo, y
 *                     una sola frase de orientación: «Siguiente: …».
 *   · `LineaPasos`  — la misma ruta en UNA línea, arriba de la ficha del
 *                     documento (2026-12-13): los mismos círculos con el
 *                     nombre al costado; en un panel angosto, puntos y solo
 *                     el nombre del paso de ahora.
 *
 * Todo lo que sea número de paso en la pantalla pasa por aquí. Si algo se ve
 * distinto en dos sitios, el error está en el sitio, no en este archivo.
 */
import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import CheckIcon from '@mui/icons-material/Check'
import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import type { Etapa } from '../flujo'
import { CURVA, DURA, PALETA, entrada } from '@qillqa/tiqsi'
import { ayudaDePaso, nombreCorto, type DatosPaso } from '../lineaPasos'

// Paleta de los pasos: un gris neutro para lo pendiente y el color de la casa
// para lo actual y lo hecho. Nada más.
const GRIS = PALETA.apagado
// El número y la palabra de lo pendiente, en el gris de texto: `apagado` da 3,4:1, que basta para el aro (WCAG 1.4.11)
// pero no para leer (1.4.3 pide 4,5:1; 2026-11-13).
const GRIS_TEXTO = PALETA.textoTenue
// La cifra del círculo, al paso de la escala de diseño más cercano y nunca bajo 11 px (2026-11-13: un círculo de 18 px
// daba 10 px; la escala está en qillqa/frontend/src/diseno.ts).
const ESCALA_LETRA = [11, 12, 13, 14, 16, 20, 24]
const enEscala = (px: number) => ESCALA_LETRA.reduce((a, b) => (Math.abs(b - px) < Math.abs(a - px) ? b : a))
const GRIS_LINEA = PALETA.borde
// Paso observado: el aviso de la paleta (dorado oscuro de la marca, paleta.ts), el mismo de
// «parcial»/«clave temporal» en Estilo.tsx. Sin naranja ni amarillo.
const AMBAR = PALETA.aviso

/** El círculo de un paso. `sobreOscuro` = va sobre la barra de color. */
export function NumeroPaso({
  paso,
  sobreOscuro = false,
  tamano = 20,
  siempreNumero = false,
}: {
  paso: Etapa
  sobreOscuro?: boolean
  tamano?: number
  /** El número aun con el paso hecho (sin check): donde otra marca ya dice el estado. */
  siempreNumero?: boolean
}) {
  const primario = sobreOscuro ? '#fff' : 'primary.main' // sobreOscuro: sobre una barra siempre oscura (visores)
  const observado = paso.estado === 'observado'
  const color = observado
    ? AMBAR
    : paso.actual || paso.hecho ? primario : sobreOscuro ? 'rgba(255,255,255,.7)' : GRIS
  return (
    <Box
      component="span"
      aria-label={`Paso ${paso.orden}`}
      sx={{
        width: tamano,
        height: tamano,
        flex: '0 0 auto',
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        borderRadius: '50%',
        boxSizing: 'border-box',
        fontSize: enEscala(tamano * 0.55),
        fontWeight: 600,
        lineHeight: 1,
        fontVariantNumeric: 'tabular-nums',
        border: '1.5px',
        borderStyle: paso.opcional && !paso.hecho ? 'dashed' : 'solid',
        borderColor: color,
        bgcolor: observado ? AMBAR : paso.actual ? primario : 'transparent',
        color: observado ? PALETA.sobrePrimario : paso.actual ? (sobreOscuro ? 'primary.main' : 'primary.contrastText') : color === GRIS ? GRIS_TEXTO : color,
        transition: 'all .15s',
      }}
    >
      {observado ? '!' : paso.hecho && !paso.actual && !siempreNumero ? <CheckIcon sx={{ fontSize: Math.round(tamano * 0.65) }} /> : paso.orden}
    </Box>
  )
}

/** «1.2» — sub-numeral de un campo o sección del paso 1 (Redactar). */
export function SubNumero({ n }: { n: string | number }) {
  return (
    <Box
      component="span"
      sx={{
        display: 'inline-block',
        mr: 0.75,
        fontSize: 12, // en la escala (0,78em daba 9,4 y 12,5 px según el título; 2026-11-13)
        fontWeight: 600,
        letterSpacing: '0.02em',
        fontVariantNumeric: 'tabular-nums',
        color: GRIS_TEXTO,
        verticalAlign: 'baseline',
      }}
    >
      {n}
    </Box>
  )
}

/** Etiqueta con su sub-numeral delante: `<Rotulo n="1.2">Asunto</Rotulo>`.
 *  Sin `n` devuelve el texto tal cual. */
export function Rotulo({ n, children }: { n?: string | number; children: React.ReactNode }) {
  if (n === undefined || n === null || n === '') return <>{children}</>
  return (
    <>
      <SubNumero n={n} />
      {children}
    </>
  )
}

/**
 * Indicador de progreso lineal. Círculos unidos por una línea de 1 px (la
 * línea ya recorrida va en color de la casa), etiqueta corta debajo. Con
 * `orientacion` (por defecto) añade la frase «Siguiente: …» al pie.
 */
export function RutaPasos({
  etapas,
  orientacion = true,
  compacto = false,
}: {
  etapas: Etapa[]
  /** Muestra «Siguiente: …» debajo. */
  orientacion?: boolean
  /** Sin etiquetas (solo círculos y línea), para espacios estrechos. */
  compacto?: boolean
}) {
  const actual = etapas.find((e) => e.actual)
  const observada = etapas.find((e) => e.estado === 'observado')
  const completo = etapas.length > 0 && etapas.every((e) => e.hecho || e.opcional)
  return (
    <Box>
      {/* En el celular la ruta entera no cabe (8 pasos × 56 px): se desplaza
          dentro de su recuadro en vez de ensanchar la página. */}
      <Box sx={{ display: 'flex', alignItems: 'flex-start', overflowX: 'auto' }}>
        {etapas.map((e, i) => {
          const siguiente = etapas[i + 1]
          // La línea que sale de un paso va «recorrida» si ese paso ya está
          // hecho (o es opcional y el siguiente ya empezó).
          const recorrida = e.hecho || (e.opcional && Boolean(siguiente?.hecho || siguiente?.actual))
          return (
            <Box
              key={e.clave}
              sx={{
                flex: i < etapas.length - 1 ? 1 : '0 0 auto',
                display: 'flex',
                flexDirection: 'column',
                minWidth: compacto ? 0 : 56,
              }}
            >
              <Box sx={{ display: 'flex', alignItems: 'center' }}>
                <Tooltip
                  title={`Paso ${e.orden} · ${e.titulo}${e.opcional ? ' (opcional)' : ''}. ${e.ayuda}`}
                >
                  <span>
                    <NumeroPaso paso={e} />
                  </span>
                </Tooltip>
                {i < etapas.length - 1 && (
                  <Box
                    sx={{
                      flex: 1,
                      height: '1px',
                      mx: 0.75,
                      bgcolor: recorrida ? 'primary.main' : GRIS_LINEA,
                      opacity: recorrida ? 0.55 : 1,
                    }}
                  />
                )}
              </Box>
              {!compacto && (
                <Typography
                  variant="caption"
                  sx={{
                    mt: 0.5,
                    pr: 1,
                    lineHeight: 1.2,
                    fontSize: 11,
                    color: e.actual ? 'primary.main' : e.hecho ? 'text.primary' : 'text.secondary',
                    fontWeight: e.actual ? 700 : 400,
                    opacity: e.hecho && !e.actual ? 0.75 : 1,
                  }}
                >
                  {e.titulo}
                  {e.opcional && (
                    <Box component="span" sx={{ display: 'block', fontSize: 11, color: GRIS_TEXTO }}>
                      opcional
                    </Box>
                  )}
                  {e.estado === 'observado' && (
                    <Box component="span" sx={{ display: 'block', fontSize: 11, color: AMBAR, fontWeight: 700 }}>
                      observado
                    </Box>
                  )}
                </Typography>
              )}
            </Box>
          )
        })}
      </Box>
      {orientacion && (
        <Stack direction="row" spacing={0.5} alignItems="center" sx={{ mt: compacto ? 0.75 : 1 }}>
          <ArrowForwardIcon sx={{ fontSize: 14, color: observada ? AMBAR : completo ? 'success.main' : 'primary.main' }} />
          <Typography variant="caption" sx={{ color: observada ? AMBAR : completo ? 'success.main' : 'primary.main', fontWeight: 600 }}>
            {observada
              ? `Observado en «${observada.titulo}»: subsane y vuelva a enviar`
              : completo
                ? 'Trámite completo'
                : actual
                  ? `Siguiente: ${actual.titulo}`
                  : 'Sin paso pendiente'}
          </Typography>
          {actual && !completo && !observada && (
            <Typography variant="caption" color="text.secondary" noWrap sx={{ display: { xs: 'none', md: 'block' } }}>
              — {actual.ayuda}
            </Typography>
          )}
        </Stack>
      )}
    </Box>
  )
}

// Bajo este ancho de SU contenedor (no de la ventana: la ficha también vive en un panel de la vista dividida) la línea
// se reduce a puntos y solo nombra el paso de ahora.
const angostaBajo = (px: number) => `@container (max-width: ${px - 0.05}px)`
const QUIETO = '@media (prefers-reduced-motion: reduce)'

/**
 * LA LÍNEA DE PASOS de la ficha (Edison 2026-12-13): de un vistazo, por dónde va el documento. Una sola línea con los
 * pasos reales (`tramite.etapas`): lo hecho con su marca, el de ahora en tinta, lo que falta tenue; «observado» no es un
 * paso más sino el estado del paso donde ocurrió. Solo informa: `alPulsar` enlaza un paso con algo que la ficha YA tiene
 * (ir a su sección), nunca crea una acción nueva. El tramo recorrido se alarga con una transición cuando el estado cambia.
 */
export function LineaPasos({
  etapas,
  datos,
  alPulsar,
  nombre = nombreCorto,
  ayuda: ayudaDe,
  etiqueta = 'Pasos del documento',
  angosta = 760,
}: {
  etapas: Etapa[]
  datos?: DatosPaso
  /** Otra línea con los mismos pasos (las etapas de un proyecto de ley): su nombre corto, su `title` y su rótulo. */
  nombre?: (e: Etapa) => string
  ayuda?: (e: Etapa) => string
  etiqueta?: string
  /** Bajo qué ancho de su contenedor se reduce a puntos: una línea con más pasos necesita más sitio. */
  angosta?: number
  /** Lo que hace tocar un paso, si la ficha ya tiene a dónde llevar; sin eso, el paso es solo un rótulo. */
  alPulsar?: (e: Etapa) => (() => void) | undefined
}) {
  const completo = etapas.length > 0 && etapas.every((e) => e.hecho || e.opcional)
  const ANGOSTA = angostaBajo(angosta)
  // En la línea angosta cabe UN nombre: el del paso observado si lo hay (es lo que hay que atender); si no, el de ahora.
  const nombrada = etapas.find((e) => e.estado === 'observado') ?? etapas.find((e) => e.actual)
  return (
    <Box
      role="list"
      aria-label={etiqueta}
      sx={{ containerType: 'inline-size', display: 'flex', alignItems: 'center', minHeight: 28, minWidth: 0, ...entrada(0) }}
    >
      {etapas.map((e, i) => {
        const siguiente = etapas[i + 1]
        const recorrida = e.hecho || (Boolean(e.opcional) && Boolean(siguiente?.hecho || siguiente?.actual))
        const observado = e.estado === 'observado'
        const destacado = e.actual || observado
        const accion = alPulsar?.(e)
        const ayuda = ayudaDe ? ayudaDe(e) : ayudaDePaso(e, datos)
        return (
          <Box key={e.clave} role="listitem" sx={{ display: 'flex', alignItems: 'center', flex: i < etapas.length - 1 ? '1 1 auto' : '0 0 auto', minWidth: 0, [ANGOSTA]: { flex: i < etapas.length - 1 ? (e === nombrada ? '1 1 auto' : '1 0 auto') : '0 0 auto' } }}>
            <Box
              component={accion ? 'button' : 'span'}
              type={accion ? 'button' : undefined}
              onClick={accion}
              title={ayuda}
              aria-label={ayuda}
              aria-current={e.actual ? 'step' : undefined}
              sx={{
                all: 'unset',
                boxSizing: 'border-box',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 0.75,
                minHeight: 24,
                flex: '0 0 auto',
                borderRadius: 12,
                cursor: accion ? 'pointer' : 'default',
                fontSize: 13,
                lineHeight: 1,
                whiteSpace: 'nowrap',
                color: destacado ? 'text.primary' : e.hecho ? 'text.secondary' : GRIS_TEXTO,
                fontWeight: destacado ? 600 : 400,
                transition: `color ${DURA.paso}ms`,
                '&:focus-visible': { outline: '2px solid', outlineColor: 'primary.main', outlineOffset: 2 },
                ...(accion ? { '&:hover .linea-nombre': { textDecoration: 'underline', textUnderlineOffset: '3px' } } : {}),
                // El punto de lo que no toca ahora: en la línea angosta reemplaza al círculo numerado.
                '& .linea-punto': {
                  display: 'none', width: 8, height: 8, borderRadius: '50%', boxSizing: 'border-box',
                  border: '1.5px solid', borderColor: e.hecho ? 'primary.main' : GRIS,
                  bgcolor: e.hecho ? 'primary.main' : 'transparent', opacity: e.hecho ? 0.55 : 1,
                  borderStyle: e.opcional && !e.hecho ? 'dashed' : 'solid',
                },
                [ANGOSTA]: e === nombrada
                  ? { flex: '0 1 auto', minWidth: 0, '& .linea-nombre': { minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis' } }
                  : destacado
                    ? { '& .linea-nombre': { display: 'none' } }
                    : { minWidth: 16, '& .linea-numero, & .linea-nombre': { display: 'none' }, '& .linea-punto': { display: 'block' } },
                [QUIETO]: { transition: 'none' },
              }}
            >
              <Box component="span" className="linea-numero" sx={{ display: 'inline-flex' }}><NumeroPaso paso={e} /></Box>
              <Box component="span" className="linea-punto" />
              <Box component="span" className="linea-nombre">
                {nombre(e)}
                {observado && <Box component="span" sx={{ color: AMBAR }}> · observado</Box>}
              </Box>
            </Box>
            {i < etapas.length - 1 && (
              <Box aria-hidden sx={{ flex: '1 1 0', minWidth: 8, height: '1px', mx: 0.75, bgcolor: GRIS_LINEA, position: 'relative', [ANGOSTA]: { mx: 0.25 } }}>
                <Box sx={{
                  position: 'absolute', inset: 0, bgcolor: 'primary.main', opacity: 0.55, transformOrigin: 'left center',
                  transform: recorrida ? 'scaleX(1)' : 'scaleX(0)', transition: `transform ${DURA.entrada}ms ${CURVA}`,
                  [QUIETO]: { transition: 'none' },
                }} />
              </Box>
            )}
          </Box>
        )
      })}
      {/* Sin paso pendiente no hay nombre que mostrar en la línea angosta: se dice que terminó. */}
      {completo && (
        <Box component="span" sx={{ display: 'none', ml: 1, fontSize: 13, fontWeight: 600, color: 'text.primary', whiteSpace: 'nowrap', [ANGOSTA]: { display: 'inline' } }}>
          Completo
        </Box>
      )}
    </Box>
  )
}
