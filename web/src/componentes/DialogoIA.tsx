/**
 * «Con la IA» (2026-11-17, Edison: «esos tres deben estar en un solo botón, porque se va a usar ya con documentos que
 * tienen información»): una sola entrada del menú «Más» abre esta ventana con lo que se hace con la IA sobre el
 * documento. Revisar lo ya escrito va primero (copiar el prompt de revisión con el borrador tal como está en pantalla y
 * pegar la revisión, que se acepta campo por campo); redactar desde cero (pegar lo que redactó la IA), al pie.
 */
import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Divider from '@mui/material/Divider'
import Typography from '@mui/material/Typography'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import ContentPasteOutlinedIcon from '@mui/icons-material/ContentPasteOutlined'
import { copiarPromptConDocumento } from '../revisionIA'

export default function DialogoIA({ abierto, alCerrar, documentoId, contenido, alPegarRevision, alPegarRedaccion }: {
  abierto: boolean
  alCerrar: () => void
  documentoId?: string
  /** Lo que hay en pantalla, guardado o no. */
  contenido: () => { campos: Record<string, string>; cuerpoTexto: string }
  alPegarRevision: () => void
  alPegarRedaccion: () => void
}) {
  const [ocupado, setOcupado] = useState(false)
  const [copia, setCopia] = useState<{ tipo: 'success' | 'error'; texto: string } | null>(null)
  useEffect(() => {
    if (abierto) setCopia(null)
  }, [abierto])
  const copiar = async () => {
    if (!documentoId) return
    setOcupado(true)
    try {
      const { campos, cuerpoTexto } = contenido()
      setCopia({ tipo: 'success', texto: await copiarPromptConDocumento({
        tipo: 'documento-administrativo', variante: 'revision', documentoId, para: 'revision', campos, cuerpoTexto,
      }) })
    } catch (e) {
      setCopia({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo copiar.' })
    } finally {
      setOcupado(false)
    }
  }
  return (
    <Dialog open={abierto} onClose={alCerrar} maxWidth="xs" fullWidth>
      <DialogTitle>Con la IA</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 1.25, pt: '4px !important' }}>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>Revisar este documento</Typography>
        <Typography variant="caption" color="text.secondary">
          1. Copie el prompt de revisión con el borrador tal como está y péguelo en la IA que prefiera.
        </Typography>
        <Button variant="contained" disableElevation startIcon={<ContentCopyOutlinedIcon />} onClick={() => void copiar()} disabled={ocupado || !documentoId}>
          Copiar para revisar
        </Button>
        {copia && <Alert severity={copia.tipo} sx={{ py: 0 }}>{copia.texto}</Alert>}
        <Typography variant="caption" color="text.secondary" sx={{ mt: 0.5 }}>
          2. Pegue la respuesta: verá cada cambio para aceptarlo o no, y las observaciones quedan junto a su campo.
        </Typography>
        <Button variant="outlined" startIcon={<ContentPasteOutlinedIcon />} onClick={() => { alCerrar(); alPegarRevision() }}>
          Pegar la revisión
        </Button>
        <Divider sx={{ my: 0.75 }} />
        <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 1 }}>
          <Typography variant="body2" color="text.secondary">¿La IA lo redactó desde cero?</Typography>
          <Button size="small" startIcon={<ContentPasteOutlinedIcon />} onClick={() => { alCerrar(); alPegarRedaccion() }}>
            Pegar lo que redactó
          </Button>
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar}>Cerrar</Button>
      </DialogActions>
    </Dialog>
  )
}
