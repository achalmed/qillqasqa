/**
 * EL SEGUIMIENTO COMPLETO (se llamó «laboratorio de seguimiento» hasta el 2026-11-14; 2026-11-12, Edison: «si tenemos varios destinatarios va a ocupar mucho espacio; dejar
 * solo el flujo interno y llevar los demás a una ventana tipo Zen Browser, y ahí mostrar todo lo relacionado al
 * seguimiento, que sea un verdadero laboratorio de seguimiento, muy interactivo, intuitivo, fácil de entender, con
 * gráficos»).
 *
 * Lo que pasó con el documento DESPUÉS de enviarlo, destino por destino (GET /api/documentos/{id}/destinos con su ruta,
 * servicios/destinos.py::situacion): a la izquierda, cada destinatario y cada copia con en qué está; a la derecha, el
 * elegido: su expediente (Copiar, Corregir, Consultar), su RUTA dibujada (cada etapa con su fecha, su oficina y lo que
 * duró, la actual resaltada), cuánto lleva sin novedades y sus movimientos. Abajo, todas las actuaciones con «Pegar
 * seguimiento», «Anotar» y el prompt. Desde el 2026-11-14 también el plazo con sus ajustes y la lista entera de
 * actuaciones, que salieron de la ficha (allí queda un resumen: DestinosEnvio.tsx); «Pegar seguimiento» vive solo aquí. Va en la ventana tipo Zen (VentanaSeguimiento) y en la pestaña «Seguimiento» de la
 * ventana del Directorio del destinatario.
 */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import LinearProgress from '@mui/material/LinearProgress'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import type { Theme } from '@mui/material/styles'
import { PALETA, api } from '@qillqa/tiqsi'
import { abrirConExtension } from '../../extensionMesa'
import { Actuaciones, BotonesPrompt } from '../qillqasqa/piezas'
import CopiarPromptDocumento from '../CopiarPromptDocumento'
import DialogoPegarSeguimiento from './DialogoPegarSeguimiento'
import { textoEtapa, type Destino } from './DestinosEnvio'

interface Etapa { clase: string; etiqueta: string; fecha: string; oficina: string; funcionario: string; codigo: string; texto: string; dias: number | null; actual: boolean }
interface Ruta { etapas: Etapa[]; actual: Etapa | null; respondido: boolean; dias_total: number | null; dias_sin_novedad: number | null; sin_informacion: boolean }
interface Movimiento { id: number; fecha: string; clase: string; clase_texto?: string; texto: string; oficina?: string; funcionario?: string; codigo?: string; fuente?: string; confirmada?: boolean }
export interface DestinoLab extends Destino { ruta?: Ruta; lista?: Movimiento[]; por_confirmar?: number }

const fechaCorta = (iso?: string) => (iso && iso.length >= 10 ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : '')
const dias = (n: number | null | undefined) => (n == null ? '' : n === 0 ? 'hoy' : n === 1 ? '1 día' : `${n} días`)

/** La ruta dibujada: una barra por etapa, de largo según lo que duró; en el celular, de arriba abajo. */
function RutaDibujada({ ruta }: { ruta: Ruta }) {
  const vertical = useMediaQuery((t: Theme) => t.breakpoints.down('sm'))
  if (ruta.sin_informacion) {
    return (
      <Typography variant="body2" color="text.secondary" sx={{ py: 1.5 }}>
        Aún no hay movimientos confirmados de este destino. Pegue sus avisos con «Pegar seguimiento».
      </Typography>
    )
  }
  const color = (e: Etapa) => (e.clase === 'respuesta' ? 'success.main' : e.actual ? 'text.primary' : 'text.disabled')
  if (vertical) {
    return (
      <Box sx={{ position: 'relative', pl: 2.5, py: 0.5 }}>
        <Box sx={{ position: 'absolute', left: 7, top: 10, bottom: 10, width: 2, bgcolor: 'divider' }} />
        {ruta.etapas.map((e, i) => (
          <Box key={i} sx={{ position: 'relative', pb: 1.25 }}>
            <Box sx={{ position: 'absolute', left: -21, top: 4, width: 12, height: 12, borderRadius: '50%', bgcolor: color(e), border: '2px solid', borderColor: 'background.paper' }} />
            <Typography variant="body2" sx={{ fontWeight: e.actual ? 700 : 400 }}>{e.etiqueta}{e.oficina ? ` · ${e.oficina}` : ''}</Typography>
            <Typography variant="caption" color="text.secondary">{fechaCorta(e.fecha)}{e.dias != null ? ` · ${e.actual ? 'lleva' : 'duró'} ${dias(e.dias)}` : ''}</Typography>
          </Box>
        ))}
      </Box>
    )
  }
  return (
    <Box sx={{ display: 'flex', alignItems: 'stretch', gap: 0.5, py: 1, overflowX: 'auto' }}>
      {ruta.etapas.map((e, i) => (
        <Tooltip key={i} title={[e.texto, e.funcionario, e.codigo && `código ${e.codigo}`].filter(Boolean).join(' · ')}>
          <Box sx={{ flex: `${Math.min(30, Math.max(1, e.dias ?? 1))} 1 0`, minWidth: 96 }}>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>{fechaCorta(e.fecha)}</Typography>
            <Box sx={{ height: 8, borderRadius: 4, bgcolor: color(e), opacity: e.actual || e.clase === 'respuesta' ? 1 : 0.55, my: 0.5 }} />
            <Typography variant="body2" sx={{ fontWeight: e.actual ? 700 : 400, lineHeight: 1.25 }}>{e.etiqueta}</Typography>
            {e.oficina && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', lineHeight: 1.25, overflowWrap: 'anywhere' }}>{e.oficina}</Typography>}
            {e.dias != null && <Typography variant="caption" sx={{ display: 'block', color: e.actual ? 'text.primary' : 'text.secondary' }}>{e.actual ? `lleva ${dias(e.dias)}` : dias(e.dias)}</Typography>}
          </Box>
        </Tooltip>
      ))}
    </Box>
  )
}

export default function LaboratorioSeguimiento({ documentoId, plazo }: {
  documentoId: number | string
  /** El plazo de respuesta con sus ajustes (PlazoSeguimiento del panel), si lo hay. */
  plazo?: ReactNode
}) {
  const [destinos, setDestinos] = useState<DestinoLab[] | null>(null)
  const [sinDestino, setSinDestino] = useState(0)
  const [elegido, setElegido] = useState('')
  const [editando, setEditando] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [copiado, setCopiado] = useState(false)
  const [pegar, setPegar] = useState(false)
  const [version, setVersion] = useState(0)

  const cargar = useCallback(() => {
    api<{ destinos: DestinoLab[]; sin_destino: number }>(`/api/documentos/${documentoId}/destinos`)
      .then((r) => { setDestinos(r.destinos); setSinDestino(r.sin_destino) })
      .catch(() => setDestinos([]))
  }, [documentoId])
  useEffect(cargar, [cargar, version])
  useEffect(() => {
    window.addEventListener('qillqa:adjuntos', cargar)
    return () => window.removeEventListener('qillqa:adjuntos', cargar)
  }, [cargar])

  const clave = (d: Destino) => `${d.rol}:${d.clave}`
  const actual = useMemo(() => destinos?.find((d) => clave(d) === elegido) ?? destinos?.[0] ?? null, [destinos, elegido])
  const principales = destinos?.filter((d) => d.rol === 'destinatario') ?? []

  if (!destinos) return <LinearProgress />
  const cuenta = (f: (d: DestinoLab) => boolean) => destinos.filter(f).length
  const resumen = [
    `${destinos.length} ${destinos.length === 1 ? 'destino' : 'destinos'}`,
    `${cuenta((d) => d.etapa !== 'sin_cargo' && d.etapa !== 'no_devuelve')} recibieron`,
    cuenta((d) => d.etapa === 'en_tramite') ? `${cuenta((d) => d.etapa === 'en_tramite')} en trámite` : '',
    `${cuenta((d) => d.etapa === 'respondido')} respondieron`,
  ].filter(Boolean).join(' · ')

  const guardar = async (d: Destino, texto: string) => {
    try {
      await api(`/api/documentos/${documentoId}/destinos/expediente`, { method: 'PUT', body: JSON.stringify({ clave: d.clave, rol: d.rol, expediente: texto }) })
      setEditando(null)
      cargar()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo guardar el n.º de expediente.')
    }
  }
  const consultar = (d: Destino) => {
    if (d.enlace) { void abrirConExtension(documentoId, 'seguimiento', d.enlace).catch(() => setError('No se pudo abrir la consulta.')); return }
    const i = Math.max(0, principales.indexOf(d as DestinoLab))
    void abrirConExtension(documentoId, 'seguimiento', (p) => p.destinos?.[i]?.seguimiento || p.destinos?.[i]?.mesa_partes || '')
      .then((x) => { if (!x.abierta) setError('La entidad no tiene página de seguimiento en el Directorio.') })
      .catch(() => setError('No se pudo abrir la consulta.'))
  }

  return (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      {/* El vistazo: cuántos destinos, cuántos recibieron, cuántos respondieron, y el plazo. */}
      <Box sx={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 1, flexWrap: 'wrap' }}>
        <Box>
          <Typography variant="h6" sx={{ fontWeight: 600, lineHeight: 1.2 }}>{destinos.length ? 'Seguimiento después del envío' : 'Seguimiento'}</Typography>
          {destinos.length > 0 && <Typography variant="body2" color="text.secondary">{resumen}</Typography>}
        </Box>
        <Stack direction="row" spacing={1} alignItems="center">
          <Button variant="contained" disableElevation onClick={() => setPegar(true)}>Pegar seguimiento</Button>
          <CopiarPromptDocumento tipo="seguimiento-documento" documentoId={documentoId} para="seguimiento" compacto />
          <BotonesPrompt tipo="seguimiento-documento" compacto soloDescargar />
        </Stack>
      </Box>
      {error && <Typography variant="body2" color="error">{error}</Typography>}
      {plazo}

      {destinos.length > 0 && <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '300px 1fr' }, gap: 2, alignItems: 'start' }}>
        {/* Los destinos: uno por renglón, con en qué está. */}
        <Stack spacing={0.75} role="tablist" aria-label="Destinos">
          {destinos.map((d) => {
            const activo = actual && clave(actual) === clave(d)
            return (
              <ButtonBase key={clave(d)} role="tab" aria-selected={!!activo} onClick={() => setElegido(clave(d))}
                sx={{ display: 'block', textAlign: 'left', p: 1.25, borderRadius: 2, border: '1px solid',
                  borderColor: activo ? 'text.primary' : 'divider', bgcolor: activo ? 'background.paper' : PALETA.superficieTenue,
                  '&:hover': { bgcolor: 'background.paper' } }}>
                <Typography variant="body2" sx={{ fontWeight: 600, overflowWrap: 'anywhere' }}>{d.clave}</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
                  {d.rol === 'copia' ? 'Con copia' : 'Destinatario'}{d.expediente ? ` · ${d.expediente}` : ''}
                </Typography>
                <Typography variant="caption" sx={{ display: 'block', color: d.etapa === 'respondido' ? 'success.main' : d.etapa === 'sin_cargo' ? 'text.secondary' : 'text.primary' }}>
                  {textoEtapa(d)}{d.por_confirmar ? ` · ${d.por_confirmar} por confirmar` : ''}
                </Typography>
              </ButtonBase>
            )
          })}
        </Stack>

        {/* El destino elegido: su expediente, su ruta y sus movimientos. */}
        {actual && (
          <Box sx={{ p: { xs: 1.5, sm: 2 }, borderRadius: 2.5, border: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', minWidth: 0 }}>
            <Typography variant="subtitle1" sx={{ fontWeight: 600, overflowWrap: 'anywhere' }}>{actual.clave}</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
              {[actual.rol === 'copia' ? 'Con copia' : 'Destinatario', actual.cargo, actual.entidad].filter(Boolean).join(' · ')}
            </Typography>
            {editando === clave(actual) ? (
              <EditarExpediente inicial={actual.expediente} alGuardar={(v) => void guardar(actual, v)} alCancelar={() => setEditando(null)} />
            ) : actual.etapa !== 'no_devuelve' && (
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, flexWrap: 'wrap', mt: 1 }}>
                <Typography variant="body2" color="text.secondary">
                  Expediente: {actual.expediente ? <b style={{ color: 'inherit' }}>{actual.expediente}</b> : 'sin número'}
                </Typography>
                {actual.expediente && (
                  <Button size="small" sx={{ minWidth: 0 }} onClick={() => void navigator.clipboard?.writeText(actual.expediente).then(() => { setCopiado(true); window.setTimeout(() => setCopiado(false), 1500) })}>
                    {copiado ? 'Copiado' : 'Copiar'}
                  </Button>
                )}
                <Button size="small" sx={{ minWidth: 0 }} onClick={() => setEditando(clave(actual))}>{actual.expediente ? 'Corregir' : 'Escribir'}</Button>
                {(actual.enlace || (actual.rol === 'destinatario' && actual.expediente)) && <Button size="small" sx={{ minWidth: 0 }} onClick={() => consultar(actual)}>Consultar</Button>}
              </Box>
            )}

            <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mt: 1.5, lineHeight: 1.5 }}>Ruta en la entidad</Typography>
            {actual.ruta && <RutaDibujada ruta={actual.ruta} />}
            {actual.ruta && actual.ruta.etapas.length > 1 && (
              <Typography variant="caption" color="text.secondary">
                {[actual.ruta.dias_total != null ? `${dias(actual.ruta.dias_total)} desde la primera etapa` : '',
                  actual.ruta.dias_sin_novedad != null && actual.ruta.dias_sin_novedad !== actual.ruta.actual?.dias
                    ? (actual.ruta.dias_sin_novedad === 0 ? 'novedad hoy' : `${dias(actual.ruta.dias_sin_novedad)} sin novedades`) : ''].filter(Boolean).join(' · ')}
              </Typography>
            )}

            {!!actual.lista?.length && (
              <>
                <Typography variant="overline" color="text.secondary" sx={{ display: 'block', mt: 1.5, lineHeight: 1.5 }}>Movimientos</Typography>
                <Stack spacing={0.5}>
                  {actual.lista.map((m) => (
                    <Box key={m.id} sx={{ display: 'flex', gap: 1, alignItems: 'baseline', opacity: m.confirmada === false ? 0.65 : 1 }}>
                      <Typography variant="caption" color="text.secondary" sx={{ minWidth: 40 }}>{fechaCorta(m.fecha)}</Typography>
                      <Typography variant="body2" sx={{ minWidth: 0, overflowWrap: 'anywhere' }}>
                        <b>{m.clase_texto ?? m.clase}</b>{m.oficina ? ` · ${m.oficina}` : ''} · {m.texto}
                        {m.confirmada === false && <Typography component="span" variant="caption" color="text.secondary"> (por confirmar)</Typography>}
                      </Typography>
                    </Box>
                  ))}
                </Stack>
              </>
            )}
          </Box>
        )}
      </Box>}

      {/* Todas las actuaciones del documento: confirmar lo pegado, anotar, retirar. */}
      <Box>
        <Actuaciones entidad={`doc:${documentoId}`} version={version} />
        {sinDestino > 0 && (
          <Typography variant="caption" color="text.secondary">{sinDestino} sin destino: son del documento entero o de antes de separar los destinos.</Typography>
        )}
      </Box>
      <DialogoPegarSeguimiento abierto={pegar} documentoId={documentoId} alCerrar={() => setPegar(false)}
        alAplicado={() => setVersion((n) => n + 1)} />
    </Box>
  )
}

function EditarExpediente({ inicial, alGuardar, alCancelar }: { inicial: string; alGuardar: (v: string) => void; alCancelar: () => void }) {
  const [texto, setTexto] = useState(inicial)
  return (
    <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 1 }}>
      <TextField size="small" label="N.º de expediente en su entidad" value={texto} autoFocus sx={{ flex: 1 }}
        onChange={(e) => setTexto(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') alGuardar(texto) }} />
      <Button size="small" variant="contained" disableElevation onClick={() => alGuardar(texto)}>Guardar</Button>
      <Button size="small" onClick={alCancelar}>Cancelar</Button>
    </Stack>
  )
}
