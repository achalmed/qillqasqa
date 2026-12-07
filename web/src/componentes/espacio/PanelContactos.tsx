/**
 * El lado de los CONTACTOS del espacio de seguimiento (2026-10-30): por organización, cada uno con lo que recibió;
 * se arrastran a un destinatario (o se tocan si hay uno «armado»), se marcan varios para editarlos, destacarlos o
 * relacionarlos, y se sueltan sobre una organización para pasarlos a ella. Ver EspacioSeguimiento.tsx.
 */
import { useMemo, useState, type DragEvent } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import IconButton from '@mui/material/IconButton'
import InputAdornment from '@mui/material/InputAdornment'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import SearchIcon from '@mui/icons-material/Search'
import CloseIcon from '@mui/icons-material/Close'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import StarRoundedIcon from '@mui/icons-material/StarRounded'
import StarOutlineRoundedIcon from '@mui/icons-material/StarOutlineRounded'
import { Desplazable, PALETA } from '@qillqa/tiqsi'
import {
  TEXTO_ENVIO, claveOrganizacion, gruposDe, nombreOrganizacion, numeroCorto, plano,
  type ContactoMatriz, type FilaMatriz, type GrupoContactos,
} from '../../espacio'
import type { Ctx } from './EspacioSeguimiento'
import { tonoEnvio } from './PanelDocumentos'

const CLAVE = 'qillqa_espacio_contactos'
interface Filtros { destacados: boolean; sinDocumento: boolean; provincia: string; tipo: string; etiqueta: string }
const POR_OMISION: Filtros = { destacados: false, sinDocumento: false, provincia: '', tipo: '', etiqueta: '' }
const leer = (): Filtros => {
  try { return { ...POR_OMISION, ...(JSON.parse(localStorage.getItem(CLAVE) || '{}') as Partial<Filtros>) } } catch { return POR_OMISION }
}
const punto = (e: { clientX: number; clientY: number }) => ({ x: e.clientX, y: e.clientY })

export default function PanelContactos({ ctx, alVerDocumentos }: { ctx: Ctx; alVerDocumentos?: () => void }) {
  const { datos, docPorId, recibido, arrastre, armado, foco, acciones, angosto } = ctx
  const [f, setF] = useState<Filtros>(leer)
  const [busqueda, setBusqueda] = useState('')
  const [sel, setSel] = useState<Set<number>>(new Set())
  const [verTodos, setVerTodos] = useState(false)
  const [cuantos, setCuantos] = useState(25)
  const [sobre, setSobre] = useState<string | null>(null)
  const [menu, setMenu] = useState<{ el: HTMLElement; c: ContactoMatriz } | null>(null)
  const poner = (c: Partial<Filtros>) => setF((x) => {
    const n = { ...x, ...c }
    try { localStorage.setItem(CLAVE, JSON.stringify(n)) } catch { /* sin almacenamiento */ }
    return n
  })

  const opciones = useMemo(() => {
    const provincias = new Set<string>(), tipos = new Set<string>(), etiquetas = new Set<string>()
    datos.contactos.forEach((c) => {
      if (c.provincia) provincias.add(c.provincia)
      if (c.tipo_organizacion) tipos.add(c.tipo_organizacion)
      c.etiquetas.forEach((e) => etiquetas.add(e))
    })
    const orden = (s: Set<string>) => [...s].sort((a, b) => a.localeCompare(b, 'es'))
    return { provincias: orden(provincias), tipos: orden(tipos), etiquetas: orden(etiquetas) }
  }, [datos.contactos])

  // ¿A quiénes se reduce la lista? Al documento en foco, o al destinatario que se está relacionando.
  const restriccion = useMemo(() => {
    if (verTodos) return null
    const filas: FilaMatriz[] = armado?.tipo === 'destino' ? [armado.fila] : foco?.tipo === 'documento' ? docPorId.get(foco.id)?.destinos ?? [] : []
    if (!filas.length) return null
    const orgs = new Set(filas.map((x) => claveOrganizacion(x.organizacion, x.siglas)).filter(Boolean))
    const ids = new Set(filas.flatMap((x) => [...x.personas, ...x.candidatos]))
    const nombres = new Set(filas.map((x) => plano(x.destinatario)).filter(Boolean))
    return { orgs, ids, nombres }
  }, [armado, foco, docPorId, verTodos])

  const palabras = plano(busqueda).split(' ').filter(Boolean)
  const pasa = (c: ContactoMatriz) => {
    if (restriccion) return restriccion.ids.has(c.id) || restriccion.orgs.has(claveOrganizacion(c.organizacion, c.siglas)) || restriccion.nombres.has(plano(c.nombre))
    if (f.destacados && !c.destacado && !c.favorito) return false
    if (f.sinDocumento && recibido.has(c.id)) return false
    if (f.provincia && c.provincia !== f.provincia) return false
    if (f.tipo && c.tipo_organizacion !== f.tipo) return false
    if (f.etiqueta && !c.etiquetas.includes(f.etiqueta)) return false
    const t = plano(`${c.nombre} ${c.cargo} ${c.organizacion} ${c.siglas} ${c.distrito} ${c.provincia} ${c.etiquetas.join(' ')}`)
    if (!palabras.every((p) => t.includes(p))) return false
    // Sin organización ni nada recibido no ayuda a ordenarse: sale si se lo destaca, se lo busca o se lo filtra.
    return Boolean(c.organizacion || c.siglas || recibido.has(c.id) || c.destacado || c.favorito || palabras.length || f.etiqueta)
  }
  const pasaSuelto = (x: FilaMatriz) => {
    if (restriccion) return restriccion.orgs.has(claveOrganizacion(x.organizacion, x.siglas))
    if (f.destacados || f.sinDocumento || f.etiqueta) return false
    if (f.provincia && x.provincia !== f.provincia) return false
    if (f.tipo && x.tipo_organizacion !== f.tipo) return false
    const t = plano(`${x.organizacion} ${x.siglas} ${x.destinatario} ${x.distrito}`)
    return palabras.every((p) => t.includes(p))
  }
  const grupos = useMemo(() => gruposDe(datos.contactos, datos.filas, pasa, pasaSuelto),
    [datos, f, busqueda, restriccion, recibido]) // eslint-disable-line react-hooks/exhaustive-deps
  const marcados = [...sel]

  const alternar = (ids: number[], poner?: boolean) => setSel((s) => {
    const n = new Set(s)
    const todos = ids.every((i) => n.has(i))
    ids.forEach((i) => ((poner ?? !todos) ? n.add(i) : n.delete(i)))
    return n
  })

  // --- Arrastrar y soltar --------------------------------------------------------------------------------------------
  const empezar = (e: DragEvent, c: ContactoMatriz) => {
    const ids = sel.has(c.id) ? marcados : [c.id]
    e.dataTransfer.setData('text/plain', ids.map((i) => ctx.contactoPorId.get(i)?.nombre).join(', '))
    e.dataTransfer.effectAllowed = 'copyLink'
    ctx.setArrastre({ tipo: 'contactos', ids })
  }
  const soltarEnGrupo = (e: DragEvent, g: GrupoContactos) => {
    e.preventDefault()
    setSobre(null)
    if (arrastre?.tipo === 'contactos' && g.clave !== '~') acciones.moverAOrganizacion(arrastre.ids, g.nombre, g.siglas)
    ctx.setArrastre(null)
  }
  const soltarEnContacto = (e: DragEvent, c: ContactoMatriz) => {
    e.preventDefault()
    e.stopPropagation()
    setSobre(null)
    if (arrastre?.tipo === 'documento') acciones.soltarDocumentoEnContacto(arrastre.id, c, punto(e))
    else if (arrastre?.tipo === 'contactos') {
      const g = { nombre: c.organizacion, siglas: c.siglas }
      if (g.nombre || g.siglas) acciones.moverAOrganizacion(arrastre.ids.filter((i) => i !== c.id), g.nombre, g.siglas)
    }
    ctx.setArrastre(null)
  }
  const tocarContacto = (c: ContactoMatriz) => {
    if (armado?.tipo === 'destino') acciones.vincular(armado.fila, [c.id])
    else {
      ctx.setFoco(foco?.tipo === 'contacto' && foco.id === c.id ? null : { tipo: 'contacto', id: c.id })
      if (angosto) alVerDocumentos?.()
    }
  }

  const chipDocumento = (x: FilaMatriz) => {
    const d = docPorId.get(x.documento_id)
    const tono = tonoEnvio(x.envio)
    return (
      <Tooltip key={x.id} title={`${TEXTO_ENVIO[x.envio]} · ${x.numero_completo} · ${x.asunto || 'sin asunto'}`}>
        <Chip size="small" label={`${x.tipo_nombre} ${numeroCorto(x)}`}
          onClick={(e) => { e.stopPropagation(); if (d) { ctx.setFoco({ tipo: 'documento', id: d.id }); if (angosto) alVerDocumentos?.() } }}
          sx={{ height: 22, fontSize: 12, fontWeight: 600, bgcolor: `${tono}1A`, color: tono, '&:hover': { bgcolor: `${tono}2E` } }} />
      </Tooltip>
    )
  }

  const filaContacto = (c: ContactoMatriz, i: number) => {
    const docs = recibido.get(c.id) ?? []
    const clave = `c:${c.id}`
    const eligiendo = armado?.tipo === 'destino'
    const enFoco = foco?.tipo === 'contacto' && foco.id === c.id
    const sugerido = restriccion?.ids.has(c.id) || restriccion?.nombres.has(plano(c.nombre))
    return (
      <Box key={c.id}
        draggable={!angosto}
        onDragStart={(e) => empezar(e, c)}
        onDragEnd={() => { ctx.setArrastre(null); setSobre(null) }}
        onDragOver={(e) => { if (arrastre) { e.preventDefault(); e.stopPropagation(); if (sobre !== clave) setSobre(clave) } }}
        onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setSobre((s) => (s === clave ? null : s)) }}
        onDrop={(e) => soltarEnContacto(e, c)}
        onClick={() => tocarContacto(c)}
        sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.75, px: 1.25, py: 0.75, borderTop: i ? 1 : 0, borderColor: 'divider',
          cursor: eligiendo ? 'copy' : angosto ? 'pointer' : 'grab',
          bgcolor: sel.has(c.id) || enFoco ? 'action.selected' : sugerido && eligiendo ? 'action.hover' : undefined,
          outline: sobre === clave ? `2px solid ${PALETA.acento}` : 'none', outlineOffset: -2,
          opacity: arrastre?.tipo === 'contactos' && arrastre.ids.includes(c.id) ? 0.5 : 1 }}>
        <Checkbox size="small" checked={sel.has(c.id)} onClick={(e) => e.stopPropagation()} onChange={() => alternar([c.id])} sx={{ p: 0.25, mt: 0.1 }}
          inputProps={{ 'aria-label': `Marcar a ${c.nombre}` }} />
        <IconButton size="small" aria-label={c.destacado ? 'Quitar de destacados' : 'Destacar'} sx={{ p: 0.25, mt: 0.1 }}
          onClick={(e) => { e.stopPropagation(); acciones.cambiarContactos([c.id], { destacar: !c.destacado }, c.destacado ? `${c.nombre} ya no es destacado.` : `${c.nombre}, destacado.`) }}>
          {c.destacado ? <StarRoundedIcon sx={{ fontSize: 17, color: PALETA.aviso }} /> : <StarOutlineRoundedIcon sx={{ fontSize: 17, color: 'text.disabled' }} />}
        </IconButton>
        <Box sx={{ minWidth: 0, flex: 1 }}>
          <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75, flexWrap: 'wrap' }}>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>{c.nombre}</Typography>
            <Typography variant="caption" color="text.secondary">{[c.cargo, c.distrito].filter(Boolean).join(' · ')}</Typography>
          </Box>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5, mt: 0.4, alignItems: 'center' }}>
            {docs.length ? docs.map(chipDocumento) : <Typography variant="caption" sx={{ color: PALETA.aviso, fontWeight: 600 }}>Sin documento</Typography>}
            {c.etiquetas.map((e) => (
              <Chip key={e} size="small" variant="outlined" label={e}
                onDelete={(ev) => { ev.stopPropagation(); acciones.cambiarContactos([c.id], { quitar_etiquetas: [e] }, `Se quitó «${e}» a ${c.nombre}.`) }}
                sx={{ height: 20, fontSize: 11, color: 'text.secondary' }} />
            ))}
          </Box>
        </Box>
        {eligiendo ? (
          <Button size="small" variant={sugerido ? 'contained' : 'outlined'} onClick={(e) => { e.stopPropagation(); acciones.vincular(armado.fila, [c.id]) }}
            sx={{ textTransform: 'none', flexShrink: 0, py: 0.1 }}>Es este</Button>
        ) : (
          <IconButton size="small" aria-label={`Más acciones de ${c.nombre}`} onClick={(e) => { e.stopPropagation(); setMenu({ el: e.currentTarget, c }) }}>
            <MoreVertIcon fontSize="small" />
          </IconButton>
        )}
      </Box>
    )
  }

  const grupo = (g: GrupoContactos) => {
    const clave = `g:${g.clave}`
    const ids = g.contactos.map((c) => c.id)
    const todos = ids.length > 0 && ids.every((i) => sel.has(i))
    const conDoc = g.contactos.filter((c) => recibido.has(c.id)).length
    const aceptaMover = arrastre?.tipo === 'contactos' && g.clave !== '~'
    return (
      <Box key={g.clave} sx={{ border: 1, borderColor: sobre === clave ? PALETA.acento : 'divider', borderRadius: 1.5, overflow: 'hidden',
        boxShadow: sobre === clave ? `0 0 0 2px ${PALETA.acento}` : 'none' }}
        onDragOver={(e) => { if (aceptaMover) { e.preventDefault(); if (sobre !== clave) setSobre(clave) } }}
        onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setSobre((s) => (s === clave ? null : s)) }}
        onDrop={(e) => soltarEnGrupo(e, g)}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, px: 1.25, py: 0.6, bgcolor: 'action.hover' }}>
          {ids.length > 0 && (
            <Checkbox size="small" checked={todos} indeterminate={!todos && ids.some((i) => sel.has(i))} onChange={() => alternar(ids, !todos)}
              sx={{ p: 0.25 }} inputProps={{ 'aria-label': `Marcar a todos de ${g.siglas || g.nombre}` }} />
          )}
          <Box sx={{ minWidth: 0, flex: 1 }}>
            <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap title={g.nombre}>{g.clave === '~' ? 'Sin organización' : nombreOrganizacion(g.nombre, g.siglas)}</Typography>
            <Typography variant="caption" color="text.secondary">
              {sobre === clave ? 'Suelte para pasarlos a esta organización'
                : [g.tipo, g.lugar, ids.length ? `${conDoc} de ${ids.length} con documento` : ''].filter(Boolean).join(' · ')}
            </Typography>
          </Box>
        </Box>
        {g.sueltos.length > 0 && (
          <Box sx={{ px: 1.25, py: 0.75, display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 0.75, borderTop: 1, borderColor: 'divider' }}>
            <Typography variant="caption" color="text.secondary">Enviado sin contacto:</Typography>
            {g.sueltos.map((x) => (
              <Box key={x.id} sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
                {chipDocumento(x)}
                <ButtonBase onClick={() => ctx.setArmado(armado?.tipo === 'destino' && armado.fila.id === x.id ? null : { tipo: 'destino', fila: x })}
                  sx={{ fontSize: 12, color: 'primary.main', fontWeight: 600, borderRadius: 1, px: 0.5 }}>
                  {armado?.tipo === 'destino' && armado.fila.id === x.id ? 'Cancelar' : x.destinatario ? `¿Quién es ${x.destinatario}?` : '¿A quién se entregó?'}
                </ButtonBase>
              </Box>
            ))}
          </Box>
        )}
        {g.contactos.length > 0 && <Box sx={{ borderTop: 1, borderColor: 'divider' }}>{g.contactos.map(filaContacto)}</Box>}
      </Box>
    )
  }

  const filaArmada = armado?.tipo === 'destino' ? armado.fila : null
  const docFoco = foco?.tipo === 'documento' ? docPorId.get(foco.id) : undefined
  const elegir = (etiqueta: string, valor: string, lista: string[], cambiar: (v: string) => void) => (
    <TextField select size="small" label={etiqueta} value={lista.includes(valor) ? valor : ''} onChange={(e) => cambiar(e.target.value)}
      sx={{ flex: '1 1 120px', minWidth: 0 }}>
      <MenuItem value="">Todos</MenuItem>
      {lista.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
    </TextField>
  )

  return (
    <>
      <Box sx={{ p: 1.25, pb: 1, borderBottom: 1, borderColor: 'divider', display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Typography sx={{ fontWeight: 600, fontSize: 16, flexGrow: 1 }}>Contactos</Typography>
          <Chip size="small" label="Destacados" clickable onClick={() => poner({ destacados: !f.destacados })} aria-pressed={f.destacados}
            color={f.destacados ? 'primary' : 'default'} variant={f.destacados ? 'filled' : 'outlined'} />
          <Chip size="small" label="Sin documento" clickable onClick={() => poner({ sinDocumento: !f.sinDocumento })} aria-pressed={f.sinDocumento}
            color={f.sinDocumento ? 'primary' : 'default'} variant={f.sinDocumento ? 'filled' : 'outlined'} />
        </Box>
        <TextField size="small" placeholder="Buscar persona, organización, sigla…" value={busqueda} onChange={(e) => setBusqueda(e.target.value)}
          InputProps={{ startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> }} />
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
          {elegir('Provincia', f.provincia, opciones.provincias, (v) => poner({ provincia: v }))}
          {elegir('Tipo', f.tipo, opciones.tipos, (v) => poner({ tipo: v }))}
          {opciones.etiquetas.length > 0 && elegir('Etiqueta', f.etiqueta, opciones.etiquetas, (v) => poner({ etiqueta: v }))}
        </Box>
      </Box>
      {filaArmada && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1.25, py: 0.75, bgcolor: 'action.selected', borderBottom: 1, borderColor: 'divider' }}>
          <Typography variant="body2" sx={{ flexGrow: 1, minWidth: 0 }}>
            {`Toque a quién corresponde ${filaArmada.destinatario ? `«${filaArmada.destinatario}»` : `lo enviado a ${filaArmada.siglas || filaArmada.organizacion || 'la organización'}`} (${filaArmada.tipo_nombre} ${numeroCorto(filaArmada)}).`}
          </Typography>
          <Button size="small" onClick={() => setVerTodos((v) => !v)} sx={{ textTransform: 'none', flexShrink: 0 }}>{verTodos ? 'Solo sugeridos' : 'Ver todos'}</Button>
          <Button size="small" onClick={() => { ctx.setArmado(null); setVerTodos(false) }} sx={{ textTransform: 'none', flexShrink: 0 }}>Cancelar</Button>
        </Box>
      )}
      {!filaArmada && docFoco && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1.25, py: 0.75, bgcolor: 'action.hover', borderBottom: 1, borderColor: 'divider' }}>
          <Typography variant="body2" sx={{ flexGrow: 1, minWidth: 0 }}>{`Contactos de ${docFoco.tipo_nombre} ${numeroCorto(docFoco)}`}</Typography>
          <Button size="small" onClick={() => { ctx.setFoco(null); setVerTodos(false) }} sx={{ textTransform: 'none' }}>Ver todos</Button>
        </Box>
      )}
      {marcados.length > 0 && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, flexWrap: 'wrap', px: 1.25, py: 0.75, borderBottom: 1, borderColor: 'divider' }}>
          <Typography variant="body2" sx={{ fontWeight: 600, mr: 0.5 }}>{marcados.length} marcados</Typography>
          <Button size="small" onClick={() => acciones.editarContactos(marcados)} sx={{ textTransform: 'none' }}>Editar</Button>
          <Button size="small" onClick={() => acciones.cambiarContactos(marcados, { destacar: true }, `${marcados.length} destacados.`)} sx={{ textTransform: 'none' }}>Destacar</Button>
          <Button size="small" onClick={() => ctx.setArmado({ tipo: 'contactos', ids: marcados })} sx={{ textTransform: 'none' }}>Relacionar con un documento</Button>
          <Box sx={{ flexGrow: 1 }} />
          <IconButton size="small" aria-label="Quitar la marca" onClick={() => setSel(new Set())}><CloseIcon fontSize="small" /></IconButton>
        </Box>
      )}
      <Desplazable sx={{ flex: 1, minHeight: { xs: 'auto', md: 0 } }} sxContenido={{ p: 1.25, display: 'flex', flexDirection: 'column', gap: 1, '& > *': { flexShrink: 0 } }}>
        {grupos.length === 0 ? (
          <Typography variant="body2" color="text.secondary" sx={{ textAlign: 'center', py: 4 }}>
            {restriccion ? 'Nadie de esa organización en Contactos. Toque «Ver todos».' : 'Nadie con estos filtros.'}
          </Typography>
        ) : grupos.slice(0, cuantos).map(grupo)}
        {grupos.length > cuantos && (
          <Button onClick={() => setCuantos((n) => n + 25)} sx={{ alignSelf: 'center', textTransform: 'none' }}>Mostrar más ({grupos.length - cuantos})</Button>
        )}
      </Desplazable>

      <Menu anchorEl={menu?.el ?? null} open={menu !== null} onClose={() => setMenu(null)}>
        <MenuItem onClick={() => { const c = menu!.c; setMenu(null); acciones.editarContactos([c.id]) }}>Editar (organización, lugar, etiquetas)</MenuItem>
        <MenuItem onClick={() => { const c = menu!.c; setMenu(null); ctx.setArmado({ tipo: 'contactos', ids: [c.id] }) }}>Relacionar con un documento</MenuItem>
        <MenuItem onClick={() => { const c = menu!.c; setMenu(null); ctx.setFoco({ tipo: 'contacto', id: c.id }); if (angosto) alVerDocumentos?.() }}>Ver sus documentos</MenuItem>
      </Menu>
    </>
  )
}
