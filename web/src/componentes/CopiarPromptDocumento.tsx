/**
 * «Copiar el prompt con el documento» (2026-10-26, Edison: «ese prompt de seguimiento también debería copiarse con la
 * información del documento incluida y, si fuera posible, de sus anexos y adjuntos, para mayor contexto y
 * precisión»). Copia el prompt del formato y, debajo, el documento (revisionIA.ts → `POST …/contexto-ia`); el
 * aviso, abajo y centrado como el de `BotonesPrompt`, que sigue para descargar el prompt solo.
 */
import { useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import Snackbar from '@mui/material/Snackbar'
import Tooltip from '@mui/material/Tooltip'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import { copiarPromptConDocumento } from '../revisionIA'

export default function CopiarPromptDocumento({ tipo, documentoId, para, compacto = false }: {
  tipo: string
  documentoId: number | string
  para: 'revision' | 'seguimiento'
  compacto?: boolean
}) {
  const [ocupado, setOcupado] = useState(false)
  const [aviso, setAviso] = useState<{ tipo: 'success' | 'error'; texto: string } | null>(null)
  const copiar = async () => {
    setOcupado(true)
    try {
      setAviso({ tipo: 'success', texto: await copiarPromptConDocumento({ tipo, documentoId, para }) })
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo copiar.' })
    } finally {
      setOcupado(false)
    }
  }
  const texto = 'Copiar el prompt con el documento'
  return (
    <>
      {compacto ? (
        <Tooltip title={`${texto} (cargos, relacionados y adjuntos)`}>
          <span>
            <IconButton size="small" disabled={ocupado} onClick={() => void copiar()} aria-label={texto}>
              <ContentCopyOutlinedIcon fontSize="small" />
            </IconButton>
          </span>
        </Tooltip>
      ) : (
        <Button size="small" variant="outlined" startIcon={<ContentCopyOutlinedIcon fontSize="small" />} disabled={ocupado} onClick={() => void copiar()}>
          {texto}
        </Button>
      )}
      <Snackbar open={aviso !== null} autoHideDuration={6000} onClose={() => setAviso(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        {aviso ? <Alert severity={aviso.tipo} variant="filled" onClose={() => setAviso(null)} sx={{ maxWidth: 'calc(100vw - 32px)' }}>{aviso.texto}</Alert> : undefined}
      </Snackbar>
    </>
  )
}
