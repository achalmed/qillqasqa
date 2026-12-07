/**
 * El lado de los DOCUMENTOS del espacio de seguimiento (2026-10-30): cada documento con sus destinatarios, y en cada
 * destinatario su contacto (o el lugar donde soltarlo). Se marcan varios para cambiarles el estado o las etiquetas.
 * Ver EspacioSeguimiento.tsx.
 */
import { useMemo, useState, type DragEvent } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import IconButton from '@mui/material/IconButton'
import InputAdornment from '@mui/material/InputAdornment'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import SearchIcon from '@mui/icons-material/Search'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import CloseIcon from '@mui/icons-material/Close'
import LocalOfferOutlinedIcon from '@mui/icons-material/LocalOfferOutlined'
import PersonAddAltOutlinedIcon from '@mui/icons-material/PersonAddAltOutlined'
import { Desplazable, PALETA } from '@qillqa/tiqsi'
import {
  AYUDA_ENVIO, ORDEN_ENVIO, TEXTO_ENVIO, claveOrganizacion, envioDe, faltaContacto, numeroCorto, plano,
  type DocEspacio, type Envio, type FilaMatriz,
} from '../../espacio'
import { pasaEtiquetas, type ElegidaFiltro } from '../../etiquetas'
import { FiltroEtiquetas, MarcasEtiquetas } from '../Etiquetas'
import type { Ctx } from './EspacioSeguimiento'

export const tonoEnvio = (e: Envio): string => ({
  redaccion: PALETA.borrador, por_enviar: PALETA.observado, enviado: PALETA.enRevision, recibido: PALETA.enviado, respondido: PALETA.aprobado,
}[e] ?? PALETA.borrador)

const CLAVE = 'qillqa_espacio_docs'
interface Filtros { alcance: 'mios' | 'todos'; envios: Envio[]; etiquetas: ElegidaFiltro[]; sinContacto: boolean }
const POR_OMISION: Filtros = { alcance: 'mios', envios: [], etiquetas: [], sinContacto: false }
const leer = (): Filtros => {
  try { return { ...POR_OMISION, ...(JSON.parse(localStorage.getItem(CLAVE) || '{}') as Partial<Filtros>) } } catch { return POR_OMISION }
}
const punto = (e: { clientX: number; clientY: number }) => ({ x: e.clientX, y: e.clientY })

export default function PanelDocumentos({ ctx, alVerContactos }: { ctx: Ctx; alVerContactos?: () => void }) {
  const { documentos, contactoPorId, docPorId, arrastre, armado, foco, acciones, angosto } = ctx
  const [f, setF] = useState<Filtros>(leer)
  const [busqueda, setBusqueda] = useState('')
  const [sel, setSel] = useState<Set<number>>(new Set())
  const [cuantos, setCuantos] = useState(30)
  const [sobre, setSobre] = useState<string | null>(null)
  const poner = (c: Partial<Filtros>) => setF((x) => {
    const n = { ...x, ...c }
    try { localStorage.setItem(CLAVE, JSON.stringify(n)) } catch { /* sin almacenamiento */ }
    return n
  })

  const contactoFoco = foco?.tipo === 'contacto' ? contactoPorId.get(foco.id) ?? null : null
  const textoDoc = (d: DocEspacio) => plano([d.numero_completo, d.tipo_nombre, d.asunto, ...d.destinos.flatMap((x) => [x.destinatario, x.organizacion,
    x.siglas, x.distrito, x.tipo_organizacion, ...x.personas.map((i) => contactoPorId.get(i)?.nombre ?? '')])].join(' '))
  const palabras = plano(busqueda).split(' ').filter(Boolean)

  // Lo que se ve, antes del filtro de envío (para contar cada paso).
  const base = useMemo(() => documentos.filter((d) => {
    if (contactoFoco) {
      const org = claveOrganizacion(contactoFoco.organizacion, contactoFoco.siglas)
      return d.destinos.some((x) => x.personas.includes(contactoFoco.id) || (!x.personas.length && org && claveOrganizacion(x.organizacion, x.siglas) === org))
    }
    if (f.alcance === 'mios' && !d.mio) return false
    if (f.sinContacto && !faltaContacto(d)) return false
    if (!pasaEtiquetas(d.etiquetas, f.etiquetas)) return false
    const t = textoDoc(d)
    return palabras.every((p) => t.includes(p))
  }), [documentos, contactoFoco, f, busqueda]) // eslint-disable-line react-hooks/exhaustive-deps
  const cuenta = useMemo(() => {
    const c: Record<Envio, number> = { redaccion: 0, por_enviar: 0, enviado: 0, recibido: 0, respondido: 0 }
    base.forEach((d) => { c[envioDe(d).envio] += 1 })
    return c
  }, [base])
  const visibles = base.filter((d) => contactoFoco || !f.envios.length || f.envios.includes(envioDe(d).envio))
  const marcados = documentos.filter((d) => sel.has(d.id))

  const alternar = (id: number) => setSel((s) => {
    const n = new Set(s)
    if (n.has(id)) n.delete(id)
    else n.add(id)
    return n
  })

  // --- Soltar --------------------------------------------------------------------------------------------------------
  const aceptaEnDoc = (d: DocEspacio) => arrastre && (arrastre.tipo === 'contactos' || arrastre.id !== d.id)
  const soltarEnDoc = (e: DragEvent, d: DocEspacio) => {
    e.preventDefault()
    setSobre(null)
    if (!arrastre) return
    if (arrastre.tipo === 'contactos') acciones.soltarContactos(d, arrastre.ids, punto(e))
    else acciones.soltarDocumentoEnDoc(arrastre.id, d, punto(e))
    ctx.setArrastre(null)
  }
  const soltarEnDestino = (e: DragEvent, x: FilaMatriz) => {
    e.preventDefault()
    e.stopPropagation()
    setSobre(null)
    if (arrastre?.tipo === 'contactos') acciones.vincular(x, arrastre.ids)
    else if (arrastre?.tipo === 'documento') acciones.soltarDocumentoEnDoc(arrastre.id, docPorId.get(x.documento_id)!, punto(e))
    ctx.setArrastre(null)
  }
  // Tocar con algo «armado» (relacionar tocando).
  const tocarDoc = (e: React.MouseEvent, d: DocEspacio) => {
    if (armado?.tipo === 'contactos') acciones.soltarContactos(d, armado.ids, punto(e))
    else if (armado?.tipo === 'documento' && armado.id !== d.id) acciones.soltarDocumentoEnDoc(armado.id, d, punto(e))
    else ctx.setFoco(foco?.tipo === 'documento' && foco.id === d.id ? null : { tipo: 'documento', id: d.id })
  }

  const relaciones = (d: DocEspacio) => ctx.datos.relaciones.filter((r) => r.origen_id === d.id || r.destino_id === d.id)

  const filaDestino = (x: FilaMatriz) => {
    const clave = `d:${x.id}`
    const activo = armado?.tipo === 'destino' && armado.fila.id === x.id
    const asignable = armado?.tipo === 'contactos'
    return (
      <Box key={x.id}
        onDragOver={(e) => { if (arrastre) { e.preventDefault(); e.stopPropagation(); if (sobre !== clave) setSobre(clave) } }}
        onDragLeave={() => setSobre((s) => (s === clave ? null : s))}
        onDrop={(e) => soltarEnDestino(e, x)}
        onClick={(e) => { if (asignable) { e.stopPropagation(); acciones.vincular(x, armado.ids) } }}
        sx={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 0.75, py: 0.5, px: 0.75, mx: -0.75, borderRadius: 1,
          cursor: asignable ? 'copy' : undefined,
          outline: sobre === clave || activo ? `2px solid ${PALETA.acento}` : arrastre?.tipo === 'contactos' || asignable ? `1px dashed ${PALETA.borde}` : 'none',
          bgcolor: sobre === clave || activo ? 'action.selected' : undefined }}>
        <Tooltip title={`${TEXTO_ENVIO[x.envio]}: ${AYUDA_ENVIO[x.envio]}`}>
          <Box component="span" sx={{ width: 8, height: 8, borderRadius: '50%', bgcolor: tonoEnvio(x.envio), flexShrink: 0 }} />
        </Tooltip>
        <Typography variant="body2" sx={{ minWidth: 0, flexShrink: 1 }} noWrap title={[x.destinatario, x.cargo, x.organizacion].filter(Boolean).join(' · ')}>
          {x.destinatario || <Box component="span" sx={{ color: 'text.secondary' }}>A la organización</Box>}
          {(x.siglas || x.organizacion) && <Box component="span" sx={{ color: 'text.secondary' }}>{` · ${x.siglas || x.organizacion}`}</Box>}
        </Typography>
        {x.personas.map((id) => {
          const c = contactoPorId.get(id)
          return (
            <Chip key={id} size="small" label={c?.nombre ?? `#${id}`} variant="outlined"
              onClick={(e) => { e.stopPropagation(); ctx.setFoco({ tipo: 'contacto', id }); alVerContactos?.() }}
              onDelete={(e) => { e.stopPropagation(); acciones.quitarContacto(x, id) }}
              sx={{ height: 22, fontSize: 12, maxWidth: 200, borderColor: x.vinculado_a_mano ? PALETA.acento : undefined }} />
          )
        })}
        {!asignable && (
          <Tooltip title={x.personas.length ? 'Agregar o cambiar el contacto' : 'Relacionar con su contacto'}>
            <ButtonBase onClick={(e) => { e.stopPropagation(); ctx.setArmado(activo ? null : { tipo: 'destino', fila: x }) }}
              sx={{ fontSize: 12, color: 'primary.main', borderRadius: 1, px: 0.5, gap: 0.25, fontWeight: 600 }}>
              {!x.personas.length && <PersonAddAltOutlinedIcon sx={{ fontSize: 15 }} />}
              {activo ? 'Cancelar' : x.personas.length ? '+' : x.candidatos.length ? `Relacionar (${x.candidatos.length} con ese nombre)` : 'Relacionar'}
            </ButtonBase>
          </Tooltip>
        )}
        {!asignable && !angosto && (
          <ButtonBase onClick={(e) => { e.stopPropagation(); acciones.elegirContactos(x) }} sx={{ fontSize: 12, color: 'text.secondary', borderRadius: 1, px: 0.5 }}>
            Buscar…
          </ButtonBase>
        )}
      </Box>
    )
  }

  const tarjeta = (d: DocEspacio) => {
    const { envio, texto } = envioDe(d)
    const tono = tonoEnvio(envio)
    const clave = `doc:${d.id}`
    const enFoco = foco?.tipo === 'documento' && foco.id === d.id
    const rels = relaciones(d)
    return (
      <Box key={d.id}
        draggable={!angosto}
        onDragStart={(e) => { e.dataTransfer.setData('text/plain', `documento ${d.id}`); e.dataTransfer.effectAllowed = 'link'; ctx.setArrastre({ tipo: 'documento', id: d.id }) }}
        onDragEnd={() => { ctx.setArrastre(null); setSobre(null) }}
        onDragOver={(e) => { if (aceptaEnDoc(d)) { e.preventDefault(); if (sobre !== clave) setSobre(clave) } }}
        onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setSobre((s) => (s === clave ? null : s)) }}
        onDrop={(e) => soltarEnDoc(e, d)}
        onClick={(e) => tocarDoc(e, d)}
        sx={{ border: 1, borderColor: enFoco || sobre === clave ? PALETA.acento : 'divider', borderRadius: 1.5, p: 1.25, bgcolor: sel.has(d.id) ? 'action.selected' : 'background.paper',
          cursor: armado && armado.tipo !== 'destino' ? 'copy' : angosto ? 'pointer' : 'grab', boxShadow: sobre === clave ? `0 0 0 2px ${PALETA.acento}` : 'none',
          opacity: arrastre?.tipo === 'documento' && arrastre.id === d.id ? 0.5 : 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75 }}>
          <Checkbox size="small" checked={sel.has(d.id)} onClick={(e) => e.stopPropagation()} onChange={() => alternar(d.id)} sx={{ p: 0.25, ml: -0.5 }}
            inputProps={{ 'aria-label': `Marcar ${numeroCorto(d)}` }} />
          <Tooltip title={d.numero_completo}>
            <Typography variant="body2" sx={{ fontWeight: 600, whiteSpace: 'nowrap' }}>{d.tipo_nombre} {numeroCorto(d)}</Typography>
          </Tooltip>
          {d.fecha && <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>{d.fecha.split('-').reverse().join('/')}</Typography>}
          <Box sx={{ flexGrow: 1 }} />
          <ButtonBase onClick={(e) => { e.stopPropagation(); acciones.menuEstado(e.currentTarget, [d]) }}
            sx={{ height: 22, px: 1, borderRadius: 11, fontSize: 12, fontWeight: 600, bgcolor: `${tono}1A`, color: tono, whiteSpace: 'nowrap' }}>
            {texto}
          </ButtonBase>
          <Tooltip title="Etiquetas">
            <IconButton size="small" aria-label="Etiquetas" onClick={(e) => { e.stopPropagation(); acciones.menuEtiquetas(e.currentTarget, [d]) }}>
              <LocalOfferOutlinedIcon sx={{ fontSize: 17 }} />
            </IconButton>
          </Tooltip>
          <Tooltip title="Abrir el documento">
            <IconButton size="small" aria-label="Abrir el documento" onClick={(e) => { e.stopPropagation(); acciones.abrir(d.id) }}>
              <OpenInNewIcon sx={{ fontSize: 17 }} />
            </IconButton>
          </Tooltip>
        </Box>
        <Typography variant="body2" color="text.secondary" noWrap title={d.asunto} sx={{ mb: 0.25 }}>{d.asunto || 'Sin asunto'}</Typography>
        <MarcasEtiquetas ids={d.etiquetas} sx={{ mb: 0.5 }} />
        <Box sx={{ mt: 0.25 }}>{d.destinos.map(filaDestino)}</Box>
        {(rels.length > 0 || angosto) && (
          <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 0.5, mt: 0.75 }}>
            {rels.map((r) => {
              const otro = docPorId.get(r.origen_id === d.id ? r.destino_id : r.origen_id)
              const etiqueta = r.tipo === 'relacionado' ? 'Relacionado con' : r.origen_id === d.id ? 'Responde a' : 'Respondido por'
              return (
                <Chip key={r.id} size="small" variant="outlined" label={`${etiqueta} ${otro ? numeroCorto(otro) : ''}`}
                  onClick={(e) => { e.stopPropagation(); if (otro) ctx.setFoco({ tipo: 'documento', id: otro.id }) }}
                  onDelete={(e) => { e.stopPropagation(); acciones.quitarRelacion(r) }} sx={{ height: 22, fontSize: 12 }} />
              )
            })}
            {angosto && (
              <ButtonBase onClick={(e) => { e.stopPropagation(); ctx.setArmado(armado?.tipo === 'documento' && armado.id === d.id ? null : { tipo: 'documento', id: d.id }) }}
                sx={{ fontSize: 12, color: 'primary.main', borderRadius: 1, px: 0.5, fontWeight: 600 }}>
                {armado?.tipo === 'documento' && armado.id === d.id ? 'Cancelar' : 'Relacionar con otro documento'}
              </ButtonBase>
            )}
          </Box>
        )}
      </Box>
    )
  }

  // --- Avisos de lo que está pasando ---------------------------------------------------------------------------------
  const franja = (texto: string, alCerrar: () => void, boton = 'Ver todos') => (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1.25, py: 0.75, bgcolor: 'action.hover', borderBottom: 1, borderColor: 'divider' }}>
      <Typography variant="body2" sx={{ flexGrow: 1, minWidth: 0 }}>{texto}</Typography>
      <Button size="small" onClick={alCerrar} sx={{ textTransform: 'none', flexShrink: 0 }}>{boton}</Button>
    </Box>
  )
  const nombresArmados = armado?.tipo === 'contactos' ? armado.ids.map((i) => contactoPorId.get(i)?.nombre).filter(Boolean).join(', ') : ''

  return (
    <>
      <Box sx={{ p: 1.25, pb: 1, borderBottom: 1, borderColor: 'divider', display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Typography sx={{ fontWeight: 600, fontSize: 16, flexGrow: 1 }}>Documentos <Box component="span" sx={{ color: 'text.secondary', fontWeight: 400 }}>{visibles.length}</Box></Typography>
          <ToggleButtonGroup size="small" exclusive value={f.alcance} onChange={(_, v) => v && poner({ alcance: v })} aria-label="Qué documentos">
            <ToggleButton value="mios" sx={{ textTransform: 'none', py: 0.25, px: 1.25 }}>Míos</ToggleButton>
            <ToggleButton value="todos" sx={{ textTransform: 'none', py: 0.25, px: 1.25 }}>Todos</ToggleButton>
          </ToggleButtonGroup>
        </Box>
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
          <TextField size="small" placeholder="Buscar n.º, asunto, persona, sigla…" value={busqueda} onChange={(e) => setBusqueda(e.target.value)}
            sx={{ flex: '1 1 180px' }} InputProps={{ startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> }} />
          <FiltroEtiquetas elegidas={f.etiquetas} alCambiar={(e) => poner({ etiquetas: e })} tamano="chico" />
          <Chip size="small" label="Sin contacto" clickable onClick={() => poner({ sinContacto: !f.sinContacto })} aria-pressed={f.sinContacto}
            color={f.sinContacto ? 'primary' : 'default'} variant={f.sinContacto ? 'filled' : 'outlined'} />
        </Box>
        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }} role="group" aria-label="Filtrar por envío">
          {ORDEN_ENVIO.map((e) => {
            const activo = f.envios.includes(e)
            const tono = tonoEnvio(e)
            return (
              <Chip key={e} size="small" clickable aria-pressed={activo} label={`${TEXTO_ENVIO[e]} ${cuenta[e]}`}
                onClick={() => poner({ envios: activo ? f.envios.filter((x) => x !== e) : [...f.envios, e] })}
                sx={{ height: 22, fontSize: 12, fontWeight: 600, color: tono, bgcolor: activo ? `${tono}33` : `${tono}12`, border: 1, borderColor: activo ? tono : 'transparent' }} />
            )
          })}
        </Box>
      </Box>
      {contactoFoco && franja(`Documentos de ${contactoFoco.nombre}${contactoFoco.siglas || contactoFoco.organizacion ? ` y de ${contactoFoco.siglas || contactoFoco.organizacion}` : ''}`, () => ctx.setFoco(null))}
      {armado?.tipo === 'contactos' && franja(`Toque el destinatario o el documento para ${nombresArmados}.`, () => ctx.setArmado(null), 'Cancelar')}
      {armado?.tipo === 'documento' && franja(`Toque el documento que se relaciona con ${docPorId.get(armado.id) ? numeroCorto(docPorId.get(armado.id)!) : ''}.`, () => ctx.setArmado(null), 'Cancelar')}
      {marcados.length > 0 && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', px: 1.25, py: 0.75, borderBottom: 1, borderColor: 'divider' }}>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>{marcados.length} marcados</Typography>
          <Button size="small" onClick={(e) => acciones.menuEstado(e.currentTarget, marcados)} sx={{ textTransform: 'none' }}>Estado</Button>
          <Button size="small" onClick={(e) => acciones.menuEtiquetas(e.currentTarget, marcados)} sx={{ textTransform: 'none' }}>Etiquetas</Button>
          <Box sx={{ flexGrow: 1 }} />
          <Button size="small" color="inherit" onClick={() => setSel(new Set(visibles.map((d) => d.id)))} sx={{ textTransform: 'none' }}>Todos</Button>
          <IconButton size="small" aria-label="Quitar la marca" onClick={() => setSel(new Set())}><CloseIcon fontSize="small" /></IconButton>
        </Box>
      )}
      <Desplazable sx={{ flex: 1, minHeight: { xs: 'auto', md: 0 } }} sxContenido={{ p: 1.25, display: 'flex', flexDirection: 'column', gap: 1, '& > *': { flexShrink: 0 } }}>
        {visibles.length === 0 ? (
          <Typography variant="body2" color="text.secondary" sx={{ textAlign: 'center', py: 4 }}>
            {f.alcance === 'mios' && !contactoFoco ? 'Nada suyo con estos filtros. Pruebe con «Todos».' : 'Nada con estos filtros.'}
          </Typography>
        ) : visibles.slice(0, cuantos).map(tarjeta)}
        {visibles.length > cuantos && (
          <Button onClick={() => setCuantos((n) => n + 30)} sx={{ alignSelf: 'center', textTransform: 'none' }}>Mostrar más ({visibles.length - cuantos})</Button>
        )}
      </Desplazable>
    </>
  )
}
