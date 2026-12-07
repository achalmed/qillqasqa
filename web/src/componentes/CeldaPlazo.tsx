/**
 * El PLAZO DE RESPUESTA de lo que el despacho pide (2026-10-22, Edison: «que el sistema haga seguimiento de 15 y 7
 * días de los documentos presentados; visualmente fácil de saber en la bandeja, sutil, para mandar un documento de
 * reiteración en caso no responda»). Lo calcula el servidor (qillqasqa/servicios/plazos.py, art. 159 lit. e) del
 * Reglamento de la Cámara de Diputados): aquí solo se pinta.
 *
 * 2026-10-26 (Edison: «solo van a ver un número y eso no es tan bueno; que sea fácil generar la reiteración, de manera
 * similar a Mesa de partes para pedir más tiempo»): una pastilla tenue por situación (gris en plazo, arena por vencer,
 * rojo tenue vencido, salvia respondido) con la fecha de vencimiento debajo; al pasar el cursor, una tarjeta con el
 * inicio, el vencimiento, los días y la norma; y «Reiterar» abre `DialogoReiterar`, que muestra lo que se va a crear
 * antes de crearlo (como «Pedir ampliación» de un recibido).
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { alpha } from '@mui/material/styles'
import { PALETA, api } from '@qillqa/tiqsi'

export interface PlazoDoc {
  dias: number
  desde: string
  vence: string
  restantes: number
  situacion: 'en_plazo' | 'por_vencer' | 'vencido' | 'respondido'
  estimado: boolean
  /** De dónde sale el inicio: el cargo de recepción, la fecha fijada a mano o la del documento. */
  desde_origen?: 'cargo' | 'fijado' | 'documento'
  origen: 'automatico' | 'manual' | 'pegado' | 'reiteracion'
  reitera?: number | null
  reiterado: boolean
  reiteraciones: { id: number | null; numero: string; fecha: string }[]
  /** «pedido»: el art. 159 (o su reiteración); «solicitud»: otro oficio que pide algo, o activado a mano. */
  regla?: 'pedido' | 'solicitud'
  norma: string
  articulo: string
}

/** «Reglamento de la Cámara de Diputados, art. 159, literal e)» o, sin artículo, solo la norma. */
export const normaPlazo = (p: PlazoDoc) => (p.articulo ? `${p.norma}, art. ${p.articulo}` : p.norma)

export const ETIQUETA_PLAZO: Record<PlazoDoc['situacion'], string> = {
  en_plazo: 'En plazo', por_vencer: 'Por vencer', vencido: 'Vencido', respondido: 'Respondido',
}

/** La reiteración más reciente, si la hay. */
export const ultima = (p: PlazoDoc) => (p.reiteraciones.length ? p.reiteraciones[p.reiteraciones.length - 1] : undefined)

export const dm = (iso: string) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : '')
export const diasHabiles = (n: number) => `${n} día${n === 1 ? '' : 's'} hábil${n === 1 ? '' : 'es'}`

/** ¿Pide reiterar? Vencido, sin reiteración y sin respuesta. */
export const pideReiterar = (p?: PlazoDoc | null) => Boolean(p && p.situacion === 'vencido' && !p.reiterado)

/** Lo que dice el plazo en una frase corta: «Venció hace 4 días hábiles», «Vence hoy», «Quedan 3 días hábiles». */
export function cuandoPlazo(p: PlazoDoc): string {
  if (p.situacion === 'respondido') return 'Respondido'
  if (p.situacion === 'vencido') return `${p.reiterado ? 'Reiterado; venció' : 'Venció'} hace ${diasHabiles(-p.restantes)}`
  return p.restantes === 0 ? 'Vence hoy' : `Quedan ${diasHabiles(p.restantes)}`
}

/** Lo que dice el plazo en una línea, para el seguimiento. */
export function detallePlazo(p: PlazoDoc): string {
  const inicio = p.desde_origen === 'fijado' ? 'el inicio fijado a mano' : p.estimado ? 'la fecha del documento' : 'el cargo de recepción'
  const base = `${p.dias} días hábiles desde ${inicio} del ${dm(p.desde)}`
  const cuando = p.situacion === 'respondido' ? 'Respondido'
    : p.situacion === 'vencido' ? `Venció el ${dm(p.vence)} (hace ${diasHabiles(-p.restantes)})`
      : p.restantes === 0 ? 'Vence hoy' : `Vence el ${dm(p.vence)}: quedan ${diasHabiles(p.restantes)}`
  const reit = p.reiterado ? ` Reiterado${ultima(p)?.numero ? ` con ${ultima(p)?.numero}` : ''}.` : ''
  const de = p.origen === 'reiteracion' ? ' Es una reiteración: siete días.' : p.origen === 'manual' ? ' Activado a mano.' : ''
  return `${cuando}. ${base}; ${normaPlazo(p)}.${de}${reit}`
}

/** El plazo en una línea, para el resumen de la ficha y de la bandeja (2026-11-14): cuándo vence y si se reiteró; la
 *  cuenta de días, la norma y el origen quedan en `detallePlazo` (el título de la línea y el seguimiento completo). */
export function plazoBreve(p: PlazoDoc): string {
  return detallePlazo(p).split('. ')[0] + (p.reiterado ? ` · reiterado${ultima(p)?.numero ? ` con ${ultima(p)?.numero}` : ''}` : '')
}

/** Los colores de la pastilla: texto y fondo tenue. */
export function tonoPlazo(p: PlazoDoc): { color: string; fondo: string } {
  if (p.situacion === 'vencido' && !p.reiterado) return { color: PALETA.error, fondo: alpha(PALETA.error, 0.1) }
  if (p.situacion === 'por_vencer') return { color: PALETA.avisoOscuro, fondo: PALETA.avisoFondo }
  if (p.situacion === 'respondido') return { color: PALETA.exito, fondo: PALETA.exitoFondo }
  return { color: PALETA.textoSecundario, fondo: PALETA.velo }
}

/** Crea el borrador de la reiteración y devuelve su id. */
export async function reiterar(documentoId: number): Promise<number> {
  const r = await api<{ documento_id: number }>(`/api/documentos/${documentoId}/reiterar`, { method: 'POST' })
  return r.documento_id
}

/** La tarjeta del cursor: situación, inicio, vencimiento, días y norma, y cuánto del plazo ya corrió. */
function TarjetaPlazo({ p }: { p: PlazoDoc }) {
  const inicio = p.desde_origen === 'fijado' ? 'fijado a mano' : p.estimado ? 'fecha del documento' : 'cargo de recepción'
  const corrido = Math.min(1, Math.max(0, (p.dias - p.restantes) / (p.dias || 1)))
  const filas: [string, string][] = [
    ['Desde', `${dm(p.desde)}, ${inicio}`],
    ['Vence', dm(p.vence)],
    ['Plazo', `${diasHabiles(p.dias)}${p.origen === 'reiteracion' ? ' (reiteración)' : ''}`],
    ['Norma', normaPlazo(p)],
  ]
  if (p.reiterado) filas.push(['Reiterado', ultima(p)?.numero || dm(ultima(p)?.fecha ?? '') || 'sí'])
  return (
    <Box sx={{ minWidth: 220, maxWidth: 300 }}>
      <Typography sx={{ fontSize: 13, fontWeight: 600, mb: 0.75, color: tonoPlazo(p).color }}>{cuandoPlazo(p)}</Typography>
      {filas.map(([k, v]) => (
        <Box key={k} sx={{ display: 'flex', gap: 1.5, justifyContent: 'space-between', fontSize: 13, py: 0.15 }}>
          <Box component="span" sx={{ color: 'text.secondary' }}>{k}</Box>
          <Box component="span" sx={{ textAlign: 'right' }}>{v}</Box>
        </Box>
      ))}
      {p.situacion !== 'respondido' && (
        <Box sx={{ mt: 1, height: 4, borderRadius: 2, bgcolor: PALETA.superficieMedia, overflow: 'hidden' }}>
          <Box sx={{ width: `${corrido * 100}%`, height: '100%', borderRadius: 2, bgcolor: tonoPlazo(p).color }} />
        </Box>
      )}
      {p.estimado && p.situacion !== 'respondido' && (
        <Typography sx={{ fontSize: 12, color: 'text.secondary', mt: 0.75 }}>Estimado: falta el cargo de recepción.</Typography>
      )}
    </Box>
  )
}

/** Tooltip con aspecto de tarjeta (fondo de la superficie, borde fino), no la etiqueta oscura de siempre. */
export const TOOLTIP_TARJETA = {
  tooltip: { sx: { bgcolor: 'background.paper', color: 'text.primary', border: '1px solid', borderColor: 'divider', boxShadow: PALETA.sombra, p: 1.25, borderRadius: 2, maxWidth: 320 } },
}

export default function CeldaPlazo({ plazo, alReiterar }: { plazo?: PlazoDoc | null; alReiterar?: () => void }) {
  if (!plazo) return null
  const { color, fondo } = tonoPlazo(plazo)
  const texto = plazo.situacion === 'respondido' ? 'Respondido'
    : plazo.situacion === 'vencido' ? (plazo.reiterado ? 'Reiterado' : `Vencido · ${-plazo.restantes} d`)
      : plazo.restantes === 0 ? 'Vence hoy' : `${plazo.restantes} d`
  const debajo = plazo.situacion === 'en_plazo' || plazo.situacion === 'por_vencer' ? `vence ${dm(plazo.vence)}` : ''
  return (
    <Tooltip title={<TarjetaPlazo p={plazo} />} disableInteractive componentsProps={TOOLTIP_TARJETA}>
      <Box sx={{ display: 'inline-flex', flexDirection: 'column', alignItems: 'center', gap: 0.25, lineHeight: 1.2 }}>
        <Box component="span" sx={{ fontSize: 12, fontWeight: plazo.situacion === 'en_plazo' || plazo.reiterado ? 400 : 600, color, bgcolor: fondo,
          px: 0.9, py: 0.2, borderRadius: 5, whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>
          {texto}{plazo.estimado && plazo.situacion !== 'respondido' ? '*' : ''}
        </Box>
        {debajo && <Box component="span" sx={{ fontSize: 11, color: 'text.secondary', whiteSpace: 'nowrap' }}>{debajo}</Box>}
        {pideReiterar(plazo) && alReiterar && (
          <ButtonBase onClick={(e) => { e.stopPropagation(); alReiterar() }} aria-label="Reiterar el pedido"
            sx={{ fontSize: 12, fontWeight: 600, color: 'primary.main', borderRadius: 1, px: 0.5, '&:hover': { textDecoration: 'underline' } }}>
            Reiterar
          </ButtonBase>
        )}
      </Box>
    </Tooltip>
  )
}

/** La línea discreta bajo el asunto de la fila, en todo documento con plazo (2026-10-26, Edison: «hay varios oficios
 *  que no tienen plazo; el 147 debería tener»: en plazo no se veía nada). Gris «Vence el 05/11» en plazo; ámbar «Vence
 *  en 2 días hábiles»; rojo «Venció hace 4 días hábiles» con «Reiterar»; verde «Respondido», sin barrita. `atendido`:
 *  hay documento de respuesta; aunque el oficio no lleve plazo, dice «Respondido» (la columna Estado sigue en
 *  «Enviado», 2026-10-26: «se ve más bonito y ordenado así»).
 *
 *  Ancho fijo, texto a la izquierda y «Reiterar» al borde derecho (2026-10-26, Edison: «el botoncito Reiterar debe
 *  estar alineado verticalmente, no desordenado»): «hace 1 día hábil» y «hace 12 días hábiles» miden distinto y el
 *  botón saltaba de fila en fila. La barrita ocupa el mismo ancho debajo. */
export function AvisoPlazo({ plazo, atendido, alReiterar }: { plazo?: PlazoDoc | null; atendido?: boolean; alReiterar?: () => void }) {
  if (!plazo && !atendido) return null
  if (!plazo) {
    return (
      <Box component="span" sx={{ display: 'block', mt: 0.25, fontSize: 12, color: PALETA.exito, whiteSpace: 'nowrap' }}>
        Respondido
      </Box>
    )
  }
  const texto = plazo.situacion === 'en_plazo' ? `Vence el ${dm(plazo.vence)}`
    : plazo.situacion === 'por_vencer' ? (plazo.restantes === 0 ? 'Vence hoy' : `Vence en ${diasHabiles(plazo.restantes)}`)
      : cuandoPlazo(plazo)
  const { color } = tonoPlazo(plazo)
  const reiterar = pideReiterar(plazo) && alReiterar
  return (
    <Tooltip title={<TarjetaPlazo p={plazo} />} disableInteractive componentsProps={TOOLTIP_TARJETA}>
      <Box component="span" sx={{
        display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) auto', columnGap: 1, alignItems: 'baseline',
        width: 210, maxWidth: '100%', mt: 0.25, fontSize: 12, color,
      }}>
        <Box component="span" sx={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{texto}</Box>
        {reiterar ? (
          <Box component="span" role="button" tabIndex={0} aria-label="Reiterar el pedido"
            onClick={(e) => { e.stopPropagation(); alReiterar() }}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.stopPropagation(); alReiterar() } }}
            sx={{ fontWeight: 600, color: 'primary.main', cursor: 'pointer', textAlign: 'right', '&:hover': { textDecoration: 'underline' } }}>
            Reiterar
          </Box>
        ) : <span />}
        {/* La barrita (2026-10-26, Edison: «una barrita horizontal muy elegante»): cuánto del plazo ya corrió; llena
            si venció. Fina, del color del aviso sobre un riel neutro. Respondido ya no corre: sin barrita. */}
        {plazo.situacion !== 'respondido' && <Box component="span" aria-hidden sx={{ gridColumn: '1 / -1', display: 'block', height: 3, borderRadius: 2, bgcolor: PALETA.superficieMedia, overflow: 'hidden', mt: 0.5 }}>
          <Box component="span" sx={{ display: 'block', height: '100%', borderRadius: 2, bgcolor: color, opacity: 0.85,
            width: `${Math.round(Math.min(1, Math.max(0, (plazo.dias - plazo.restantes) / (plazo.dias || 1))) * 100)}%` }} />
        </Box>}
      </Box>
    </Tooltip>
  )
}

interface VistaReiteracion {
  original: string
  dias: number
  campos: { asunto: string; referencia: string; destinatario_nombre?: string; destinatario_cargo?: string; destinatario_institucion?: string }
  plazo: PlazoDoc | null
}

/**
 * «Reiterar el pedido» (2026-10-26): como «Pedir ampliación» de un recibido, dice qué se va a crear (al mismo
 * destinatario, con el original en la Referencia, siete días hábiles) y lo crea con «Crear el oficio»; `alCreado`
 * recibe el id del borrador para abrirlo. La vista previa la da el servidor (GET …/reiterar): el mismo asunto que se crea.
 */
export function DialogoReiterar({ documentoId, alCerrar, alCreado }: {
  documentoId: number | null; alCerrar: () => void; alCreado: (id: number) => void
}) {
  const [vista, setVista] = useState<VistaReiteracion | null>(null)
  const [error, setError] = useState('')
  const [ocupado, setOcupado] = useState(false)
  useEffect(() => {
    setVista(null)
    setError('')
    if (documentoId == null) return
    let vivo = true
    api<VistaReiteracion>(`/api/documentos/${documentoId}/reiterar`)
      .then((v) => { if (vivo) setVista(v) })
      .catch((e) => { if (vivo) setError(e instanceof Error ? e.message : 'No se pudo leer el documento.') })
    return () => { vivo = false }
  }, [documentoId])
  const crear = async () => {
    if (documentoId == null) return
    setOcupado(true)
    try {
      alCreado(await reiterar(documentoId))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo crear la reiteración.')
    } finally {
      setOcupado(false)
    }
  }
  const p = vista?.plazo
  const c = vista?.campos
  const destinatario = [c?.destinatario_nombre, c?.destinatario_cargo, c?.destinatario_institucion].filter(Boolean).join(', ')
  const filas: [string, string][] = !vista ? [] : [
    ['Para', destinatario || 'El destinatario del original'],
    ['Referencia', c?.referencia || vista.original],
    ...(p ? [
      [p.estimado ? 'Fecha' : 'Recibido', dm(p.desde)],
      ['Venció', `${dm(p.vence)}${p.situacion === 'vencido' ? `, hace ${diasHabiles(-p.restantes)}` : ''}`],
    ] as [string, string][] : []),
    ['Asunto', c?.asunto ?? ''],
  ]
  return (
    <Dialog open={documentoId != null} onClose={ocupado ? undefined : alCerrar} fullWidth maxWidth="xs">
      <DialogTitle sx={{ pb: 0.5 }}>Reiterar el pedido</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
          Se crea el borrador del oficio de reiteración. La entidad tendrá {vista?.dias ?? 7} días hábiles desde que lo reciba
          {p?.regla === 'solicitud' ? '.' : ' (art. 159, lit. e).'}
        </Typography>
        {filas.map(([k, v]) => (
          <Box key={k} sx={{ display: 'grid', gridTemplateColumns: '84px 1fr', gap: 1, py: 0.6, borderTop: '1px solid', borderColor: 'divider', fontSize: 14 }}>
            <Box component="span" sx={{ color: 'text.secondary', fontSize: 13 }}>{k}</Box>
            <Box component="span" sx={{ minWidth: 0, overflowWrap: 'anywhere' }}>{v}</Box>
          </Box>
        ))}
        {!vista && !error && <Typography variant="body2" color="text.secondary">Preparando…</Typography>}
        {error && <Typography variant="body2" sx={{ color: PALETA.error, mt: 1 }}>{error}</Typography>}
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar} disabled={ocupado}>Cancelar</Button>
        <Button variant="contained" disableElevation onClick={() => void crear()} disabled={ocupado || !vista}>Crear el oficio</Button>
      </DialogActions>
    </Dialog>
  )
}
