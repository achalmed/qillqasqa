/**
 * SEMANA DE REPRESENTACIÓN — las semanas y la versión vigente de su informe
 * (paso 4.3 de la hoja de ruta). Desde 2026-10-02 cada semana se TRABAJA en el
 * sistema (paginas/SemanaSR.tsx: actividades, pedidos, fotos, textos, generar);
 * esta página es la entrada: la lista, «Nueva semana» y, para el administrador,
 * traer al sistema las semanas hechas antes con los YAML. Solo la edición
 * pública se lee; la interna no sale por la web (backend/app/servicios/informes_sr.py).
 *
 * Rediseño (Edison 2026-10-01: «más intuitiva, ordenada y fácil de utilizar,
 * sin perder funciones»; «el diputado usa casi siempre el celular»):
 *   - arriba, el resumen de todas las semanas (semanas, provincias, pedidos,
 *     informes aprobados);
 *   - buscador y filtro por estado del informe;
 *   - cada semana es una tarjeta con su periodo, recorrido y pedidos, y dos
 *     formas de leer: «Leer» (dos columnas) y «Celular» (una columna);
 *   - en escritorio el informe se lee a la derecha, dentro del sistema
 *     («no en otra ventana»); en el celular se abre a pantalla completa y,
 *     como su navegador no muestra PDF dentro de la página, con «Abrir PDF»;
 *   - `?ver=territorio`: las provincias recorridas y los pedidos de todas las
 *     semanas juntos.
 *
 * 2026-12-13, el mosaico (Edison: «cada módulo de acuerdo a su realidad»): aquí cada semana es una ficha con su avance.
 * Arriba, la franja con el título y su contexto (semanas, actividades, provincias, pedidos; la que está en curso) y, a
 * la derecha, los informes por estado como cifras que filtran y «Nueva semana». La única pieza en tinta es la semana en
 * curso (o, si ninguna lo está, la más reciente de las que se ven), con su código, tema, fechas, el avance de su informe
 * en un anillo y el botón redondo de abrir; las demás son fichas claras que pasan a tinta al acercar el cursor.
 */
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import Typography from '@mui/material/Typography'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Alert from '@mui/material/Alert'
import TextField from '@mui/material/TextField'
import InputAdornment from '@mui/material/InputAdornment'
import ButtonBase from '@mui/material/ButtonBase'
import Dialog from '@mui/material/Dialog'
import IconButton from '@mui/material/IconButton'
import LinearProgress from '@mui/material/LinearProgress'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import SearchIcon from '@mui/icons-material/Search'
import CloseIcon from '@mui/icons-material/Close'
import PlaceOutlinedIcon from '@mui/icons-material/PlaceOutlined'
import EditNoteOutlinedIcon from '@mui/icons-material/EditNoteOutlined'
import AddIcon from '@mui/icons-material/Add'
import DownloadingOutlinedIcon from '@mui/icons-material/DownloadingOutlined'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import FileDownloadOutlinedIcon from '@mui/icons-material/FileDownloadOutlined'
import { archivosSemana } from '../componentes/semana/modelo'
import DialogoExportarMd from '../componentes/semana/DialogoExportarMd'
import MenuItem from '@mui/material/MenuItem'
import { PALETA, api, confirmar, Marco, VisorPdf, ElegirEntrada, ANCHO_RIEL, AsaLista, RielLista, usePanelRecogido, Cuenta, entrada,
  Anillo, BotonRedondo, CifraEnLinea, FICHA, FICHA_MENOR, FranjaTitulo, TINTA, VacioFicha, aTinta, filaVelo } from '@qillqa/tiqsi'
import CheckIcon from '@mui/icons-material/Check'
import { avanceDeLista } from '../componentes/semana/avance'
import { esAdmin } from '../componentes/qillqasqa/apoyo'
import { mensajePegado, textoDeMensaje } from '../componentes/qillqasqa/pegar'
import Link from '@mui/material/Link'

interface Pdf {
  nombre: string
  version: string
  estado: string
  una_columna: boolean
  tamano: number
}
interface Semana {
  carpeta: string
  id: string
  informe: string
  tema: string
  inicio: string
  fin: string
  estado: string
  provincias: string[]
  distritos: string[]
  pedidos: number | null
  /** registrados → derivados → respondidos → cerrados (lo que traiga el expediente). */
  pedidos_estado: Partial<Record<EtapaPedido, number>>
  pdfs: Pdf[]
  /** Solo en las semanas del sistema (`GET /api/semanas`): con ellos se calcula el anillo de avance. */
  actividades?: number
  estado_informe?: string
  documento_id?: number | null
}
type EtapaPedido = 'registrados' | 'derivados' | 'respondidos' | 'cerrados'
/** Una semana registrada, tal como la da `GET /api/semanas` (de la base; auditoría SR-08). */
interface SemanaRegistrada {
  id: number
  codigo: string
  carpeta: string
  estado: string
  informe: string
  tema: string
  inicio: string
  fin: string
  provincias: string[]
  distritos?: string[]
  pedidos: number
  pedidos_estado?: Partial<Record<EtapaPedido, number>>
  pdfs: Pdf[]
  actividades?: number
  estado_informe?: string
  documento_id?: number | null
}
const desdeLaBase = (s: SemanaRegistrada): Semana => ({
  carpeta: s.carpeta, id: s.codigo, informe: s.informe, tema: s.tema, inicio: s.inicio, fin: s.fin, estado: s.estado,
  provincias: s.provincias, distritos: s.distritos ?? [], pedidos: s.pedidos || null, pedidos_estado: s.pedidos_estado ?? {}, pdfs: s.pdfs,
  actividades: s.actividades ?? 0, estado_informe: s.estado_informe ?? '', documento_id: s.documento_id ?? null,
})
const ETAPAS: EtapaPedido[] = ['registrados', 'derivados', 'respondidos', 'cerrados']
interface Elegido {
  carpeta: string
  nombre: string
  titulo: string
}

const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'set', 'oct', 'nov', 'dic']
const dia = (iso: string) => (iso ? new Date(`${iso}T12:00:00`) : null)
/** «12–16 set 2026», «29 set – 3 oct 2026». */
function periodo(s: Semana): string {
  const a = dia(s.inicio)
  const b = dia(s.fin)
  if (!a) return ''
  if (!b) return `${a.getDate()} ${MES[a.getMonth()]} ${a.getFullYear()}`
  return a.getMonth() === b.getMonth()
    ? `${a.getDate()}–${b.getDate()} ${MES[b.getMonth()]} ${b.getFullYear()}`
    : `${a.getDate()} ${MES[a.getMonth()]} – ${b.getDate()} ${MES[b.getMonth()]} ${b.getFullYear()}`
}
const dias = (s: Semana) => {
  const a = dia(s.inicio)
  const b = dia(s.fin)
  return a && b ? Math.round((b.getTime() - a.getTime()) / 86400000) + 1 : 0
}
const estadoInforme = (s: Semana) => s.pdfs[0]?.estado ?? 'sin informe'
/** El color solo dice algo: lo aprobado, en verde; lo que no tiene informe, en ámbar. Lo demás, sin punto de color. */
const PUNTO_ESTADO: Record<string, string> = { aprobado: 'success.main', 'sin informe': 'warning.main' }
const FILTROS = ['todos', 'aprobado', 'en revisión', 'borrador', 'sin informe'] as const
/** Cómo se lee cada estado junto a su cifra, en la franja. */
const ROTULO_FILTRO: Record<(typeof FILTROS)[number], [string, string]> = {
  todos: ['semanas', 'semana'], aprobado: ['informes aprobados', 'informe aprobado'], 'en revisión': ['en revisión', 'en revisión'],
  borrador: ['en borrador', 'en borrador'], 'sin informe': ['sin informe', 'sin informe'],
}
/** El tema como se escribe: solo la primera letra en mayúscula («Educación superior»). */
const conMayuscula = (t: string) => (t ? t[0].toUpperCase() + t.slice(1) : t)
const tituloDe = (s: Semana, p: Pdf) => `${s.informe} v${p.version}${p.una_columna ? ' · una columna' : ''} — ${conMayuscula(s.tema)}`
const hoyIso = () => new Date().toLocaleDateString('sv')
const enCurso = (s: Semana, hoy = hoyIso()) => Boolean(s.inicio && s.fin && s.inicio <= hoy && hoy <= s.fin)

const FLECHA = <Box component="svg" viewBox="0 0 24 24" aria-hidden sx={{ width: 20, height: 20, fill: 'currentColor' }}><path d="M6 6v2h8.59L5 17.59 6.41 19 16 9.41V18h2V6z" /></Box>

/**
 * Una semana, como ficha: su código y periodo, el tema, por dónde pasó, en qué va su informe y, si la semana está en el
 * sistema, el anillo de su avance. Tocar la ficha lee el informe; el botón redondo abre la semana para trabajarla.
 * `tinta`: la pieza que manda en la pantalla (la semana en curso o la más reciente), más grande y con su rótulo.
 */
function TarjetaSemana({ s, rotulo, tinta, elegido, alLeer, registro, alAbrir, alImportar, orden = 0 }: {
  s: Semana
  /** Su lugar en la lista: las tarjetas entran una tras otra. */
  orden?: number
  /** «En curso», «La más reciente»: lo que la distingue, sobre su código. */
  rotulo?: string
  tinta?: boolean
  elegido: string | undefined
  alLeer: (p: Pdf) => void
  /** Id de la semana en el sistema; sin él, la semana solo existe en sus YAML. */
  registro?: number
  alAbrir: (id: number) => void
  alImportar?: () => void
}) {
  const dos = s.pdfs.find((p) => !p.una_columna)
  const una = s.pdfs.find((p) => p.una_columna)
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const leer = (celular ? una ?? dos : dos ?? una)
  const activa = s.pdfs.some((p) => p.nombre === elegido)
  const est = estadoInforme(s)
  // El anillo: cuánto del informe está hecho con lo que la lista sabe (periodo, actividades, borrador, aprobado, registrado).
  const avance = registro ? avanceDeLista(s) : null
  // Lugares en una sola fila (2026-10-08): en el celular caben dos, en la computadora cuatro.
  const visibles = s.provincias.slice(0, celular ? 2 : 4)
  const nota = tinta ? { color: 'inherit', opacity: 0.72 } : { color: 'text.secondary' }
  return (
    <Box
      component="article" data-semana={s.carpeta} aria-label={`${s.id}: ${conMayuscula(s.tema)}`} aria-current={activa ? 'true' : undefined}
      // 2026-10-08 (Edison): toda la tarjeta se lee con un clic; ya no hay botón «Leer».
      role={leer ? 'button' : undefined}
      tabIndex={leer ? 0 : undefined}
      title={leer ? `Leer el informe de ${s.id}` : undefined}
      onClick={() => leer && alLeer(leer)}
      onKeyDown={(e) => { if (leer && e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); alLeer(leer) } }}
      sx={{
        ...(tinta ? TINTA : { ...FICHA_MENOR, ...(leer ? aTinta : {}) }),
        display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) auto', columnGap: 1.5, alignItems: 'stretch',
        p: tinta ? { xs: 2, md: 2.5 } : 1.75, cursor: leer ? 'pointer' : 'default',
        // La que se está leyendo a la derecha lleva un anillo (el mismo del filtro puesto).
        outline: activa ? '2px solid' : 'none', outlineColor: 'text.primary', outlineOffset: 2,
        '&:focus-visible': { outline: '2px solid', outlineColor: 'text.primary', outlineOffset: 2 },
        ...entrada(orden),
      }}
    >
      <Box sx={{ minWidth: 0 }}>
        {rotulo && <Typography component="p" className="ficha-nota" sx={{ m: 0, mb: 0.75, fontSize: 12, fontWeight: 600, letterSpacing: '.06em', textTransform: 'uppercase', ...nota }}>{rotulo}</Typography>}
        <Typography component="p" sx={{ m: 0, fontSize: 12, lineHeight: 1.4, fontVariantNumeric: 'tabular-nums', display: 'flex', flexWrap: 'wrap', columnGap: 1 }}>
          <Box component="span" sx={{ fontWeight: 600 }}>{s.id}</Box>
          <Box component="span" className="ficha-nota" sx={nota}>{[periodo(s), dias(s) > 0 ? `${dias(s)} días` : ''].filter(Boolean).join(' · ')}</Box>
        </Typography>
        <Typography component="h3" sx={{ m: 0, mt: 0.5, fontWeight: 600, fontSize: tinta ? { xs: 20, md: 22 } : 16, lineHeight: 1.3, letterSpacing: tinta ? '-0.015em' : 0, overflowWrap: 'anywhere' }}>{conMayuscula(s.tema)}</Typography>
        {s.provincias.length > 0 && (
          <Box className="ficha-nota" sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.5, mt: 0.75, minWidth: 0, ...nota }}>
            <PlaceOutlinedIcon sx={{ fontSize: 16, flexShrink: 0 }} />
            <Typography variant="caption" sx={{ minWidth: 0, lineHeight: 1.3, color: 'inherit' }}>
              {visibles.join(', ')}{s.provincias.length > visibles.length ? ` y ${s.provincias.length - visibles.length} más` : ''}
            </Typography>
          </Box>
        )}
        <Typography component="p" sx={{ m: 0, mt: 0.75, fontSize: 12, lineHeight: 1.5, display: 'flex', flexWrap: 'wrap', alignItems: 'center', columnGap: 0.75 }}>
          <Box component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.625, fontWeight: 600, textTransform: 'capitalize' }}>
            {PUNTO_ESTADO[est] && <Box component="span" aria-hidden sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: PUNTO_ESTADO[est] }} />}
            {est}
          </Box>
          <Box component="span" className="ficha-nota" sx={nota}>
            {[s.pdfs[0] ? `${s.informe} v${s.pdfs[0].version}` : '', (s.distritos?.length ?? 0) > 0 ? `${s.distritos.length} distritos` : '', s.pedidos ? `${s.pedidos} pedidos` : '',
              s.actividades ? `${s.actividades} ${s.actividades === 1 ? 'actividad' : 'actividades'}` : ''].filter(Boolean).map((x) => `· ${x}`).join(' ')}
          </Box>
        </Typography>
        {tinta && avance && <Typography component="p" sx={{ m: 0, mt: 1.25, fontSize: 12, lineHeight: 1.4, ...nota }}>{avance.ayuda}</Typography>}
      </Box>
      {/* El clic en el botón no es un clic en la ficha (que lee el informe). */}
      <Box onClick={(e) => e.stopPropagation()} sx={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', justifyContent: 'space-between', gap: 1 }}>
        {avance ? (
          <Box title={avance.ayuda} role="img" aria-label={avance.ayuda}>
            <Anillo parte={avance.hechos / avance.total} tamano={tinta ? 72 : 40} grosor={tinta ? 6 : 4}>
              {avance.hechos === avance.total
                ? <CheckIcon sx={{ fontSize: tinta ? 24 : 16 }} />
                : <Box component="span" sx={{ fontSize: tinta ? 15 : 11, fontWeight: 700, lineHeight: 1 }}>{avance.hechos}/{avance.total}</Box>}
            </Anillo>
          </Box>
        ) : <span />}
        {/* «Abrir» lleva a trabajar la semana (antes un botón delineado por tarjeta; 2026-12-13: redondo, con su título). */}
        {registro ? (
          <BotonRedondo titulo={`Abrir ${s.id}`} ruta={`/informes/${registro}`} relleno={tinta} sobreTinta={tinta} tamano={tinta ? 44 : 36}
            alPulsar={() => alAbrir(registro)} sx={{ '& svg': { fontSize: 20 } }}>
            {tinta ? FLECHA : <EditNoteOutlinedIcon />}
          </BotonRedondo>
        ) : alImportar ? (
          <BotonRedondo titulo={`Traer ${s.id} al sistema`} alPulsar={alImportar} tamano={36} sx={{ '& svg': { fontSize: 20 } }}><DownloadingOutlinedIcon /></BotonRedondo>
        ) : null}
      </Box>
    </Box>
  )
}

/** Todas las semanas juntas: por dónde se pasó y cuántos pedidos dejó cada semana. */
function Territorio({ semanas, alVerSemana, registro }: { semanas: Semana[]; alVerSemana: (s: Semana) => void; registro: Record<string, number> }) {
  const [exportar, setExportar] = useState(false)
  const provincias = useMemo(() => {
    const m = new Map<string, Semana[]>()
    for (const s of semanas) for (const p of s.provincias) m.set(p, [...(m.get(p) ?? []), s])
    return [...m.entries()].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0], 'es'))
  }, [semanas])
  const maxPedidos = Math.max(1, ...semanas.map((s) => s.pedidos ?? 0))
  const conPedidos = semanas.filter((s) => s.pedidos)
  return (
    <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: 'minmax(0, 1fr) minmax(0, 1fr)' }, gap: 2, alignItems: 'start' }}>
      <Box component="section" aria-label="Provincias recorridas" sx={{ ...FICHA, p: { xs: 2, md: 2.5 }, ...entrada(1) }}>
        <Typography component="h2" sx={{ m: 0, fontWeight: 600, fontSize: 16 }}>Provincias recorridas</Typography>
        <Typography variant="caption" color="text.secondary">Toque una semana para ver su informe.</Typography>
        {provincias.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>Las semanas aún no registran provincias.</Typography>}
        {provincias.map(([p, ss]) => (
          <Box key={p} data-provincia sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 1, px: 1, mx: -1, borderTop: '1px solid', borderColor: 'divider', mt: 1, flexWrap: 'wrap', ...filaVelo }}>
            <PlaceOutlinedIcon sx={{ fontSize: 18, color: 'text.secondary' }} />
            <Typography sx={{ fontWeight: 600, fontSize: 14, flex: 1, minWidth: 120 }}>{p}</Typography>
            <Typography variant="caption" color="text.secondary">{ss.length} {ss.length === 1 ? 'semana' : 'semanas'}</Typography>
            <Typography variant="caption" component="div" sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
              {ss.map((s) => <Link key={s.carpeta} component="button" variant="caption" underline="hover" onClick={() => alVerSemana(s)}>{s.id}</Link>)}
            </Typography>
          </Box>
        ))}
      </Box>
      <Box component="section" aria-label="Pedidos de la población" sx={{ ...FICHA, p: { xs: 2, md: 2.5 }, ...entrada(2) }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <Typography component="h2" sx={{ m: 0, fontWeight: 600, fontSize: 16, flex: 1 }}>Pedidos de la población</Typography>
          {conPedidos.length > 0 && (
            <Button
              size="small"
              variant="outlined"
              startIcon={<FileDownloadOutlinedIcon />}
              onClick={() => setExportar(true)}
              title="Pedidos de todas las semanas (.md): elija qué datos, fechas e instituciones"
              sx={{ textTransform: 'none', borderRadius: 999 }}
            >
              Descargar .md
            </Button>
          )}
          <DialogoExportarMd abierto={exportar} alCerrar={() => setExportar(false)} ruta="/api/semanas/pedidos.md"
            titulo="Descargar pedidos de las semanas" semanas={conPedidos.map((x) => ({ id: registro[x.carpeta] ?? 0, texto: x.id })).filter((x) => x.id)} />
        </Box>
        {/* 2026-10-06: sin la línea «Recogidos en cada semana…»; los contadores por etapa ya lo dicen. */}
        {conPedidos.length > 0 && (
          <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 0.75, mt: 1.5 }}>
            {ETAPAS.map((e) => {
              const n = semanas.reduce((t, s) => t + (s.pedidos_estado?.[e] ?? 0), 0)
              return (
                <Box key={e} sx={{ textAlign: 'center', py: 1, borderRadius: '14px', bgcolor: PALETA.superficieTenue }}>
                  <Typography sx={{ fontWeight: 600, fontSize: 20, lineHeight: 1.2, letterSpacing: '-0.02em', fontVariantNumeric: 'tabular-nums' }}><Cuenta n={n} /></Typography>
                  <Typography sx={{ fontSize: 11, color: 'text.secondary' }}>{e}</Typography>
                </Box>
              )
            })}
          </Box>
        )}
        {conPedidos.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>Las semanas aún no registran pedidos.</Typography>}
        {conPedidos.map((s) => (
          <ButtonBase key={s.carpeta} onClick={() => alVerSemana(s)} sx={{ display: 'block', width: 'calc(100% + 16px)', textAlign: 'left', mt: 0.75, mx: -1, px: 1, py: 0.75, borderRadius: '12px', ...filaVelo }}>
            <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline' }}>
              <Typography sx={{ fontSize: 13, fontWeight: 600 }}>{s.id}</Typography>
              <Typography sx={{ fontSize: 13, flex: 1, minWidth: 0, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflowWrap: 'anywhere' }}>{conMayuscula(s.tema)}</Typography>
              <Typography sx={{ fontSize: 13, fontWeight: 700 }}>{s.pedidos}</Typography>
            </Box>
            <Box sx={{ height: 4, borderRadius: 2, mt: 0.75, mb: 0.25, bgcolor: 'rgba(127, 127, 127, .25)', overflow: 'hidden' }}>
              <Box sx={{ height: '100%', borderRadius: 2, bgcolor: 'text.primary', width: `${(100 * (s.pedidos ?? 0)) / maxPedidos}%` }} />
            </Box>
            {Object.keys(s.pedidos_estado ?? {}).length > 0 && (
              <Typography variant="caption" color="text.secondary">
                {ETAPAS.filter((e) => e in s.pedidos_estado).map((e) => `${s.pedidos_estado[e]} ${e}`).join(' · ')}
              </Typography>
            )}
          </ButtonBase>
        ))}
      </Box>
    </Box>
  )
}

/** El slug de la carpeta sale del tema: «Educación superior» → educacion-superior. */
const slugDe = (t: string) =>
  t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40)

/** Lo que el registro pegado propone para una semana nueva: sus días y provincias. */
interface DesdeRegistro { texto: string; inicio: string; fin: string; provincias: string }

/** Alta de una semana: el servidor copia la plantilla de la entidad y la deja lista para registrar.
 *  Desde el registro de la jornada (prompt), llega con el periodo y las provincias ya puestos. */
function DialogoNueva({ abierto, alCerrar, alCreada, inicial }: { abierto: boolean; alCerrar: () => void; alCreada: (id: number) => void; inicial?: DesdeRegistro | null }) {
  const [tema, setTema] = useState('')
  const [inicio, setInicio] = useState('')
  const [fin, setFin] = useState('')
  const [provincias, setProvincias] = useState('')
  const [error, setError] = useState('')
  const [creando, setCreando] = useState(false)
  useEffect(() => {
    if (!abierto || !inicial) return
    setInicio(inicial.inicio)
    setFin(inicial.fin)
    setProvincias(inicial.provincias)
  }, [abierto, inicial])
  const crear = async () => {
    setCreando(true)
    setError('')
    try {
      const r = await api<{ id: number }>('/api/semanas', {
        method: 'POST',
        body: JSON.stringify({ tema, slug: slugDe(tema), inicio, fin, provincias: provincias.split(',').map((p) => p.trim()).filter(Boolean) }),
      })
      alCreada(r.id)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo crear.')
    } finally {
      setCreando(false)
    }
  }
  return (
    <Dialog open={abierto} onClose={creando ? undefined : alCerrar} maxWidth="sm" fullWidth>
      <DialogTitle>Nueva semana de representación</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 2, pt: '8px !important' }}>
        {inicial && <Typography variant="body2" color="text.secondary">El registro no cae en ninguna semana del sistema. Escriba el tema: al crearla, se abre con el registro listo.</Typography>}
        <TextField label="Tema" value={tema} onChange={(e) => setTema(e.target.value)} helperText={tema ? `Carpeta: …_${slugDe(tema)}` : 'Lo que articula la semana: «Salud en Huanta y La Mar».'} autoFocus />
        <Box sx={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 2 }}>
          <TextField label="Del" type="date" value={inicio} onChange={(e) => setInicio(e.target.value)} InputLabelProps={{ shrink: true }} />
          <TextField label="Al" type="date" value={fin} onChange={(e) => setFin(e.target.value)} InputLabelProps={{ shrink: true }} />
        </Box>
        <TextField label="Provincias (separadas por comas)" value={provincias} onChange={(e) => setProvincias(e.target.value)} />
        {error && <Alert severity="error">{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar} disabled={creando}>Cancelar</Button>
        <Button variant="contained" onClick={crear} disabled={creando || tema.trim().length < 3 || !inicio || !fin}>{creando ? 'Creando…' : 'Crear semana'}</Button>
      </DialogActions>
    </Dialog>
  )
}

/** «Nueva semana» desde el registro de la jornada (prompt `registro-representacion`): se lee el
 *  bloque (sin escribir nada) para saber sus días y provincias; la página decide si va a una
 *  semana que ya existe o a una nueva. */
function DialogoPegarNuevaSemana({ abierto, alCerrar, alLeido }: { abierto: boolean; alCerrar: () => void; alLeido: (r: DesdeRegistro) => void }) {
  const [texto, setTexto] = useState('')
  const [leyendo, setLeyendo] = useState(false)
  const [error, setError] = useState('')
  const cerrar = () => { setTexto(''); setError(''); alCerrar() }
  const leer = async () => {
    setLeyendo(true)
    setError('')
    try {
      const r = await api<{ lectura: { valores: { actividades?: { fecha?: string; provincia?: string }[] } } }>('/api/pegar/interpretar', {
        method: 'POST', body: JSON.stringify({ texto, tipos: ['registro-representacion'] }),
      })
      const acts = r.lectura.valores.actividades ?? []
      const fechas = acts.map((a) => a.fecha ?? '').filter(Boolean).sort()
      const provincias = [...new Set(acts.map((a) => (a.provincia ?? '').trim()).filter(Boolean))]
      alLeido({ texto, inicio: fechas[0] ?? '', fin: fechas[fechas.length - 1] ?? '', provincias: provincias.join(', ') })
      setTexto('')
    } catch (e) {
      setError(mensajePegado(e))
    } finally {
      setLeyendo(false)
    }
  }
  return (
    <Dialog open={abierto} onClose={cerrar} fullWidth maxWidth="sm">
      <DialogTitle>Pegar el registro de la jornada</DialogTitle>
      <DialogContent dividers sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Typography variant="body2" color="text.secondary" title="Si su fecha cae en una semana del sistema, se abre allí; si no, se crea la semana.">
          Pegue el resultado del prompt de la Semana (empieza por «tipo: registro-representacion»).
        </Typography>
        <TextField multiline minRows={6} maxRows={16} autoFocus size="small" value={texto} onChange={(e) => setTexto(e.target.value)} label="Resultado del prompt" />
        {leyendo && <LinearProgress />}
        {error && <Alert severity="error" sx={{ py: 0 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={cerrar}>Cancelar</Button>
        <Button variant="contained" disabled={!texto.trim() || leyendo} onClick={() => void leer()}>Leer</Button>
      </DialogActions>
    </Dialog>
  )
}

export default function InformesSR() {
  const tema = useTheme()
  const ancha = useMediaQuery(tema.breakpoints.up('md'))
  // La lista de semanas se recoge para dejarle el ancho al informe (2026-12-13).
  const [listaRecogida, alternarLista] = usePanelRecogido('semana_lista')
  const [consulta, setConsulta] = useSearchParams()
  const vista = consulta.get('ver') === 'territorio' ? 'territorio' : 'semanas'
  const [semanas, setSemanas] = useState<Semana[] | null>(null)
  const [error, setError] = useState('')
  const [texto, setTexto] = useState('')
  const [filtro, setFiltro] = useState<(typeof FILTROS)[number]>('todos')
  const [elegido, setElegido] = useState<Elegido | null>(null)
  // En pantallas angostas el informe se abre encima, a pantalla completa.
  const [hoja, setHoja] = useState(false)
  const navegar = useNavigate()
  const [registro, setRegistro] = useState<Record<string, number>>({})
  const [sinImportar, setSinImportar] = useState<string[]>([])
  const [nueva, setNueva] = useState(false)
  // Entrada doble de «Nueva semana» (fase 9.5): el formulario o el registro de la jornada (prompt).
  const [anclaNueva, setAnclaNueva] = useState<HTMLElement | null>(null)
  const [pegarNueva, setPegarNueva] = useState(false)
  const [desdeRegistro, setDesdeRegistro] = useState<DesdeRegistro | null>(null)
  // `?pegar=<id de mensaje>` (chat, fase 9.3): el registro de una jornada va a SU semana. Se
  // deduce por la primera fecha del bloque; si no cae en una sola semana registrada, se elige.
  const [pegar, setPegar] = useState<{ mid: number; fecha: string } | null>(null)
  const [semanaElegida, setSemanaElegida] = useState('')
  // Las semanas del sistema salen de la base (`/api/semanas`): su `expediente.yaml` solo se reescribe al generar, y
  // una semana sin carpeta en disco desaparecía de la lista (auditoría SR-08, 2026-11-14). De `/api/informes-sr`
  // (los YAML de disco) quedan solo las carpetas sueltas que aún no se importaron.
  const cargar = () => {
    Promise.all([
      api<{ semanas: SemanaRegistrada[]; sin_importar: string[] }>('/api/semanas'),
      api<Semana[]>('/api/informes-sr').catch(() => [] as Semana[]),
    ])
      .then(([r, disco]) => {
        setRegistro(Object.fromEntries(r.semanas.map((x) => [x.carpeta, x.id])))
        setSinImportar(r.sin_importar)
        const sueltas = disco.filter((x) => r.sin_importar.includes(x.carpeta))
        setSemanas([...r.semanas.map(desdeLaBase), ...sueltas].sort((a, b) => b.carpeta.localeCompare(a.carpeta)))
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'No se pudo leer.'))
  }
  useEffect(cargar, [])
  // `?nuevo=1` (opción «Nueva semana» del módulo) abre el alta.
  useEffect(() => {
    if (consulta.get('nuevo') === '1') setNueva(true)
    const mid = Number(consulta.get('pegar') ?? '')
    if (mid) {
      const c = new URLSearchParams(consulta)
      c.delete('pegar')
      setConsulta(c, { replace: true })
      textoDeMensaje(mid)
        .then((texto) => setPegar({ mid, fecha: /fecha:\s*["']?(\d{4}-\d{2}-\d{2})/.exec(texto)?.[1] ?? '' }))
        .catch(() => setError('No se pudo traer el mensaje del chat; abra la semana y pegue el texto a mano.'))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consulta])
  const registradas = useMemo(() => (semanas ?? []).filter((s) => registro[s.carpeta]), [semanas, registro])
  useEffect(() => {
    if (!pegar || semanas === null) return
    const candidatas = pegar.fecha ? registradas.filter((s) => s.inicio <= pegar.fecha && pegar.fecha <= s.fin) : []
    if (candidatas.length === 1) {
      setPegar(null)
      navegar(`/informes/${registro[candidatas[0].carpeta]}?ver=actividades&pegar=${pegar.mid}`)
    } else if (!semanaElegida && (candidatas[0] ?? registradas[0])) setSemanaElegida((candidatas[0] ?? registradas[0]).carpeta)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pegar, semanas, registradas])
  const importar = async (carpeta: string) => {
    if (!(await confirmar(`¿Traer ${carpeta} al sistema? Sus YAML se reescribirán al generar.`, { aceptar: 'Traer' }))) return
    try {
      const r = await api<{ id: number }>('/api/semanas/importar', { method: 'POST', body: JSON.stringify({ carpeta }) })
      navegar(`/informes/${r.id}`)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo traer la semana.')
    }
  }

  const ver = (s: Semana, p: Pdf) => {
    setElegido({ carpeta: s.carpeta, nombre: p.nombre, titulo: tituloDe(s, p) })
    if (!ancha) setHoja(true)
  }
  // En escritorio se abre el más reciente al entrar (a la derecha).
  useEffect(() => {
    const s = semanas?.find((x) => x.pdfs.length)
    if (s && !elegido && ancha) setElegido({ carpeta: s.carpeta, nombre: s.pdfs[0].nombre, titulo: tituloDe(s, s.pdfs[0]) })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [semanas, ancha])

  const lista = useMemo(() => {
    const q = texto.trim().toLowerCase()
    return (semanas ?? []).filter(
      (s) =>
        (filtro === 'todos' || estadoInforme(s) === filtro) &&
        (!q || [s.id, s.informe, s.tema, ...s.provincias, ...(s.distritos ?? [])].some((x) => x.toLowerCase().includes(q))),
    )
  }, [semanas, texto, filtro])
  const todas = semanas ?? []
  const provincias = new Set(todas.flatMap((s) => s.provincias)).size
  const pedidos = todas.reduce((n, s) => n + (s.pedidos ?? 0), 0)
  const reciente = todas[0]?.carpeta
  const actividades = todas.reduce((n, s) => n + (s.actividades ?? 0), 0)
  const cuenta = (f: (typeof FILTROS)[number]) => (f === 'todos' ? todas.length : todas.filter((s) => estadoInforme(s) === f).length)
  // La pieza en tinta: la semana en curso; si ninguna lo está (o el filtro la deja fuera), la primera de las que se ven.
  const hoy = hoyIso()
  const semanaEnCurso = todas.find((s) => enCurso(s, hoy))
  const destacada = lista.find((s) => enCurso(s, hoy)) ?? lista[0]
  const rotuloDestacada = !destacada ? undefined : enCurso(destacada, hoy) ? 'En curso' : destacada.carpeta === reciente ? 'La más reciente' : undefined
  const irA = (v: 'semanas' | 'territorio') => setConsulta(v === 'territorio' ? { ver: 'territorio' } : {})
  const filtrar = (f: (typeof FILTROS)[number]) => {
    setFiltro(filtro === f ? 'todos' : f)
    if (vista === 'territorio') irA('semanas')
  }

  const rutaPdf = elegido ? `/api/informes-sr/${encodeURIComponent(elegido.carpeta)}/${encodeURIComponent(elegido.nombre)}` : ''
  const visor = (alto: string) => (
    <VisorPdf
      ruta={rutaPdf}
      nombre={elegido?.nombre}
      archivos={elegido ? archivosSemana(elegido.carpeta, todas.find((x) => x.carpeta === elegido.carpeta)?.pdfs ?? []) : undefined}
      claveInicial={elegido?.nombre}
      alto={alto}
      vacio={<Typography variant="body2" color="text.secondary">Elija una semana para leer su informe aquí.</Typography>}
    />
  )

  return (
    <Marco modulo="representacion" fondo={PALETA.fondo}>
      <Box sx={{ px: { xs: 1.5, sm: 2.5 }, py: { xs: 1.5, sm: 2.5 }, maxWidth: 1600, width: '100%', mx: 'auto' }}>
        {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}

        {/* La franja: el título, su contexto con cifras reales y, a la derecha, los informes por estado (cada cifra
            filtra la lista; tocarla otra vez la quita) y la acción principal (2026-12-13, el mosaico). */}
        <FranjaTitulo titulo={vista === 'territorio' ? 'Territorio recorrido' : 'Semana de representación'} rotulo={vista === 'territorio' ? 'Semana de representación' : undefined}
          sx={{ mb: { xs: 1.5, md: 2.5 } }}
          nota={semanaEnCurso ? <>En curso: <Box component="span" sx={{ fontWeight: 600, color: 'text.primary' }}>{semanaEnCurso.id}</Box></> : undefined}
          contexto={[
            { n: todas.length, texto: 'semanas', uno: 'semana', siempre: todas.length > 0, alPulsar: vista === 'territorio' || filtro !== 'todos' || texto ? () => { setFiltro('todos'); setTexto(''); if (vista === 'territorio') irA('semanas') } : undefined },
            { n: actividades, texto: 'actividades', uno: 'actividad' },
            { n: provincias, texto: 'provincias recorridas', uno: 'provincia recorrida', alPulsar: vista === 'territorio' ? undefined : () => irA('territorio') },
            { n: pedidos, texto: 'pedidos registrados', uno: 'pedido registrado', alPulsar: vista === 'territorio' ? undefined : () => irA('territorio') },
          ]}
          vacio={semanas === null ? ' ' : 'Aún no hay semanas'}>
          {todas.length > 0 && (
            <Box role="group" aria-label="Informes por estado" sx={{ display: 'flex', minWidth: 0, maxWidth: '100%', overflowX: 'auto', scrollbarWidth: 'none', '&::-webkit-scrollbar': { display: 'none' }, mx: { xs: -1.25, md: 0 } }}>
              {FILTROS.filter((f) => f !== 'todos' && (cuenta(f) > 0 || filtro === f)).map((f) => (
                <CifraEnLinea key={f} n={cuenta(f)} rotulo={ROTULO_FILTRO[f][cuenta(f) === 1 ? 1 : 0]} activa={vista === 'semanas' && filtro === f} alPulsar={() => filtrar(f)}
                  titulo={`Semanas con el informe ${f === 'sin informe' ? 'sin generar' : f}. Toque para ver solo estas.`} />
              ))}
            </Box>
          )}
          <Button variant="contained" startIcon={<AddIcon />} onClick={(e) => setAnclaNueva(e.currentTarget)} sx={{ borderRadius: 999, flexShrink: 0, whiteSpace: 'nowrap' }}>
            Nueva semana
          </Button>
        </FranjaTitulo>
        {semanas === null && !error && <LinearProgress sx={{ borderRadius: 2 }} />}
        {semanas?.length === 0 && (
          <Box sx={FICHA}><VacioFicha icono={<PlaceOutlinedIcon />} titulo="Aún no hay semanas de representación" texto="Cree la primera con «Nueva semana»." /></Box>
        )}

        {semanas && semanas.length > 0 && vista === 'territorio' && (
          <Territorio
            registro={registro}
            semanas={todas}
            alVerSemana={(s) => {
              setConsulta({}, { replace: false })
              setTexto(s.id)
              if (s.pdfs[0]) ver(s, s.pdfs.find((p) => p.una_columna === !ancha) ?? s.pdfs[0])
            }}
          />
        )}

        {semanas && semanas.length > 0 && vista === 'semanas' && (
          <Box sx={{ display: 'grid', gridTemplateColumns: ancha && listaRecogida ? `${ANCHO_RIEL}px minmax(0, 1fr)` : { xs: '1fr', md: 'minmax(340px, 440px) minmax(0, 1fr)' }, gap: ancha && listaRecogida ? 1 : 2.5, alignItems: 'start' }}>
            {ancha && listaRecogida && <RielLista rotulo="Mostrar la lista de semanas" alPulsar={alternarLista} arriba="calc(var(--marco-alto, 0px) + 16px)" />}
            <Box sx={{ minWidth: 0, display: ancha && listaRecogida ? 'none' : 'block' }}>
              {ancha && <AsaLista rotulo="Ocultar la lista de semanas" alPulsar={alternarLista} hueco={20} arriba="calc(var(--marco-alto, 0px) + 16px)" />}
              <TextField
                fullWidth
                placeholder="Buscar tema, provincia, distrito…"
                value={texto}
                onChange={(e) => setTexto(e.target.value)}
                size="small"
                inputProps={{ 'aria-label': 'Buscar tema, provincia, distrito' }}
                sx={{ mb: 1.5 }}
                InputProps={{
                  sx: { borderRadius: 999, bgcolor: 'background.paper', pl: 1.5 },
                  startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment>,
                  endAdornment: texto ? <IconButton size="small" onClick={() => setTexto('')} aria-label="Limpiar"><CloseIcon fontSize="small" /></IconButton> : undefined,
                }}
              />
              {lista.length === 0 && (
                <Box sx={FICHA_MENOR}>
                  <VacioFicha icono={<SearchIcon />} titulo={`Ninguna semana coincide con ${texto.trim() ? 'la búsqueda' : 'este filtro'}`} sx={{ py: { xs: 3, md: 4 } }}
                    accion={<Button onClick={() => { setFiltro('todos'); setTexto('') }} sx={{ borderRadius: 999 }}>Ver todas</Button>} />
                </Box>
              )}
              <Box role="list" aria-label="Semanas de representación" sx={{ display: 'grid', gap: 1.5, p: '3px', m: '-3px' }}>
                {lista.map((s, i) => (
                  <Box role="listitem" key={s.carpeta} sx={{ minWidth: 0 }}>
                    <TarjetaSemana
                      orden={i + 1}
                      s={s}
                      tinta={s.carpeta === destacada?.carpeta}
                      rotulo={s.carpeta === destacada?.carpeta ? rotuloDestacada : s.carpeta === reciente ? 'La más reciente' : undefined}
                      elegido={elegido?.nombre}
                      alLeer={(p) => ver(s, p)}
                      registro={registro[s.carpeta]}
                      alAbrir={(id) => navegar(`/informes/${id}`)}
                      alImportar={esAdmin() && sinImportar.includes(s.carpeta) ? () => importar(s.carpeta) : undefined}
                    />
                  </Box>
                ))}
              </Box>
            </Box>
            {ancha && (
              <Box sx={{ minWidth: 0, position: 'sticky', top: 'calc(var(--marco-alto, 0px) + 12px)' }}>
                <Typography variant="subtitle2" sx={{ mb: 1, px: 0.5 }} noWrap>{elegido?.titulo ?? 'Informe'}</Typography>
                {visor('calc(100vh - 190px)')}
              </Box>
            )}
          </Box>
        )}
      </Box>

      <DialogoNueva abierto={nueva} inicial={desdeRegistro} alCerrar={() => { setNueva(false); setDesdeRegistro(null); if (consulta.get('nuevo')) setConsulta({}, { replace: true }) }}
        alCreada={(id) => desdeRegistro
          ? navegar(`/informes/${id}?ver=actividades`, { state: { textoPegar: desdeRegistro.texto } })
          : navegar(`/informes/${id}?ver=datos`)} />
      <ElegirEntrada
        ancla={anclaNueva}
        alCerrar={() => setAnclaNueva(null)}
        tipo="registro-representacion"
        etiquetaPrompt="Desde el registro de la jornada (prompt)"
        alManual={() => { setDesdeRegistro(null); setNueva(true) }}
        alPrompt={() => setPegarNueva(true)}
      />
      <DialogoPegarNuevaSemana
        abierto={pegarNueva}
        alCerrar={() => setPegarNueva(false)}
        alLeido={(r) => {
          setPegarNueva(false)
          // Si su primer día cae en una sola semana del sistema, el registro va allí.
          const candidatas = r.inicio ? registradas.filter((x) => x.inicio <= r.inicio && r.inicio <= x.fin) : []
          if (candidatas.length === 1) return navegar(`/informes/${registro[candidatas[0].carpeta]}?ver=actividades`, { state: { textoPegar: r.texto } })
          setDesdeRegistro(r)
          setNueva(true)
        }}
      />

      {/* El pegado del chat no dice sola su semana: se elige entre las registradas. */}
      <Dialog open={pegar !== null && semanas !== null} onClose={() => setPegar(null)} maxWidth="xs" fullWidth>
        <DialogTitle>¿A qué semana va el registro?</DialogTitle>
        <DialogContent sx={{ pt: '8px !important' }}>
          {registradas.length === 0 ? (
            <Alert severity="info">No hay semanas en el sistema: cree una con «Nueva semana».</Alert>
          ) : (
            <TextField select fullWidth label="Semana" value={semanaElegida} onChange={(e) => setSemanaElegida(e.target.value)}>
              {registradas.map((s) => <MenuItem key={s.carpeta} value={s.carpeta}>{s.id} · {s.tema}</MenuItem>)}
            </TextField>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPegar(null)}>Cancelar</Button>
          <Button variant="contained" disabled={!semanaElegida || !registro[semanaElegida]} onClick={() => { const mid = pegar?.mid; setPegar(null); navegar(`/informes/${registro[semanaElegida]}?ver=actividades&pegar=${mid}`) }}>
            Abrir
          </Button>
        </DialogActions>
      </Dialog>

      {/* Celular y tableta: el informe a pantalla completa. */}
      <Dialog fullScreen open={hoja && !ancha} onClose={() => setHoja(false)}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1, py: 0.75, bgcolor: 'background.paper', borderBottom: '1px solid', borderColor: 'divider' }}>
          <IconButton color="inherit" onClick={() => setHoja(false)} aria-label="Cerrar el informe"><CloseIcon /></IconButton>
          <Typography noWrap sx={{ fontSize: 14, fontWeight: 600, flex: 1 }}>{elegido?.titulo}</Typography>
        </Box>
        <Box sx={{ flex: 1, p: 1, display: 'flex', flexDirection: 'column' }}>{visor('100%')}</Box>
      </Dialog>
    </Marco>
  )
}
