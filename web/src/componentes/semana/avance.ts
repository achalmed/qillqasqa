/**
 * EL AVANCE DE UNA SEMANA (2026-12-13): por dónde va su informe, cuánto lleva y dónde estuvo. Todo sale de lo que la
 * semana ya trae (`GET /api/semanas/{id}`) o de lo que la lista ya carga (`GET /api/semanas`): aquí no se pide nada.
 *
 *   · `pasosDeSemana`: los pasos reales del informe, en el orden del trabajo (datos, actividades, pedidos, fotos,
 *     textos, borrador, aprobado), para la línea de pasos común (`LineaPasos`); la ayuda de cada uno dice qué falta.
 *   · `cifrasDeSemana`: lo que cuentan los anillos; cada cifra es la misma que la de su sección.
 *   · `provinciasDe`: las actividades por provincia, de más a menos; lo que no la trae queda en «Sin provincia», para
 *     que los puntos sumen siempre el total de actividades.
 *   · `avanceDeLista`: cuánto del informe está hecho con lo poco que trae la lista (sin fotos ni textos).
 *
 * Puro y probado en `pruebas/avanceSemana.test.ts`.
 */
import type { Etapa } from '../../flujo'
import type { Fila, SemanaDetalle } from './modelo'

const t = (v: unknown): string => (v === null || v === undefined ? '' : String(v).trim())
const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`

/** A qué sección de la semana lleva cada paso (las pestañas de `SemanaSR`). */
export const SECCION_DE_PASO: Record<string, 'datos' | 'actividades' | 'pedidos' | 'fotos' | 'textos'> = {
  datos: 'datos', actividades: 'actividades', pedidos: 'pedidos', fotos: 'fotos', textos: 'textos', borrador: 'textos', aprobado: 'textos',
}

export const SIN_PROVINCIA = ''

const APROBADOS = ['aprobado', 'hecho', 'publicado']
/** Un pedido atendido: ya tiene respuesta o se cerró. */
const ATENDIDOS = ['respondido', 'cerrado']

export interface CifrasSemana {
  actividades: number
  /** Las que tienen al menos una foto. */
  conFoto: number
  /** Las que quedaron fuera del informe (excluidas desde la agenda). */
  excluidas: number
  sinProvincia: number
  pedidos: number
  atendidos: number
  /** Registrados y aún sin derivar. */
  porDerivar: number
  fotos: number
  porRevisar: number
  /** Fotos cuya actividad no existe: no llegan al informe. */
  sinActividad: number
  textos: number
  textosListos: number
  provincias: number
}

export function cifrasDeSemana(s: Pick<SemanaDetalle, 'actividades' | 'pedidos' | 'fotos' | 'pendientes' | 'textos_total'>): CifrasSemana {
  const codigos = new Set(s.actividades.map((a) => a.codigo))
  const conFotos = new Set(s.fotos.map((f) => t(f.datos.actividad)).filter((c) => codigos.has(c)))
  const textos = Math.max(s.textos_total ?? 0, s.pendientes.length)
  return {
    actividades: s.actividades.length,
    conFoto: conFotos.size,
    excluidas: s.actividades.filter((a) => a.datos.excluida).length,
    sinProvincia: s.actividades.filter((a) => !t(a.datos.provincia)).length,
    pedidos: s.pedidos.length,
    atendidos: s.pedidos.filter((p) => ATENDIDOS.includes(t(p.datos.estado))).length,
    porDerivar: s.pedidos.filter((p) => t(p.datos.estado) === 'registrado').length,
    fotos: s.fotos.length,
    porRevisar: s.fotos.filter((f) => f.datos.estado === 'revisar').length,
    sinActividad: s.fotos.filter((f) => !codigos.has(t(f.datos.actividad))).length,
    textos,
    textosListos: textos - s.pendientes.length,
    provincias: provinciasDe(s.actividades).filter((p) => p.clave !== SIN_PROVINCIA).length,
  }
}

export interface ProvinciaSemana {
  /** El nombre tal como se compara («huanta»); '' = sin provincia. */
  clave: string
  nombre: string
  n: number
  distritos: string[]
}

/** La clave con que se agrupa una provincia: sin tildes ni mayúsculas («Huamanga» = «huamanga »). */
export const claveProvincia = (v: unknown): string =>
  t(v).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ')

/** Las actividades por provincia, de más a menos (empate, por nombre); «Sin provincia» va al final. */
export function provinciasDe(actividades: Fila[]): ProvinciaSemana[] {
  const m = new Map<string, ProvinciaSemana>()
  for (const a of actividades) {
    const clave = claveProvincia(a.datos.provincia)
    const p = m.get(clave) ?? { clave, nombre: clave ? t(a.datos.provincia) : 'Sin provincia', n: 0, distritos: [] }
    p.n += 1
    const d = t(a.datos.distrito)
    if (d && !p.distritos.some((x) => claveProvincia(x) === claveProvincia(d))) p.distritos.push(d)
    m.set(clave, p)
  }
  return [...m.values()].sort((a, b) =>
    Number(a.clave === SIN_PROVINCIA) - Number(b.clave === SIN_PROVINCIA) || b.n - a.n || a.nombre.localeCompare(b.nombre, 'es'))
}

/** Los pasos del informe de una semana, para `LineaPasos`. El paso de ahora es el primero que falta y no es opcional. */
export function pasosDeSemana(s: SemanaDetalle): Etapa[] {
  const c = cifrasDeSemana(s)
  const periodo = (s.expediente.periodo ?? {}) as { inicio?: unknown; fin?: unknown }
  const dias = ((s.resto.actividades?.dias as unknown[] | undefined) ?? []).length
  const porRevisarAgenda = s.agenda?.por_revisar.length ?? 0
  const estado = t(s.informe.estado) || 'borrador'
  const aprobado = APROBADOS.includes(estado)
  const sinFoto = c.actividades - c.conFoto

  const faltaDatos = [!t(periodo.inicio) || !t(periodo.fin) ? 'falta el periodo' : '', !dias ? 'faltan los días del recorrido' : ''].filter(Boolean)
  const faltaActividades = [
    !c.actividades ? 'aún no hay actividades' : '',
    porRevisarAgenda ? `${plural(porRevisarAgenda, 'actividad', 'actividades')} de la agenda por revisar` : '',
    c.actividades && c.sinProvincia ? `${plural(c.sinProvincia, 'actividad', 'actividades')} sin provincia` : '',
  ].filter(Boolean)
  const faltaFotos = [
    !c.fotos ? 'aún no hay fotos' : '',
    c.porRevisar ? `${plural(c.porRevisar, 'foto', 'fotos')} por revisar` : '',
    c.fotos && sinFoto > 0 ? `${plural(sinFoto, 'actividad', 'actividades')} sin foto` : '',
    c.sinActividad ? `${plural(c.sinActividad, 'foto', 'fotos')} sin actividad` : '',
  ].filter(Boolean)

  const pasos: (Omit<Etapa, 'orden' | 'actual' | 'accion'>)[] = [
    { clave: 'datos', titulo: 'Datos', hecho: faltaDatos.length === 0,
      ayuda: faltaDatos.length ? `Datos de la semana: ${faltaDatos.join(', ')}.` : `Datos de la semana: periodo y ${plural(dias, 'día', 'días')} del recorrido.` },
    { clave: 'actividades', titulo: 'Actividades', hecho: c.actividades > 0 && porRevisarAgenda === 0,
      ayuda: `Actividades: ${[c.actividades ? plural(c.actividades, 'registrada', 'registradas') : '', ...faltaActividades].filter(Boolean).join(', ')}.` },
    // Una semana puede no dejar pedidos: el paso no detiene el informe.
    { clave: 'pedidos', titulo: 'Pedidos', opcional: true, hecho: c.pedidos > 0 && c.porDerivar === 0,
      ayuda: c.pedidos
        ? `Pedidos: ${plural(c.pedidos, 'registrado', 'registrados')}, ${plural(c.atendidos, 'atendido', 'atendidos')}${c.porDerivar ? `, ${c.porDerivar} por derivar` : ''}.`
        : 'Pedidos: ninguno registrado (una semana puede no dejar pedidos).' },
    { clave: 'fotos', titulo: 'Fotos', hecho: c.fotos > 0 && c.porRevisar === 0,
      ayuda: `Fotos: ${[c.fotos ? plural(c.fotos, 'subida', 'subidas') : '', ...faltaFotos].filter(Boolean).join(', ')}.` },
    { clave: 'textos', titulo: 'Textos', hecho: c.textos > 0 && s.pendientes.length === 0,
      ayuda: s.pendientes.length ? `Textos del informe: ${c.textosListos} de ${c.textos} listos, ${plural(s.pendientes.length, 'falta', 'faltan')}.` : 'Textos del informe: completos.' },
    { clave: 'borrador', titulo: 'Borrador', hecho: s.pdfs.length > 0 || aprobado,
      ayuda: s.pdfs.length ? `Borrador: generado (v${t(s.informe.version) || '0.1'}).` : 'Borrador: aún no se generó el PDF.' },
    { clave: 'aprobado', titulo: 'Aprobado', hecho: aprobado,
      ayuda: aprobado ? `Aprobado${s.isr?.codigo ? ` y registrado como ${s.isr.codigo}` : ''}.` : 'Aprobar: falta aprobar la versión final (se registra como ISR).' },
  ]
  const ahora = pasos.findIndex((p) => !p.hecho && !p.opcional)
  return pasos.map((p, i) => ({ ...p, accion: '', orden: i + 1, actual: i === ahora }))
}

/** Cuánto del informe está completo: pasos hechos entre los que cuentan (los opcionales, solo si están hechos). */
export function avanceDePasos(pasos: Pick<Etapa, 'hecho' | 'opcional'>[]): { hechos: number; total: number } {
  const cuentan = pasos.filter((p) => !p.opcional || p.hecho)
  return { hechos: cuentan.filter((p) => p.hecho).length, total: cuentan.length }
}

/** Lo que la lista de semanas sabe de cada una (`GET /api/semanas`). */
export interface SemanaDeLista {
  inicio: string
  fin: string
  actividades?: number
  estado_informe?: string
  documento_id?: number | null
  pdfs: { estado: string }[]
}

/**
 * El avance con lo que la lista ya carga: datos, actividades, borrador, aprobado y registrado. Fotos y textos no viajan
 * en la lista, así que no entran. `null` si la semana no viene de la base (una carpeta sin importar): sin anillo.
 */
export function avanceDeLista(s: SemanaDeLista): { hechos: number; total: number; ayuda: string } | null {
  if (s.actividades === undefined) return null
  const aprobado = APROBADOS.includes(s.estado_informe ?? '') || s.pdfs.some((p) => p.estado === 'aprobado')
  const pasos: [string, boolean][] = [
    ['el periodo', Boolean(s.inicio && s.fin)],
    ['las actividades', s.actividades > 0],
    ['el borrador', s.pdfs.length > 0 || aprobado],
    ['aprobarlo', aprobado],
    ['registrarlo', Boolean(s.documento_id)],
  ]
  const falta = pasos.filter(([, ok]) => !ok).map(([n]) => n)
  const hechos = pasos.length - falta.length
  return { hechos, total: pasos.length, ayuda: falta.length ? `Informe: ${hechos} de ${pasos.length} pasos. Falta ${falta.join(', ')}.` : 'Informe completo: aprobado y registrado.' }
}

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
/** «2 al 6 de mayo de 2033», «29 de septiembre al 3 de octubre de 2026». */
export function periodoLargo(inicio: string, fin: string): string {
  const a = inicio ? new Date(`${inicio}T12:00:00`) : null
  const b = fin ? new Date(`${fin}T12:00:00`) : null
  if (!a || Number.isNaN(a.getTime())) return ''
  if (!b || Number.isNaN(b.getTime())) return `${a.getDate()} de ${MESES[a.getMonth()]} de ${a.getFullYear()}`
  return a.getMonth() === b.getMonth() && a.getFullYear() === b.getFullYear()
    ? `${a.getDate()} al ${b.getDate()} de ${MESES[b.getMonth()]} de ${b.getFullYear()}`
    : `${a.getDate()} de ${MESES[a.getMonth()]} al ${b.getDate()} de ${MESES[b.getMonth()]} de ${b.getFullYear()}`
}

/** La línea de contexto de la semana: «2 al 6 de mayo de 2033 · 20 actividades · en 3 provincias». */
export function contextoDeSemana(s: SemanaDetalle): string {
  const c = cifrasDeSemana(s)
  const periodo = (s.expediente.periodo ?? {}) as { inicio?: unknown; fin?: unknown }
  return [
    periodoLargo(t(periodo.inicio), t(periodo.fin)),
    c.actividades ? plural(c.actividades, 'actividad', 'actividades') : 'sin actividades',
    c.provincias ? `en ${plural(c.provincias, 'provincia', 'provincias')}` : '',
  ].filter(Boolean).join(' · ')
}
