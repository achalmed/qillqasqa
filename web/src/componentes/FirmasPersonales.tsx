import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'

const FIRMANTES = 'fmt_firmantes_personales'

interface Firmante {
  nombre: string
  detalle: string
  dni?: string
}

function leerFirmantes(valor: string | undefined): Firmante[] {
  if (!valor) return []
  try {
    const filas: unknown = JSON.parse(valor)
    if (!Array.isArray(filas)) return []
    return filas.filter((fila) => typeof fila?.nombre === 'string').map((fila) => {
      const detalle = typeof fila.detalle === 'string' ? fila.detalle : ''
      const legado = /^(?:DNI\s*(?:N[.°ºo ]+)?\s*:?\s*)?([0-9]{8})$/i.exec(detalle.trim())
      return { nombre: fila.nombre, detalle: legado ? '' : detalle,
        dni: (typeof fila.dni === 'string' ? fila.dni : '') || legado?.[1] || '' }
    })
  } catch {
    return []
  }
}

export function FirmaPredeterminada({ visible, bloqueado, alCambiar }: {
  visible: boolean
  bloqueado: boolean
  alCambiar: (visible: boolean) => void
}) {
  return (
    <FormControlLabel
      label="Mostrar mi firma predeterminada"
      control={<Switch checked={visible} disabled={bloqueado}
        onChange={(_, valor) => alCambiar(valor)} />}
    />
  )
}

export default function FirmasPersonales({ campos, alCambiar, bloqueado }: {
  campos: Record<string, string>
  alCambiar: (campo: string, valor: string) => void
  bloqueado: boolean
}) {
  const firmantes = leerFirmantes(campos[FIRMANTES])
  const guardar = (filas: Firmante[]) => alCambiar(FIRMANTES, JSON.stringify(filas))
  const editar = (indice: number, cambios: Partial<Firmante>) =>
    guardar(firmantes.map((fila, i) => i === indice ? { ...fila, ...cambios } : fila))
  return (
    <Box sx={{ display: 'grid', gap: 1.5 }}>
      <Typography variant="subtitle2">Firmas adicionales</Typography>
      {firmantes.map((fila, i) => (
        <Box key={i} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', flexWrap: 'wrap' }}>
          <TextField size="small" label={`Nombre del firmante ${i + 1}`} value={fila.nombre} disabled={bloqueado}
            onChange={(e) => editar(i, { nombre: e.target.value })} sx={{ flex: '1 1 200px' }} />
          <TextField size="small" label={`Cargo ${i + 1} (opcional)`} value={fila.detalle} disabled={bloqueado}
            onChange={(e) => editar(i, { detalle: e.target.value })} sx={{ flex: '1 1 200px' }} />
          <TextField size="small" label={'DNI del firmante ' + (i + 1)} value={fila.dni ?? ''} disabled={bloqueado}
            onChange={(e) => editar(i, { dni: e.target.value })} sx={{ flex: '1 1 150px' }} />
          <Button size="small" disabled={bloqueado} aria-label={`Quitar firmante ${i + 1}`}
            onClick={() => guardar(firmantes.filter((_, j) => j !== i))}>Quitar</Button>
        </Box>
      ))}
      <Button size="small" variant="outlined" disabled={bloqueado} sx={{ justifySelf: 'start' }}
        onClick={() => guardar([...firmantes, { nombre: '', detalle: '' }])}>Agregar firma</Button>
    </Box>
  )
}
