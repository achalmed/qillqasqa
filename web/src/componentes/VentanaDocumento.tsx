/**
 * La VENTANA de agregar un documento, como la de los adjuntos (2026-10-26, Edison: «primero se sube el archivo, se abre
 * el visor y a la izquierda están las opciones a llenar; luego Adjuntar o Cancelar; lo mismo en Documentos recibidos y
 * relacionados y en las referencias de 1.4»). A la izquierda, lo que se llena (`children`); a la derecha, el documento:
 * el archivo elegido, todavía sin subir (`archivo`), o uno del sistema (`ruta`, un PDF de la API). Sin ninguno de los
 * dos, la ventana es angosta y sin visor. En el celular, donde el PDF no se ve dentro de la página, «Ver el documento»
 * lo abre en el visor completo. Nada se guarda hasta el botón de la acción.
 */
import { useEffect, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined'
import OpenInFullIcon from '@mui/icons-material/OpenInFull'
import { PALETA } from '@qillqa/tiqsi'
import { pdfEnLinea } from '@qillqa/tiqsi/estilo'
import { apiPdf } from './qillqasqa/apoyo'
import { VisorAvanzado, VisorIncrustado, hayVisorIncrustado } from './qillqasqa/piezas'

const esPdf = (f: File) => f.type === 'application/pdf' || /\.pdf$/i.test(f.name)
const esImagen = (f: File) => f.type.startsWith('image/') || /\.(jpe?g|png)$/i.test(f.name)

export default function VentanaDocumento({
  abierta,
  titulo,
  archivo,
  ruta,
  children,
  accion,
  listo,
  ocupado = false,
  pie,
  alAceptar,
  alCancelar,
}: {
  abierta: boolean
  titulo: string
  /** El archivo recién elegido (se ve tal cual, sin subirlo). */
  archivo?: File | null
  /** O un PDF del sistema (p. ej. `/api/documentos/12/pdf`). */
  ruta?: string | null
  /** Lo que se llena, a la izquierda. */
  children: ReactNode
  /** El texto del botón: «Adjuntar», «Vincular», «Agregar». */
  accion: string
  listo: boolean
  ocupado?: boolean
  /** Una línea discreta al pie de la columna (p. ej. «Nada se sube hasta Adjuntar»). */
  pie?: ReactNode
  alAceptar: () => void
  alCancelar: () => void
}) {
  const tema = useTheme()
  const angosta = useMediaQuery(tema.breakpoints.down('md'))
  const [url, setUrl] = useState('')
  const [fallo, setFallo] = useState(false)
  const [completo, setCompleto] = useState(false)

  useEffect(() => {
    setUrl('')
    setFallo(false)
    setCompleto(false)
    if (!abierta) return
    if (archivo) {
      const u = URL.createObjectURL(archivo)
      setUrl(u)
      return () => URL.revokeObjectURL(u)
    }
    if (!ruta) return
    let vivo = true
    let creada = ''
    apiPdf(ruta)
      .then((u) => {
        creada = u
        if (vivo) setUrl(u)
        else URL.revokeObjectURL(u)
      })
      .catch(() => { if (vivo) setFallo(true) })
    return () => {
      vivo = false
      if (creada) URL.revokeObjectURL(creada)
    }
  }, [abierta, archivo, ruta])

  const hayDocumento = !!archivo || !!ruta
  const imagen = !!archivo && esImagen(archivo)
  const pdf = archivo ? esPdf(archivo) : !!ruta
  const conVista = hayDocumento && !angosta && (imagen || (pdf && pdfEnLinea()))
  const nombre = archivo?.name ?? 'Documento'

  const vista = !hayDocumento ? null : fallo ? (
    <Typography variant="body2" color="text.secondary" sx={{ p: 1.5 }}>No se pudo abrir el documento.</Typography>
  ) : conVista && url && hayVisorIncrustado() ? (
    // En la computadora, el visor de una sola barra (2026-12-11): buscar, hoja, zoom y girar, sin la barra del lector del navegador.
    <VisorIncrustado url={url} nombre={nombre} sx={{ borderRadius: 2 }} />
  ) : imagen && url ? (
    <Box sx={{ flex: 1, minHeight: 0, maxHeight: conVista ? undefined : '45dvh', overflow: 'auto', display: 'flex', justifyContent: 'center', alignItems: 'flex-start', p: 1, bgcolor: PALETA.superficieMedia, borderRadius: 2 }}>
      <Box component="img" src={url} alt={nombre} sx={{ maxWidth: '100%', height: 'auto' }} />
    </Box>
  ) : conVista && url ? (
    <Box component="object" data={`${url}#toolbar=0&navpanes=0&pagemode=none`} type="application/pdf" aria-label={`Vista de ${nombre}`}
      sx={{ flex: 1, minHeight: 0, width: '100%', border: 'none', borderRadius: 2, bgcolor: PALETA.superficieMedia }} />
  ) : conVista ? (
    <Box sx={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', bgcolor: PALETA.superficieMedia, borderRadius: 2, color: 'text.secondary', fontSize: 14 }}>
      Cargando…
    </Box>
  ) : (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, p: 1.5, borderRadius: 2, bgcolor: PALETA.superficieTenue, border: '1px solid', borderColor: 'divider' }}>
      <DescriptionOutlinedIcon sx={{ color: 'text.secondary' }} />
      <Typography sx={{ flex: 1, minWidth: 0, fontSize: 14, fontWeight: 600 }} noWrap>{nombre}</Typography>
      {pdf && url && (
        <Button size="small" variant="outlined" startIcon={<OpenInFullIcon />} onClick={() => setCompleto(true)} sx={{ flexShrink: 0 }}>
          Ver el documento
        </Button>
      )}
    </Box>
  )

  return (
    <Dialog open={abierta} onClose={ocupado ? undefined : alCancelar} fullWidth maxWidth={conVista ? 'lg' : 'sm'} fullScreen={angosta && hayDocumento}
      PaperProps={{ sx: conVista ? { height: 'min(88dvh, 900px)' } : undefined }}>
      <DialogTitle sx={{ pb: 0.5 }}>{titulo}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: conVista ? 'row' : 'column', gap: 2.5, pt: '8px !important', minHeight: 0 }}>
        <Box sx={{ width: conVista ? 360 : '100%', flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 1.75, overflowY: 'auto' }}>
          {children}
          {!conVista && vista}
          {pie && <Typography variant="caption" color="text.secondary" sx={{ mt: 'auto' }}>{pie}</Typography>}
        </Box>
        {conVista && <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>{vista}</Box>}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={alCancelar} disabled={ocupado}>Cancelar</Button>
        <Button variant="contained" disableElevation onClick={alAceptar} disabled={!listo || ocupado}>
          {ocupado ? 'Guardando…' : accion}
        </Button>
      </DialogActions>
      {url && pdf && <VisorAvanzado url={url} nombre={nombre} abierto={completo} alCerrar={() => setCompleto(false)} />}
    </Dialog>
  )
}

/** Abre el selector de archivos y devuelve lo elegido ([] si se cancela). */
export function elegirArchivos(multiple = false, acepta = '.pdf,.jpg,.jpeg,.png,.docx,.xlsx'): Promise<File[]> {
  return new Promise((resolver) => {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = acepta
    input.multiple = multiple
    input.onchange = () => resolver(Array.from(input.files ?? []))
    input.addEventListener('cancel', () => resolver([]))
    input.click()
  })
}
