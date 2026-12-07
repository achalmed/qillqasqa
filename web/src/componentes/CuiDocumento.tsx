/**
 * LOS PROYECTOS DE INVERSIÓN (CUI) QUE NOMBRA ESTE DOCUMENTO (2026-11-14, Edison: «cuando un CUI no está en el
 * consolidado, poder agregarlo directamente desde un oficio»). La Mesa de Partes lee los CUI del texto del documento
 * (`POST /api/entradas/casos/cui/detectar`, las mismas reglas que con lo recibido) y dice cuál tiene ficha; el que no la
 * tiene se crea aquí con los datos del MEF y el lugar a revisar, ya vinculado a este documento
 * (`POST /api/entradas/casos/cui/agregar`, el mismo camino que «Agregar un CUI» del consolidado). Sin Mesa de Partes o sin
 * CUI en el texto, no se muestra nada.
 */
import { useCallback, useEffect, useState } from 'react'
import { Link as RouterLink } from 'react-router'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'

interface CuiHallado { cui: string; texto: string; ficha: { id: number; titulo: string; departamento: string; provincia: string } | null }
interface Respuesta { estado: 'listo' | 'confirmar' | 'error'; id?: string; mensaje: string; pedir?: { clave: string; etiqueta: string; valor: string }[] }
type Avisar = (tipo: 'success' | 'error', texto: string) => void

const LUGAR = ['departamento', 'provincia', 'distrito']

/** Detecta los CUI del documento; `alContar` dice cuántos hay (la pieza solo se muestra con alguno). */
export function useCuiDocumento(documentoId: string) {
  const [items, setItems] = useState<CuiHallado[] | null>(null)
  const cargar = useCallback(() => {
    if (!/^\d+$/.test(documentoId)) { setItems([]); return }
    api<{ items: CuiHallado[] }>('/api/entradas/casos/cui/detectar', { method: 'POST', body: JSON.stringify({ documento_id: Number(documentoId) }) })
      .then((r) => setItems(r.items ?? []))
      .catch(() => setItems([]))        // sin Mesa de Partes: nada que mostrar
  }, [documentoId])
  useEffect(() => { cargar() }, [cargar])
  return { items: items ?? [], cargar }
}

function FilaCui({ x, documentoId, alAvisar, alCrear }: { x: CuiHallado; documentoId: string; alAvisar?: Avisar; alCrear: () => void }) {
  const [ocupado, setOcupado] = useState(false)
  const [previa, setPrevia] = useState<Respuesta | null>(null)
  const [lugar, setLugar] = useState<Record<string, string>>({})

  const pedir = async (confirmar: boolean) => {
    setOcupado(true)
    try {
      const r = await api<Respuesta>('/api/entradas/casos/cui/agregar', {
        method: 'POST', body: JSON.stringify({ cui: x.cui, confirmar, extra: lugar, vincular: [`doc:${documentoId}`] }) })
      if (r.estado === 'listo') { setPrevia(null); alAvisar?.('success', r.mensaje); alCrear() }
      else if (r.estado === 'confirmar') {
        setPrevia(r)
        if (!confirmar) setLugar(Object.fromEntries((r.pedir ?? []).filter((p) => LUGAR.includes(p.clave)).map((p) => [p.clave, p.valor])))
      } else alAvisar?.('error', r.mensaje || 'No se pudo crear la ficha.')
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo crear la ficha.')
    } finally {
      setOcupado(false)
    }
  }

  const campos = (previa?.pedir ?? []).filter((p) => LUGAR.includes(p.clave))
  return (
    <Box sx={{ py: 0.75, borderBottom: '1px solid', borderColor: 'divider', '&:last-of-type': { borderBottom: 0 } }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <Box sx={{ minWidth: 0, flex: 1 }}>
          <Typography variant="body2" noWrap sx={{ fontWeight: 600 }}>
            CUI {x.cui}{x.ficha ? `: ${x.ficha.titulo}` : ''}
          </Typography>
          <Typography variant="caption" color="text.secondary" noWrap component="div">
            {x.ficha ? [x.ficha.provincia, x.ficha.departamento].filter(Boolean).join(', ') || 'Con ficha en la Mesa de Partes' : 'Sin ficha en Qillqa'}
          </Typography>
        </Box>
        {x.ficha
          ? <Button size="small" component={RouterLink} to={`/recibidos?vista=casos&caso=${x.ficha.id}`}>Abrir</Button>
          : !previa && (
            <Button size="small" disabled={ocupado} onClick={() => void pedir(false)}
              startIcon={ocupado ? <CircularProgress size={14} color="inherit" /> : undefined}>
              {ocupado ? 'Consultando el MEF…' : 'Crear la ficha'}
            </Button>
          )}
      </Box>
      {previa && (
        <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1, mt: 1 }}>
          <Typography variant="body2">{previa.mensaje}</Typography>
          {campos.length > 0 && (
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: 'repeat(3, 1fr)' }, gap: 1 }}>
              {campos.map((p) => (
                <TextField key={p.clave} size="small" label={p.etiqueta} value={lugar[p.clave] ?? ''}
                  onChange={(e) => setLugar({ ...lugar, [p.clave]: e.target.value })} />
              ))}
            </Box>
          )}
          <Box sx={{ display: 'flex', gap: 1, justifyContent: 'flex-end' }}>
            <Button size="small" color="inherit" disabled={ocupado} onClick={() => setPrevia(null)}>Cancelar</Button>
            <Button size="small" variant="contained" disabled={ocupado || (campos.length > 0 && !lugar.departamento?.trim())} onClick={() => void pedir(true)}>
              {ocupado ? 'Creando…' : 'Crear la ficha'}
            </Button>
          </Box>
        </Box>
      )}
    </Box>
  )
}

export default function CuiDocumento({ documentoId, items, alAvisar, alCambiar }: {
  documentoId: string
  items: CuiHallado[]
  alAvisar?: Avisar
  alCambiar: () => void
}) {
  return (
    <Box>
      {items.map((x) => <FilaCui key={x.cui} x={x} documentoId={documentoId} alAvisar={alAvisar} alCrear={alCambiar} />)}
    </Box>
  )
}
