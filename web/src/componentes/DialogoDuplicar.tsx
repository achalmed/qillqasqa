/**
 * DUPLICAR un documento (2026-10-26, Edison: «quiero duplicar un borrador en otro, o antes de firmar, y así
 * sucesivamente, porque quiero mandar un oficio similar a varios: duplicar su avance para otra entidad o
 * destinatario»). Cuántas copias y si van sin destinatario, para completar cada una con su entidad. Lo usan el
 * documento (menú «Más») y la bandeja; el servidor hace las copias (`POST …/duplicar`).
 */
import { useEffect, useState } from 'react'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'
import { avisarCambioDocumentos } from '../canalDocumentos'

export default function DialogoDuplicar({ documentoId, rotulo, antes, alCerrar, alHecho }: {
  /** El documento que se duplica; null = cerrada. */
  documentoId: number | string | null
  /** «Oficio (borrador)», «OF-0153-2026-2027»: para decir qué se copia. */
  rotulo?: string
  /** Lo que hay que hacer antes de copiar (guardar lo que está en pantalla); false = no seguir. */
  antes?: () => Promise<boolean>
  alCerrar: () => void
  /** Los ids de las copias, en orden. */
  alHecho: (ids: number[]) => void
}) {
  const [copias, setCopias] = useState('1')
  const [sinDestinatario, setSinDestinatario] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    if (documentoId === null) return
    setCopias('1')
    setSinDestinatario(false)
    setError('')
  }, [documentoId])
  const n = Number(copias)
  const valido = Number.isInteger(n) && n >= 1 && n <= 20
  const duplicar = async () => {
    if (!valido || documentoId === null) return
    setOcupado(true)
    setError('')
    try {
      if (antes && !(await antes())) return
      const r = await api<{ id: number; ids?: number[] }>(`/api/documentos/${documentoId}/duplicar`, {
        method: 'POST',
        body: JSON.stringify({ copias: n, sin_destinatario: sinDestinatario }),
      })
      avisarCambioDocumentos()
      alHecho(r.ids ?? [r.id])
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo duplicar.')
    } finally {
      setOcupado(false)
    }
  }
  return (
    <Dialog open={documentoId !== null} onClose={ocupado ? undefined : alCerrar} maxWidth="xs" fullWidth>
      <DialogTitle>Duplicar {rotulo ? `«${rotulo}»` : 'el documento'}</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2, pt: '8px !important' }}>
        <Typography variant="body2" color="text.secondary">
          Cada copia es un borrador nuevo, sin número y con fecha de hoy; el trámite no se copia.
        </Typography>
        <TextField size="small" type="number" label="Cuántas copias" value={copias} onChange={(e) => setCopias(e.target.value)}
          inputProps={{ min: 1, max: 20 }} error={!valido} helperText={valido ? 'Una por cada entidad o destinatario.' : 'Entre 1 y 20.'} />
        <FormControlLabel
          control={<Checkbox checked={sinDestinatario} onChange={(e) => setSinDestinatario(e.target.checked)} />}
          label={<Typography variant="body2">Sin destinatario: cada copia se completa con su nombre, cargo y entidad</Typography>}
        />
        {error && <Typography variant="body2" color="error">{error}</Typography>}
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar} disabled={ocupado}>Cancelar</Button>
        <Button variant="contained" disableElevation onClick={() => void duplicar()} disabled={!valido || ocupado}>
          {ocupado ? 'Duplicando…' : n > 1 ? `Crear ${n} copias` : 'Duplicar'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
