/**
 * «Desde la agenda» (2026-11-09; servicios/semana_agenda.py): lo que la Agenda aporta a la semana, a la vista y apagable.
 *
 * Entra solo un evento de tipo «Semana de representación», confirmado o realizado, dentro del periodo. Lo demás del periodo
 * queda «fuera» con su motivo (la reunión en el despacho de alguien que no viajó no se cuela, pero se ve). Un confirmado
 * cuyo día ya pasó se revisa: «Se realizó» lo marca realizado en la Agenda; «No se realizó» lo cancela y sale de la semana y
 * de la rendición. Cada evento fuera se puede incluir a mano (o volver a la regla).
 */
import { useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import FormControlLabel from '@mui/material/FormControlLabel'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Switch from '@mui/material/Switch'
import Typography from '@mui/material/Typography'
import { api, ListaCatalogo, type ItemCatalogo } from '@qillqa/tiqsi'
import { Titulo } from '@qillqa/tiqsi/estilo'
import { conMayuscula, fechaLarga, type Avisar, type EventoAgenda, type SemanaDetalle } from './modelo'

const dia = (iso: string) => conMayuscula(fechaLarga(iso))
/** Lo que no entra ni a mano: una serie, o lo que no ocurrió (cancelado, descartado, suspendido). */
const noIncluible = (e: EventoAgenda) => e.serie || ['cancelado', 'descartado', 'suspendido'].includes(e.estado)

export default function AgendaSemana({ s, recargar, avisar }: { s: SemanaDetalle; recargar: () => Promise<void>; avisar: Avisar }) {
  const [elegido, setElegido] = useState<EventoAgenda | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const a = s.agenda
  if (!a) return null
  const pedir = async (cuerpo: object, texto: string) => {
    setOcupado(true)
    try {
      await api(`/api/semanas/${s.id}/agenda`, { method: 'POST', body: JSON.stringify(cuerpo) })
      await recargar()
      avisar('success', texto)
    } catch (er) {
      avisar('error', er instanceof Error ? er.message : 'No se pudo guardar.')
    } finally {
      setOcupado(false)
    }
  }
  const fuera: ItemCatalogo[] = a.fuera.map((e) => ({
    clave: String(e.id),
    grupo: 'Quedaron fuera',
    titulo: e.titulo,
    descripcion: `${dia(e.fecha)}${e.hora_inicio ? `, ${e.hora_inicio}` : ''} · ${e.motivo}`,
    meta: e.a_mano ? 'a mano' : undefined,
  }))
  return (
    <Box sx={{ mb: 3 }}>
      <Titulo nivel="sub" accion={
        <FormControlLabel sx={{ mr: 0 }} disabled={ocupado}
          control={<Switch size="small" checked={a.automatica} onChange={(_, v) => void pedir({ automatica: v }, v ? 'La agenda vuelve a alimentar la semana.' : 'La agenda deja de alimentar la semana.')} />}
          label={<Typography variant="body2">Automática</Typography>} />
      }>
        Desde la agenda
      </Titulo>
      <Typography variant="caption" color="text.secondary" component="div" sx={{ mb: 1 }}>
        Entra sola cada actividad agendada como «Semana de representación», confirmada o realizada, en estas fechas: {a.entran.length} ahora.
        El nombre, el día, la hora y el lugar se corrigen aquí, en la agenda o en la rendición, y cambian en los tres.
      </Typography>
      {a.por_revisar.length > 0 && (
        <Box sx={{ mb: 1.5 }}>
          <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>Por revisar: confirmadas que ya pasaron</Typography>
          {a.por_revisar.map((e) => (
            <Box key={e.id} sx={{ display: 'flex', alignItems: 'center', columnGap: 1, py: 0.75, borderTop: '1px solid', borderColor: 'divider', flexWrap: 'wrap' }}>
              <Box sx={{ flex: '1 1 220px', minWidth: 0 }}>
                <Typography variant="body2">{e.titulo}</Typography>
                <Typography variant="caption" color="text.secondary">{e.codigo ? `${e.codigo} · ` : ''}{dia(e.fecha)}{e.hora_inicio ? `, ${e.hora_inicio}` : ''}</Typography>
              </Box>
              <Box sx={{ display: 'flex', gap: 0.5, ml: 'auto', flexShrink: 0 }}>
                <Button size="small" color="inherit" disabled={ocupado} onClick={() => void pedir({ evento_id: e.id, accion: 'no_realizado' }, 'Cancelada en la agenda: sale de la semana y de la rendición.')}>No se realizó</Button>
                <Button size="small" variant="outlined" disabled={ocupado} onClick={() => void pedir({ evento_id: e.id, accion: 'realizado' }, 'Marcada como realizada en la agenda.')}>Se realizó</Button>
              </Box>
            </Box>
          ))}
        </Box>
      )}
      {fuera.length > 0 && (
        <>
          {/* Plegada: se ve cuántas quedaron fuera y se abre de un toque (no empuja las actividades del día). */}
          <ListaCatalogo items={fuera} buscar={false} gruposCerrados
            alElegir={(i) => setElegido(a.fuera.find((x) => String(x.id) === i.clave) ?? null)} />
        </>
      )}
      <Dialog open={Boolean(elegido)} onClose={() => setElegido(null)} fullWidth maxWidth="xs">
        <DialogTitle>{elegido?.titulo}</DialogTitle>
        <DialogContent>
          <Typography variant="body2">{elegido ? `${dia(elegido.fecha)} · ${elegido.tipo_nombre} · ${elegido.estado_nombre}` : ''}</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>Fuera porque: {elegido?.motivo}.</Typography>
          {elegido && !elegido.a_mano && noIncluible(elegido) && (
            <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 1 }}>
              {elegido.serie ? 'Una serie de la agenda no se incluye: agende esa fecha como un evento propio.' : 'Lo que no ocurrió no se rinde.'}
            </Typography>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setElegido(null)}>Dejarla fuera</Button>
          {elegido?.a_mano ? (
            <Button variant="contained" disabled={ocupado} onClick={() => { const e = elegido; setElegido(null); void pedir({ evento_id: e.id, accion: 'automatico' }, 'Vuelve a la regla de la agenda.') }}>Volver a la regla</Button>
          ) : (
            <Button variant="contained" disabled={ocupado || !elegido || noIncluible(elegido)} onClick={() => { const e = elegido!; setElegido(null); void pedir({ evento_id: e.id, accion: 'incluir' }, 'Incluida en la semana y en la rendición.') }}>Incluir en la semana</Button>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  )
}
