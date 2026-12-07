// LA COLUMNA IZQUIERDA DE LA FICHA (2026-10-28, Edison: «quiero esas funcionalidades en esa barra izquierda, que tiene
// espacio por gusto»): bajo el índice de las partes, el paso al documento anterior o siguiente, lo que el directorio
// sabe del destinatario y los documentos citados en «Referencia». En la computadora van ahí, en un carril fijo; en el
// celular, sin carril, el paso de documento sigue junto al número y los accesos bajo su campo.
import { useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import CloseIcon from '@mui/icons-material/Close'
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined'
import LinkIcon from '@mui/icons-material/Link'
import TimelineOutlinedIcon from '@mui/icons-material/TimelineOutlined'
import { api } from '@qillqa/tiqsi'
import { AccesosDirectorio, type PestanaDirectorio } from './qillqasqa/piezas'
import DocumentosInstitucion, { ListaDocumentos } from './DocumentosInstitucion'
import LaboratorioSeguimiento from './seguimiento/LaboratorioSeguimiento'
import { bandejaPorOmision } from './CambiarDocumento'
import { citadosEn } from '../ordenBandeja'
import type { DocRapido } from '../visorRapido'
import type { Como, PersonaDirectorio, Por } from '../viasDestinatario'

/** Lo que el directorio sabe del destinatario (la ficha de su institución, el organigrama, la persona) y los otros
 *  documentos dirigidos a esa institución. `vertical`: una pastilla por renglón, en la columna izquierda. */
export function AccesosDestinatario({ documentoId, institucion, persona, vertical, alUsar }: {
  documentoId: number
  institucion: string
  persona: string
  vertical?: boolean
  /** Poner a un contacto relacionado como destinatario o como copia (2026-10-31); sin él (firmado), no se ofrece. */
  alUsar?: (p: PersonaDirectorio, por: Por, como: Como) => void
}) {
  const extras: PestanaDirectorio[] = [{
    clave: 'documentos',
    etiqueta: 'Otros documentos',
    icono: <DescriptionOutlinedIcon />,
    contenido: ({ institucion: inst, cerrar }) => inst
      ? <DocumentosInstitucion institucion={inst} documentoId={documentoId} alCerrar={cerrar} />
      : null,
  }, {
    // El seguimiento completo también aquí (2026-11-12, Edison: «en esta ventana puedo agregar eso de seguimiento»).
    clave: 'seguimiento',
    etiqueta: 'Seguimiento',
    icono: <TimelineOutlinedIcon />,
    contenido: () => <LaboratorioSeguimiento documentoId={documentoId} />,
  }]
  return <AccesosDirectorio institucion={institucion} persona={persona} extras={extras} vertical={vertical} alUsar={alUsar} />
}

/** La pastilla de los accesos (la misma del directorio del anfitrión), con la letra de la página. `ancha` (la columna
 *  izquierda de la ficha): un enlace de la lista, sin caja, con la medida de las partes del índice (2026-11-14, Edison:
 *  la navegación es una lista de enlaces, no una pila de pastillas con borde). */
export function Pastilla({ icono, texto, ancha, alPulsar }: { icono?: ReactNode; texto: string; ancha?: boolean; alPulsar: () => void }) {
  return (
    <ButtonBase onClick={alPulsar}
      sx={{
        display: 'inline-flex', alignItems: 'center', justifyContent: 'flex-start', gap: 0.75, px: 1.25, py: ancha ? 0.6 : 0.4,
        borderRadius: ancha ? 1 : 5, fontFamily: 'inherit', fontSize: 13, fontWeight: 400, color: 'text.secondary', textAlign: 'left',
        border: ancha ? 0 : '1px solid', borderColor: 'divider', '&:hover': { bgcolor: 'action.hover', color: 'text.primary' },
        '&:focus-visible': { outline: '2px solid', outlineColor: 'primary.main', outlineOffset: 1 },
        '& svg': { fontSize: 16, flexShrink: 0 },
        ...(ancha ? { width: '100%', whiteSpace: 'normal', lineHeight: 1.3, minHeight: 32 } : { whiteSpace: 'nowrap' }),
      }}>
      {icono}{texto}
    </ButtonBase>
  )
}

interface Relacion {
  externo: boolean
  etiqueta: string
  documento: DocRapido & { id: number | null; institucion?: string | null; fecha?: string | null }
}

/** Los documentos citados: los vinculados (lo elegido en «Referencia» y las respuestas) y los propios que la
 *  referencia nombra por su número. Sin ninguno, no se pinta. */
export function DocumentosCitados({ documentoId, referencia, ancha }: { documentoId: number; referencia: string; ancha?: boolean }) {
  const [vinculados, setVinculados] = useState<Relacion[] | null>(null)
  const [nombrados, setNombrados] = useState<(DocRapido & { fecha?: string | null })[]>([])
  const [abierta, setAbierta] = useState(false)
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))

  useEffect(() => {
    let vivo = true
    api<Relacion[]>(`/api/documentos/${documentoId}/relaciones`)
      .then((r) => { if (vivo) setVinculados(r) })
      .catch(() => { if (vivo) setVinculados([]) })
    return () => { vivo = false }
  }, [documentoId, abierta])
  useEffect(() => {
    if (!referencia.trim()) { setNombrados([]); return }
    let vivo = true
    bandejaPorOmision().then((t) => { if (vivo) setNombrados(citadosEn(t, referencia).filter((d) => d.id !== documentoId)) }).catch(() => {})
    return () => { vivo = false }
  }, [referencia, documentoId])

  const internos = useMemo(() => {
    const vistos = new Map<number, DocRapido & { fecha?: string | null }>()
    for (const r of vinculados ?? []) if (!r.externo && r.documento.id != null) vistos.set(r.documento.id, { ...r.documento, id: r.documento.id })
    for (const d of nombrados) if (!vistos.has(d.id)) vistos.set(d.id, d)
    return [...vistos.values()]
  }, [vinculados, nombrados])
  const externos = (vinculados ?? []).filter((r) => r.externo)
  const total = internos.length + externos.length
  if (total === 0) return null

  return (
    <>
      <Pastilla icono={<LinkIcon />} texto={`Documentos citados · ${total}`} ancha={ancha} alPulsar={() => setAbierta(true)} />
      <Dialog open={abierta} onClose={() => setAbierta(false)} maxWidth={false} fullScreen={celular} aria-label="Documentos citados"
        slotProps={{ backdrop: { sx: { backdropFilter: 'blur(3px)', bgcolor: 'rgba(0, 0, 0, 0.32)' } } }}
        PaperProps={{ sx: { ...(celular ? {} : { width: 'min(860px, 94vw)', maxHeight: '90vh', borderRadius: 3 }), display: 'flex', flexDirection: 'column' } }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 2, py: 1.25, borderBottom: '1px solid', borderColor: 'divider' }}>
          <Typography sx={{ fontWeight: 600, flex: 1 }}>Documentos citados</Typography>
          <Tooltip title="Cerrar (Esc)">
            <IconButton size="small" onClick={() => setAbierta(false)} aria-label="Cerrar"><CloseIcon fontSize="small" /></IconButton>
          </Tooltip>
        </Box>
        <Box sx={{ p: 2, overflowY: 'auto' }}>
          {vinculados === null && <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}><CircularProgress size={28} /></Box>}
          {internos.length > 0 && <>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>Toque uno para verlo aquí mismo.</Typography>
            <ListaDocumentos filas={internos} documentoId={documentoId} alCerrar={() => setAbierta(false)} />
          </>}
          {externos.length > 0 && <>
            <Typography variant="body2" color="text.secondary" sx={{ mt: internos.length ? 2.5 : 0, mb: 1 }}>De otras entidades</Typography>
            <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2, overflow: 'hidden' }}>
              {externos.map((r, i) => (
                <Box key={i} sx={{ px: 1.75, py: 1.25, borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
                  <Typography sx={{ fontSize: 14, fontWeight: 600 }}>{r.etiqueta} {r.documento.numero_completo}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {[r.documento.institucion, r.documento.asunto].filter(Boolean).join(' · ') || 'Sin asunto'}
                  </Typography>
                </Box>
              ))}
            </Box>
          </>}
        </Box>
      </Dialog>
    </>
  )
}
