/** La Mesa de revisión como pantalla: /documentos/revisar?ids=12,13,14 (2026-12-15). La abren la bandeja (los marcados)
 *  y cualquier módulo que tenga los ids (la Semana, un recibido, un evento de la agenda). Cerrarla vuelve atrás. */
import { useNavigate, useSearchParams } from 'react-router'
import Typography from '@mui/material/Typography'
import MesaRevision from '../componentes/MesaRevision'
import { idsDeConsulta } from '../mesaRevision'

export default function PaginaMesaRevision() {
  const [consulta] = useSearchParams()
  const navegar = useNavigate()
  const ids = idsDeConsulta(consulta.get('ids'))
  if (!ids.length) return <Typography sx={{ p: 2 }} color="text.secondary">Elija en la bandeja los documentos que quiere revisar.</Typography>
  const volver = () => (window.history.length > 1 ? navegar(-1) : navegar('/documentos'))
  return <MesaRevision key={ids.join(',')} ids={ids} alCerrar={volver} />
}
