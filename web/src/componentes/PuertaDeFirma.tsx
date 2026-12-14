/**
 * «Firmar en otra laptop» (2026-12-11): desde aquí se ABRE y se vigila una puerta de firma.
 *
 * Edison: «tenemos una laptop para firmar y ahí no podemos instalar Qillqa… un acceso seguro solo para recibir y enviar
 * documentos temporalmente, para no estar usando USB». Se eligen los documentos que esperan firma y cuánto dura; sale
 * un código que se escribe en la otra laptop, en `/firma`. La puerta se cierra sola, o aquí con «Cerrar puerta».
 * El código se ve una sola vez (el servidor guarda su huella): si se pierde, se cierra la puerta y se abre otra.
 */
import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Link from '@mui/material/Link'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import Alert from '@mui/material/Alert'
import DrawOutlinedIcon from '@mui/icons-material/DrawOutlined'
import { api } from '@qillqa/tiqsi'
import { tiempoRestante } from '../firma/puerta'

interface Candidato { id: number; numero: string; asunto: string; nombre: string }
interface DocDePuerta extends Candidato { estado: string; descargado: boolean; firmado: boolean }
interface Puerta {
  id: number; situacion: string; segundos: number; abierta_por: string; entradas: number
  documentos: DocDePuerta[]
}
interface Estado { candidatos: Candidato[]; puertas: Puerta[]; duraciones: number[]; duracion: number }

const local = (): boolean => /^(localhost|127\.|\[::1\]|100\.)/.test(window.location.hostname)

/** En qué va un documento dentro de la puerta, en palabras. */
export function enQueVa(d: Pick<DocDePuerta, 'descargado' | 'firmado'>): string {
  if (d.firmado) return 'firmado recibido'
  return d.descargado ? 'descargado, falta el firmado' : 'aún no se descarga'
}

export default function PuertaDeFirma() {
  const [estado, setEstado] = useState<Estado | null>(null)
  const [error, setError] = useState('')
  const [eligiendo, setEligiendo] = useState(false)
  const [marcados, setMarcados] = useState<Set<number>>(new Set())
  const [minutos, setMinutos] = useState(30)
  const [abriendo, setAbriendo] = useState(false)
  // El código de las puertas abiertas en ESTA pantalla: el servidor no lo vuelve a dar.
  const [codigos, setCodigos] = useState<Record<number, string>>({})
  const [copiado, setCopiado] = useState('')

  const leer = useCallback(async () => {
    try {
      setEstado(await api<Estado>('/api/puerta-firma'))
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo consultar.')
    }
  }, [])

  useEffect(() => { void leer() }, [leer])

  // Con una puerta abierta, la tarjeta se pone al día sola: quien abrió ve llegar cada firmado.
  const hayPuerta = (estado?.puertas.length ?? 0) > 0
  useEffect(() => {
    if (!hayPuerta) return
    const t = window.setInterval(() => { if (!document.hidden) void leer() }, 5000)
    return () => window.clearInterval(t)
  }, [hayPuerta, leer])

  const empezar = () => {
    setMarcados(new Set())
    setMinutos(estado?.duracion ?? 30)
    setEligiendo(true)
  }

  const alternar = (id: number) => setMarcados((m) => {
    const n = new Set(m)
    if (n.has(id)) n.delete(id)
    else n.add(id)
    return n
  })

  const abrir = async () => {
    setAbriendo(true)
    try {
      const r = await api<{ codigo: string; puerta: Puerta }>('/api/puerta-firma', {
        method: 'POST', body: JSON.stringify({ documentos: [...marcados], minutos }),
      })
      setCodigos((c) => ({ ...c, [r.puerta.id]: r.codigo }))
      setEligiendo(false)
      await leer()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo abrir la puerta.')
      setEligiendo(false)
    } finally {
      setAbriendo(false)
    }
  }

  const cerrar = async (id: number) => {
    try {
      await api(`/api/puerta-firma/${id}`, { method: 'DELETE' })
      setCodigos(({ [id]: _, ...resto }) => resto)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo cerrar la puerta.')
    }
    await leer()
  }

  const copiar = async (texto: string, cual: string) => {
    try {
      await navigator.clipboard.writeText(texto)
      setCopiado(cual)
      window.setTimeout(() => setCopiado(''), 2000)
    } catch {
      setCopiado('')
    }
  }

  const direccion = `${window.location.origin}/firma`
  const candidatos = estado?.candidatos ?? []
  const todos = candidatos.length > 0 && marcados.size === candidatos.length

  return (
    <Paper variant="outlined" sx={{ p: 2, mb: 2, display: 'flex', flexDirection: 'column', gap: 1, borderRadius: 2 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <DrawOutlinedIcon fontSize="small" color="action" />
        <Typography sx={{ fontWeight: 600, fontSize: 16 }}>Firmar en otra laptop</Typography>
      </Box>
      <Typography variant="body2" color="text.secondary">
        Sin USB y sin instalar Qillqa en ella: abre una puerta temporal para los documentos que elija. En la otra laptop se entra con un código, se descarga el PDF vigente y se sube el firmado.
      </Typography>
      {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}

      {(estado?.puertas ?? []).map((p) => (
        <Box key={p.id} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2, p: 1.5, display: 'flex', flexDirection: 'column', gap: 1 }}>
          {codigos[p.id] ? (
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5 }}>
              <Typography variant="body2" color="text.secondary">En la otra laptop abra esta dirección y escriba el código:</Typography>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                <Typography sx={{ fontWeight: 600, wordBreak: 'break-all', flex: 1, minWidth: 0 }}>{direccion}</Typography>
                <Button size="small" onClick={() => void copiar(direccion, `d${p.id}`)}>{copiado === `d${p.id}` ? 'Copiado' : 'Copiar'}</Button>
              </Box>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                <Typography sx={{ fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace', fontSize: { xs: 24, sm: 28 }, fontWeight: 700, letterSpacing: 2, flex: 1, minWidth: 0 }}>
                  {codigos[p.id]}
                </Typography>
                <Button size="small" onClick={() => void copiar(codigos[p.id], `c${p.id}`)}>{copiado === `c${p.id}` ? 'Copiado' : 'Copiar'}</Button>
              </Box>
              {local() && (
                <Typography variant="caption" color="text.secondary">
                  Esta dirección solo sirve en este equipo: desde otra laptop use el enlace con que el equipo entra a Qillqa, seguido de /firma.
                </Typography>
              )}
            </Box>
          ) : (
            <Typography variant="body2" color="text.secondary">
              Puerta abierta{p.abierta_por ? ` por ${p.abierta_por}` : ''}. El código se mostró al abrirla; si se perdió, ciérrela y abra otra.
            </Typography>
          )}
          <Typography variant="body2">
            Se cierra en <b>{tiempoRestante(p.segundos)}</b>{p.entradas ? ` · ya entraron con el código (${p.entradas})` : ' · todavía nadie entró'}
          </Typography>
          <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 0.5 }}>
            {p.documentos.map((d) => (
              <Box component="li" key={d.id} sx={{ minWidth: 0 }}>
                <Link href={`/documentos/${d.id}`} underline="hover" sx={{ fontWeight: 600, fontSize: 14 }}>{d.numero}</Link>
                <Typography component="span" variant="body2" color={d.firmado ? 'success.main' : 'text.secondary'}>{' · '}{enQueVa(d)}</Typography>
              </Box>
            ))}
          </Box>
          <Box>
            <Button color="error" onClick={() => void cerrar(p.id)}>Cerrar puerta</Button>
          </Box>
        </Box>
      ))}

      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, flexWrap: 'wrap', pt: 0.5 }}>
        <Button variant={hayPuerta ? 'text' : 'outlined'} onClick={empezar} disabled={!estado || candidatos.length === 0}>
          {hayPuerta ? 'Abrir otra puerta' : 'Abrir puerta'}
        </Button>
        {estado && candidatos.length === 0 && (
          <Typography variant="body2" color="text.secondary">Ahora no hay documentos que esperen firma.</Typography>
        )}
      </Box>

      <Dialog open={eligiendo} onClose={() => !abriendo && setEligiendo(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Abrir una puerta de firma</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          <Typography variant="body2" color="text.secondary">
            Elija lo que se va a firmar ahora. Por la puerta solo salen estos documentos, y solo su PDF vigente.
          </Typography>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Checkbox
              checked={todos} indeterminate={marcados.size > 0 && !todos}
              onChange={() => setMarcados(todos ? new Set() : new Set(candidatos.map((c) => c.id)))}
              inputProps={{ 'aria-label': 'Marcar todos' }} sx={{ ml: -1 }}
            />
            <Typography variant="body2" sx={{ flex: 1 }}>{marcados.size ? `${marcados.size} elegido(s)` : 'Esperan firma'}</Typography>
            <TextField select size="small" label="Dura" value={minutos} onChange={(e) => setMinutos(Number(e.target.value))} sx={{ minWidth: 120 }}>
              {(estado?.duraciones ?? [30]).map((m) => <MenuItem key={m} value={m}>{tiempoRestante(m * 60)}</MenuItem>)}
            </TextField>
          </Box>
          <Box component="ul" sx={{ m: 0, p: 0, listStyle: 'none', maxHeight: '48vh', overflowY: 'auto', borderTop: '1px solid', borderColor: 'divider' }}>
            {candidatos.map((c) => (
              <Box
                component="li" key={c.id} onClick={() => alternar(c.id)}
                sx={{ display: 'flex', alignItems: 'flex-start', gap: 1, py: 0.5, cursor: 'pointer', borderBottom: '1px solid', borderColor: 'divider' }}
              >
                <Checkbox checked={marcados.has(c.id)} tabIndex={0} sx={{ ml: -1, mt: -0.25 }} inputProps={{ 'aria-label': c.numero }} />
                <Box sx={{ minWidth: 0, py: 0.75 }}>
                  <Typography sx={{ fontWeight: 600, fontSize: 14, wordBreak: 'break-word' }}>{c.numero}</Typography>
                  <Typography variant="body2" color="text.secondary" sx={{ wordBreak: 'break-word' }}>{c.asunto}</Typography>
                </Box>
              </Box>
            ))}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEligiendo(false)} disabled={abriendo}>Cancelar</Button>
          <Button variant="contained" disableElevation onClick={() => void abrir()} disabled={abriendo || marcados.size === 0}>Abrir puerta</Button>
        </DialogActions>
      </Dialog>
    </Paper>
  )
}
