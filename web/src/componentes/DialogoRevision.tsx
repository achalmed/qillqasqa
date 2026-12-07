/**
 * «Enviar a revisión» con delegación (Edison 2026-10-10): una ventana para elegir a quién se
 * le encarga revisar el documento y qué se le pide. El servidor (PUT /estado con
 * `responsable_id` y `comentario`) registra quién delega, a quién y deja la nota; el estado
 * de la revisión se sigue en el panel de seguimiento (responsable, observaciones, estado).
 *
 * CON IA (2026-10-26, Edison: «al poner Enviar a revisión saldría IA o Personal de la entidad; ahí debe estar el
 * prompt que se copia junto con la información del documento»): dos pasos en la misma ventana. 1) Copiar el prompt
 * de revisión (prompt_20) con el documento tal como está en pantalla, campos, cuerpo y adjuntos (revisionIA.ts).
 * 2) Pegar la respuesta: se abre la ventana de pegado, que compara campo por campo; lo aceptado entra al formulario
 * y cada observación queda junto a su campo. El estado no cambia: la revisión con IA no es la de una persona.
 *
 * EL AVISO A LA VISTA (2026-11-17, Edison: «que me muestre qué mensaje va a mandar al Telegram, como ya lo hace Mesa de
 * Partes… ajustar algunos detalles… y desactivar el mensaje de ese documento, solo para mí, el administrador»): con la
 * persona elegida, el aviso tal como saldrá (`POST …/aviso/vista-previa`, lo compone Qillqa); «Editar el texto» lo
 * ajusta y «No avisar» (solo el administrador; el servidor lo vuelve a comprobar) calla el chat y Telegram.
 */
import { useEffect, useState } from 'react'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import ContentPasteOutlinedIcon from '@mui/icons-material/ContentPasteOutlined'
import GroupsOutlinedIcon from '@mui/icons-material/GroupsOutlined'
import { api } from '@qillqa/tiqsi'
import { copiarPromptConDocumento } from '../revisionIA'
import { esAdmin } from './qillqasqa/apoyo'
import { miId as idEnSesion } from '../sesion.ts'

/** El aviso del chat y de Telegram con que sale el envío: vacío = el automático; `silenciar`, solo el administrador. */
export interface AvisoRevision {
  aviso_texto: string
  silenciar: boolean
}

interface Miembro {
  id: number
  nombre_completo: string
  rol: string
  cargo?: string
}

export default function DialogoRevision({ abierto, alCerrar, alEnviar, responsableActual, documentoId, contenido, alPegarRespuesta, avisoDe }: {
  abierto: boolean
  alCerrar: () => void
  /** Se llama con la persona elegida (o null: sin cambiar el responsable) y la nota. */
  /** Resuelve `true` si el envío se registró: solo entonces se cierra el diálogo. */
  alEnviar: (responsableId: number | null, nota: string, aviso: AvisoRevision) => Promise<boolean>
  responsableActual?: number | null
  /** Para la revisión con IA: el documento y lo que hay en pantalla (guardado o no). Sin ellos, solo personal. */
  documentoId?: string
  contenido?: () => { campos: Record<string, string>; cuerpoTexto: string }
  /** Abre la ventana de pegar la respuesta de la IA. */
  alPegarRespuesta?: () => void
  /** El documento cuyo aviso se muestra antes de enviar (aunque esté bloqueado para la IA). */
  avisoDe?: number | string
}) {
  const conIA = Boolean(documentoId && contenido && alPegarRespuesta)
  const [modo, setModo] = useState<'ia' | 'personal'>(conIA ? 'ia' : 'personal')
  const [equipo, setEquipo] = useState<Miembro[]>([])
  const [quien, setQuien] = useState<number | ''>('')
  const [nota, setNota] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [copia, setCopia] = useState<{ tipo: 'success' | 'error'; texto: string } | null>(null)
  const [automatico, setAutomatico] = useState<string | null>(null)
  const [propio, setPropio] = useState<string | null>(null)   // null = el automático
  const [silenciar, setSilenciar] = useState(false)
  const admin = esAdmin()
  useEffect(() => {
    if (!abierto) return
    setPropio(null)
    setSilenciar(false)
  }, [abierto])
  // El aviso con la persona elegida; si no hay quien lo componga (otra versión de Qillqa), no se muestra nada.
  useEffect(() => {
    if (!abierto || !avisoDe || modo !== 'personal') return
    let vigente = true
    api<{ disponible: boolean; texto: string }>(`/api/documentos/${avisoDe}/aviso/vista-previa`, {
      method: 'POST', body: JSON.stringify({ estado: 'EN_REVISION', responsable_id: quien === '' ? null : quien }),
    })
      .then((r) => { if (vigente) setAutomatico(r.disponible ? r.texto : null) })
      .catch(() => { if (vigente) setAutomatico(null) })
    return () => { vigente = false }
  }, [abierto, avisoDe, modo, quien])
  useEffect(() => {
    if (!abierto) return
    api<Miembro[]>('/api/documentos/equipo').then((e) => setEquipo(e.filter((m) => m.rol !== 'invitado'))).catch(() => setEquipo([]))
    setQuien(responsableActual ?? '')
    setNota('')
    setCopia(null)
    setModo(conIA ? 'ia' : 'personal')
  }, [abierto, responsableActual, conIA])
  // Mi id sale del JWT (`qillqa_usuario_id` nunca se escribe en localStorage; auditoría
  // 2026-10-10, GD-06): va primero en la lista, como «(usted)».
  const yo = idEnSesion() ?? -1 // -1: sin sesión legible no soy ninguno del equipo
  const enviar = async () => {
    setOcupado(true)
    try {
      // Cierra solo si el servidor aceptó: antes se cerraba aunque fallara y el aviso de
      // error quedaba detrás sin que se notara (GD-06).
      if (quien === '') return
      const aviso = { aviso_texto: propio !== null && propio.trim() !== (automatico ?? '').trim() ? propio.trim() : '', silenciar: admin && silenciar }
      if (await alEnviar(Number(quien), nota.trim(), aviso)) alCerrar()
    } finally {
      setOcupado(false)
    }
  }
  const copiar = async () => {
    if (!documentoId || !contenido) return
    setOcupado(true)
    try {
      const { campos, cuerpoTexto } = contenido()
      const texto = await copiarPromptConDocumento({
        tipo: 'documento-administrativo', variante: 'revision', documentoId, para: 'revision', campos, cuerpoTexto,
      })
      setCopia({ tipo: 'success', texto })
    } catch (e) {
      setCopia({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo copiar.' })
    } finally {
      setOcupado(false)
    }
  }
  return (
    <Dialog open={abierto} onClose={alCerrar} maxWidth="xs" fullWidth>
      <DialogTitle>Enviar a revisión</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2, pt: '8px !important' }}>
        {conIA && (
          <ToggleButtonGroup exclusive fullWidth size="small" value={modo} onChange={(_, v) => v && setModo(v)}
            sx={{ '& .MuiToggleButton-root': { textTransform: 'none', gap: 0.75 } }}>
            <ToggleButton value="ia"><AutoAwesomeOutlinedIcon fontSize="small" />Con IA</ToggleButton>
            <ToggleButton value="personal"><GroupsOutlinedIcon fontSize="small" />Personal de la entidad</ToggleButton>
          </ToggleButtonGroup>
        )}
        {modo === 'ia' ? (
          <>
            <Typography variant="body2" color="text.secondary" title="Ortografía, mayúsculas, siglas, puntuación, concordancia y estructura del documento.">
              Revisión de forma antes de firmar: la IA no cambia el contenido y lo de fondo lo observa.
            </Typography>
            <Box sx={{ display: 'grid', gap: 1 }}>
              <Typography variant="caption" color="text.secondary">1. Copie el prompt con el documento y péguelo en la IA que prefiera.</Typography>
              <Button variant="contained" disableElevation startIcon={<ContentCopyOutlinedIcon />} onClick={() => void copiar()} disabled={ocupado}>
                Copiar el prompt con el documento
              </Button>
              {copia && <Alert severity={copia.tipo} sx={{ py: 0 }}>{copia.texto}</Alert>}
              <Typography variant="caption" color="text.secondary" sx={{ mt: 1 }}>
                2. Pegue aquí la respuesta de la IA: verá cada cambio para aceptarlo o no.
              </Typography>
              <Button variant="outlined" startIcon={<ContentPasteOutlinedIcon />} onClick={() => { alCerrar(); alPegarRespuesta?.() }}>
                Pegar la respuesta de la IA
              </Button>
            </Box>
          </>
        ) : (
          <>
            <Typography variant="body2" color="text.secondary">
              Elija quién revisa el documento (puede ser usted). Recibirá un aviso y lo verá en su bandeja como pendiente.
            </Typography>
            {/* El revisor es obligatorio y puede ser uno mismo (Edison 2026-10-26: «sí o sí debe seleccionar un revisor;
                si no, no pasa»). Antes se podía enviar «sin asignar a nadie» y la revisión quedaba sin dueño. */}
            <TextField select required label="Quién lo revisa" value={quien} onChange={(e) => setQuien(e.target.value === '' ? '' : Number(e.target.value))}
              SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }} error={quien === ''} helperText={quien === '' ? 'Elija un revisor para enviar.' : ' '}>
              <MenuItem value="" disabled><em>Elija un revisor</em></MenuItem>
              {[...equipo.filter((m) => m.id === yo), ...equipo.filter((m) => m.id !== yo)].map((m) => (
                <MenuItem key={m.id} value={m.id}>{m.nombre_completo}{m.id === yo ? ' (usted)' : m.cargo ? ` · ${m.cargo}` : ` · ${m.rol}`}</MenuItem>
              ))}
            </TextField>
            <TextField label="Qué revisar (opcional)" value={nota} onChange={(e) => setNota(e.target.value)} multiline minRows={2} placeholder="p. ej. revisar la base legal del segundo párrafo" />
            {automatico !== null && (
              <Box sx={{ display: 'grid', gap: 0.75 }}>
                <Box sx={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 1 }}>
                  <Typography variant="caption" color="text.secondary">Aviso en el chat y en Telegram</Typography>
                  {!silenciar && (propio === null ? (
                    <Button size="small" sx={{ py: 0 }} onClick={() => setPropio(automatico)}>Editar el texto</Button>
                  ) : (
                    <Button size="small" sx={{ py: 0 }} onClick={() => setPropio(null)}>Volver al automático</Button>
                  ))}
                </Box>
                {propio !== null && !silenciar ? (
                  <TextField value={propio} onChange={(e) => setPropio(e.target.value)} multiline minRows={4} maxRows={12} size="small"
                    inputProps={{ maxLength: 4000, 'aria-label': 'Texto del aviso' }} sx={{ '& textarea': { fontSize: 13 } }} />
                ) : (
                  <Box sx={{ whiteSpace: 'pre-wrap', fontSize: 13, lineHeight: 1.45, p: 1.25, borderRadius: 1.5, bgcolor: 'action.hover',
                    maxHeight: 220, overflowY: 'auto', opacity: silenciar ? 0.45 : 1, textDecoration: silenciar ? 'line-through' : 'none' }}>
                    {automatico}
                  </Box>
                )}
                {admin && (
                  <FormControlLabel sx={{ ml: 0 }} control={<Checkbox size="small" checked={silenciar} onChange={(e) => setSilenciar(e.target.checked)} />}
                    label={<Typography variant="body2">No avisar este documento (solo usted, como administrador)</Typography>} />
                )}
              </Box>
            )}
          </>
        )}
      </DialogContent>
      <DialogActions>
        {modo !== 'ia' && <Button onClick={alCerrar}>Cancelar</Button>}
        {modo === 'personal' && <Button variant="contained" onClick={() => void enviar()} disabled={ocupado || quien === ''}>Enviar a revisión</Button>}
      </DialogActions>
    </Dialog>
  )
}
