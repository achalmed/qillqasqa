// OTROS DOCUMENTOS CON ESA INSTITUCIÓN (2026-10-28): la pestaña que Gestión documental pone en la ventana del
// directorio sobre un documento (la pieza `directorio.Accesos` del anfitrión). Los dirigidos a la institución, en el
// orden de la bandeja por omisión; tocar uno lo muestra en el visor rápido, encima, sin salir del documento abierto, y
// desde allí «Abrir documento» lleva a su ficha.
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { bandejaPorOmision, type FilaBandeja } from './CambiarDocumento'
import type { DocRapido } from '../visorRapido'
import VisorRapido from './VisorRapido'
import { dirigidosA } from '../ordenBandeja'
import { ETIQUETA_ESTADO, sxEstado } from '../estados'

export default function DocumentosInstitucion({ institucion, documentoId, alCerrar }: {
  institucion: { nombre: string; siglas?: string }
  /** El documento abierto: se marca, no se repite como «otro». */
  documentoId: number
  alCerrar: () => void
}) {
  const [filas, setFilas] = useState<FilaBandeja[] | null>(null)
  useEffect(() => {
    let vivo = true
    bandejaPorOmision().then((t) => { if (vivo) setFilas(dirigidosA(t, institucion)) }).catch(() => { if (vivo) setFilas([]) })
    return () => { vivo = false }
  }, [institucion])

  if (filas === null) return <Box sx={{ display: 'flex', justifyContent: 'center', py: 6 }}><CircularProgress size={28} /></Box>
  const otros = filas.filter((d) => d.id !== documentoId)
  return (
    <Box sx={{ maxWidth: 860, mx: 'auto' }}>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
        {otros.length === 0
          ? `No hay otros documentos dirigidos a ${institucion.nombre}.`
          : `${otros.length} ${otros.length === 1 ? 'documento más dirigido' : 'documentos más dirigidos'} a ${institucion.nombre}. Toque uno para verlo aquí mismo.`}
      </Typography>
      <ListaDocumentos filas={filas} documentoId={documentoId} alCerrar={alCerrar} />
    </Box>
  )
}

/** La lista de documentos de una ventana sobre la ficha (otros con esa institución, los citados): tocar uno lo muestra
 *  en el visor rápido, encima; «Abrir documento» cierra la ventana y lleva a su ficha. */
export function ListaDocumentos({ filas, documentoId, alCerrar }: {
  filas: readonly (DocRapido & { fecha?: string | null })[]
  /** El documento abierto: se marca y no se abre. */
  documentoId: number
  alCerrar: () => void
}) {
  const navegar = useNavigate()
  const [rapido, setRapido] = useState<number | null>(null)
  const otros = filas.filter((d) => d.id !== documentoId)
  return (
    <>
      {filas.length > 0 && <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2, overflow: 'hidden', bgcolor: 'background.paper' }}>
        {filas.map((d, i) => {
          const este = d.id === documentoId
          return (
            <ButtonBase key={d.id} disabled={este} onClick={() => setRapido(d.id)}
              sx={{
                display: 'flex', width: '100%', textAlign: 'left', alignItems: 'flex-start', gap: 1.5, px: 1.75, py: 1.25,
                borderTop: i ? '1px solid' : 'none', borderColor: 'divider', '&:hover': { bgcolor: 'action.hover' },
                ...(este ? { bgcolor: 'action.selected' } : {}),
              }}>
              <Box sx={{ minWidth: 0, flex: 1 }}>
                <Typography sx={{ fontSize: 14, fontWeight: 600 }} noWrap>
                  {d.numero_completo}{este ? ' · este documento' : ''}
                </Typography>
                <Typography variant="body2" color="text.secondary"
                  sx={{ display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                  {d.asunto || 'Sin asunto'}
                </Typography>
              </Box>
              <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 0.5, flexShrink: 0 }}>
                <Box component="span" sx={{ ...sxEstado(d.estado), fontSize: 12, px: 1, py: 0.25, borderRadius: 5, whiteSpace: 'nowrap' }}>
                  {ETIQUETA_ESTADO[d.estado] ?? d.estado}
                </Box>
                {d.fecha && <Typography variant="caption" color="text.secondary">{new Date(`${d.fecha}T12:00:00`).toLocaleDateString('es-PE')}</Typography>}
              </Box>
            </ButtonBase>
          )
        })}
      </Box>}
      {rapido !== null && (
        <VisorRapido documentos={otros} id={rapido} alCambiar={setRapido} alCerrar={() => setRapido(null)}
          alAbrir={(id) => { setRapido(null); alCerrar(); navegar(`/documentos/${id}`) }} />
      )}
    </>
  )
}
