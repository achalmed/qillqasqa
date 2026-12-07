/**
 * La PAPELERA de la bandeja (2026-10-22, Edison: «debe haber una función de recuperación de documentos eliminados por
 * error»). Lo eliminado en los últimos 30 días (qillqasqa/servicios/papelera.py): «Restaurar» lo devuelve como un
 * borrador nuevo, sin número, con su contenido, sus versiones y sus adjuntos comunes; se abre para revisarlo.
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { api, confirmar } from '@qillqa/tiqsi'

interface EnPapelera {
  id: number
  etiqueta: string
  tipo: string
  asunto: string
  numerado: boolean
  eliminado_en: string
  eliminado_por: string
  se_descarta_el: string
  adjuntos: number
}

const dma = (iso: string) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : '')

export default function DialogoPapelera({ abierto, alCerrar, alRestaurado }: {
  abierto: boolean
  alCerrar: () => void
  alRestaurado: (documentoId: number) => void
}) {
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const [lista, setLista] = useState<EnPapelera[] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!abierto) return
    setLista(null)
    api<EnPapelera[]>('/api/documentos/papelera').then(setLista).catch(() => { setLista([]); setError('No se pudo leer la papelera.') })
  }, [abierto])
  const restaurar = async (f: EnPapelera) => {
    const aviso = f.numerado
      ? `¿Restaurar ${f.etiqueta}? Vuelve como borrador sin número: al numerarlo recibe el siguiente de su serie.`
      : `¿Restaurar ${f.etiqueta}? Vuelve como borrador.`
    if (!(await confirmar(aviso, { aceptar: 'Restaurar' }))) return
    try {
      const r = await api<{ documento_id: number }>(`/api/documentos/papelera/${f.id}/restaurar`, { method: 'POST' })
      alRestaurado(r.documento_id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo restaurar.')
    }
  }
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm" fullScreen={celular}>
      <DialogTitle sx={{ pb: 0.5 }}>Papelera</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
          Lo eliminado se guarda 30 días. Al restaurarlo vuelve como borrador.
        </Typography>
        {error && <Typography variant="body2" color="error" sx={{ mb: 1 }}>{error}</Typography>}
        {lista === null && <Typography variant="body2" color="text.secondary">Cargando…</Typography>}
        {lista?.length === 0 && <Typography variant="body2" color="text.secondary">La papelera está vacía.</Typography>}
        {lista?.map((f) => (
          <Box key={f.id} sx={{ display: 'flex', alignItems: 'center', gap: 1.5, py: 1, borderTop: '1px solid', borderColor: 'divider' }}>
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography sx={{ fontSize: 14, fontWeight: 600 }} noWrap>{f.etiqueta}</Typography>
              <Typography variant="body2" sx={{ overflow: 'hidden', textOverflow: 'ellipsis', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical' }}>
                {f.asunto || '(sin asunto)'}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                Eliminado el {dma(f.eliminado_en)}{f.eliminado_por ? ` por ${f.eliminado_por}` : ''} · se descarta el {dma(f.se_descarta_el)}
                {f.adjuntos ? ` · ${f.adjuntos} archivo${f.adjuntos === 1 ? '' : 's'}` : ''}
              </Typography>
            </Box>
            <Button size="small" variant="outlined" onClick={() => void restaurar(f)}>Restaurar</Button>
          </Box>
        ))}
      </DialogContent>
    </Dialog>
  )
}
