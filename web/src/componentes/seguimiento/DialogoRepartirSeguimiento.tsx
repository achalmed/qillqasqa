/**
 * PEGAR EL SEGUIMIENTO DESDE LA BANDEJA (2026-11-12, Edison: «toma tiempo buscar el documento, abrir, copiar el prompt y
 * pegar el resultado; sería más fácil si en la bandeja tenga una opción de pegar el resultado y el sistema se encarga de
 * mandarlo a su documento»; «puedo procesar con el prompt el aviso de varios documentos»).
 *
 * Se pega la respuesta de la IA (uno o varios bloques `seguimiento-documento`, uno por documento) → `POST
 * /api/documentos/repartir-seguimiento` dice de cada bloque a qué documento va (por su número, un código que la entidad
 * ya le dio o su asunto) o entre cuáles elegir → «Revisar» abre la misma ventana de dentro del documento
 * (DialogoPegarSeguimiento) con ese bloque, donde se marca y se aplica. Nada se guarda sin pasar por ella.
 */
import { useEffect, useRef, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { PALETA, api } from '@qillqa/tiqsi'
import { BotonesPrompt } from '../qillqasqa/piezas'
import { copiarTexto, mensajePegado } from '../qillqasqa/pegar'
import DialogoPegarSeguimiento from './DialogoPegarSeguimiento'

interface DocBloque { id: number; numero: string; asunto: string; motivo: string }
interface Bloque {
  indice: number
  texto: string
  valido: boolean
  errores: string[]
  descripcion: string
  documento: DocBloque | null
  candidatos: DocBloque[]
  actuaciones: number
  descartados: number
}
/** Un documento de la bandeja, para elegirlo a mano cuando el bloque no dice cuál es. */
export interface DocElegible { id: number; numero_completo: string; asunto?: string }

export default function DialogoRepartirSeguimiento({ abierto, textoInicial, documentos, alCerrar, alAplicado }: {
  abierto: boolean
  /** Lo que llega ya pegado (del chat, sin documento hallado): se lee solo al abrir. */
  textoInicial?: string
  /** Los documentos de la bandeja, para elegir a mano. */
  documentos: DocElegible[]
  alCerrar: () => void
  alAplicado?: () => void
}) {
  const [texto, setTexto] = useState('')
  const [leyendo, setLeyendo] = useState(false)
  const [error, setError] = useState('')
  const [bloques, setBloques] = useState<Bloque[] | null>(null)
  const [eleccion, setEleccion] = useState<Record<number, number | ''>>({})
  const [hechos, setHechos] = useState<Set<number>>(new Set())
  const [revisando, setRevisando] = useState<{ indice: number; documentoId: number; texto: string } | null>(null)
  const [aviso, setAviso] = useState('')

  const cerrar = () => { setTexto(''); setBloques(null); setError(''); setHechos(new Set()); setEleccion({}); alCerrar() }

  const leer = async (t: string = texto) => {
    setLeyendo(true)
    setError('')
    try {
      const r = await api<{ bloques: Bloque[] }>('/api/documentos/repartir-seguimiento', { method: 'POST', body: JSON.stringify({ texto: t }) })
      setBloques(r.bloques)
      setEleccion(Object.fromEntries(r.bloques.map((b) => [b.indice, b.documento?.id ?? ''])))
      setHechos(new Set())
    } catch (e) {
      setError(mensajePegado(e))
    } finally {
      setLeyendo(false)
    }
  }

  const leidoInicial = useRef('')
  useEffect(() => {
    if (!abierto || !textoInicial || leidoInicial.current === textoInicial) return
    leidoInicial.current = textoInicial
    setTexto(textoInicial)
    void leer(textoInicial)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto, textoInicial])

  const nombreDe = (id: number, b: Bloque) =>
    [b.documento, ...b.candidatos].find((d) => d?.id === id)?.numero ?? documentos.find((d) => d.id === id)?.numero_completo ?? `Documento ${id}`

  const fila = (b: Bloque) => {
    const elegido = eleccion[b.indice] ?? ''
    const opciones = [...b.candidatos, ...documentos.filter((d) => !b.candidatos.some((c) => c.id === d.id))
      .map((d) => ({ id: d.id, numero: d.numero_completo, asunto: d.asunto ?? '', motivo: '' }))]
    const hecho = hechos.has(b.indice)
    return (
      <Box key={b.indice} sx={{ p: 1, borderRadius: 1.5, border: '1px solid', borderColor: 'divider', bgcolor: PALETA.superficieTenue, opacity: hecho ? 0.6 : 1 }}>
        <Typography variant="body2" sx={{ fontWeight: 600, overflowWrap: 'anywhere' }}>{b.valido && b.descripcion !== 'un documento sin número' ? b.descripcion : `Bloque ${b.indice + 1}`}</Typography>
        {!b.valido ? (
          <Typography variant="caption" color="error" sx={{ display: 'block' }}>No se pudo leer: {b.errores.join(' ')}</Typography>
        ) : (
          <>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
              {[`${b.actuaciones} movimiento(s)`, b.descartados ? `${b.descartados} fuera por repetido o ajeno` : '',
                b.documento ? '' : b.candidatos.length ? 'elija su documento' : 'no se encontró su documento'].filter(Boolean).join(' · ')}
            </Typography>
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap', mt: 0.75 }}>
              <TextField select size="small" label="Va al documento" value={elegido} sx={{ flex: '1 1 260px', minWidth: 0 }}
                onChange={(e) => setEleccion({ ...eleccion, [b.indice]: e.target.value === '' ? '' : Number(e.target.value) })}
                SelectProps={{ MenuProps: { PaperProps: { sx: { maxHeight: 360 } } } }}>
                <MenuItem value="">Sin elegir</MenuItem>
                {opciones.map((o) => (
                  <MenuItem key={o.id} value={o.id} sx={{ display: 'block', whiteSpace: 'normal' }}>
                    <Typography variant="body2" component="span">{o.numero}</Typography>
                    {(o.motivo || o.asunto) && (
                      <Typography variant="caption" color="text.secondary" component="span" sx={{ display: 'block' }}>
                        {o.motivo ? `por ${o.motivo}` : o.asunto.slice(0, 90)}
                      </Typography>
                    )}
                  </MenuItem>
                ))}
              </TextField>
              {hecho ? (
                <Typography variant="body2" color="text.secondary">Aplicado</Typography>
              ) : (
                <Button size="small" variant="contained" disableElevation disabled={elegido === ''}
                  onClick={() => elegido !== '' && setRevisando({ indice: b.indice, documentoId: elegido, texto: b.texto })}>
                  Revisar
                </Button>
              )}
              <Button size="small" onClick={() => void copiarTexto(b.texto).then(() => setAviso('Bloque copiado.')).catch(() => setError('No se pudo copiar.'))}>Copiar</Button>
            </Box>
          </>
        )}
      </Box>
    )
  }

  const pendientes = bloques?.filter((b) => b.valido && !hechos.has(b.indice)).length ?? 0
  return (
    <>
      <Dialog open={abierto && !revisando} onClose={cerrar} fullWidth maxWidth="sm" scroll="paper">
        <DialogTitle>Pegar seguimiento</DialogTitle>
        <DialogContent dividers sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
          {!bloques && (
            <>
              <Typography variant="body2" color="text.secondary">
                Pegue la respuesta de la IA con el seguimiento de uno o varios documentos: cada bloque va a su documento.
              </Typography>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                <Typography variant="caption" color="text.secondary">¿Aún sin el prompt?</Typography>
                <BotonesPrompt tipo="seguimiento-documento" compacto />
              </Box>
              <TextField multiline minRows={6} maxRows={16} autoFocus size="small" value={texto} onChange={(e) => setTexto(e.target.value)} label="Respuesta de la IA" />
              {leyendo && <LinearProgress />}
            </>
          )}
          {bloques && (
            <>
              <Typography variant="body2" color="text.secondary">
                {bloques.length === 1 ? 'Un documento.' : `${bloques.length} documentos.`} Revise cada uno: se abre con lo nuevo marcado y nada se guarda hasta «Aplicar».
              </Typography>
              {bloques.map(fila)}
            </>
          )}
          {aviso && <Alert severity="success" sx={{ py: 0 }} onClose={() => setAviso('')}>{aviso}</Alert>}
          {error && <Alert severity="error" sx={{ py: 0 }}>{error}</Alert>}
        </DialogContent>
        <DialogActions>
          {bloques && !pendientes && <Button color="inherit" onClick={cerrar}>Listo</Button>}
          {bloques && <Button color="inherit" onClick={() => setBloques(null)}>Volver a pegar</Button>}
          {!bloques && <Button variant="contained" disabled={!texto.trim() || leyendo} onClick={() => void leer()}>Leer</Button>}
        </DialogActions>
      </Dialog>
      {revisando && (
        <DialogoPegarSeguimiento key={`${revisando.indice}:${revisando.documentoId}`} abierto documentoId={revisando.documentoId}
          textoInicial={revisando.texto}
          alCerrar={() => setRevisando(null)}
          alAplicado={() => {
            setHechos((h) => new Set(h).add(revisando.indice))
            setAviso(`Seguimiento aplicado a ${bloques ? nombreDe(revisando.documentoId, bloques.find((b) => b.indice === revisando.indice)!) : 'su documento'}.`)
            alAplicado?.()
          }} />
      )}
    </>
  )
}
