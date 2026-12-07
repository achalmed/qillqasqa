/**
 * PARTES EDITABLES de un proyecto de ley (2026-10-19; Edison: «añadir, quitar, renombrar y reordenar
 * las partes de cada proyecto, con el mayor control posible»). Un solo gancho para las dos
 * modalidades —la pestaña Texto (`paginas/Proyecto.tsx`) y el Formato Word (`ProyectoWord.tsx`)—:
 * el menú «Añadir» (partes de la plantilla que faltan, o una parte nueva con nombre y grupo), el
 * menú ⋮ de cada parte (renombrar, subir, bajar, quitar) y el arrastre, todo contra la API
 * (`POST/DELETE /api/proyectos/{pid}/secciones[/{clave}]`, `PUT …/secciones-orden`). Reglas que la
 * API hace cumplir y aquí solo se reflejan: la clave no cambia; el título de la ley no se renombra
 * ni se quita; las obligatorias no se quitan ni se apagan; las partes fijas de la fórmula legal (las
 * de la plantilla) no se mueven; los grupos no se cruzan; quitar una parte con texto pide confirmación.
 * APAGAR (2026-12-02) es lo contrario de quitar: la parte conserva su texto, su historia y su sitio,
 * y solo deja de imprimirse; apagar una de las secciones que el artículo 106 exige se pregunta antes.
 */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward'
import ArrowUpwardIcon from '@mui/icons-material/ArrowUpward'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import DriveFileRenameOutlineIcon from '@mui/icons-material/DriveFileRenameOutline'
import RestoreIcon from '@mui/icons-material/Restore'
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined'
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined'
import { MenuAnidado } from './word/BarraWord'
import { SEPARADOR, type ItemMenu } from './word/menus'
import { esTitulo, laExigeElArticulo106, moverA, puedeMover, seApaga, type ParteBasica } from '../partesProyecto'
import { api, ErrorApi, confirmar, pedirTexto } from '@qillqa/tiqsi'

export type { ParteBasica }

interface Disponibles { plantilla: { clave: string; titulo: string; grupo: string }[]; grupos: { clave: string; nombre: string }[] }

export function usePartesProyecto({ pid, partes, recargar, avisar, soloLectura = false }: {
  pid: number
  partes: ParteBasica[]
  /** El proyecto cambió en el servidor: releerlo. */
  recargar: () => Promise<unknown> | void
  avisar: (tipo: 'success' | 'error' | 'info', texto: string) => void
  soloLectura?: boolean
}) {
  const [anclaAnadir, setAnclaAnadir] = useState<HTMLElement | null>(null)
  const [disponibles, setDisponibles] = useState<Disponibles | null>(null)
  const [nueva, setNueva] = useState<{ titulo: string; grupo: string } | null>(null)
  const [guardando, setGuardando] = useState(false)

  const fallo = useCallback((e: unknown, texto: string) => avisar('error', e instanceof Error ? e.message : texto), [avisar])

  const abrirAnadir = useCallback((ancla: HTMLElement) => {
    setAnclaAnadir(ancla)
    api<Disponibles>(`/api/proyectos/${pid}/partes-disponibles`).then(setDisponibles).catch(() => setDisponibles({ plantilla: [], grupos: [] }))
  }, [pid])

  const restaurar = useCallback(async (clave: string) => {
    try {
      await api(`/api/proyectos/${pid}/secciones`, { method: 'POST', body: JSON.stringify({ plantilla: clave }) })
      await recargar()
      avisar('success', 'Parte restaurada (vacía).')
    } catch (e) { fallo(e, 'No se pudo restaurar la parte.') }
  }, [pid, recargar, avisar, fallo])

  const crear = useCallback(async () => {
    if (!nueva) return
    setGuardando(true)
    try {
      await api(`/api/proyectos/${pid}/secciones`, { method: 'POST', body: JSON.stringify({ titulo: nueva.titulo, grupo: nueva.grupo }) })
      setNueva(null)
      await recargar()
      avisar('success', `Parte «${nueva.titulo.trim()}» añadida.`)
    } catch (e) { fallo(e, 'No se pudo añadir la parte.') } finally { setGuardando(false) }
  }, [nueva, pid, recargar, avisar, fallo])

  const renombrar = useCallback(async (p: ParteBasica) => {
    const t = await pedirTexto('Nombre de la parte (así sale en el PDF; en las disposiciones, el bloque lo rotula la técnica legislativa):', { inicial: p.titulo, etiqueta: 'Nombre', aceptar: 'Renombrar' })
    if (t === null || !t.trim() || t.trim() === p.titulo) return
    try {
      await api(`/api/proyectos/${pid}/secciones/${p.clave}`, { method: 'PATCH', body: JSON.stringify({ titulo: t.trim() }) })
      await recargar()
      avisar('success', 'Parte renombrada.')
    } catch (e) { fallo(e, 'No se pudo renombrar.') }
  }, [pid, recargar, avisar, fallo])

  /** Apaga o enciende la parte: deja de imprimirse (PDF y Word) sin perder nada. */
  const apagar = useCallback(async (p: ParteBasica, apagada: boolean) => {
    // Las secciones que el artículo 106 exige se apagan, pero no en silencio: lo decide quien
    // escribe, sabiendo cuál es. Al generar vuelve a decirse, con las palabras del artículo.
    if (apagada && laExigeElArticulo106(p) && !(await confirmar(
      `«${p.titulo}» es una de las secciones que el artículo 106 del Reglamento exige. Apagada no sale en el PDF ni en el Word; su texto y su historia se conservan.`,
      { aceptar: 'Apagar' }))) return
    try {
      await api(`/api/proyectos/${pid}/secciones/${p.clave}`, { method: 'PATCH', body: JSON.stringify({ apagada }) })
      await recargar()
      avisar('success', apagada ? `«${p.titulo}» no saldrá en el PDF; su texto queda.` : `«${p.titulo}» vuelve a salir en el PDF.`)
    } catch (e) { fallo(e, apagada ? 'No se pudo apagar la parte.' : 'No se pudo encender la parte.') }
  }, [pid, recargar, avisar, fallo])

  const quitar = useCallback(async (p: ParteBasica) => {
    const pedir = async (confirmado: boolean): Promise<void> => {
      try {
        await api(`/api/proyectos/${pid}/secciones/${p.clave}${confirmado ? '?confirmar=true' : ''}`, { method: 'DELETE' })
        await recargar()
        avisar('success', `Parte «${p.titulo}» quitada.`)
      } catch (e) {
        const detalle = e instanceof ErrorApi ? (e.detalle as { codigo?: string; palabras?: number } | undefined) : undefined
        if (e instanceof ErrorApi && e.estado === 409 && detalle?.codigo === 'parte_con_texto' && !confirmado) {
          const ok = await confirmar(`«${p.titulo}» tiene ${detalle.palabras} palabras. ¿Quitarla con su texto y sus versiones?`, { aceptar: 'Quitar', peligro: true })
          if (ok) await pedir(true)
          return
        }
        fallo(e, 'No se pudo quitar la parte.')
      }
    }
    if (!(await confirmar(`¿Quitar la parte «${p.titulo}»?${p.palabras ? ` Tiene ${p.palabras} palabras.` : ''}`, { aceptar: 'Quitar', peligro: true }))) return
    await pedir(Boolean(p.palabras))
  }, [pid, recargar, avisar, fallo])

  const ordenar = useCallback(async (claves: string[]) => {
    try {
      await api(`/api/proyectos/${pid}/secciones-orden`, { method: 'PUT', body: JSON.stringify({ claves }) })
      await recargar()
    } catch (e) { fallo(e, 'No se pudo reordenar.') }
  }, [pid, recargar, fallo])

  /** Mueve `clave` al lugar de `destino` (arrastre). */
  const mover = useCallback((clave: string, destino: string) => {
    if (!puedeMover(partes, clave, destino)) return
    void ordenar(moverA(partes, clave, destino))
  }, [partes, ordenar])

  const vecino = useCallback((p: ParteBasica, paso: -1 | 1): ParteBasica | undefined => {
    const i = partes.findIndex((x) => x.clave === p.clave)
    const v = partes[i + paso]
    return v && puedeMover(partes, p.clave, v.clave) && !v.fija ? v : undefined
  }, [partes])

  /** Los items del menú ⋮ de una parte. Con `sinMover`, sin «Subir» ni «Bajar»: mueven el orden de IMPRESIÓN, y quien
   *  está viendo la lista en orden de escritura no vería moverse nada (2026-12-02, §9.6). */
  const menuDe = useCallback((p: ParteBasica, opciones?: { sinMover?: boolean }): ItemMenu[] => {
    if (soloLectura) return []
    const arriba = vecino(p, -1)
    const abajo = vecino(p, 1)
    const titulo = esTitulo(p)
    return [
      { texto: 'Renombrar', icono: <DriveFileRenameOutlineIcon fontSize="small" />, deshabilitado: titulo, accion: () => void renombrar(p) },
      ...(opciones?.sinMover ? [] : [
        { texto: 'Subir', icono: <ArrowUpwardIcon fontSize="small" />, deshabilitado: !arriba, accion: () => { if (arriba) void ordenar(moverA(partes, p.clave, arriba.clave)) } },
        { texto: 'Bajar', icono: <ArrowDownwardIcon fontSize="small" />, deshabilitado: !abajo, accion: () => { if (abajo) void ordenar(moverA(partes, p.clave, abajo.clave)) } },
      ]),
      SEPARADOR,
      p.apagada
        ? { texto: 'Encender (volver a imprimirla)', icono: <VisibilityOutlinedIcon fontSize="small" />, accion: () => void apagar(p, false) }
        : { texto: seApaga(p) ? 'Apagar (no imprimirla)' : 'Apagar (es obligatoria)', icono: <VisibilityOffOutlinedIcon fontSize="small" />, deshabilitado: !seApaga(p), accion: () => void apagar(p, true) },
      { texto: p.obligatoria || titulo ? 'Quitar (es obligatoria)' : 'Quitar', icono: <DeleteOutlineIcon fontSize="small" />, deshabilitado: p.obligatoria || titulo, accion: () => void quitar(p) },
    ]
  }, [soloLectura, vecino, renombrar, ordenar, partes, apagar, quitar])

  const itemsAnadir: ItemMenu[] = useMemo(() => {
    const pl = disponibles?.plantilla ?? []
    return [
      { texto: 'Parte nueva…', icono: <AddIcon fontSize="small" />, accion: () => setNueva({ titulo: '', grupo: 'exposicion' }) },
      ...(pl.length ? [SEPARADOR, ...pl.map((x) => ({ texto: x.titulo, icono: <RestoreIcon fontSize="small" />, accion: () => void restaurar(x.clave) }))] : []),
    ]
  }, [disponibles, restaurar])

  useEffect(() => { if (!anclaAnadir) setDisponibles(null) }, [anclaAnadir])

  const grupos = disponibles?.grupos ?? [{ clave: 'formula', nombre: 'Fórmula legal' }, { clave: 'exposicion', nombre: 'Exposición de motivos' }, { clave: 'final', nombre: 'Complementos' }]
  const elementos: ReactNode = (
    <>
      <MenuAnidado ancla={anclaAnadir} items={itemsAnadir} alCerrar={() => setAnclaAnadir(null)} titulo={disponibles && disponibles.plantilla.length ? 'Añadir o restaurar' : 'Añadir'} />
      <Dialog open={nueva !== null} onClose={() => setNueva(null)} fullWidth maxWidth="xs">
        <DialogTitle>Parte nueva</DialogTitle>
        <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: '8px !important' }}>
          <TextField autoFocus size="small" label="Nombre (así sale en el PDF)" value={nueva?.titulo ?? ''} onChange={(e) => setNueva((n) => (n ? { ...n, titulo: e.target.value } : n))} onKeyDown={(e) => { if (e.key === 'Enter' && (nueva?.titulo.trim().length ?? 0) >= 3) void crear() }} />
          <TextField select size="small" label="Dónde va" value={nueva?.grupo ?? 'exposicion'} onChange={(e) => setNueva((n) => (n ? { ...n, grupo: e.target.value } : n))}>
            {grupos.map((g) => <MenuItem key={g.clave} value={g.clave}>{g.nombre}</MenuItem>)}
          </TextField>
          <Typography variant="caption" color="text.secondary" title="En la fórmula legal lleva artículos; en la exposición, su número de sección.">Nace vacía al final de su grupo; luego se mueve arrastrándola o desde ⋮.</Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setNueva(null)}>Cancelar</Button>
          <Button variant="contained" disabled={guardando || (nueva?.titulo.trim().length ?? 0) < 3} onClick={() => void crear()}>Añadir</Button>
        </DialogActions>
      </Dialog>
    </>
  )
  return { abrirAnadir, menuDe, mover, elementos }
}
