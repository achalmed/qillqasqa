/**
 * «EMITE»: quién emite el documento (2026-10-29, Edison: «un oficio de la bancada a partir de las plantillas del
 * despacho; solo cambia el nombre»). El despacho por omisión; las demás organizaciones se crean en Administración →
 * Emisores. Se elige en borrador: el emisor fija la serie (JPOF numera aparte de OF) y, numerado, ya no cambia. Solo se
 * pinta si hay algún emisor activo además de la entidad y el tipo lo admite. Lo usan el editor y la incorporación.
 */
import { useEffect, useState } from 'react'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import { api } from '@qillqa/tiqsi'

export interface Emisor {
  id: number
  codigo: string
  nombre: string
  principal: boolean
  activo: boolean
  datos: Record<string, string | number | boolean>
}

interface Lista {
  emisores: Emisor[]
  tipos: { codigo: string; nombre: string }[]
}

// Una lectura por carga de página: la lista cambia solo desde Administración.
let pedido: Promise<Lista> | null = null
export const cargarEmisores = (forzar = false): Promise<Lista> => {
  if (!pedido || forzar) pedido = api<Lista>('/api/emisores').catch(() => ({ emisores: [], tipos: [] }))
  return pedido
}

/** El nombre en una línea (en Administración se escribe en dos para cortar la caja del membrete). Pura. */
export const nombreEnLinea = (e: Pick<Emisor, 'nombre'>): string => e.nombre.split('\n').map((p) => p.trim()).filter(Boolean).join(' ')

export default function CampoEmisor({ tipo, valor, alCambiar, numerado = false, deshabilitado = false }: {
  tipo: string
  valor: number | null | undefined
  alCambiar: (emisorId: number | null) => void
  numerado?: boolean
  deshabilitado?: boolean
}) {
  const [lista, setLista] = useState<Lista | null>(null)
  useEffect(() => {
    void cargarEmisores().then(setLista)
  }, [])
  if (!lista) return null
  const otros = lista.emisores.filter((e) => !e.principal && (e.activo || e.id === valor))
  if (!lista.tipos.some((t) => t.codigo === tipo) || (otros.length === 0 && !valor)) return null
  return (
    <TextField
      select
      size="small"
      fullWidth
      label="Emite"
      value={valor ?? ''}
      disabled={deshabilitado || numerado}
      helperText={numerado ? 'Numerado: su emisor ya no cambia.' : undefined}
      // «El despacho» es el valor vacío: sin esto el campo se ve en blanco.
      SelectProps={{ displayEmpty: true }}
      InputLabelProps={{ shrink: true }}
      onChange={(ev) => alCambiar(ev.target.value === '' ? null : Number(ev.target.value))}
      sx={{ mb: 1.5 }}
    >
      <MenuItem value="">El despacho</MenuItem>
      {otros.map((e) => (
        <MenuItem key={e.id} value={e.id}>{nombreEnLinea(e)}</MenuItem>
      ))}
    </TextField>
  )
}
