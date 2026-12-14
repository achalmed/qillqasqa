/**
 * PROYECTOS — lista de los proyectos de la entidad (piloto 2026-10-01: el
 * primero es el proyecto de ley). Cada fila dice en qué estado está y cuánto
 * falta: fases hechas, partes aprobadas y tareas abiertas.
 *
 * Opciones del módulo por la dirección (navegacion.ts): `?ver=mias` muestra lo
 * que la persona tiene a su cargo en todos los proyectos y `?nuevo=1` abre el
 * alta. Buscador y filtro por estado cuando la lista crece.
 *
 * Presentación (Edison 2026-10-05: «la lista se ve abrumadora; más amigable,
 * moderna, minimalista, sin perder la seriedad»): un resumen por etapa arriba
 * y dos vistas a elegir —tarjetas con el avance en un anillo, o el tablero
 * «Por etapa» del procedimiento—; la elección se recuerda en este equipo.
 *
 * 2026-12-13 (Edison, con paneles de ejemplo a la vista; en neutros): la lista tiene su título con una línea de contexto
 * y cifras por tramo que filtran; el tablero muestra el camino entero (las etapas vacías, plegadas) y una tarjeta se
 * arrastra a otra etapa, con «Deshacer» (`componentes/TableroProyectos.tsx`, `etapasProyecto.ts`). El color ya no
 * distingue etapas: avance y anillos van en tinta, y solo lo aprobado lleva verde.
 *
 * 2026-12-13, el mosaico (Edison: «cada módulo de acuerdo a su realidad»): esto es un tablero de trámite. Arriba, la
 * franja con el título, su contexto (cuántos, cuántas tareas abiertas, cuánto tengo a mi cargo) y, a la derecha, los
 * tramos del camino como cifras que filtran y «Nuevo proyecto de ley». La única pieza en tinta es el proyecto que se
 * movió último entre los que se ven: en el tablero, su tarjeta dentro de su columna; en la lista, la ficha que la
 * encabeza. Los demás van en filas densas dentro de una ficha, cada una con su anillo, su etapa y la línea del camino.
 */
import { useEffect, useState, useCallback } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import Typography from '@mui/material/Typography'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Container from '@mui/material/Container'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import TextField from '@mui/material/TextField'
import LinearProgress from '@mui/material/LinearProgress'
import Avatar from '@mui/material/Avatar'
import Tooltip from '@mui/material/Tooltip'
import ButtonBase from '@mui/material/ButtonBase'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import AddIcon from '@mui/icons-material/Add'
import ChecklistOutlinedIcon from '@mui/icons-material/ChecklistOutlined'
import EditNoteOutlinedIcon from '@mui/icons-material/EditNoteOutlined'
import { ETIQUETA_ESTADO_PROYECTO } from '../componentes/qillqasqa/publico'
import { api, PALETA, Marco, BarraModulo, ElegirEntrada, avisoBreve, entrada, rol,
  Anillo, BotonRedondo, CifraEnLinea, FICHA, FranjaTitulo, TINTA, VacioFicha, filaVelo } from '@qillqa/tiqsi'
import { Buscador, Segmentado } from '@qillqa/tiqsi/estilo'
import TableroProyectos, { PuntoEtapa, type FilaTablero } from '../componentes/TableroProyectos'
import { CAMINO, TRAMOS, tramoDe, type Tramo } from '../etapasProyecto'
import { haceCuanto, iniciales } from '../componentes/qillqasqa/apoyo'
import { registrarPegado, textoDeMensaje } from '../componentes/qillqasqa/pegar'
import type { PegadoAplicado } from '../componentes/qillqasqa/pegar'
import { PegarResultado } from '../componentes/qillqasqa/piezas'

const VISTA_GUARDADA = 'qillqa_proyectos_vista'

interface Fila {
  id: number
  codigo: string
  tipo_nombre: string
  titulo: string
  estado: string
  numero_oficial: string
  responsable: string
  actualizado_en: string
  avance: { fases_hechas: number; fases_total: number; partes_aprobadas: number; partes_total: number; tareas_abiertas: number
    // 2026-11-18: el avance del texto (escrita = la mitad, aprobada = entera) sobre las partes en uso.
    partes_en_uso?: number; partes_escritas?: number; partes_listas?: number; texto?: number }
}

interface MiTarea {
  id?: number
  proyecto_id: number
  proyecto: string
  titulo: string
  estado_texto: string
  limite?: string
  clave?: string
}

interface Mias { tareas: MiTarea[]; partes: MiTarea[] }

const hoyIso = () => new Date().toLocaleDateString('sv')

/** Lo que la persona tiene a su cargo: tareas y partes, cada una con su acceso directo. Filas densas en su ficha. */
function MisTareas({ mias }: { mias: Mias | null }) {
  const navegar = useNavigate()
  if (!mias) return <LinearProgress sx={{ borderRadius: 2 }} />
  const hoy = hoyIso()
  const grupos: [string, MiTarea[], boolean][] = [
    ['Tareas', mias.tareas, false],
    ['Partes del texto a su cargo', mias.partes, true],
  ]
  if (!mias.tareas.length && !mias.partes.length)
    return <Box sx={FICHA}><VacioFicha icono={<ChecklistOutlinedIcon />} titulo="No tiene nada pendiente" texto="Aquí verá las tareas y partes que le encarguen." /></Box>
  return (
    <>
      {grupos.filter(([, l]) => l.length).map(([nombre, l, esParte], g) => (
        <Box key={nombre} component="section" aria-label={nombre} sx={{ ...FICHA, overflow: 'hidden', mb: 2, ...entrada(g + 1) }}>
          <Typography component="h2" sx={{ m: 0, px: { xs: 2, md: 2.5 }, pt: 1.75, pb: 1, fontSize: 14, fontWeight: 600 }}>
            {nombre} <Box component="span" sx={{ color: 'text.secondary', fontWeight: 400, fontVariantNumeric: 'tabular-nums' }}>{l.length}</Box>
          </Typography>
          {l.map((t) => (
            <ButtonBase
              key={`${t.id ?? t.clave}-${t.proyecto_id}`}
              data-mia
              onClick={() => navegar(`/proyectos/${t.proyecto_id}?ir=${encodeURIComponent(esParte ? `parte:${t.clave}` : `tarea:${t.id}`)}`)}
              sx={{ display: 'flex', width: '100%', justifyContent: 'flex-start', textAlign: 'left', gap: 1.5, px: { xs: 2, md: 2.5 }, py: 1.25, minHeight: 48, borderTop: '1px solid', borderColor: 'divider', ...filaVelo }}
            >
              <Box sx={{ color: 'text.secondary', display: 'flex' }}>{esParte ? <EditNoteOutlinedIcon /> : <ChecklistOutlinedIcon />}</Box>
              <Box sx={{ minWidth: 0, flex: 1 }}>
                <Typography sx={{ fontSize: 14 }}>{t.titulo}</Typography>
                <Typography variant="caption" color="text.secondary">{t.proyecto} · {t.estado_texto}</Typography>
              </Box>
              {t.limite && (
                <Typography component="span" sx={{ fontSize: 12, whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums', fontWeight: t.limite < hoy ? 600 : 400, color: t.limite < hoy ? 'error.main' : 'text.secondary' }}>
                  {t.limite < hoy ? 'Venció el' : 'Hasta'} {t.limite.slice(8, 10)}/{t.limite.slice(5, 7)}
                </Typography>
              )}
            </ButtonBase>
          ))}
        </Box>
      ))}
    </>
  )
}

/** Punto + nombre de la etapa: sobrio, sin cápsula de color lleno. */
function Etapa({ estado }: { estado: string }) {
  return (
    <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75, fontSize: 12, fontWeight: 600, color: 'text.secondary', whiteSpace: 'nowrap' }}>
      <PuntoEtapa estado={estado} tam={7} />
      {ETIQUETA_ESTADO_PROYECTO[estado] ?? estado}
    </Box>
  )
}

/** El camino del proyecto en diez tramos finos: lo recorrido, la etapa de ahora (entera) y lo que falta (tenue). Hereda
 *  el color del texto, así vale sobre papel y sobre tinta. Un proyecto archivado o retirado no dice aquí hasta dónde
 *  llegó (la lista no lo trae): todos sus tramos quedan tenues y lo dice su etapa. */
function Camino({ estado, sx }: { estado: string; sx?: object }) {
  const i = (CAMINO as readonly string[]).indexOf(estado)
  const nombre = ETIQUETA_ESTADO_PROYECTO[estado] ?? estado
  const dice = i < 0 ? `${nombre}: fuera del camino` : `Etapa ${i + 1} de ${CAMINO.length}: ${nombre}`
  return (
    <Box role="img" aria-label={dice} title={dice} sx={{ display: 'flex', gap: '3px', alignItems: 'center', minWidth: 0, ...sx }}>
      {CAMINO.map((c, k) => (
        <Box key={c} component="span" sx={{ flex: 1, minWidth: 4, height: 4, borderRadius: 2, bgcolor: 'currentColor', opacity: i < 0 ? 0.14 : k < i ? 0.5 : k === i ? 1 : 0.14 }} />
      ))}
    </Box>
  )
}

/** Fases del procedimiento como una fila de segmentos (las hechas, enteras). */
function Fases({ hechas, total }: { hechas: number; total: number }) {
  if (!total) return null
  return (
    <Tooltip title={`Fases del procedimiento: ${hechas} de ${total} hechas`}>
      <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75, minWidth: 0 }}>
        <Box sx={{ display: 'flex', gap: '3px', width: Math.min(96, total * 12) }}>
          {Array.from({ length: total }, (_, i) => (
            <Box key={i} sx={{ flex: 1, height: 4, borderRadius: 2, bgcolor: 'currentColor', opacity: i < hechas ? 0.75 : 0.16 }} />
          ))}
        </Box>
        <Box component="span" sx={{ fontSize: 12, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>{hechas}/{total} fases</Box>
      </Box>
    </Tooltip>
  )
}

function Responsable({ nombre, sobreTinta }: { nombre: string; sobreTinta?: boolean }) {
  if (!nombre) return null
  return (
    <Tooltip title={`Responsable: ${nombre}`}>
      <Avatar sx={{ width: 24, height: 24, fontSize: 11, fontWeight: 700, border: '1px solid',
        ...(sobreTinta ? { bgcolor: 'background.paper', color: 'text.primary', borderColor: 'transparent' } : { bgcolor: PALETA.superficieMedia, color: PALETA.textoSecundario, borderColor: 'divider' }) }}>
        {iniciales(nombre)}
      </Avatar>
    </Tooltip>
  )
}

/** Lo que una fila o la ficha en tinta dicen del avance de un proyecto. */
function avanceDe(f: Fila) {
  const a = f.avance
  // El avance del TEXTO (2026-11-18, Edison: un proyecto con todas sus partes escritas decía «0 %»): escrita cuenta la
  // mitad y aprobada, entera, sobre las partes en uso (servicios/proyectos.py::avance). Sin el dato, como antes.
  const pct = a.texto ?? (a.partes_total ? Math.round((100 * a.partes_aprobadas) / a.partes_total) : 0)
  const ayuda = a.partes_en_uso !== undefined
    ? `Texto: ${a.partes_escritas} de ${a.partes_en_uso} partes escritas y ${a.partes_listas} aprobadas (escrita cuenta la mitad; aprobada, entera)`
    : `Partes aprobadas ${a.partes_aprobadas} de ${a.partes_total}`
  const partes = a.partes_en_uso !== undefined
    ? `${a.partes_escritas}/${a.partes_en_uso} escritas · ${a.partes_listas} ${a.partes_listas === 1 ? 'aprobada' : 'aprobadas'}`
    : `${a.partes_aprobadas}/${a.partes_total} partes`
  return { pct, ayuda, partes }
}

const abrirCon = (alAbrir: () => void) => ({
  role: 'button' as const, tabIndex: 0, onClick: alAbrir,
  onKeyDown: (e: React.KeyboardEvent) => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); alAbrir() } },
})

/** LA PIEZA EN TINTA de la lista: el proyecto que se movió último entre los que se ven. Código, etapa y título con aire;
 *  el camino entero, el avance del texto en su anillo y el botón redondo de abrir. */
function ProyectoEnTinta({ f, alAbrir }: { f: Fila; alAbrir: () => void }) {
  const a = f.avance
  const { pct, ayuda, partes } = avanceDe(f)
  const i = (CAMINO as readonly string[]).indexOf(f.estado)
  const tenue = { opacity: 0.72 }
  return (
    <Box component="article" data-proyecto={f.id} aria-label={`${f.codigo}: ${f.titulo}`} {...abrirCon(alAbrir)}
      sx={{ ...TINTA, p: { xs: 2, md: 2.5, lg: 3 }, cursor: 'pointer', display: 'grid', gap: { xs: 1.5, md: 3 }, alignItems: 'center',
        gridTemplateColumns: { xs: 'minmax(0, 1fr) auto', sm: 'minmax(0, 1fr) auto auto' },
        '&:focus-visible': { outline: '2px solid', outlineColor: 'text.primary', outlineOffset: 2 }, ...entrada(1) }}>
      <Box sx={{ minWidth: 0, gridColumn: { xs: '1 / -1', sm: 'auto' } }}>
        <Typography component="p" sx={{ m: 0, fontSize: 12, fontWeight: 600, letterSpacing: '.06em', textTransform: 'uppercase', ...tenue }}>
          Último movimiento{f.actualizado_en ? ` · ${haceCuanto(f.actualizado_en)}` : ''}
        </Typography>
        <Typography component="p" sx={{ m: 0, mt: 0.75, fontSize: 13, fontVariantNumeric: 'tabular-nums', display: 'flex', flexWrap: 'wrap', columnGap: 1 }}>
          <Box component="span" sx={{ fontWeight: 600 }}>{f.codigo}</Box>
          {f.numero_oficial && <Box component="span" sx={tenue}>N.º {f.numero_oficial}</Box>}
          <Box component="span" sx={tenue}>{ETIQUETA_ESTADO_PROYECTO[f.estado] ?? f.estado}{i >= 0 ? ` · etapa ${i + 1} de ${CAMINO.length}` : ''}</Box>
        </Typography>
        <Typography component="h3" sx={{ m: 0, mt: 0.5, fontSize: { xs: 18, md: 22 }, fontWeight: 600, lineHeight: 1.3, letterSpacing: '-0.015em', overflowWrap: 'anywhere',
          display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
          {f.titulo}
        </Typography>
        <Camino estado={f.estado} sx={{ mt: 1.5, maxWidth: 420 }} />
        <Box sx={{ mt: 1.25, display: 'flex', alignItems: 'center', flexWrap: 'wrap', columnGap: 1.5, rowGap: 0.5, fontSize: 12 }}>
          <Box component="span" sx={tenue}>{partes}</Box>
          <Box sx={tenue}><Fases hechas={a.fases_hechas} total={a.fases_total} /></Box>
          {a.tareas_abiertas > 0 && <Box component="span" sx={tenue}>{a.tareas_abiertas} {a.tareas_abiertas === 1 ? 'tarea abierta' : 'tareas abiertas'}</Box>}
          <Responsable nombre={f.responsable} sobreTinta />
        </Box>
      </Box>
      <Tooltip title={ayuda}><Box><Anillo parte={pct / 100} tamano={84} grosor={7} /></Box></Tooltip>
      <Box onClick={(e) => e.stopPropagation()} sx={{ justifySelf: 'end', display: 'flex' }}>
        <BotonRedondo titulo={`Abrir ${f.codigo}`} ruta={`/proyectos/${f.id}`} alPulsar={alAbrir} relleno sobreTinta tamano={44}>
          <Box component="svg" viewBox="0 0 24 24" aria-hidden sx={{ width: 22, height: 22, fill: 'currentColor' }}><path d="M6 6v2h8.59L5 17.59 6.41 19 16 9.41V18h2V6z" /></Box>
        </BotonRedondo>
      </Box>
    </Box>
  )
}

/** Un proyecto en una fila densa: su anillo, código y título, su etapa con el camino, y al pie fases, tareas y quién. */
function FilaProyecto({ f, alAbrir, orden = 0, primera }: { f: Fila; alAbrir: () => void; orden?: number; primera: boolean }) {
  const a = f.avance
  const { pct, ayuda, partes } = avanceDe(f)
  const t = tramoDe(f.estado)
  return (
    <Box data-proyecto={f.id} data-ruta={`/proyectos/${f.id}`} aria-label={`${f.codigo}: ${f.titulo}`} {...abrirCon(alAbrir)}
      sx={{ display: 'grid', alignItems: 'center', columnGap: { xs: 1.5, md: 2 }, rowGap: 0.75, px: { xs: 1.75, md: 2.5 }, py: 1.5, cursor: 'pointer',
        borderTop: primera ? 'none' : '1px solid', borderColor: 'divider',
        gridTemplateColumns: { xs: '44px minmax(0, 1fr)', md: '44px minmax(0, 1fr) 160px 216px' },
        gridTemplateAreas: { xs: '"anillo principal" ". etapa" ". pie"', md: '"anillo principal etapa pie"' },
        '&:focus-visible': { outline: '2px solid', outlineColor: 'text.primary', outlineOffset: -2 }, ...filaVelo, ...entrada(orden) }}>
      <Tooltip title={ayuda}>
        <Box sx={{ gridArea: 'anillo', alignSelf: { xs: 'start', md: 'center' }, color: t === 'ley' ? PALETA.exito : t === 'cerrado' ? 'text.disabled' : 'text.primary' }}>
          <Anillo parte={pct / 100} tamano={44} grosor={4} />
        </Box>
      </Tooltip>
      <Box sx={{ gridArea: 'principal', minWidth: 0 }}>
        <Typography component="p" sx={{ m: 0, fontSize: 12, lineHeight: 1.4, color: 'text.secondary', fontVariantNumeric: 'tabular-nums', display: 'flex', flexWrap: 'wrap', columnGap: 1 }}>
          <Box component="span" sx={{ fontWeight: 600 }}>{f.codigo}</Box>
          {f.numero_oficial && <Box component="span" sx={{ color: 'text.primary', fontWeight: 600 }}>N.º {f.numero_oficial}</Box>}
          {f.actualizado_en && <span>Último movimiento {haceCuanto(f.actualizado_en)}</span>}
        </Typography>
        <Typography sx={{ mt: 0.25, fontSize: { xs: 14, md: 15 }, fontWeight: 600, lineHeight: 1.4, overflowWrap: 'anywhere', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
          {f.titulo}
        </Typography>
      </Box>
      <Box sx={{ gridArea: 'etapa', minWidth: 0, display: 'grid', gap: 0.75, color: 'text.primary' }}>
        <Etapa estado={f.estado} />
        <Camino estado={f.estado} sx={{ maxWidth: { xs: 220, md: 'none' }, color: t === 'ley' ? PALETA.exito : 'inherit' }} />
      </Box>
      <Box sx={{ gridArea: 'pie', minWidth: 0, display: 'flex', alignItems: 'center', flexWrap: { xs: 'wrap', md: 'nowrap' }, columnGap: 1.25, rowGap: 0.5, fontSize: 12, color: 'text.secondary' }}>
        <Box sx={{ flex: '1 1 auto', minWidth: 0, display: 'grid', gap: 0.5 }}>
          <span>{partes}</span>
          <Fases hechas={a.fases_hechas} total={a.fases_total} />
        </Box>
        {a.tareas_abiertas > 0 && (
          <Tooltip title={`${a.tareas_abiertas} tarea(s) abiertas`}>
            <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, fontWeight: 600 }}>
              <ChecklistOutlinedIcon sx={{ fontSize: 15 }} />
              {a.tareas_abiertas}
            </Box>
          </Tooltip>
        )}
        <Responsable nombre={f.responsable} />
      </Box>
    </Box>
  )
}

const aTablero = (f: Fila): FilaTablero => ({
  id: f.id, codigo: f.codigo, titulo: f.titulo, estado: f.estado, numero_oficial: f.numero_oficial, responsable: f.responsable, actualizado_en: f.actualizado_en,
  texto: f.avance.texto ?? (f.avance.partes_total ? Math.round((100 * f.avance.partes_aprobadas) / f.avance.partes_total) : 0),
  tareasAbiertas: f.avance.tareas_abiertas,
})

export default function Proyectos() {
  const navegar = useNavigate()
  const tema = useTheme()
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const [consulta, setConsulta] = useSearchParams()
  const vista = consulta.get('ver') === 'mias' ? 'mias' : 'todos'
  const [filas, setFilas] = useState<Fila[] | null>(null)
  const [titulo, setTitulo] = useState('')
  const [error, setError] = useState('')
  const [texto, setTexto] = useState('')
  const [tramo, setTramo] = useState<Tramo | ''>('')
  const [modo, setModo] = useState<'tarjetas' | 'etapas'>(() => {
    try {
      return localStorage.getItem(VISTA_GUARDADA) === 'etapas' ? 'etapas' : 'tarjetas'
    } catch {
      return 'tarjetas'
    }
  })
  const cambiarModo = (m: 'tarjetas' | 'etapas' | null) => {
    if (!m) return
    setModo(m)
    try {
      localStorage.setItem(VISTA_GUARDADA, m)
    } catch {
      /* sin almacenamiento: solo esta vez */
    }
  }
  const nuevo = consulta.get('nuevo') === '1'
  const abrirNuevo = (v: boolean) => {
    const c = new URLSearchParams(consulta)
    if (v) c.set('nuevo', '1')
    else c.delete('nuevo')
    setConsulta(c, { replace: true })
  }
  // Entrada doble de «Nuevo proyecto» (fase 9.5): a mano (título) o desde la ficha del prompt
  // (bloque `proyecto-de-ley`); `?pegar=<id de mensaje>` (chat) llega ya leída.
  const [anclaNuevo, setAnclaNuevo] = useState<HTMLElement | null>(null)
  const [modoNuevo, setModoNuevo] = useState<'manual' | 'prompt'>('manual')
  const [textoPegar, setTextoPegar] = useState('')
  // Lo que el pegado dejó para guardar en la ficha tras crear (y su constancia).
  const [pendiente, setPendiente] = useState<{ datos: Record<string, string>; aplicado: PegadoAplicado } | null>(null)
  const [creando, setCreando] = useState(false)
  const pidePegar = Number(consulta.get('pegar') ?? '') || 0
  // Lo que la persona tiene a su cargo (tareas y partes): la cifra de la franja y, con `?ver=mias`, su lista.
  const [mias, setMias] = useState<Mias | null>(null)
  const cargar = useCallback(() => {
    api<Mias>('/api/proyectos/mis-tareas').then(setMias).catch(() => setMias({ tareas: [], partes: [] }))
    return api<Fila[]>('/api/proyectos').then(setFilas).catch(() => setFilas([]))
  }, [])
  useEffect(() => { void cargar() }, [cargar])
  useEffect(() => {
    if (!pidePegar) return
    const c = new URLSearchParams(consulta)
    c.delete('pegar')
    c.set('nuevo', '1')
    setConsulta(c, { replace: true })
    textoDeMensaje(pidePegar)
      .then((t) => { setTextoPegar(t); setModoNuevo('prompt') })
      .catch(() => { setError('No se pudo traer el mensaje del chat; pegue el texto a mano.'); setModoNuevo('prompt') })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pidePegar])
  const cerrarNuevo = () => {
    abrirNuevo(false)
    setModoNuevo('manual')
    setTextoPegar('')
    setPendiente(null)
  }

  // Un título igual a otro proyecto suele ser un duplicado (en la lista
  // había dos proyectos con la misma sumilla): se avisa, sin impedirlo.
  const normal = (t: string) => t.trim().toLowerCase().replace(/\s+/g, ' ')
  const repetido = titulo.trim().length >= 3 ? (filas ?? []).find((f) => normal(f.titulo) === normal(titulo)) : undefined
  const crear = async (t: string = titulo, conPegado: typeof pendiente = pendiente) => {
    if (t.trim().length < 3 || creando) return
    setCreando(true)
    try {
      const r = await api<{ id: number }>('/api/proyectos', {
        method: 'POST',
        body: JSON.stringify({ tipo: 'proyecto_de_ley', titulo: t.replace(/\s+/g, ' ').trim() }),
      })
      // La ficha del prompt va al proyecto recién creado; la constancia, a su entidad.
      if (conPegado) {
        if (Object.keys(conPegado.datos).length) await api(`/api/proyectos/${r.id}`, { method: 'PATCH', body: JSON.stringify({ datos: conPegado.datos }) }).catch(() => {})
        const { aceptadas, rechazadas, ...resto } = conPegado.aplicado
        void registrarPegado({ ...resto, rechazados: rechazadas, entidad: `pl:${r.id}`, campos_aplicados: { titulo: t, ...conPegado.datos, ...Object.fromEntries([...aceptadas].filter((k) => !(k in conPegado.datos)).map((k) => [k, resto.campos_propuestos[k]])) } })
      }
      navegar(`/proyectos/${r.id}${conPegado ? '?ir=resumen' : ''}`)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo crear.')
    } finally {
      setCreando(false)
    }
  }
  // Lo aceptado del bloque: el título crea el proyecto; el resto es la ficha (como en Resumen).
  const aplicarPegado = (campos: Record<string, unknown>, aplicado: PegadoAplicado) => {
    const datos: Record<string, string> = {}
    for (const [k, v] of Object.entries(campos)) {
      if (['titulo', 'estado', 'numero_presentado', 'observaciones'].includes(k) || v == null || v === '') continue
      datos[k] = Array.isArray(v) ? v.map(String).join(k === 'adherentes' ? '\n' : '; ') : String(v)
    }
    const t = String(campos.titulo ?? '').replace(/\s+/g, ' ').trim()
    const p = { datos, aplicado }
    if (t.length >= 3) void crear(t, p)
    else {
      setPendiente(p)
      setTitulo(t)
      setModoNuevo('manual')
      setError('')
    }
  }

  const visibles = (filas ?? []).filter(
    (f) => (!tramo || tramoDe(f.estado) === tramo) && (!texto.trim() || `${f.codigo} ${f.titulo} ${f.numero_oficial} ${f.responsable}`.toLowerCase().includes(texto.trim().toLowerCase())),
  )

  // La pieza en tinta: el que se movió último entre los que se ven (los que siguen en trámite, antes que los cerrados).
  const destacado = [...visibles].sort((a, b) =>
    Number(tramoDe(a.estado) === 'cerrado') - Number(tramoDe(b.estado) === 'cerrado') || (b.actualizado_en ?? '').localeCompare(a.actualizado_en ?? ''))[0]
  const todos = filas ?? []
  const tareasAbiertas = todos.reduce((n, f) => n + (f.avance.tareas_abiertas || 0), 0)
  const aMiCargo = mias ? mias.tareas.length + mias.partes.length : 0
  const vencidas = mias ? mias.tareas.filter((t) => t.limite && t.limite < hoyIso()).length : 0
  const verMias = (v: boolean) => {
    const c = new URLSearchParams(consulta)
    if (v) c.set('ver', 'mias')
    else c.delete('ver')
    setConsulta(c)
  }
  const botonNuevo = (
    <Button variant="contained" startIcon={<AddIcon />} onClick={(e) => setAnclaNuevo(e.currentTarget)} sx={{ borderRadius: 999, flexShrink: 0, whiteSpace: 'nowrap' }}>
      Nuevo proyecto de ley
    </Button>
  )

  // Mover un proyecto de etapa desde el tablero: se ve al instante, se guarda con el mismo PATCH del selector «Estado»
  // de la ficha y se puede deshacer. Si el servidor no lo acepta, la tarjeta vuelve a su columna.
  const ponerEstado = (id: number, e: string) =>
    setFilas((l) => l && l.map((x) => (x.id === id ? { ...x, estado: e, actualizado_en: new Date().toISOString() } : x)))
  const mover = async (f: FilaTablero, destino: string, deshaciendo = false) => {
    const antes = f.estado
    ponerEstado(f.id, destino)
    try {
      await api(`/api/proyectos/${f.id}`, { method: 'PATCH', body: JSON.stringify({ estado: destino }) })
      const nombre = ETIQUETA_ESTADO_PROYECTO[destino] ?? destino
      if (deshaciendo) avisoBreve(`${f.codigo} volvió a «${nombre}»`)
      else avisoBreve(`${f.codigo} pasó a «${nombre}»`, { etiqueta: 'Deshacer', alHacer: () => void mover({ ...f, estado: destino }, antes, true) })
    } catch (e) {
      ponerEstado(f.id, antes)
      avisoBreve(`No se pudo mover ${f.codigo}: ${e instanceof Error ? e.message : 'sin conexión'}`)
    }
  }

  return (
    <Marco modulo="proyectos" fondo={PALETA.fondo}>
      <Container maxWidth={vista !== 'mias' && modo === 'etapas' ? false : 'lg'} sx={{ py: { xs: 2, sm: 3 }, px: { xs: 1.5, sm: 3 } }}>
        {vista === 'mias' ? (
          <>
            <FranjaTitulo rotulo="Proyectos de ley" titulo="A mi cargo" sx={{ mb: 2 }}
              contexto={[
                { n: mias?.tareas.length ?? 0, texto: 'tareas', uno: 'tarea' },
                { n: mias?.partes.length ?? 0, texto: 'partes del texto', uno: 'parte del texto' },
                { n: vencidas, texto: 'vencidas', uno: 'vencida', alerta: true },
              ]}
              vacio={mias ? 'Nada pendiente' : ' '}>
              <Button onClick={() => verMias(false)} sx={{ borderRadius: 999 }}>Todos los proyectos</Button>
            </FranjaTitulo>
            <MisTareas mias={mias} />
          </>
        ) : (
          <>
            {/* La franja: el título, su contexto con cifras reales y, a la derecha, los tramos del camino (cada uno
                filtra; tocarlo otra vez lo quita) y la acción principal (2026-12-13, el mosaico). */}
            <FranjaTitulo titulo="Proyectos de ley" sx={{ mb: { xs: 1.5, md: 2 } }}
              contexto={[
                { n: todos.length, texto: 'proyectos', uno: 'proyecto', siempre: filas !== null && todos.length > 0, alPulsar: tramo || texto ? () => { setTramo(''); setTexto('') } : undefined },
                { n: tareasAbiertas, texto: 'tareas abiertas', uno: 'tarea abierta' },
                { n: aMiCargo, texto: 'a mi cargo', alPulsar: () => verMias(true) },
              ]}
              vacio={filas === null ? ' ' : 'Aún no hay ninguno'}>
              {todos.length > 0 && (
                <Box role="group" aria-label="Proyectos por tramo" sx={{ display: 'flex', minWidth: 0, maxWidth: '100%', overflowX: 'auto', scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' }, mx: { xs: -1.25, md: 0 } }}>
                  {TRAMOS.map((t) => {
                    const n = todos.filter((f) => tramoDe(f.estado) === t.v).length
                    if (!n && tramo !== t.v) return null
                    return <CifraEnLinea key={t.v} n={n} rotulo={t.t} activa={tramo === t.v} alPulsar={() => setTramo(tramo === t.v ? '' : t.v)} titulo={`${t.ayuda} Toque para ver solo estos.`} />
                  })}
                </Box>
              )}
              {botonNuevo}
            </FranjaTitulo>
            {/* Debajo, más ligera: el buscador, la vista y «Actualizar». */}
            <BarraModulo alActualizar={cargar}>
              {todos.length > 3 && (
                <Buscador valor={texto} alCambiar={setTexto} placeholder="Buscar por título, código o número" sx={{ display: 'flex', flex: '1 1 240px', maxWidth: 520 }} />
              )}
              {todos.length > 0 && (
                <Segmentado etiqueta="Vista" valor={modo} alElegir={cambiarModo}
                  opciones={[{ v: 'tarjetas', t: 'Lista', titulo: 'Una fila por proyecto, con su avance y su etapa' }, { v: 'etapas', t: 'Tablero', titulo: 'Una columna por etapa del camino' }]} />
              )}
            </BarraModulo>
            <ElegirEntrada
              ancla={anclaNuevo}
              alCerrar={() => setAnclaNuevo(null)}
              tipo="proyecto-de-ley"
              etiquetaManual="Escribir el título"
              alManual={() => { setModoNuevo('manual'); abrirNuevo(true) }}
              alPrompt={() => { setModoNuevo('prompt'); setTextoPegar(''); abrirNuevo(true) }}
            />
            {filas === null ? (
              <LinearProgress sx={{ borderRadius: 2 }} />
            ) : filas.length === 0 ? (
              <Box sx={FICHA}><VacioFicha icono={<EditNoteOutlinedIcon />} titulo="Todavía no hay proyectos" texto="Cree el primero con «Nuevo proyecto de ley»." /></Box>
            ) : visibles.length === 0 ? (
              <Box sx={FICHA}>
                <VacioFicha icono={<EditNoteOutlinedIcon />} titulo={`Ningún proyecto coincide con ${texto.trim() ? 'la búsqueda' : 'este filtro'}`}
                  accion={<Button onClick={() => { setTramo(''); setTexto('') }} sx={{ borderRadius: 999 }}>Ver todos</Button>} />
              </Box>
            ) : modo === 'etapas' ? (
              <TableroProyectos filas={visibles.map(aTablero)} destacado={destacado?.id} soloLectura={rol() === 'invitado'} alAbrir={(f) => navegar(`/proyectos/${f.id}`)} alMover={(f, d) => void mover(f, d)} />
            ) : (
              <Box role="list" aria-label="Proyectos de ley" sx={{ display: 'grid', gap: { xs: 1.5, md: 2 } }}>
                {destacado && <Box role="listitem"><ProyectoEnTinta f={destacado} alAbrir={() => navegar(`/proyectos/${destacado.id}`)} /></Box>}
                {visibles.length > 1 && (
                  <Box sx={{ ...FICHA, overflow: 'hidden', ...entrada(2) }}>
                    {visibles.filter((f) => f.id !== destacado?.id).map((f, i) => (
                      <Box role="listitem" key={f.id}><FilaProyecto f={f} orden={i + 2} primera={i === 0} alAbrir={() => navegar(`/proyectos/${f.id}`)} /></Box>
                    ))}
                  </Box>
                )}
              </Box>
            )}
          </>
        )}
      </Container>
      <Dialog open={nuevo} onClose={cerrarNuevo} fullWidth maxWidth={modoNuevo === 'prompt' ? 'md' : 'sm'} fullScreen={celular} scroll="paper">
        <DialogTitle>Nuevo proyecto de ley</DialogTitle>
        {modoNuevo === 'prompt' ? (
          <DialogContent dividers>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
              Pegue el bloque «tipo: proyecto-de-ley»: el título crea el proyecto y lo demás llena su ficha.
            </Typography>
            <PegarResultado
              ruta="/api/pegar/interpretar"
              tipos={['proyecto-de-ley']}
              cuerpoExtra={{ tipos: ['proyecto-de-ley'] }}
              actual={{}}
              abiertoAlInicio
              textoInicial={textoPegar || undefined}
              etiquetaBoton="Pegar la ficha del prompt"
              alAplicar={aplicarPegado}
            />
            {creando && <LinearProgress sx={{ mt: 1 }} />}
            {error && <Typography variant="body2" color="error" sx={{ mt: 1 }}>{error}</Typography>}
          </DialogContent>
        ) : (
        <DialogContent>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            {pendiente ? 'El bloque no trae el título: escríbalo y se crea con la ficha pegada.' : 'Se crea con sus fases y partes; todo se ajusta después.'}
          </Typography>
          <TextField
            autoFocus
            fullWidth
            multiline
            label="Título (sumilla), como «Ley que…»"
            placeholder="Ley que promueve…"
            value={titulo}
            // Enter crea (el título es una sola línea; antes metía un salto).
            onChange={(e) => setTitulo(e.target.value.replace(/\n/g, ' '))}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void crear() } }}
            error={Boolean(error)}
            helperText={error || (repetido ? `Ya existe ${repetido.codigo} con este título.` : 'Puede cambiarlo después.')}
            FormHelperTextProps={{ sx: repetido && !error ? { color: 'warning.main' } : undefined }}
          />
          {repetido && (
            <Button size="small" data-ruta={`/proyectos/${repetido.id}`} onClick={() => navegar(`/proyectos/${repetido.id}`)}>Abrir {repetido.codigo}</Button>
          )}
        </DialogContent>
        )}
        <DialogActions>
          <Button onClick={cerrarNuevo}>Cancelar</Button>
          {modoNuevo === 'manual' && (
            <Button variant="contained" onClick={() => void crear()} disabled={titulo.trim().length < 3 || creando}>
              Crear
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </Marco>
  )
}
