/**
 * La ventanita «Quién lo ve» de un borrador (2026-12-11; servicios/visibilidad.py, src/quienLoVe.ts). Edison: «los que
 * son solo para mí, sería bueno que pueda agregar a usuarios para que me revisen, solo a algunos, para que visualicen y
 * editen sin antes publicar a todos; para trabajar en grupos». Tres alcances: todos, solo su autor, o su autor y las
 * personas que marque. Cada cambio se guarda al momento (`PUT /api/documentos/{id}/privado`) y a cada persona nueva
 * le llega su aviso con el enlace. La usan la bandeja, «Mi área» y la ficha del documento.
 */
import { useEffect, useMemo, useState } from 'react'
import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import Popover from '@mui/material/Popover'
import Radio from '@mui/material/Radio'
import RadioGroup from '@mui/material/RadioGroup'
import Typography from '@mui/material/Typography'
import { api } from '@qillqa/tiqsi'
import { miId } from '../sesion.ts'
import { alternarPersona, equipoParaCompartir, type ConVisibilidad } from '../quienLoVe'

export interface Miembro { id: number; nombre_completo: string; rol: string; cargo?: string }
export interface RespuestaPrivado { privado: boolean; oculto: boolean; privado_con: number[] }

// El equipo se pide una vez por visita: no cambia mientras se trabaja.
let equipoEnMemoria: Promise<Miembro[]> | null = null
export const pedirEquipo = (): Promise<Miembro[]> => (equipoEnMemoria ??= api<Miembro[]>('/api/documentos/equipo').catch(() => { equipoEnMemoria = null; return [] }))

export default function QuienLoVe({ doc, ancla, alCerrar, alCambiar, alFallar }: {
  doc: ConVisibilidad & { id: number }
  ancla: HTMLElement | null
  alCerrar: () => void
  /** Lo que el servidor dejó: la fila o la ficha se ponen al día con esto. */
  alCambiar: (r: RespuestaPrivado) => void
  alFallar: (mensaje: string) => void
}) {
  const [equipo, setEquipo] = useState<Miembro[]>([])
  const [ocupado, setOcupado] = useState(false)
  const abierto = Boolean(ancla)
  useEffect(() => { if (abierto) void pedirEquipo().then(setEquipo) }, [abierto])
  const elegidos = doc.privado ? doc.privado_con ?? [] : []
  // El orden se fija al abrir: marcar a alguien no lo hace saltar de sitio bajo el dedo.
  const lista = useMemo(() => equipoParaCompartir(equipo.filter((m) => m.rol !== 'invitado' || elegidos.includes(m.id)), elegidos, miId()),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [equipo, abierto])

  const guardar = async (privado: boolean, con?: number[]) => {
    setOcupado(true)
    try {
      alCambiar(await api<RespuestaPrivado>(`/api/documentos/${doc.id}/privado`, { method: 'PUT', body: JSON.stringify(con ? { privado, con } : { privado }) }))
    } catch (e) {
      alFallar(e instanceof Error ? e.message : 'No se pudo cambiar quién lo ve.')
    } finally {
      setOcupado(false)
    }
  }

  return (
    <Popover open={abierto} anchorEl={ancla} onClose={alCerrar} onClick={(e) => e.stopPropagation()}
      anchorOrigin={{ vertical: 'bottom', horizontal: 'left' }} transformOrigin={{ vertical: 'top', horizontal: 'left' }}
      slotProps={{ paper: { 'aria-label': 'Quién ve este borrador', sx: { width: 320, maxWidth: '95vw', borderRadius: 3 } } }}>
      <Box sx={{ px: 2, pt: 1.5, pb: 0.5 }}>
        <Typography sx={{ fontSize: 14, fontWeight: 600 }}>Quién ve este borrador</Typography>
        <RadioGroup value={doc.privado ? 'privado' : 'todos'} onChange={(_, v) => void guardar(v === 'privado')}>
          <FormControlLabel value="todos" disabled={ocupado} control={<Radio size="small" />} label={<Typography sx={{ fontSize: 14 }}>Todos</Typography>} />
          <FormControlLabel value="privado" disabled={ocupado} control={<Radio size="small" />} label={<Typography sx={{ fontSize: 14 }}>Solo yo y quienes elija</Typography>} />
        </RadioGroup>
      </Box>
      {doc.privado && (
        <>
          <Typography sx={{ px: 2, pt: 0.5, fontSize: 12, color: 'text.secondary' }}>
            {elegidos.length ? `Compartido con ${elegidos.length} persona(s)` : 'Marque a quienes lo revisarán'}
          </Typography>
          <List dense disablePadding sx={{ maxHeight: 264, overflowY: 'auto', py: 0.5 }} aria-label="Personas con las que se comparte">
            {lista.map((m) => {
              const marcado = elegidos.includes(m.id)
              return (
                <ListItemButton key={m.id} disabled={ocupado} onClick={() => void guardar(true, alternarPersona(elegidos, m.id))} sx={{ py: 0, pl: 1 }}
                  role="checkbox" aria-checked={marcado}>
                  <Checkbox size="small" edge="start" checked={marcado} tabIndex={-1} disableRipple sx={{ ml: 0 }} />
                  <ListItemText primary={m.nombre_completo} secondary={m.cargo || undefined}
                    primaryTypographyProps={{ sx: { fontSize: 14 }, noWrap: true }} secondaryTypographyProps={{ sx: { fontSize: 12 }, noWrap: true }} />
                </ListItemButton>
              )
            })}
          </List>
        </>
      )}
      <Typography sx={{ px: 2, py: 1.25, fontSize: 12, color: 'text.secondary', borderTop: '1px solid', borderColor: 'divider' }}>
        {doc.privado ? 'Quien marque lo abre y lo edita, y recibe un aviso. ' : ''}Al numerarlo o enviarlo a revisión lo ven todos.
      </Typography>
    </Popover>
  )
}
