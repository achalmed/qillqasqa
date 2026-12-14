/**
 * El INFORME de la Semana: el editor en el ORDEN DEL PDF, con todo lo que el PDF imprime a la vista y bajo control, y
 * el borrador al lado.
 *
 * 2026-11-11 (Edison: «debe llegar al nivel del editor de gestión documental»): la barra de la página, el índice de
 * partes, el editor rico y «Redactar | Vista PDF» en el celular, con las piezas de Documentos.
 * 2026-11-12 (Edison: «el editor no está en el orden de cómo se muestra el PDF… hay información que no está en el
 * editor… no tengo el control total… demora unos 90 segundos… juntar el botón Generar borrador con Guardar»):
 *
 *   - Las partes van como en el PDF: portada, créditos y ficha técnica, presentación, resumen ejecutivo, marco, la
 *     crónica de cada día, balance, compromisos, conclusiones y contraportada; la edición interna, aparte, al final.
 *   - Lo automático se ve tal como saldrá (lib/control.py del generador, GET …/automaticos) y se controla con
 *     ControlesInforme: títulos con su lápiz, textos que se reescriben o se quitan, listas que se quitan, y de dónde
 *     viene lo que no se escribe aquí (Actividades, Pedidos, Fotos, Datos de la semana, perfil de la entidad).
 *   - UN botón: «Guardar» guarda y genera el borrador de dos columnas, que el visor muestra en cuanto sale; el del
 *     celular sigue después. Mientras compila se puede seguir escribiendo; si se vuelve a guardar, se genera al terminar.
 *     Lo escrito se guarda solo tras una pausa de 4 s (sin compilar).
 *
 * Guardado: solo viajan los textos que cambiaron; ante el 409 la pestaña une a tres bandas (unionInforme.ts) y, si los
 * dos cambiaron lo mismo, pregunta. Este editor no usa la edición simultánea (Yjs): no pasa por `reiniciar()` de colab.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import FormControlLabel from '@mui/material/FormControlLabel'
import IconButton from '@mui/material/IconButton'
import LinearProgress from '@mui/material/LinearProgress'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import SaveIcon from '@mui/icons-material/Save'
import MoreVertIcon from '@mui/icons-material/MoreVert'
import EditNoteIcon from '@mui/icons-material/EditNote'
import PictureAsPdfOutlinedIcon from '@mui/icons-material/PictureAsPdfOutlined'
import HistoryIcon from '@mui/icons-material/History'
import ArrowDownwardIcon from '@mui/icons-material/ArrowDownward'
import { RotuloInforme, useGeneracionInforme } from './BarraInforme'
import SelectorPortada from './SelectorPortada'
import { CamposFila, type Campo } from './DialogoFila'
import { ListaAutomatica, Origen, TextoAutomatico, TituloParte } from './ControlesInforme'
import { type Automaticos, type Datos, type Opcion, type PropsSeccion, archivosSemana, conMayuscula, diasDe, fechaLarga, lista, texto } from './modelo'
import { ANCHO_CARRIL_RECOGIDO, IndiceSecciones, useCarrilRecogido, type SeccionIndice } from '../GuiaDocumento'
import { haceCuanto } from '../qillqasqa/apoyo'
import { palabrasMd } from '../../markdownInforme'
import { leer, poner as ponerEn, unir, type Ruta } from '../../unionInforme'
import { PALETA, ErrorApi, api, VisorPdf, EstadoVacio } from '@qillqa/tiqsi'
import { BotonActualizar } from '@qillqa/tiqsi/estilo'

type Galeria = (string | { id: string; pie?: string })[]
const idsGaleria = (g: unknown) => ((g as Galeria | undefined) ?? []).map((x) => (typeof x === 'string' ? x : x.id))
const igual = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null)

const GRAFICOS: Opcion[] = [
  { valor: 'pedidos_sector', etiqueta: 'Pedidos por sector' },
  { valor: 'entidades', etiqueta: 'Entidades más requeridas' },
  { valor: 'prioridad', etiqueta: 'Pedidos por prioridad' },
  { valor: 'tipo', etiqueta: 'Actividades por tipo' },
  { valor: 'por_dia', etiqueta: 'Actividades por día' },
  { valor: 'actividades_sector', etiqueta: 'Actividades por sector' },
]
const CIFRAS: Opcion[] = [
  { valor: 'horas', etiqueta: 'Horas en territorio' },
  { valor: 'provincias', etiqueta: 'Provincias' },
  { valor: 'ie', etiqueta: 'Instituciones educativas' },
]
// Los títulos de siempre, mientras no llega el primer borrador (los manda lib/control.py del generador).
const TITULOS: Record<string, string> = {
  presentacion: 'Presentación', resumen: 'Resumen ejecutivo', ruta: 'La ruta, día por día', marco: 'La Semana de Representación',
  galeria: 'En imágenes', balance: 'Balance: sectores, entidades y prioridades', seguimiento: 'Compromisos del diputado',
  urgentes: 'Pedidos de atención urgente', conclusiones: 'Conclusiones y recomendaciones', agenda: 'Agenda inmediata',
  contenido: 'Contenido', ficha: 'Ficha técnica', notas: 'Notas de esta versión', registro: 'Registro fotográfico',
}
// La misma pausa que el editor de documentos (EditorDocumento.tsx: AUTO_MS).
const AUTO_MS = 4000
const ALTO_CONMUTADOR = 52
const ALTO_TIRA = 40
// La cabecera de la semana (contexto y pasos, SemanaSR) va encima: su alto se descuenta para que la pestaña quepa en la ventana.
const ALTO_PESTANA = 'calc(100dvh - var(--marco-alto, 64px) - 40px - var(--semana-cabecera, 0px))'

/** Las piezas de la barra de la página que pone esta pestaña (SemanaSR las pasa al Marco). */
export interface BarraPagina {
  acciones: ReactNode
  accionesFijas: ReactNode
}

interface Conflicto {
  choques: Ruta[]
  suyo: Datos
}

export default function TextosInforme({ s, voc, recargar, avisar, puedeAprobar = false, ponerBarra }: PropsSeccion & {
  puedeAprobar?: boolean
  ponerBarra?: (b: BarraPagina | null) => void
}) {
  const tema = useTheme()
  const angosta = !useMediaQuery(tema.breakpoints.up('lg'))
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const [, setConsulta] = useSearchParams()
  const irA = (ver: string) => setConsulta({ ver }, { replace: true })
  const [vistaMovil, setVistaMovil] = useState<'redactar' | 'pdf'>('redactar')
  const [inf, setInf] = useState<Datos>(s.informe)
  const [sucio, setSucio] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [guardadoEn, setGuardadoEn] = useState<Date | null>(null)
  const [conflicto, setConflicto] = useState<Conflicto | null>(null)
  const [ahora, setAhora] = useState(Date.now())
  const [auto, setAuto] = useState<Automaticos>({})
  const infRef = useRef(inf)
  infRef.current = inf
  const baseRef = useRef<Datos>(s.informe)
  const versionRef = useRef(s.version)
  const sucioRef = useRef(sucio)
  sucioRef.current = sucio
  const conflictoRef = useRef(conflicto)
  conflictoRef.current = conflicto
  const temporizador = useRef<ReturnType<typeof setTimeout> | null>(null)
  const [columna, setColumna] = useState<HTMLElement | null>(null)
  const [carrilRecogido, alternarCarril] = useCarrilRecogido()
  const formRef = useRef<HTMLDivElement | null>(null)
  const ultimoPendiente = useRef('')
  const [elegido, setElegido] = useState(s.pdfs.find((p) => !p.una_columna)?.nombre ?? s.pdfs[0]?.nombre ?? '')
  const [menuMas, setMenuMas] = useState<HTMLElement | null>(null)
  // Guardar mientras se genera: se genera otra vez al terminar (lo último escrito entra al borrador).
  const otraVez = useRef(false)
  const [enEspera, setEnEspera] = useState(false)
  // Lo que tenía el informe cuando se generó el borrador que se ve: si cambió, el borrador quedó atrás.
  const huellaDe = (d: Datos) => JSON.stringify([d, s.fotos.filter((f) => f.datos.seleccion).map((f) => [f.codigo, f.datos])])
  const [huellaBorrador, setHuellaBorrador] = useState(() => huellaDe(s.informe))
  const atrasado = s.pdfs.length > 0 && huellaDe(inf) !== huellaBorrador

  const cargarAuto = useCallback(() => {
    api<Automaticos>(`/api/semanas/${s.id}/automaticos`).then(setAuto).catch(() => setAuto({}))
  }, [s.id])
  useEffect(() => cargarAuto(), [cargarAuto])
  useEffect(() => {
    // Lo que el servidor tiene ahora es la base; lo que se está escribiendo no se pisa (otra sección guardó).
    baseRef.current = s.informe
    versionRef.current = s.version
    if (!sucioRef.current) setInf(s.informe)
  }, [s.version, s.informe])
  useEffect(() => {
    if (!sucio) return
    const aviso = (e: BeforeUnloadEvent) => { e.preventDefault() }
    window.addEventListener('beforeunload', aviso)
    return () => window.removeEventListener('beforeunload', aviso)
  }, [sucio])
  useEffect(() => {
    const t = setInterval(() => setAhora(Date.now()), 60_000)
    return () => clearInterval(t)
  }, [])

  const programar = () => {
    if (temporizador.current) clearTimeout(temporizador.current)
    temporizador.current = setTimeout(() => void guardarRef.current(true), AUTO_MS)
  }
  const poner = (k: string, v: unknown) => {
    setInf((d) => ({ ...d, [k]: v }))
    setSucio(true)
    programar()
  }
  useEffect(() => () => { if (temporizador.current) clearTimeout(temporizador.current) }, [])

  /** Los textos que cambiaron respecto de lo último que dio el servidor. */
  const cambiadas = (d: Datos, base: Datos) => [...new Set([...Object.keys(d), ...Object.keys(base)])].filter((k) => !igual(d[k], base[k]))
  const ocupado = useRef(false)
  /** Guarda lo que cambió (sin compilar). true si quedó guardado o no había nada que guardar. */
  const guardar = async (auto = false, reintento = false): Promise<boolean> => {
    if (temporizador.current) clearTimeout(temporizador.current)
    if (ocupado.current || conflictoRef.current) return false
    const enviado = infRef.current
    const claves = cambiadas(enviado, baseRef.current)
    if (!claves.length) {
      setSucio(false)
      return true
    }
    ocupado.current = true
    setGuardando(true)
    const cuerpo = Object.fromEntries(claves.map((k) => [k, enviado[k] ?? null]))
    try {
      const r = await api<{ version: number }>(`/api/semanas/${s.id}`, { method: 'PUT', body: JSON.stringify({ version_base: versionRef.current, informe: cuerpo }) })
      baseRef.current = { ...baseRef.current, ...cuerpo }
      versionRef.current = r.version
      if (infRef.current === enviado) setSucio(false)
      else programar()
      setGuardadoEn(new Date())
      ocupado.current = false
      setGuardando(false)
      await recargar()
      return true
    } catch (e) {
      ocupado.current = false
      setGuardando(false)
      if (e instanceof ErrorApi && e.estado === 409 && !reintento) return resolverChoque(auto)
      avisar('error', e instanceof Error ? e.message : 'No se pudo guardar.')
      return false
    }
  }
  /** Otra persona guardó entretanto: se une a tres bandas; si los dos cambiaron lo mismo, se pregunta cuál queda. */
  const resolverChoque = async (auto: boolean): Promise<boolean> => {
    try {
      const fresca = await api<{ informe: Datos; version: number }>(`/api/semanas/${s.id}`)
      const { unido, choques } = unir(infRef.current, baseRef.current, fresca.informe)
      infRef.current = unido
      setInf(unido)
      baseRef.current = fresca.informe
      versionRef.current = fresca.version
      if (choques.length) {
        const c = { choques, suyo: fresca.informe }
        conflictoRef.current = c
        setConflicto(c)
        return false
      }
      return guardar(auto, true)
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo leer lo que guardó la otra persona.')
      return false
    }
  }
  const resolverConflicto = (quedarConLoMio: boolean) => {
    const c = conflictoRef.current
    if (!c) return
    if (!quedarConLoMio) {
      const d = c.choques.reduce<Datos>((acc, r) => ponerEn(acc, r, leer(c.suyo, r)), infRef.current)
      infRef.current = d
      setInf(d)
    }
    conflictoRef.current = null
    setConflicto(null)
    setTimeout(() => void guardarRef.current(false), 0)
  }
  const guardarRef = useRef(guardar)
  guardarRef.current = guardar

  const alGenerado = useCallback((pdf: string) => setElegido(pdf), [])
  const gen = useGeneracionInforme({
    s, recargar, avisar, puedeAprobar, faltan: s.pendientes.length, alGenerado, angosta,
    antes: () => (sucioRef.current ? guardarRef.current(true) : Promise.resolve(true)),
    alVersion: (v) => { versionRef.current = v },
    conCelular: inf.con_celular === true,
    // Activarla la genera en seguida (guarda y genera las dos); apagarla solo deja de generarla.
    alCelular: (activar) => {
      poner('con_celular', activar ? true : null)
      if (activar) setTimeout(() => void guardarYGenerarRef.current(), 0)
    },
    alListo: () => {
      cargarAuto()
      if (otraVez.current) {
        otraVez.current = false
        setEnEspera(false)
        setTimeout(() => void guardarYGenerarRef.current(), 0)
      }
    },
  })
  /** EL botón: guarda lo escrito y genera el borrador de dos columnas (el del celular sigue después, en el servidor). */
  const guardarYGenerar = async () => {
    if (!(await guardarRef.current(false))) return
    if (gen.enCurso) {
      otraVez.current = true
      setEnEspera(true)
      return
    }
    const huella = huellaDe(infRef.current)
    if (await gen.lanzar({ edicion: 'publica', columnas: inf.con_celular === true ? [2, 1] : [2], nueva_version: false })) setHuellaBorrador(huella)
    else if (!conflictoRef.current) {
      // Otra generación en curso (de otra pestaña): se reintenta al terminar.
      otraVez.current = true
      setEnEspera(true)
    }
  }
  const guardarYGenerarRef = useRef(guardarYGenerar)
  guardarYGenerarRef.current = guardarYGenerar
  // Ctrl+S (⌘S) guarda y genera, como el botón.
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault()
        void guardarYGenerarRef.current()
      }
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [])
  const actualizar = async () => {
    if (sucioRef.current) await guardarRef.current(true)
    else await recargar()
    cargarAuto()
  }
  const actualizarRef = useRef(actualizar)
  actualizarRef.current = actualizar

  // --- Lo que se controla de lo automático (lib/control.py del generador) -----------------------------------------------
  const titulosPropios = (inf.titulos as Record<string, string> | undefined) ?? {}
  const tituloAuto = (k: string) => auto.titulos_auto?.[k] ?? TITULOS[k] ?? k
  const ponerTitulo = (k: string) => (v: string | null) => {
    const t = { ...titulosPropios }
    if (v) t[k] = v
    else delete t[k]
    poner('titulos', Object.keys(t).length ? t : null)
  }
  const ocultos = new Set(lista(inf.ocultar))
  const ocultar = (k: string) => (si: boolean) => {
    const o = new Set(ocultos)
    if (si) o.add(k)
    else o.delete(k)
    poner('ocultar', o.size ? [...o] : null)
  }
  const titulo = (k: string, nivel: 'parte' | 'sub' = 'parte') => (
    <TituloParte auto={tituloAuto(k)} propio={titulosPropios[k]} alCambiar={ponerTitulo(k)} nivel={nivel} />
  )
  const cifrasPropias = (inf.cifras as Record<string, { etiqueta?: string; fuente?: string }> | undefined) ?? {}
  const ponerCifra = (clave: string, campo: 'etiqueta' | 'fuente', v: string) => {
    const c = { ...cifrasPropias, [clave]: { ...cifrasPropias[clave], [campo]: v || undefined } }
    if (!c[clave].etiqueta && !c[clave].fuente) delete c[clave]
    poner('cifras', Object.keys(c).length ? c : null)
  }

  const publicas = useMemo(
    () => s.fotos.filter((f) => f.datos.estado === 'publica' && f.datos.seleccion)
      .map((f) => ({ valor: f.codigo, etiqueta: `${f.codigo} · ${texto(f.datos.pie).slice(0, 60)}` })),
    [s.fotos],
  )
  const cita = (inf.cita_cierre as Datos | undefined) ?? {}
  const equipo = ((inf.equipo as { nombre?: string; rol?: string }[] | undefined) ?? []).map((r) => (r.rol ? `${r.nombre ?? ''} — ${r.rol}` : r.nombre ?? ''))
  const datosVista: Datos = { ...inf, equipo, cita_texto: cita.texto, cita_autor: cita.autor, cita_contexto: cita.contexto }
  const ponerVista = (k: string, v: unknown) => {
    if (k === 'equipo') {
      poner('equipo', lista(v).map((l) => {
        const [nombre, ...rol] = l.split(/\s+[—-]\s+/)
        return { nombre, rol: rol.join(' — ') }
      }))
    } else if (k.startsWith('cita_')) {
      poner('cita_cierre', { ...cita, [k.slice(5)]: v })
    } else poner(k, v)
  }
  const campos = (cs: Campo[]) => <CamposFila campos={cs} datos={datosVista} poner={ponerVista} pendientes={s.pendientes} rico />

  // --- Las partes, en el orden del PDF ----------------------------------------------------------------------------
  const portada: Campo[] = [
    { clave: 'titulo_portada', etiqueta: 'Título grande', tipo: 'lineas', ayuda: 'Un renglón por línea, como en la portada.' },
    { clave: 'ambito_texto', etiqueta: 'Ámbito, como se lee', tipo: 'texto', medio: true, ayuda: 'Sale de las provincias de la semana; también va en la ficha técnica.' },
    { clave: 'foto_portada', etiqueta: 'Foto de portada', tipo: 'opcion', medio: true, opciones: publicas, ayuda: publicas.length ? 'Horizontal. Vacía: la primera elegida.' : 'Elija fotos primero en «Fotos».' },
    { clave: 'portada_codigo', etiqueta: 'Texto de portada si aún no hay foto', tipo: 'texto' },
  ]
  const ficha: Campo[] = [
    { clave: 'titulo_documento', etiqueta: 'Documento', tipo: 'texto', ayuda: 'Automático; cámbielo solo si hace falta.' },
    { clave: 'periodo_texto', etiqueta: 'Periodo informado', tipo: 'texto', medio: true, ayuda: 'Sale de las fechas de la semana.' },
    { clave: 'fecha_documento', etiqueta: 'Fecha del documento', tipo: 'fecha', medio: true, ayuda: 'Al aprobar se pone la del día.' },
    { clave: 'equipo', etiqueta: 'Equipo', tipo: 'lineas', ayuda: 'Un nombre por línea; el informe no imprime cargos.' },
    { clave: 'fuentes', etiqueta: 'Fuentes', tipo: 'lineas', ayuda: 'Una por línea; salen unidas con punto y coma.' },
    { clave: 'pendientes', etiqueta: 'Notas de esta versión', tipo: 'lineas', ayuda: 'Solo salen en el borrador; vacías, no sale el bloque.' },
    { clave: 'titulo_corrido', etiqueta: 'Cabecera de las páginas', tipo: 'texto', ayuda: 'Arriba a la izquierda de cada página, en mayúsculas.' },
  ]
  const presentacion: Campo[] = [
    { clave: 'presentacion', etiqueta: 'Carta del diputado, en primera persona', tipo: 'area' },
    { clave: 'retrato_pie', etiqueta: 'Pie del retrato', tipo: 'texto', ayuda: 'Vacío: el nombre y el cargo del perfil de la entidad.' },
  ]
  const resumen: Campo[] = [{ clave: 'resumen', etiqueta: '', tipo: 'area', ayuda: 'Un párrafo: dónde, con quiénes, cuántos pedidos y qué se atenderá primero.' }]
  const marco: Campo[] = [{ clave: 'marco_normativo', etiqueta: '', tipo: 'area', ayuda: 'Qué es la Semana de Representación y qué norma la regula.' }]
  const balance1: Campo[] = [{ clave: 'analisis_intro', etiqueta: 'Introducción', tipo: 'area' }]
  const balance2: Campo[] = [{ clave: 'analisis_sectores', etiqueta: 'Por sectores', tipo: 'area' }]
  const grafico = auto.grafico
  const balanceGrafico: Campo[] = [
    { clave: 'grafico_balance', etiqueta: 'Gráfico', tipo: 'opcion', medio: true, opciones: GRAFICOS },
    { clave: 'foto_evidencia', etiqueta: 'Foto de evidencia', tipo: 'opcion', medio: true, opciones: publicas, ayuda: 'Vertical: infraestructura o evidencia. Su pie, en «Fotos».' },
    { clave: 'grafico_balance_titulo', etiqueta: 'Título del gráfico', tipo: 'texto', medio: true, ayuda: `Vacío: «${grafico?.titulo_auto ?? 'el del gráfico elegido'}».` },
    { clave: 'grafico_balance_fuente', etiqueta: 'Fuente del gráfico', tipo: 'texto', medio: true, ayuda: grafico ? `Vacía: «${grafico.fuente_auto}»` : 'Vacía: la del registro de la Semana.' },
  ]
  const balance3: Campo[] = [
    { clave: 'analisis_entidades', etiqueta: 'Por entidades', tipo: 'area' },
    { clave: 'analisis_prioridad', etiqueta: 'Por prioridad', tipo: 'area' },
  ]
  const compromisos1: Campo[] = [{ clave: 'seguimiento_intro', etiqueta: 'Qué se atenderá primero', tipo: 'area' }]
  const compromisos2: Campo[] = [{ clave: 'compromisos_prosa', etiqueta: 'Compromisos del diputado', tipo: 'area' }]
  const conclusiones: Campo[] = [{ clave: 'conclusiones', etiqueta: '', tipo: 'area' }]
  const agenda: Campo[] = [{ clave: 'recomendaciones', etiqueta: 'Acciones, una por línea', tipo: 'lineas', ayuda: 'Acciones del diputado hacia fuera. Vacía, no sale.' }]
  const citaCampos: Campo[] = [
    { clave: 'cita_texto', etiqueta: 'Cita de cierre', tipo: 'area' },
    { clave: 'cita_autor', etiqueta: 'Autor', tipo: 'texto', medio: true },
    { clave: 'cita_contexto', etiqueta: 'Contexto', tipo: 'texto', medio: true },
  ]
  const contraportada: Campo[] = [{ clave: 'nota_contraportada', etiqueta: 'Nota final', tipo: 'area', ayuda: 'Vacía: «Informe de la Semana de Representación elaborado por el despacho parlamentario…».' }]
  const interna: Campo[] = [
    { clave: 'criterio_competencia', etiqueta: 'Criterio de competencia', tipo: 'area' },
    { clave: 'pauta_prosa', etiqueta: 'Pauta de seguimiento', tipo: 'area' },
    { clave: 'metodologia', etiqueta: 'Metodología', tipo: 'area' },
    { clave: 'prioridad_explicacion', etiqueta: 'Cómo se propuso la prioridad', tipo: 'area' },
    { clave: 'ambito_descripcion', etiqueta: 'Ámbito: descripción', tipo: 'area' },
    { clave: 'matriz_intro', etiqueta: 'Matriz de pedidos: introducción', tipo: 'area' },
  ]

  // Crónicas: una por día del recorrido, unida por fecha (como lo hace el generador).
  const dias = diasDe(s)
  const cronicas = (inf.dias as Datos[] | undefined) ?? []
  const cronicaDe = (fecha: string) => cronicas.find((c) => texto(c.fecha) === fecha)
  const kickerDe = (i: number, fecha: string, ambito: string) => `Día ${i + 1} · ${conMayuscula(fechaLarga(fecha))}${ambito ? ` · ${ambito}` : ''}`
  const fotosDelDia = (fecha: string) => {
    const acts = new Set(s.actividades.filter((a) => a.datos.fecha === fecha).map((a) => a.codigo))
    return s.fotos.filter((f) => acts.has(texto(f.datos.actividad)) && f.datos.estado === 'publica')
      .map((f) => ({ valor: f.codigo, etiqueta: `${f.codigo} · ${texto(f.datos.pie).slice(0, 50)}` }))
  }
  const camposCronica = (fecha: string): Campo[] => {
    const disponibles = fotosDelDia(fecha)
    const galeriaAuto = auto.dias?.[fecha]?.galeria ?? []
    return [
      { clave: 'foto', etiqueta: 'Foto de apertura', tipo: 'opcion', medio: true, opciones: disponibles },
      { clave: 'foto_pie', etiqueta: 'Pie de la apertura', tipo: 'texto', medio: true, ayuda: 'Vacío: la foto sale sin pie.' },
      { clave: 'kicker', etiqueta: 'Antetítulo', tipo: 'texto', ayuda: 'También va arriba de cada página de la crónica.' },
      { clave: 'titular', etiqueta: 'Titular', tipo: 'texto', ayuda: `Vacío: «${auto.dias?.[fecha]?.titular_auto ?? 'Día N · fecha'}». Va también al índice.` },
      { clave: 'entrada', etiqueta: 'Entrada (una o dos frases)', tipo: 'area' },
      { clave: 'relato', etiqueta: 'Crónica', tipo: 'area', ayuda: '300 a 500 palabras: qué se vio, qué pidieron, qué se hará.' },
      { clave: 'foto_columna', etiqueta: 'Foto en la columna (opcional)', tipo: 'opcion', medio: true, opciones: disponibles },
      { clave: 'foto_columna_tras', etiqueta: 'Tras el párrafo n.º', tipo: 'numero', medio: true },
      { clave: 'foto_columna_pie', etiqueta: 'Pie de la foto en la columna', tipo: 'texto' },
      { clave: 'galeria', etiqueta: 'Galería (códigos de foto, en orden)', tipo: 'chips',
        ayuda: galeriaAuto.length && !idsGaleria(cronicaDe(fecha)?.galeria).length
          ? `Vacía: salen solas ${galeriaAuto.join(', ')}. Los pies, en «Fotos».`
          : disponibles.length ? `Públicas de este día: ${disponibles.map((o) => o.valor).join(', ')}. Los pies, en «Fotos».` : 'Este día aún no tiene fotos públicas (pestaña «Fotos»).' },
    ]
  }
  const ponerCronica = (fecha: string, i: number, ambito: string, k: string, v: unknown) => {
    const previa: Datos = cronicaDe(fecha) ?? { fecha, kicker: kickerDe(i, fecha, ambito) }
    let valor = v
    if (k === 'galeria') {
      const pies = Object.fromEntries(((previa.galeria as Galeria | undefined) ?? []).filter((x) => typeof x !== 'string').map((x) => [(x as { id: string }).id, x]))
      valor = lista(v).map((id) => pies[id] ?? id)
    }
    const nueva = { ...previa, [k]: valor }
    const otras = cronicas.filter((c) => texto(c.fecha) !== fecha)
    poner('dias', [...otras, nueva].sort((a, b) => texto(a.fecha).localeCompare(texto(b.fecha))))
  }

  const pendientes = s.pendientes
  const total = s.textos_total ?? pendientes.length
  const listos = Math.max(0, total - pendientes.length)
  const faltanEn = (cs: Campo[]) => cs.filter((c) => pendientes.includes(c.clave)).length
  const resumenDe = (...grupos: Campo[][]): Pick<SeccionIndice, 'detalle' | 'aviso'> => {
    const n = grupos.reduce((a, cs) => a + faltanEn(cs), 0)
    return n ? { detalle: `${n} por escribir`, aviso: true } : { detalle: 'listo' }
  }
  const sinSeguimiento = inf.seguimiento === false
  const isr = `ISR-${String(s.numero).padStart(2, '0')}`
  const cifras = auto.cifras ?? []

  const partes: (SeccionIndice & { contenido: ReactNode })[] = [
    { id: 'portada', texto: 'Portada', ...resumenDe(portada), contenido: (
      <>
        <TituloParte auto="Portada" />
        <SelectorPortada portadas={voc.portadas ?? []} valor={inf.portada} alCambiar={(v) => poner('portada', v)}
          hayFoto={Boolean(inf.foto_portada) || s.fotos.some((f) => f.datos.estado === 'publica' && f.datos.seleccion)} />
        {campos(portada)}
        <Origen>Antetítulo «Informe N.º {String(s.numero).padStart(2, '0')} · mes y año», institución, periodo, nombre y cargo: de la semana y del perfil de la entidad.</Origen>
      </>
    ) },
    { id: 'creditos', texto: 'Créditos', ...resumenDe(ficha), contenido: (
      <>
        <TituloParte auto="Créditos y ficha técnica" />
        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap', mb: 1 }}>
          {titulo('contenido', 'sub')}{titulo('ficha', 'sub')}{titulo('notas', 'sub')}
        </Box>
        {campos(ficha)}
        <Origen>Código y versión: {isr} · v{texto(inf.version) || '0.1'} · {texto(inf.estado) || 'borrador'} (lo fijan Guardar y Aprobar). El índice se arma solo con los títulos.</Origen>
        <Box sx={{ mt: 2 }}>
          <TextoAutomatico clave="registro_fotografico" etiqueta={titulosPropios.registro || tituloAuto('registro')} auto={auto.registro_auto}
            propio={texto(inf.registro_fotografico)} oculto={ocultos.has('registro')}
            alPropio={(v) => poner('registro_fotografico', v)} alOcultar={ocultar('registro')} />
        </Box>
      </>
    ) },
    { id: 'presentacion', texto: 'Presentación', ...resumenDe(presentacion), contenido: (
      <>
        {titulo('presentacion')}
        {campos(presentacion)}
        <Origen>Membrete y retrato: del perfil de la entidad.</Origen>
      </>
    ) },
    { id: 'resumen', texto: 'Resumen', ...resumenDe(resumen), contenido: (
      <>
        {titulo('resumen')}
        <Typography sx={{ fontSize: 13, fontWeight: 600, color: 'text.secondary', mb: 0.5 }}>Cifras</Typography>
        {cifras.length === 0 && <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>Se calculan al guardar el borrador.</Typography>}
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 1.5, mb: 1.5 }}>
          {cifras.map((c) => (
            <Box key={c.clave} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', minWidth: 0 }}>
              <Typography sx={{ fontSize: 24, fontWeight: 700, lineHeight: 1.1, minWidth: 48, textAlign: 'right', pt: 0.75 }}>{c.valor}</Typography>
              <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 0.75 }}>
                <TextField size="small" fullWidth multiline value={cifrasPropias[c.clave]?.etiqueta ?? ''} placeholder={c.etiqueta_auto}
                  onChange={(e) => ponerCifra(c.clave, 'etiqueta', e.target.value)} inputProps={{ 'aria-label': `Etiqueta de la cifra ${c.valor}` }} />
                <TextField size="small" fullWidth value={cifrasPropias[c.clave]?.fuente ?? ''} placeholder={`Fuente: ${c.fuente_auto}`}
                  onChange={(e) => ponerCifra(c.clave, 'fuente', e.target.value)} inputProps={{ 'aria-label': `Fuente de la cifra ${c.valor}` }}
                  sx={{ '& input': { fontSize: 13 } }} />
              </Box>
            </Box>
          ))}
        </Box>
        <TextField select size="small" label="Tercera cifra" value={texto(inf.cifra_resumen) || 'horas'} onChange={(e) => poner('cifra_resumen', e.target.value)} sx={{ minWidth: 240, mb: 1 }}>
          {CIFRAS.map((o) => <MenuItem key={o.valor} value={o.valor}>{o.etiqueta}</MenuItem>)}
        </TextField>
        <Origen accion="Ver actividades" alPulsar={() => irA('actividades')}>Los números salen de las actividades y los pedidos; las etiquetas se escriben aquí (vacías: las de siempre).</Origen>
        <Box sx={{ mt: 2 }}>{campos(resumen)}</Box>
        <Box sx={{ mt: 2 }}>
          {titulo('ruta', 'sub')}
          <ListaAutomatica etiqueta="Un renglón por día" oculto={ocultos.has('ruta')} alOcultar={ocultar('ruta')}
            origen={<Origen accion="Cambiar en Datos de la semana" alPulsar={() => irA('datos')}>El ámbito de cada día viene de «Datos de la semana»; los conteos, de las actividades.</Origen>}>
            {auto.ruta?.length ? auto.ruta.map((r) => <Box key={r.dia}><b>{r.dia}</b> · {r.ambito}. {r.detalle}</Box>) : null}
          </ListaAutomatica>
        </Box>
      </>
    ) },
    { id: 'marco', texto: 'Marco', ...resumenDe(marco), contenido: <>{titulo('marco')}{campos(marco)}</> },
    ...dias.map((d, i) => {
      const c = cronicaDe(d.fecha)
      const n = palabrasMd(c?.relato)
      const fuera = n > 0 && (n < 250 || n > 600)
      return {
        id: `dia-${d.fecha}`, texto: `Día ${i + 1}`,
        detalle: n ? `${n} palabras${texto(c?.titular) ? ` · ${texto(c?.titular)}` : ''}` : 'crónica por escribir',
        aviso: !n || fuera,
        contenido: (
          <>
            <TituloParte auto={`Día ${i + 1} · ${conMayuscula(fechaLarga(d.fecha))}${d.ambito ? ` · ${d.ambito}` : ''}`}
              pagina={fuera ? <Box component="span" sx={{ color: 'warning.dark' }}>la crónica pide 300 a 500 palabras</Box> : undefined} />
            <CamposFila campos={camposCronica(d.fecha)} prefijo={`cronica-${d.fecha}:`} rico
              datos={{ ...(c ?? { kicker: kickerDe(i, d.fecha, d.ambito) }), galeria: idsGaleria(c?.galeria) }}
              poner={(k, v) => ponerCronica(d.fecha, i, d.ambito, k, v)} />
            {i === 0 && <Box sx={{ mt: 1.5 }}>{titulo('galeria', 'sub')}<Origen>Título de la galería de cada día (el mismo en todos).</Origen></Box>}
          </>
        ),
      }
    }),
    { id: 'balance', texto: 'Balance', ...resumenDe(balance1, balance2, balance3), contenido: (
      <>
        {titulo('balance')}
        {campos(balance1)}
        <Box sx={{ my: 2 }}>
          <TextoAutomatico clave="balance_dato" etiqueta="Párrafo de datos" auto={auto.balance_dato_auto} propio={texto(inf.balance_dato)}
            oculto={ocultos.has('balance_dato')} alPropio={(v) => poner('balance_dato', v)} alOcultar={ocultar('balance_dato')}
            sinCalcular="Se calcula de los pedidos y las actividades al guardar el borrador." />
        </Box>
        {campos(balance2)}
        <Box sx={{ mt: 2 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 0.5 }}>
            <Typography sx={{ fontSize: 13, fontWeight: 600, color: 'text.secondary' }}>Gráfico y foto</Typography>
            <Box sx={{ flex: 1 }} />
            <Button size="small" color="inherit" onClick={() => ocultar('grafico')(!ocultos.has('grafico'))} sx={{ py: 0, minHeight: 24, fontSize: 13, textTransform: 'none' }}>
              {ocultos.has('grafico') ? 'Volver a poner el gráfico' : 'Quitar el gráfico del PDF'}
            </Button>
          </Box>
          {campos(balanceGrafico)}
        </Box>
        <Box sx={{ mt: 2 }}>{campos(balance3)}</Box>
      </>
    ) },
    { id: 'compromisos', texto: 'Compromisos', ...(sinSeguimiento ? { detalle: 'no sale en el PDF' } : resumenDe(compromisos1, compromisos2)), contenido: (
      <>
        {titulo('seguimiento')}
        <FormControlLabel sx={{ mb: 1 }} label={<Typography variant="body2">Esta parte sale en el informe</Typography>}
          control={<Switch size="small" checked={!sinSeguimiento} onChange={(e) => poner('seguimiento', e.target.checked ? null : false)} />} />
        <Box sx={{ opacity: sinSeguimiento ? 0.5 : 1 }}>
          {campos(compromisos1)}
          <Box sx={{ my: 2 }}>
            {titulo('urgentes', 'sub')}
            <ListaAutomatica etiqueta="Los pedidos con prioridad urgente" oculto={ocultos.has('urgentes')} alOcultar={ocultar('urgentes')}
              vacia={auto.urgentes ? 'Ningún pedido urgente: la lista no sale.' : undefined}
              origen={<Origen accion="Cambiar en Pedidos" alPulsar={() => irA('pedidos')}>Salen de los pedidos marcados «urgente».</Origen>}>
              {auto.urgentes?.length ? auto.urgentes.map((p) => <Box key={p.id}><b>{p.id}</b> · {p.pedido} <Box component="span" sx={{ color: 'text.disabled' }}>{p.entidades}</Box></Box>) : null}
            </ListaAutomatica>
          </Box>
          {campos(compromisos2)}
        </Box>
      </>
    ) },
    { id: 'conclusiones', texto: 'Conclusiones', ...resumenDe(conclusiones, agenda, citaCampos), contenido: (
      <>
        {titulo('conclusiones')}
        {campos(conclusiones)}
        <Box sx={{ mt: 2 }}>{titulo('agenda', 'sub')}{campos(agenda)}</Box>
        <Box sx={{ mt: 2 }}>{campos(citaCampos)}</Box>
      </>
    ) },
    { id: 'contraportada', texto: 'Contraportada', ...resumenDe(contraportada), contenido: (
      <>
        <TituloParte auto="Contraportada" />
        {campos(contraportada)}
        <Origen>Retrato, nombre, cargo, dirección, correo y celular: del perfil de la entidad.</Origen>
      </>
    ) },
    { id: 'interna', texto: 'Edición interna', ...resumenDe(interna), contenido: (
      <>
        <TituloParte auto="Edición interna" pagina="no sale en la pública" />
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>El documento de trabajo de la entidad: fichas por día, matriz de pedidos y anexos (en «⋮»).</Typography>
        {campos(interna)}
      </>
    ) },
  ]
  const firmaIndice = partes.map((p) => `${p.id}|${p.texto}|${p.detalle}|${p.aviso}`).join('§')
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const indice: SeccionIndice[] = useMemo(() => partes.map(({ id, texto: t, detalle, aviso }) => ({ id, texto: t, detalle, aviso })), [firmaIndice])

  const siguientePendiente = () => {
    if (angosta) setVistaMovil('redactar')
    setTimeout(() => {
      const todos = Array.from(formRef.current?.querySelectorAll<HTMLElement>('[data-pendiente="si"]') ?? [])
      if (!todos.length) return
      const i = todos.findIndex((e) => e.id === ultimoPendiente.current)
      const destino = todos[(i + 1) % todos.length]
      ultimoPendiente.current = destino.id
      destino.scrollIntoView({ behavior: 'smooth', block: 'center' })
      destino.classList.add('resaltado')
      setTimeout(() => destino.classList.remove('resaltado'), 1600)
      destino.querySelector<HTMLElement>('textarea, input, [contenteditable="true"]')?.focus({ preventScroll: true })
    }, angosta ? 60 : 0)
  }

  // --- La barra de la página: UN botón, Guardar (guarda y genera el borrador); lo demás en «⋮» ----------------------
  const generando = gen.enCurso
  const etiquetaGuardar = guardando ? 'Guardando…' : generando ? (celular ? `${gen.segundos} s` : `Generando borrador… ${gen.segundos} s`) : 'Guardar'
  const acciones = (
    <>
      <Tooltip title="Guarda y genera el borrador (Ctrl+S). Lo escrito también se guarda solo al dejar de escribir.">
        <span style={{ flexShrink: 0 }}>
          <Button variant="contained" onClick={() => void guardarYGenerarRef.current()} disabled={guardando || conflicto !== null}
            startIcon={guardando || generando ? <CircularProgress size={16} color="inherit" thickness={5} /> : <SaveIcon />}
            sx={{ flexShrink: 0, whiteSpace: 'nowrap', '&.Mui-disabled': { color: 'text.primary' } }}>
            {etiquetaGuardar}
          </Button>
        </span>
      </Tooltip>
      <BotonActualizar alActualizar={() => actualizarRef.current()} etiqueta="Actualizar: traer lo guardado por otros" color="inherit" />
    </>
  )
  const accionesFijas = (
    <>
      <Tooltip title="Más: edición interna, nueva versión, aprobar, oficio de presentación">
        <IconButton color="inherit" onClick={(e) => setMenuMas(e.currentTarget)} aria-label="Más acciones del informe" sx={{ flexShrink: 0 }}>
          <MoreVertIcon />
        </IconButton>
      </Tooltip>
      <Menu anchorEl={menuMas} open={menuMas !== null} onClose={() => setMenuMas(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }} transformOrigin={{ vertical: 'top', horizontal: 'right' }}>
        {gen.opciones.map((o) => (
          <MenuItem key={o.etiqueta} disabled={gen.enCurso} onClick={() => { setMenuMas(null); o.alPulsar() }}>
            <ListItemIcon>{o.icono}</ListItemIcon>
            <ListItemText primary={o.etiqueta} secondary={o.secundario} />
          </MenuItem>
        ))}
      </Menu>
    </>
  )
  const ponerBarraRef = useRef(ponerBarra)
  ponerBarraRef.current = ponerBarra
  const firmaBarra = [guardando, conflicto !== null, celular, generando, gen.segundos, menuMas !== null,
    gen.opciones.map((o) => o.etiqueta).join('|'), s.version, texto(s.informe.version), texto(s.informe.estado)].join('§')
  useEffect(() => {
    ponerBarraRef.current?.({ acciones, accionesFijas })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [firmaBarra])
  useEffect(() => () => ponerBarraRef.current?.(null), [])

  // --- La línea de estado ---------------------------------------------------------------------------------------
  const editado = s.editado?.en ? s.editado : null
  const estadoGuardado = conflicto ? 'Sin guardar: elija qué versión queda'
    : guardando ? 'Guardando…'
      : generando ? `Generando el borrador… ${gen.segundos} s${enEspera ? ' · después, otra vez con lo último' : ''}`
        : sucio ? 'Sin guardar · se guarda solo al dejar de escribir'
          : gen.celular === 'en_curso' ? 'Borrador listo · el del celular, en camino'
            : guardadoEn ? `Guardado ${guardadoEn.toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit' })}` : 'Todo guardado'
  const lineaEstado = (
    <Box sx={{ mb: 1 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', columnGap: 1.5, rowGap: 0.25, flexWrap: 'wrap', minHeight: 30 }}>
        <Box sx={{ order: 1 }}><RotuloInforme {...gen.rotulo} /></Box>
        {editado && (
          <Tooltip title={new Date(editado.en!).toLocaleString('es-PE')}>
            <Box component="span" sx={{ order: { xs: 5, sm: 2 }, ml: { xs: 'auto', sm: 0 }, display: 'inline-flex', alignItems: 'center', gap: 0.5, fontSize: 13, color: 'text.secondary', whiteSpace: 'nowrap' }}>
              <HistoryIcon sx={{ fontSize: 16 }} />
              {celular ? '' : 'Última edición'}{editado.por ? `${celular ? '' : ': '}${editado.por.split(' ')[0]}` : ''}, {haceCuanto(editado.en!, ahora)}
            </Box>
          </Tooltip>
        )}
        <Box sx={{ order: { xs: 4, sm: 3 }, display: 'inline-flex', alignItems: 'center', gap: 0.25 }}>
          <Typography component="span" sx={{ fontSize: 13, color: pendientes.length ? 'text.secondary' : 'success.main', whiteSpace: 'nowrap' }}>
            {pendientes.length ? `${listos} de ${total} listos` : 'Textos completos: se puede aprobar'}
          </Typography>
          {pendientes.length > 0 && (
            <Button size="small" endIcon={<ArrowDownwardIcon sx={{ fontSize: '14px !important' }} />} onClick={siguientePendiente}
              sx={{ py: 0, minHeight: 24, fontSize: 13, textTransform: 'none', whiteSpace: 'nowrap' }}>
              Siguiente pendiente
            </Button>
          )}
        </Box>
        <Box sx={{ order: { xs: 3, sm: 4 }, flex: { xs: '0 0 100%', sm: 1 }, height: { xs: 0, sm: 'auto' } }} />
        <Typography component="span" sx={{ order: { xs: 2, sm: 5 }, ml: { xs: 'auto', sm: 0 }, fontSize: 13, color: conflicto ? 'warning.dark' : 'text.secondary', whiteSpace: 'nowrap' }}>
          {celular && sucio && !guardando && !conflicto && !generando ? 'Sin guardar' : estadoGuardado}
        </Typography>
      </Box>
      <LinearProgress variant={generando ? 'indeterminate' : 'determinate'} value={total ? (listos / total) * 100 : 0}
        color={pendientes.length ? 'primary' : 'success'} sx={{ height: 2, borderRadius: 1, bgcolor: 'divider', mt: 0.5 }} />
    </Box>
  )
  const nombreRuta = (r: Ruta) => r[0] === 'dias' ? `${r[2]} del ${fechaLarga(r[1])}` : `«${r.join(' · ').replace(/_/g, ' ')}»`
  const avisoConflicto = conflicto && (
    <Alert severity="warning" sx={{ mb: 1.5 }}
      action={(
        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
          <Button size="small" variant="contained" color="warning" onClick={() => resolverConflicto(true)}>Quedarme con lo mío</Button>
          <Button size="small" color="inherit" onClick={() => resolverConflicto(false)}>Traer lo suyo</Button>
        </Box>
      )}>
      <b>Otra persona cambió también {conflicto.choques.length === 1 ? 'este texto' : 'estos textos'}:</b>{' '}
      {conflicto.choques.map(nombreRuta).join(', ')}. Lo demás ya se unió.
    </Alert>
  )
  const errorCelular = gen.celular === 'error' && (
    <Alert severity="info" sx={{ mb: 1 }}>El borrador está listo; el del celular no se pudo generar. Se intentará en el próximo guardado.</Alert>
  )

  const anclaje = { scrollMarginTop: angosta ? ALTO_CONMUTADOR + ALTO_TIRA + 8 : 8 }
  const formulario = (
    <Box ref={formRef} sx={{ minWidth: 0, pb: 4 }}>
      {partes.map((p, i) => (
        <Box key={p.id} id={`sec-${p.id}`} component="section" sx={{ ...anclaje, pt: i ? 3 : 0, mt: i ? 3 : 0, borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
          {p.contenido}
        </Box>
      ))}
    </Box>
  )

  // --- El visor: siempre el borrador (o la versión elegida) ------------------------------------------------------
  const generado = s.pdfs.find((p) => p.nombre === elegido) ?? s.pdfs.find((p) => !p.una_columna) ?? s.pdfs[0]
  const ruta = generado ? `/api/informes-sr/${encodeURIComponent(s.carpeta)}/${encodeURIComponent(generado.nombre)}` : ''
  const visor = (
    <Paper variant="outlined" sx={{ borderRadius: 2, borderColor: PALETA.borde, display: 'flex', flexDirection: 'column', minWidth: 0,
      height: angosta ? { xs: `calc(100dvh - ${ALTO_CONMUTADOR + 190}px)`, sm: `calc(100dvh - ${ALTO_CONMUTADOR + 150}px)` } : '100%' }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, px: 1.25, py: 0.75, borderBottom: '1px solid', borderColor: 'divider', flexWrap: 'wrap', minHeight: 44 }}>
        {s.pdfs.length > 1 ? (
          <TextField select size="small" value={generado?.nombre ?? ''} onChange={(e) => setElegido(e.target.value)}
            sx={{ minWidth: 0, flex: '0 1 240px', '& .MuiInputBase-input': { py: 0.5, fontSize: 13 } }}>
            {s.pdfs.map((p) => <MenuItem key={p.nombre} value={p.nombre}>v{p.version}{p.una_columna ? ' · celular' : ''} · {p.estado}</MenuItem>)}
          </TextField>
        ) : (
          <Typography variant="caption" color="text.secondary">{generado ? `v${generado.version} · ${generado.estado}` : 'Sin borrador todavía'}</Typography>
        )}
        <Box sx={{ flex: 1 }} />
        {generando ? (
          <Typography variant="caption" color="text.secondary">Generando el borrador… {gen.segundos} s</Typography>
        ) : atrasado && !sucio ? (
          <Button size="small" color="warning" onClick={() => void guardarYGenerarRef.current()} sx={{ py: 0, minHeight: 24, fontSize: 13, textTransform: 'none' }}>
            Sin los últimos cambios: generar
          </Button>
        ) : null}
      </Box>
      {generando && <LinearProgress sx={{ height: 2 }} />}
      <Box sx={{ p: 1, flex: 1, minHeight: 0 }}>
        <VisorPdf
          ruta={ruta}
          version={generado?.nombre}
          alto="100%"
          nombre={generado?.nombre ?? `${isr}_borrador.pdf`}
          archivos={archivosSemana(s.carpeta, s.pdfs)}
          claveInicial={generado?.nombre ?? ''}
          vacio={generando
            ? <EstadoVacio icono={<CircularProgress size={32} />} titulo="Generando el borrador…" texto="Puede seguir escribiendo." />
            : <EstadoVacio icono={<PictureAsPdfOutlinedIcon />} titulo="Todavía no hay borrador" texto="«Guardar» lo genera. No numera ni aprueba."
                accion={<Button variant="outlined" size="small" onClick={() => void guardarYGenerarRef.current()}>Guardar y generar</Button>} />}
        />
      </Box>
    </Paper>
  )

  if (!angosta) {
    return (
      <Box sx={{ display: 'flex', flexDirection: 'column', height: ALTO_PESTANA, minHeight: 480 }}>
        {lineaEstado}
        {gen.avisos}
        {errorCelular}
        {avisoConflicto}
        <Box sx={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: 2 }}>
          <Box ref={setColumna} data-desplaza sx={{ minWidth: 0, overflowY: 'auto', pr: 1 }}>
            <Box sx={{ display: 'grid', gridTemplateColumns: `${carrilRecogido ? ANCHO_CARRIL_RECOGIDO : '148px'} minmax(0, 1fr)`, gap: carrilRecogido ? 1 : 2, alignItems: 'start' }}>
              <Box sx={{ alignSelf: 'stretch' }}><IndiceSecciones secciones={indice} contenedor={columna} fijo vertical recogido={carrilRecogido} alRecoger={alternarCarril} /></Box>
              {formulario}
            </Box>
          </Box>
          <Box sx={{ minWidth: 0, minHeight: 0 }}>{visor}</Box>
        </Box>
        {gen.dialogo}
      </Box>
    )
  }
  return (
    <Box sx={{ '--alto-fijo': `${ALTO_CONMUTADOR + ALTO_TIRA}px` }}>
      {lineaEstado}
      {gen.avisos}
      {errorCelular}
      {avisoConflicto}
      <Box sx={{ position: 'sticky', top: 0, zIndex: 6, height: ALTO_CONMUTADOR, display: 'flex', alignItems: 'center', mx: { xs: -1.5, sm: -2.5 }, px: { xs: 1.5, sm: 2.5 }, bgcolor: 'background.paper', borderBottom: '1px solid', borderColor: 'divider' }}>
        <ToggleButtonGroup exclusive fullWidth size="small" color="primary" value={vistaMovil} aria-label="Qué mostrar"
          onChange={(_, v: 'redactar' | 'pdf' | null) => { if (v) { setVistaMovil(v); window.scrollTo({ top: 0 }) } }}>
          <ToggleButton value="redactar" sx={{ gap: 0.75, textTransform: 'none', fontWeight: 600 }}>
            <EditNoteIcon fontSize="small" /> Redactar
            {sucio && <Box component="span" title="Hay cambios sin guardar" sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: 'warning.main' }} />}
          </ToggleButton>
          <ToggleButton value="pdf" sx={{ gap: 0.75, textTransform: 'none', fontWeight: 600 }}>
            <PictureAsPdfOutlinedIcon fontSize="small" /> Vista PDF
            {(generando || atrasado) && <Box component="span" title={generando ? 'Generando el borrador' : 'El borrador no tiene los últimos cambios'} sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: 'warning.main' }} />}
          </ToggleButton>
        </ToggleButtonGroup>
      </Box>
      <Box sx={{ display: vistaMovil === 'redactar' ? 'block' : 'none' }}>
        <Box sx={{ position: 'sticky', top: ALTO_CONMUTADOR, zIndex: 5, mx: { xs: -1.5, sm: -2.5 }, px: { xs: 0.5, sm: 1.5 }, bgcolor: PALETA.fondo }}>
          <IndiceSecciones secciones={indice} contenedor={null} fijo={false} margen={ALTO_CONMUTADOR + ALTO_TIRA + 24} />
        </Box>
        {formulario}
      </Box>
      <Box sx={{ display: vistaMovil === 'pdf' ? 'block' : 'none', pt: 1 }}>{visor}</Box>
      {gen.dialogo}
    </Box>
  )
}
