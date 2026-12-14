/**
 * NOMBRAR UN ADJUNTO, en su ventanita (2026-10-22, Edison: «cuando ponga elegir un archivo para adjuntar, justo
 * después de elegirlo me debe salir una ventanita para poner su nombre, y adjuntar solo cuando haya puesto el nombre
 * correcto del documento, o cancelar; con la vista del documento a la derecha, para ver y copiar su nombre o código sin
 * salir a abrirlo»).
 *
 * A la izquierda, el nombre como saldrá en la línea «Adj.» (nunca se copia solo del archivo: se escribe, o se elige a
 * conciencia «Usar el del archivo»; un nombre técnico como «scan0001» no pasa, nombresAdjunto.ts). A la derecha, el
 * archivo elegido tal cual, sin subirlo todavía: un PDF en el visor del navegador (se selecciona y se copia) o una
 * imagen. En el celular, donde el PDF no se muestra dentro de la página, «Ver el documento» lo abre en el visor
 * completo. Nada se sube hasta «Adjuntar».
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Link from '@mui/material/Link'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined'
import OpenInFullIcon from '@mui/icons-material/OpenInFull'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import { PALETA } from '@qillqa/tiqsi'
import { pdfEnLinea } from '@qillqa/tiqsi/estilo'
import { limpiarNombre, pareceArchivo } from '../nombresAdjunto'
import { VisorAvanzado, VisorIncrustado, hayVisorIncrustado } from './qillqasqa/piezas'

const sinExtension = (nombre: string) => nombre.replace(/\.[^.]+$/, '')
const esPdf = (f: File) => f.type === 'application/pdf' || /\.pdf$/i.test(f.name)
const esImagen = (f: File) => f.type.startsWith('image/') || /\.(jpe?g|png)$/i.test(f.name)

function tamano(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export default function NombrarAdjunto({ archivo, subiendo, alAdjuntar, alCancelar, inicial = '', explicacion }: {
  /** El archivo recién elegido; null = cerrada. */
  archivo: File | null
  subiendo: boolean
  alAdjuntar: (nombre: string) => void
  alCancelar: () => void
  /** El nombre con que se abre (la referencia ya escrita en 1.4, 2026-10-26); vacío, se escribe. */
  inicial?: string
  /** Qué es el nombre, sobre el campo; por omisión, el de la línea «Adj.». */
  explicacion?: string
}) {
  const tema = useTheme()
  const angosta = useMediaQuery(tema.breakpoints.down('md'))
  const [nombre, setNombre] = useState('')
  const [url, setUrl] = useState('')
  const [visor, setVisor] = useState(false)
  useEffect(() => {
    setNombre(inicial)
    setVisor(false)
    if (!archivo) {
      setUrl('')
      return
    }
    const u = URL.createObjectURL(archivo)
    setUrl(u)
    return () => URL.revokeObjectURL(u)
  }, [archivo])
  if (!archivo) return null

  // Nunca bloquea (2026-10-31, Edison: «me dice que estoy poniendo un nombre de archivo y no me deja avanzar»): lo que
  // se escribe se limpia (sin extensión, sin guiones bajos, sin «(2)») y se dice cómo quedará; un nombre que aún parece
  // de archivo («IMG 2026…») solo se sugiere cambiarlo.
  const delArchivo = limpiarNombre(sinExtension(archivo.name))
  const limpio = limpiarNombre(nombre)
  const cambia = Boolean(limpio) && limpio !== nombre.trim()
  const tecnico = pareceArchivo(limpio)
  const listo = Boolean(limpio) && !subiendo
  const adjuntar = () => { if (listo) alAdjuntar(limpio) }
  const pdf = esPdf(archivo)
  const imagen = esImagen(archivo)
  // La vista a la derecha: una imagen siempre; un PDF solo donde el navegador lo muestra dentro de la página.
  const conVista = !angosta && (imagen || (pdf && pdfEnLinea()))

  // En la computadora, el visor de una sola barra (2026-12-11): buscar, hoja, zoom y girar sobre el PDF o la foto, sin la
  // barra propia del lector del navegador. Sin anfitrión, lo de antes.
  const vista = conVista && hayVisorIncrustado() ? (
    <VisorIncrustado url={url} nombre={archivo.name} sx={{ borderRadius: 2 }} />
  ) : imagen ? (
    <Box sx={{ flex: 1, minHeight: 0, maxHeight: conVista ? undefined : '45dvh', overflow: 'auto', display: 'flex', justifyContent: 'center', alignItems: 'flex-start', p: 1, bgcolor: PALETA.superficieMedia, borderRadius: 2 }}>
      <Box component="img" src={url} alt={archivo.name} sx={{ maxWidth: '100%', height: 'auto' }} />
    </Box>
  ) : conVista ? (
    <Box component="object" data={`${url}#toolbar=0&navpanes=0&pagemode=none`} type="application/pdf" aria-label={`Vista de ${archivo.name}`}
      sx={{ flex: 1, minHeight: 0, width: '100%', border: 'none', borderRadius: 2, bgcolor: PALETA.superficieMedia }} />
  ) : (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, p: 1.5, borderRadius: 2, bgcolor: PALETA.superficieTenue, border: '1px solid', borderColor: 'divider' }}>
      <DescriptionOutlinedIcon sx={{ color: 'text.secondary' }} />
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Typography sx={{ fontSize: 14, fontWeight: 600 }} noWrap>{archivo.name}</Typography>
        <Typography variant="caption" color="text.secondary">
          {tamano(archivo.size)}{pdf ? '' : ' · sin vista previa: ábralo en su equipo si no sabe qué documento es'}
        </Typography>
      </Box>
      {pdf && (
        <Button size="small" variant="outlined" startIcon={<OpenInFullIcon />} onClick={() => setVisor(true)} sx={{ flexShrink: 0 }}>
          Ver el documento
        </Button>
      )}
    </Box>
  )

  return (
    <Dialog open onClose={subiendo ? undefined : alCancelar} fullWidth maxWidth={conVista ? 'lg' : 'sm'} fullScreen={angosta}
      PaperProps={{ sx: conVista ? { height: 'min(88dvh, 900px)' } : undefined }}>
      <DialogTitle sx={{ pb: 0.5 }}>¿Qué documento es?</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: conVista ? 'row' : 'column', gap: 2.5, pt: '8px !important', minHeight: 0 }}>
        <Box sx={{ width: conVista ? 360 : '100%', flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
          <Typography variant="body2" color="text.secondary">
            {explicacion ?? 'Escriba su nombre como saldrá en la línea «Adj.» del documento'}{conVista ? '; a la derecha puede verlo y copiar su número o código' : ''}.
          </Typography>
          <TextField
            autoFocus
            fullWidth
            multiline
            maxRows={3}
            label="Nombre del documento"
            placeholder="p. ej. Oficio N.° 0159-2026-GRA/GG"
            value={nombre}
            onChange={(e) => setNombre(e.target.value.replace(/\n/g, ' '))}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); adjuntar() } }}
            helperText={cambia ? `Se guardará como «${limpio}».` : tecnico ? 'Si puede, escriba el nombre del documento (no es obligatorio).' : ' '}
            inputProps={{ maxLength: 300 }}
          />
          {!nombre && delArchivo && (
            <Typography variant="body2" color="text.secondary">
              ¿El archivo ya se llama bien?{' '}
              <Link component="button" type="button" onClick={() => setNombre(delArchivo)} sx={{ verticalAlign: 'baseline' }}>
                Usar «{delArchivo.length > 60 ? `${delArchivo.slice(0, 60)}…` : delArchivo}»
              </Link>
            </Typography>
          )}
          {!conVista && vista}
          <Typography variant="caption" color="text.secondary" sx={{ mt: 'auto' }}>
            Archivo elegido: {archivo.name} ({tamano(archivo.size)}). Nada se sube hasta «Adjuntar».
          </Typography>
        </Box>
        {conVista && <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>{vista}</Box>}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={alCancelar} disabled={subiendo}>Cancelar</Button>
        <Button variant="contained" disableElevation startIcon={<UploadFileIcon />} onClick={adjuntar} disabled={!listo}>
          {subiendo ? 'Adjuntando…' : 'Adjuntar'}
        </Button>
      </DialogActions>
      {url && pdf && (
        <VisorAvanzado url={url} nombre={archivo.name} abierto={visor} alCerrar={() => setVisor(false)} />
      )}
    </Dialog>
  )
}
