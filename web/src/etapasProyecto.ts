/**
 * LAS ETAPAS DE UN PROYECTO DE LEY, en puro (2026-12-13): lo que comparten el tablero de la lista y la línea de etapas
 * de la ficha. Las etapas no se inventan aquí: son los estados del servidor (`servicios/proyectos.py::ESTADOS_PROYECTO`),
 * en su orden. Este módulo dice en qué tramo cae cada una, a cuál se puede pasar una tarjeta arrastrándola, cómo se ve
 * el camino de un proyecto como pasos y en qué fecha entró a cada etapa (leída de su bitácora).
 * Pruebas en `pruebas/etapasProyecto.test.ts`.
 */
import type { Etapa } from './flujo'

/** El camino, en orden. Las dos últimas no son un paso más: cierran el proyecto desde cualquier punto. */
export const CAMINO = [
  'idea', 'en_elaboracion', 'en_revision', 'listo_para_presentar',
  'presentado', 'en_comision', 'dictaminado', 'en_pleno', 'aprobado', 'ley_publicada',
] as const
export const CIERRES = ['archivado', 'retirado'] as const
export const ETAPAS_TABLERO: string[] = [...CAMINO, ...CIERRES]

/** El nombre en una palabra, para la línea de la ficha (el completo va en el `title`). */
export const NOMBRE_CORTO_ETAPA: Record<string, string> = {
  idea: 'Idea', en_elaboracion: 'Elaboración', en_revision: 'Revisión', listo_para_presentar: 'Listo',
  presentado: 'Presentado', en_comision: 'Comisión', dictaminado: 'Dictamen', en_pleno: 'Pleno',
  aprobado: 'Aprobado', ley_publicada: 'Ley', archivado: 'Archivado', retirado: 'Retirado',
}

export type Tramo = 'despacho' | 'congreso' | 'ley' | 'cerrado'
export const TRAMOS: { v: Tramo; t: string; ayuda: string }[] = [
  { v: 'despacho', t: 'En el despacho', ayuda: 'De la idea a listo para presentar.' },
  { v: 'congreso', t: 'En el Congreso', ayuda: 'Presentados, en comisión, con dictamen o en el Pleno.' },
  { v: 'ley', t: 'Aprobados', ayuda: 'Aprobados por el Pleno o ya publicados como ley.' },
  { v: 'cerrado', t: 'Cerrados', ayuda: 'Archivados o retirados.' },
]

export function tramoDe(estado: string): Tramo {
  if (estado === 'archivado' || estado === 'retirado') return 'cerrado'
  if (estado === 'aprobado' || estado === 'ley_publicada') return 'ley'
  const i = (CAMINO as readonly string[]).indexOf(estado)
  return i >= 4 ? 'congreso' : 'despacho'
}

/** Ya salió de la entidad (el servidor: `ESTADOS_PRESENTADO`). */
export const yaPresentado = (estado: string): boolean => { const t = tramoDe(estado); return t === 'congreso' || t === 'ley' }

/**
 * Por qué una tarjeta no pasa a `destino` arrastrándola ('' si pasa). La API admite cualquier cambio de estado; el
 * tablero se niega a uno solo: presentar. Al pasar de la entidad a una etapa del Congreso el servidor fija la fecha del
 * proyecto y cierra la fase de presentación, y eso no tiene «Deshacer»: se registra en la ficha, con su número y fecha.
 */
export function motivoDeNoMover(origen: string, destino: string): string {
  if (origen === destino) return 'Ya está en esta etapa.'
  if (!ETAPAS_TABLERO.includes(destino)) return 'Etapa desconocida.'
  if (!yaPresentado(origen) && yaPresentado(destino)) return 'La presentación se registra en la ficha, con su número y fecha.'
  return ''
}

export const destinosDe = (origen: string): string[] => ETAPAS_TABLERO.filter((d) => !motivoDeNoMover(origen, d))

// Como nombra el servidor cada estado en la bitácora (`servicios/proyectos.py::ETIQUETA`), para leer «A → B».
const EN_BITACORA: Record<string, string> = {
  idea: 'idea', 'en elaboración': 'en_elaboracion', 'en revisión': 'en_revision', 'lista para presentar': 'listo_para_presentar',
  presentado: 'presentado', 'en comisión': 'en_comision', dictaminado: 'dictaminado', 'en el pleno': 'en_pleno',
  aprobado: 'aprobado', 'ley publicada': 'ley_publicada', archivado: 'archivado', retirado: 'retirado',
}

export interface Movimiento { tipo: string; texto: string; creado_en: string }

/** Cuándo entró el proyecto a cada etapa (la última vez), según su bitácora; y desde cuál llegó a la de ahora. */
export function fechasDeEtapas(actividad: Movimiento[]): { fechas: Record<string, string>; anterior: string } {
  const fechas: Record<string, string> = {}
  let anterior = ''
  let ultima = ''
  for (const a of actividad) {
    if (a.tipo !== 'estado') continue
    const m = /:\s*(.+?)\s*→\s*(.+?)\.?\s*$/.exec(a.texto)
    if (!m) continue
    const de = EN_BITACORA[m[1].toLowerCase()]
    const a2 = EN_BITACORA[m[2].toLowerCase()]
    if (!a2) continue
    if (!fechas[a2] || a.creado_en > fechas[a2]) fechas[a2] = a.creado_en
    if (a.creado_en >= ultima) { ultima = a.creado_en; anterior = de ?? '' }
  }
  return { fechas, anterior }
}

const diaLargo = (iso: string): string => {
  const d = new Date(iso.length === 10 ? `${iso}T12:00:00` : iso)
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString('es-PE', { day: 'numeric', month: 'long', year: 'numeric' })
}

/**
 * El camino de un proyecto como pasos de la línea (`LineaPasos`): lo recorrido, hecho; la etapa de ahora, actual; lo
 * que falta, pendiente. Un proyecto archivado o retirado muestra hasta dónde llegó (`anterior`, de la bitácora) y, al
 * final, su cierre como el paso de ahora.
 */
export function pasosDeEtapas(estado: string, etiquetas: Record<string, string>, opciones: {
  fechas?: Record<string, string>; anterior?: string; fechaPresentacion?: string
} = {}): Etapa[] {
  const cerrado = (CIERRES as readonly string[]).includes(estado)
  const hasta = (CAMINO as readonly string[]).indexOf(cerrado ? opciones.anterior ?? '' : estado)
  const fechas = { ...(opciones.fechas ?? {}) }
  // La presentación tiene su fecha oficial en el proyecto: manda sobre la de la bitácora.
  if (opciones.fechaPresentacion && hasta >= 4) fechas.presentado = opciones.fechaPresentacion
  const paso = (clave: string, i: number, hecho: boolean, actual: boolean): Etapa => {
    const nombre = etiquetas[clave] ?? clave
    const dia = fechas[clave] ? diaLargo(fechas[clave]) : ''
    const va = actual ? 'es la etapa de ahora' : hecho ? 'recorrida' : 'pendiente'
    return { clave, titulo: nombre, accion: '', orden: i + 1, hecho, actual, ayuda: `${nombre}: ${va}${dia ? `, desde el ${dia}` : ''}.` }
  }
  const pasos = CAMINO.map((c, i) => paso(c, i, cerrado ? i <= hasta : i < hasta, !cerrado && i === hasta))
  if (cerrado) pasos.push(paso(estado, CAMINO.length, false, true))
  return pasos
}

/** La línea de contexto de la lista: «6 proyectos · 4 en el despacho · 2 en el Congreso». */
export function contextoDeLista(estados: string[]): string {
  const n = estados.length
  if (!n) return ''
  const partes = [`${n} ${n === 1 ? 'proyecto' : 'proyectos'}`]
  const dicho: Record<Tramo, [string, string]> = {
    despacho: ['en el despacho', 'en el despacho'], congreso: ['en el Congreso', 'en el Congreso'],
    ley: ['aprobado', 'aprobados'], cerrado: ['cerrado', 'cerrados'],
  }
  for (const t of TRAMOS) {
    const k = estados.filter((e) => tramoDe(e) === t.v).length
    if (k) partes.push(`${k} ${dicho[t.v][k === 1 ? 0 : 1]}`)
  }
  return partes.join(' · ')
}
