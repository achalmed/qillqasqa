import { Fragment, useEffect, useMemo, useState } from 'react'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import CircularProgress from '@mui/material/CircularProgress'
import useMediaQuery from '@mui/material/useMediaQuery'
import { alpha, useTheme } from '@mui/material/styles'
import { camposCambiados, compararEnFilas, compararTextos, textoDeCuerpo, type FilaComparada, type Trozo } from '../diferencias'

/** Una versión a comparar: rótulo («v3 · Ana Pérez, 05/10 12:30»), cuerpo
 * TipTap y, en los documentos, sus campos del formulario. */
export interface LadoComparado {
  etiqueta: string
  cuerpo: unknown
  campos?: Record<string, unknown>
}

/** Nombres legibles de los campos más comunes; el resto, su clave sin «_». */
const NOMBRE_CAMPO: Record<string, string> = {
  asunto: 'Asunto',
  fecha: 'Fecha',
  lugar: 'Lugar',
  saludo: 'Saludo',
  sumilla: 'Sumilla',
  referencia: 'Referencia',
  con_copia: 'Con copia',
  anexos: 'Anexos',
  destinatario_tratamiento: 'Tratamiento',
  destinatario_nombre: 'Destinatario',
  destinatario_cargo: 'Cargo del destinatario',
  destinatario_institucion: 'Institución del destinatario',
}
const nombreCampo = (c: string) =>
  NOMBRE_CAMPO[c] ?? (c.startsWith('fmt_') ? `Formato: ${c.slice(4).replace(/_/g, ' ')}` : c.replace(/_/g, ' '))

/** Un trozo: igual tal cual, lo agregado subrayado en verde y lo quitado tachado en rojo. */
function Marca({ trozo }: { trozo: Trozo }) {
  if (trozo.tipo === 'igual') return <span>{trozo.texto}</span>
  return (
    <Box
      component={trozo.tipo === 'agregado' ? 'ins' : 'del'}
      sx={(tema) => ({
        textDecoration: trozo.tipo === 'agregado' ? 'underline' : 'line-through',
        bgcolor: alpha(trozo.tipo === 'agregado' ? tema.palette.success.main : tema.palette.error.main, 0.18),
        color: trozo.tipo === 'agregado' ? 'success.dark' : 'error.dark',
        borderRadius: 0.5,
      })}
    >
      {trozo.texto}
    </Box>
  )
}

/** Texto con lo agregado subrayado en verde y lo quitado tachado en rojo, todo
 * en una sola columna (la vista del celular y la de los campos sueltos). */
export function TextoComparado({ trozos }: { trozos: Trozo[] }) {
  return (
    <Box component="div" sx={{ whiteSpace: 'pre-wrap', lineHeight: 1.7, fontSize: 14 }}>
      {trozos.map((t, i) => (
        <Marca key={i} trozo={t} />
      ))}
    </Box>
  )
}

/** Un lado de una fila de la vista en dos paneles: sin fondo si la línea no
 * cambió, con un tinte tenue si cambió y rayado si ese lado no tiene línea. */
function Celda({ trozos, lado }: { trozos: Trozo[] | null; lado: 'antes' | 'despues' }) {
  const cambiada = trozos?.some((t) => t.tipo !== 'igual') ?? false
  return (
    <Box
      sx={(tema) => ({
        px: 1.25,
        py: 0.75,
        borderTop: 1,
        borderRight: lado === 'antes' ? 1 : 0,
        borderColor: 'divider',
        whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere',
        fontSize: 14,
        lineHeight: 1.7,
        bgcolor:
          trozos === null
            ? alpha(tema.palette.text.primary, 0.035)
            : cambiada
              ? alpha(lado === 'antes' ? tema.palette.error.main : tema.palette.success.main, 0.07)
              : 'transparent',
      })}
    >
      {trozos?.map((t, i) => (
        <Marca key={i} trozo={t} />
      ))}
    </Box>
  )
}

/** La cabecera pegajosa de cada panel: «Antes · v8», «Después · v9». */
function Cabecera({ lado, etiqueta }: { lado: 'antes' | 'despues'; etiqueta: string }) {
  return (
    <Box
      sx={{
        position: 'sticky',
        top: 0,
        zIndex: 1,
        px: 1.25,
        py: 0.75,
        bgcolor: 'background.paper',
        borderRight: lado === 'antes' ? 1 : 0,
        borderColor: 'divider',
      }}
    >
      <Typography variant="caption" noWrap component="p" sx={{ fontWeight: 600 }}>
        {lado === 'antes' ? 'Antes' : 'Después'} · {etiqueta.split(' · ')[0]}
      </Typography>
    </Box>
  )
}

/** Lo que se pinta en la rejilla: un título de sección, una nota, una fila o un
 * tramo sin cambios plegado. */
type Elemento =
  | { clase: 'titulo'; texto: string }
  | { clase: 'nota'; texto: string }
  | { clase: 'fila'; fila: FilaComparada }
  | { clase: 'plegado'; filas: FilaComparada[] }

const cambio = (f: FilaComparada) =>
  f.izquierda === null || f.derecha === null || [...f.izquierda, ...f.derecha].some((t) => t.tipo !== 'igual')

/** Pliega las corridas largas de líneas iguales y deja una de contexto a cada
 * lado: en un documento de sesenta párrafos con dos cambios, el resto es ruido. */
const CORRIDA = 4
function plegar(filas: FilaComparada[]): Elemento[] {
  const fuera: Elemento[] = []
  let iguales: FilaComparada[] = []
  const soltar = () => {
    if (iguales.length > CORRIDA) {
      fuera.push({ clase: 'fila', fila: iguales[0] })
      fuera.push({ clase: 'plegado', filas: iguales.slice(1, -1) })
      fuera.push({ clase: 'fila', fila: iguales[iguales.length - 1] })
    } else for (const f of iguales) fuera.push({ clase: 'fila', fila: f })
    iguales = []
  }
  for (const f of filas) {
    if (cambio(f)) {
      soltar()
      fuera.push({ clase: 'fila', fila: f })
    } else iguales.push(f)
  }
  soltar()
  return fuera
}

/** El cuerpo de «Qué cambió», sin ventana: los datos del formulario que cambiaron y el texto
 * con las diferencias marcadas. Lo usan la ventana de abajo y la Mesa de revisión (2026-12-15),
 * que lo pone en una columna angosta (`unaColumna`). */
export function CambiosEntreVersiones({
  antes,
  despues,
  unaColumna = false,
}: {
  antes: LadoComparado | null
  despues: LadoComparado | null
  unaColumna?: boolean
}) {
  const tema = useTheme()
  const angosta = useMediaQuery(tema.breakpoints.down('md')) || unaColumna
  const [abiertos, setAbiertos] = useState<number[]>([])
  useEffect(() => setAbiertos([]), [antes, despues])

  const listo = antes !== null && despues !== null
  const campos = useMemo(
    () => (antes && despues && (antes.campos || despues.campos) ? camposCambiados(antes.campos, despues.campos) : []),
    [antes, despues],
  )
  const textoAntes = useMemo(() => (antes ? textoDeCuerpo(antes.cuerpo) : ''), [antes])
  const textoDespues = useMemo(() => (despues ? textoDeCuerpo(despues.cuerpo) : ''), [despues])
  const cambioTexto = textoAntes !== textoDespues
  const sinCambioTexto = `El texto no cambió${campos.length ? '; solo los datos de arriba' : ''}.`

  const elementos = useMemo<Elemento[]>(() => {
    if (!listo || angosta) return []
    const fuera: Elemento[] = []
    for (const c of campos) {
      fuera.push({ clase: 'titulo', texto: nombreCampo(c.clave) })
      fuera.push(...plegar(compararEnFilas(c.antes, c.despues)))
    }
    fuera.push({ clase: 'titulo', texto: 'Texto' })
    if (cambioTexto) fuera.push(...plegar(compararEnFilas(textoAntes, textoDespues)))
    else fuera.push({ clase: 'nota', texto: sinCambioTexto })
    return fuera
  }, [listo, angosta, campos, cambioTexto, sinCambioTexto, textoAntes, textoDespues])

  const leyenda = (
    <Typography variant="caption" color="text.secondary" component="p" sx={{ mb: 1.5 }}>
      <Box component="ins" sx={{ color: 'success.dark', textDecoration: 'underline' }}>Subrayado verde</Box>: se agregó ·{' '}
      <Box component="del" sx={{ color: 'error.dark' }}>tachado rojo</Box>: se quitó.
    </Typography>
  )

  return (
    <>
    {!listo && (
      <Box sx={{ display: 'grid', placeItems: 'center', py: 4 }}>
        <CircularProgress size={28} />
      </Box>
    )}
    {listo && angosta && (
      <>
        {leyenda}
        {campos.length > 0 && (
          <Box sx={{ mb: 2 }}>
            <Typography variant="subtitle2" sx={{ mb: 0.5 }}>
              Datos del documento
            </Typography>
            {campos.map((c) => (
              <Box key={c.clave} sx={{ mb: 1 }}>
                <Typography variant="caption" color="text.secondary">
                  {nombreCampo(c.clave)}
                </Typography>
                <TextoComparado trozos={compararTextos(c.antes, c.despues)} />
              </Box>
            ))}
          </Box>
        )}
        <Typography variant="subtitle2" sx={{ mb: 0.5 }}>
          Texto
        </Typography>
        {cambioTexto ? (
          <TextoComparado trozos={compararTextos(textoAntes, textoDespues)} />
        ) : (
          <Typography variant="body2" color="text.secondary">
            {sinCambioTexto}
          </Typography>
        )}
      </>
    )}
    {listo && !angosta && (
      <>
        {leyenda}
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            border: 1,
            borderColor: 'divider',
            borderRadius: 1,
            // «clip» y no «hidden»: con «hidden» la rejilla sería el contenedor de
            // desplazamiento y las cabeceras de los paneles dejarían de quedarse arriba.
            overflow: 'clip',
          }}
        >
          <Cabecera lado="antes" etiqueta={antes.etiqueta} />
          <Cabecera lado="despues" etiqueta={despues.etiqueta} />
          {elementos.map((e, i) => {
            if (e.clase === 'titulo')
              return (
                <Box
                  key={i}
                  sx={(t) => ({
                    gridColumn: '1 / -1',
                    px: 1.25,
                    py: 0.5,
                    borderTop: 1,
                    borderColor: 'divider',
                    bgcolor: alpha(t.palette.text.primary, 0.04),
                  })}
                >
                  <Typography variant="caption" color="text.secondary" sx={{ fontWeight: 600 }}>
                    {e.texto}
                  </Typography>
                </Box>
              )
            if (e.clase === 'nota')
              return (
                <Box key={i} sx={{ gridColumn: '1 / -1', px: 1.25, py: 1, borderTop: 1, borderColor: 'divider' }}>
                  <Typography variant="body2" color="text.secondary">
                    {e.texto}
                  </Typography>
                </Box>
              )
            if (e.clase === 'plegado')
              return abiertos.includes(i) ? (
                <Fragment key={i}>
                  {e.filas.map((f, j) => (
                    <Fragment key={j}>
                      <Celda trozos={f.izquierda} lado="antes" />
                      <Celda trozos={f.derecha} lado="despues" />
                    </Fragment>
                  ))}
                </Fragment>
              ) : (
                <Box key={i} sx={{ gridColumn: '1 / -1', borderTop: 1, borderColor: 'divider' }}>
                  <Button
                    size="small"
                    color="inherit"
                    fullWidth
                    onClick={() => setAbiertos((a) => [...a, i])}
                    sx={{ justifyContent: 'flex-start', px: 1.25, color: 'text.secondary', fontWeight: 400 }}
                  >
                    Mostrar {e.filas.length} párrafos iguales
                  </Button>
                </Box>
              )
            return (
              <Fragment key={i}>
                <Celda trozos={e.fila.izquierda} lado="antes" />
                <Celda trozos={e.fila.derecha} lado="despues" />
              </Fragment>
            )
          })}
        </Box>
      </>
    )}
    </>
  )
}

/** Qué cambió entre dos versiones (2026-10-05, «como en Google Docs»): los
 * datos del formulario que cambiaron y el texto con las diferencias marcadas.
 * Desde el 2026-11-28, en dos paneles —antes a la izquierda, después a la
 * derecha, como la vista partida de GitHub—; en el celular, una sola columna.
 * Lo usan las versiones de los documentos y las de las partes del proyecto. */
export default function ComparadorVersiones({
  abierto,
  alCerrar,
  antes,
  despues,
}: {
  abierto: boolean
  alCerrar: () => void
  antes: LadoComparado | null
  despues: LadoComparado | null
}) {
  const angosta = useMediaQuery(useTheme().breakpoints.down('md'))
  const listo = antes !== null && despues !== null
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth={angosta ? 'md' : 'lg'} scroll="paper">
      <DialogTitle sx={{ pb: 0.5 }}>
        Qué cambió
        {listo && (
          <Typography variant="body2" color="text.secondary">
            De {antes.etiqueta} a {despues.etiqueta}
          </Typography>
        )}
      </DialogTitle>
      <DialogContent dividers>
        <CambiosEntreVersiones antes={antes} despues={despues} />
      </DialogContent>
    </Dialog>
  )
}
