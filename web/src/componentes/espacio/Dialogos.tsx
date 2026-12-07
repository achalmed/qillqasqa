/**
 * Los diálogos del espacio de seguimiento (2026-10-30): elegir contactos para un destinatario, editar uno o varios
 * contactos (organización, siglas, cargo, lugar, etiquetas) y las etiquetas de varios documentos a la vez.
 */
import { useEffect, useMemo, useState } from 'react'
import Autocomplete from '@mui/material/Autocomplete'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import ListItemText from '@mui/material/ListItemText'
import ListSubheader from '@mui/material/ListSubheader'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { claveOrganizacion, numeroCorto, plano, type ContactoMatriz, type FilaMatriz } from '../../espacio'
import { porGrupo } from '../../etiquetas'
import { useEtiquetas } from '../Etiquetas'

/** Buscar y elegir los contactos de un destinatario: los de su nombre y su organización, primero. */
export function DialogoElegirContactos({ fila, contactos, alCerrar, alElegir }: {
  fila: FilaMatriz | null; contactos: ContactoMatriz[]; alCerrar: () => void; alElegir: (ids: number[]) => void
}) {
  const [elegidos, setElegidos] = useState<ContactoMatriz[]>([])
  useEffect(() => {
    if (fila) setElegidos(contactos.filter((c) => fila.personas.includes(c.id)))
  }, [fila, contactos])
  const org = fila ? claveOrganizacion(fila.organizacion, fila.siglas) : ''
  const grupoDe = (c: ContactoMatriz): string => {
    if (!fila) return ''
    if (fila.candidatos.includes(c.id) || (fila.destinatario && plano(c.nombre) === plano(fila.destinatario))) return 'Con ese nombre'
    if (org && claveOrganizacion(c.organizacion, c.siglas) === org) return `De ${fila.siglas || fila.organizacion}`
    if (c.destacado || c.favorito) return 'Sus destacados'
    return 'Todos los contactos'
  }
  const orden = ['Con ese nombre', `De ${fila?.siglas || fila?.organizacion}`, 'Sus destacados', 'Todos los contactos']
  const opciones = useMemo(() => [...contactos].sort((a, b) => orden.indexOf(grupoDe(a)) - orden.indexOf(grupoDe(b))
    || a.nombre.localeCompare(b.nombre, 'es')), [contactos, fila]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Dialog open={fila !== null} onClose={alCerrar} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ pb: 0.5 }}>{fila?.destinatario ? `¿Quién es «${fila.destinatario}»?` : '¿A quién se entregó?'}</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          {fila ? `${fila.tipo_nombre} ${numeroCorto(fila)} · ${fila.siglas || fila.organizacion || 'sin organización'}` : ''}
        </Typography>
        <Autocomplete
          multiple
          options={opciones}
          groupBy={grupoDe}
          value={elegidos}
          onChange={(_, v) => setElegidos(v)}
          getOptionLabel={(c) => c.nombre}
          isOptionEqualToValue={(a, b) => a.id === b.id}
          filterOptions={(lista, { inputValue }) => {
            const p = plano(inputValue).split(' ').filter(Boolean)
            return lista.filter((c) => p.every((x) => plano(`${c.nombre} ${c.organizacion} ${c.siglas} ${c.cargo} ${c.distrito}`).includes(x))).slice(0, 80)
          }}
          renderOption={(props, c) => (
            <li {...props} key={c.id}>
              <ListItemText primary={c.nombre} secondary={[c.cargo, c.siglas || c.organizacion, c.distrito].filter(Boolean).join(' · ')} />
            </li>
          )}
          renderInput={(p) => <TextField {...p} autoFocus label="Contactos" placeholder="Escriba un nombre o una sigla" />}
          noOptionsText="Nadie con ese nombre en Contactos"
        />
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar} color="inherit">Cancelar</Button>
        <Button variant="contained" onClick={() => alElegir(elegidos.map((c) => c.id))}>Guardar</Button>
      </DialogActions>
    </Dialog>
  )
}

export interface CambioContactos {
  organizacion?: string
  organizacion_siglas?: string
  organizacion_cargo?: string
  departamento?: string
  provincia?: string
  distrito?: string
  agregar_etiquetas?: string[]
  quitar_etiquetas?: string[]
}

/** Editar uno o varios contactos: solo viaja lo que se cambió (lo demás no se toca: `POST /api/directorio/personas/masivo`). */
export function DialogoEditarContactos({ ids, contactos, alCerrar, alGuardar }: {
  ids: number[] | null; contactos: ContactoMatriz[]; alCerrar: () => void; alGuardar: (cambio: CambioContactos) => void
}) {
  const elegidos = useMemo(() => contactos.filter((c) => ids?.includes(c.id)), [ids, contactos])
  const uno = elegidos.length === 1 ? elegidos[0] : null
  const comun = (k: 'organizacion' | 'siglas' | 'cargo' | 'departamento' | 'provincia' | 'distrito') =>
    elegidos.length && elegidos.every((c) => c[k] === elegidos[0][k]) ? elegidos[0][k] : ''
  const [org, setOrg] = useState('')
  const [siglas, setSiglas] = useState('')
  const [cargo, setCargo] = useState('')
  const [lugar, setLugar] = useState({ departamento: '', provincia: '', distrito: '' })
  const [agregar, setAgregar] = useState<string[]>([])
  const [quitar, setQuitar] = useState<string[]>([])
  useEffect(() => {
    if (!ids) return
    setOrg(comun('organizacion')); setSiglas(comun('siglas')); setCargo(uno ? uno.cargo : '')
    setLugar({ departamento: comun('departamento'), provincia: comun('provincia'), distrito: comun('distrito') })
    setAgregar([]); setQuitar([])
  }, [ids]) // eslint-disable-line react-hooks/exhaustive-deps
  const organizaciones = useMemo(() => {
    const m = new Map<string, { nombre: string; siglas: string }>()
    contactos.forEach((c) => { if (c.organizacion) m.set(claveOrganizacion(c.organizacion, c.siglas), { nombre: c.organizacion, siglas: c.siglas }) })
    return [...m.values()].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'))
  }, [contactos])
  const todasEtiquetas = useMemo(() => [...new Set(contactos.flatMap((c) => c.etiquetas))].sort((a, b) => a.localeCompare(b, 'es')), [contactos])
  const actuales = useMemo(() => [...new Set(elegidos.flatMap((c) => c.etiquetas))], [elegidos])
  const guardar = () => {
    const cambio: CambioContactos = {}
    if (org !== comun('organizacion')) cambio.organizacion = org
    if (siglas !== comun('siglas')) cambio.organizacion_siglas = siglas
    if (uno && cargo !== uno.cargo) cambio.organizacion_cargo = cargo
    if (lugar.departamento !== comun('departamento') || lugar.provincia !== comun('provincia') || lugar.distrito !== comun('distrito')) {
      Object.assign(cambio, lugar)
    }
    if (agregar.length) cambio.agregar_etiquetas = agregar
    if (quitar.length) cambio.quitar_etiquetas = quitar
    alGuardar(cambio)
  }
  return (
    <Dialog open={ids !== null} onClose={alCerrar} maxWidth="sm" fullWidth>
      <DialogTitle sx={{ pb: 0.5 }}>{uno ? `Editar a ${uno.nombre}` : `Editar ${elegidos.length} contactos`}</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          {uno ? 'Se guarda en Contactos.' : 'Lo que deje igual no se toca en ninguno.'}
        </Typography>
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '2fr 1fr' }, gap: 1.5 }}>
          <Autocomplete
            freeSolo
            options={organizaciones}
            getOptionLabel={(o) => (typeof o === 'string' ? o : o.nombre)}
            inputValue={org}
            onInputChange={(_, v) => setOrg(v)}
            onChange={(_, v) => { if (v && typeof v !== 'string') { setOrg(v.nombre); setSiglas(v.siglas) } }}
            renderOption={(props, o) => <li {...props} key={`${o.nombre}|${o.siglas}`}><ListItemText primary={o.nombre} secondary={o.siglas} /></li>}
            renderInput={(p) => <TextField {...p} size="small" label="Organización" placeholder={elegidos.length > 1 && !comun('organizacion') ? 'Varias' : ''} />}
          />
          <TextField size="small" label="Siglas" value={siglas} onChange={(e) => setSiglas(e.target.value)} />
          {uno && <TextField size="small" label="Cargo en la organización" value={cargo} onChange={(e) => setCargo(e.target.value)} sx={{ gridColumn: '1 / -1' }} />}
        </Box>
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr 1fr' }, gap: 1.5, mt: 1.5 }}>
          <TextField size="small" label="Departamento" value={lugar.departamento} onChange={(e) => setLugar((l) => ({ ...l, departamento: e.target.value }))} />
          <TextField size="small" label="Provincia" value={lugar.provincia} onChange={(e) => setLugar((l) => ({ ...l, provincia: e.target.value }))} />
          <TextField size="small" label="Distrito" value={lugar.distrito} onChange={(e) => setLugar((l) => ({ ...l, distrito: e.target.value }))} />
        </Box>
        <Autocomplete
          multiple freeSolo options={todasEtiquetas.filter((e) => !agregar.includes(e))} value={agregar}
          onChange={(_, v) => setAgregar(v.map((x) => String(x).trim()).filter(Boolean))}
          renderInput={(p) => <TextField {...p} size="small" label="Agregar etiquetas" placeholder="Escriba y pulse Enter" />}
          sx={{ mt: 1.5 }}
        />
        {actuales.length > 0 && (
          <Box sx={{ mt: 1.5 }}>
            <Typography variant="caption" color="text.secondary">Quitar (toque para marcar)</Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5, mt: 0.5 }}>
              {actuales.map((e) => {
                const fuera = quitar.includes(e)
                return <Chip key={e} size="small" label={e} onClick={() => setQuitar((q) => (fuera ? q.filter((x) => x !== e) : [...q, e]))}
                  color={fuera ? 'error' : 'default'} variant={fuera ? 'filled' : 'outlined'} sx={fuera ? { textDecoration: 'line-through' } : undefined} />
              })}
            </Box>
          </Box>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar} color="inherit">Cancelar</Button>
        <Button variant="contained" onClick={guardar}>Guardar</Button>
      </DialogActions>
    </Dialog>
  )
}

/** Las etiquetas de varios documentos a la vez: marcada = la tienen todos; a medias = algunos. */
export function MenuEtiquetasLote({ ancla, documentos, alCerrar, alCambiar }: {
  ancla: HTMLElement | null; documentos: { id: number; etiquetas: number[] }[]; alCerrar: () => void
  alCambiar: (etiqueta: number, poner: boolean) => void
}) {
  const grupos = porGrupo(useEtiquetas())
  return (
    <Menu anchorEl={ancla} open={ancla !== null} onClose={alCerrar} PaperProps={{ sx: { maxHeight: 460, minWidth: 240 } }}>
      {grupos.flatMap(({ grupo, etiquetas }) => [
        <ListSubheader key={`g-${grupo}`} sx={{ lineHeight: '28px', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.5 }}>{grupo}</ListSubheader>,
        ...etiquetas.map((e) => {
          const cuantos = documentos.filter((d) => d.etiquetas.includes(e.id)).length
          const todos = cuantos === documentos.length && cuantos > 0
          return (
            <MenuItem key={e.id} dense onClick={() => alCambiar(e.id, !todos)} sx={{ gap: 1 }}>
              <Checkbox size="small" checked={todos} indeterminate={cuantos > 0 && !todos} sx={{ p: 0.25 }} />
              <Box component="span" sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: e.color, flexShrink: 0 }} />
              {e.nombre}
            </MenuItem>
          )
        }),
      ])}
    </Menu>
  )
}
