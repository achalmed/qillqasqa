// El ORDEN de la bandeja y el paso de un documento al anterior o al siguiente (2026-10-28, Edison: «unos indicadores
// para cambiar de documento, para subir o bajar de un documento a otro»).
//
// La bandeja ordena aquí su lista y, cada vez que cambia lo que se ve (filtros, búsqueda, orden), deja en la sesión los
// identificadores en ese orden. La ficha de un documento abierta DESDE la bandeja (estado de navegación `desde`) recorre
// esa lista; abierta por un enlace directo, recorre la bandeja por omisión: sin filtros y con el orden de largo plazo.
// Puro (sin React ni navegador, salvo el almacén que se le pase): lo prueba web/pruebas/ordenBandeja.test.ts.

import { diaLocal } from './diasBandeja.ts'

/**
 * «relevancia» (2026-12-09) es lo más parecido a lo buscado, con el puntaje que calculó el servidor
 * (`GET /api/documentos/buscar-avanzado`). Es el orden de partida mientras hay algo escrito en el buscador y solo
 * se ofrece entonces: con el orden de siempre —por número— la bandeja tiraba a la basura ese puntaje y volvía a
 * poner arriba lo más nuevo, que es justo lo que Edison ve como «no encuentra lo que busco».
 */
export type Orden = 'reciente' | 'numero' | 'tipo' | 'relevancia'
export type Direccion = 'asc' | 'desc'

/** Lo que el orden mira de cada fila (ResumenDocumento lo trae). */
export interface Ordenable {
  id: number
  tipo: string
  tipo_nombre: string
  numero: number | null
  fecha: string | null
  actualizado_en: string
  estado: string
  oculto: boolean
  /** Cuánto se acerca a lo buscado; solo lo traen las filas de la búsqueda avanzada. */
  puntaje?: number
}

/** El día de una fila: su fecha (la oficial del numerado; la del borrador nace el día en que se crea); sin ella, el de
 *  su último cambio (el mismo de diasBandeja.ts::claveDia). */
const diaOficial = (d: Pick<Ordenable, 'fecha' | 'actualizado_en'>): string =>
  /^\d{4}-\d{2}-\d{2}/.test(d.fecha ?? '') ? (d.fecha as string).slice(0, 10) : diaLocal(d.actualizado_en)

/** Ordena la bandeja. La dirección invierte el COMPARADOR, no la lista: así los borradores (sin número) van SIEMPRE
 *  PRIMERO en los órdenes por número y por tipo, en las dos direcciones (Edison 2026-10-06: al final «no aparecen»;
 *  son lo que se está trabajando); después, los numerados. Entre sí, los borradores van por su identificador «#125»,
 *  que es su número mientras no tienen el oficial, en la misma dirección que los numerados (Edison 2026-12-11: por
 *  última modificación salían #600, #601, #621, #620 y «así me es difícil buscar»); quien los quiera por lo último
 *  tocado tiene el orden «reciente». Ocultos y archivados SIEMPRE al final (también para el administrador): la vista
 *  queda enfocada en lo activo. */
export function ordenar<T extends Ordenable>(filas: readonly T[], orden: Orden, dir: Direccion): T[] {
  const signo = dir === 'desc' ? -1 : 1
  const sinNumero = (a: T, b: T) =>
    Number(b.numero == null) - Number(a.numero == null) ||
    (a.numero == null && b.numero == null ? signo * (a.id - b.id) : 0)
  const porNumero = (a: T, b: T) =>
    signo * ((a.numero ?? 0) - (b.numero ?? 0)) || (b.fecha ?? '').localeCompare(a.fecha ?? '') || a.tipo.localeCompare(b.tipo)
  const porDia = (a: T, b: T) => signo * diaOficial(a).localeCompare(diaOficial(b))
  // Los sin número van arriba, y entre sí por su identificador «#125» en la dirección del orden.
  const sinNumeroArriba = (a: T, b: T) => Number(b.numero == null) - Number(a.numero == null)
  const porIdentidad = (a: T, b: T) => (a.numero == null && b.numero == null ? signo * (a.id - b.id) : porNumero(a, b))
  const comparadores: Record<Orden, (a: T, b: T) => number> = {
    // La dirección no invierte la relevancia: lo que más se acerca va siempre primero. A igual puntaje, lo de
    // siempre (los borradores arriba, después por número).
    relevancia: (a, b) => (b.puntaje ?? 0) - (a.puntaje ?? 0) || sinNumero(a, b) || porNumero(a, b),
    // Por fecha de cambio, «Descendente» es del más reciente al más antiguo (2026-10-28: salía al revés).
    reciente: (a, b) => signo * a.actualizado_en.localeCompare(b.actualizado_en),
    // Por DÍA y, dentro del día, por tipo y número (2026-12-15, Edison: «Ayer» salía dos veces porque el oficio 0296
    // lleva fecha del 14 y el 0297, del 10; y el oficio múltiple N.° 20 de hoy no aparecía en «Hoy» porque caía junto
    // al oficio 0020). Cada serie tiene su propia cuenta: por número a secas se mezclaban. Ese mismo día, «lo mismo en
    // mi área de trabajo»: los sin número también van por día (su fecha, que nace con el borrador) y tipo, y dentro
    // de eso por su «#125».
    numero: (a, b) => sinNumeroArriba(a, b) || porDia(a, b) || a.tipo_nombre.localeCompare(b.tipo_nombre, 'es') || porIdentidad(a, b),
    tipo: (a, b) => signo * a.tipo_nombre.localeCompare(b.tipo_nombre) || sinNumero(a, b) || porNumero(a, b),
  }
  const dirigidos = [...filas].sort(comparadores[orden] ?? comparadores.numero)
  const relegado = (d: T) => d.oculto || d.estado === 'ARCHIVADO'
  return [...dirigidos.filter((d) => !relegado(d)), ...dirigidos.filter(relegado)]
}

/** El orden de largo plazo de la bandeja (lo elegido la última vez; por omisión, por número de mayor a menor). */
export function ordenPorOmision(almacen: Pick<Storage, 'getItem'> | null): { orden: Orden; dir: Direccion } {
  const leer = (k: string) => {
    try { return almacen?.getItem(k) ?? null } catch { return null }
  }
  const o = leer('qillqa_orden2')
  const d = leer('qillqa_orden_dir2')
  return {
    orden: o === 'reciente' || o === 'numero' || o === 'tipo' ? o : 'numero',
    dir: d === 'asc' || d === 'desc' ? d : 'desc',
  }
}

/** Dónde está un documento en la lista y quiénes lo rodean. Fuera de la lista: sin vecinos. */
export function posicionEn(ids: readonly number[], id: number): { anterior: number | null; siguiente: number | null; posicion: number; total: number } {
  const i = ids.indexOf(id)
  if (i < 0) return { anterior: null, siguiente: null, posicion: 0, total: ids.length }
  return { anterior: i > 0 ? ids[i - 1] : null, siguiente: i < ids.length - 1 ? ids[i + 1] : null, posicion: i + 1, total: ids.length }
}

/** La lista que se ve en la bandeja, en la sesión del navegador (la escribe la bandeja; la lee la ficha). */
const CLAVE_LISTA = 'qillqa_bandeja_lista'
/** Estado de navegación con que la bandeja abre un documento: la ficha recorre entonces la lista de la bandeja. */
export const DESDE_BANDEJA = { desde: 'bandeja' } as const

export function guardarLista(ids: readonly number[], almacen: Pick<Storage, 'setItem'> | null): void {
  try { almacen?.setItem(CLAVE_LISTA, ids.join(',')) } catch { /* modo privado o cuota llena: se recorre la bandeja por omisión */ }
}

export function leerLista(almacen: Pick<Storage, 'getItem'> | null): number[] | null {
  let v: string | null = null
  try { v = almacen?.getItem(CLAVE_LISTA) ?? null } catch { return null }
  if (!v) return null
  const ids = v.split(',').map(Number).filter((n) => Number.isInteger(n) && n > 0)
  return ids.length ? ids : null
}

export const normal = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim()

/**
 * ¿La fila coincide con lo escrito en el buscador de la bandeja? (2026-11-13, Edison: «no encontraba los documentos
 * de una persona»). Sin tildes ni mayúsculas («garcia» encuentra «García»), palabra por palabra y en cualquier orden
 * («quispe oficio» encuentra el oficio a Quispe), sobre número, asunto, destinatarios, instituciones, tipo, estado,
 * fecha, responsable y quien lo procesó. Antes era una frase exacta en minúsculas.
 */
export function coincideBusqueda(
  d: { numero_completo: string; asunto: string; destinatario: string; destinatarios: string[]; instituciones: string[]; tipo_nombre: string; fecha?: string | null; responsable?: string; procesado_por?: string },
  texto: string,
  etiquetaEstado = '',
): boolean {
  const palabras = normal(texto).split(' ').filter(Boolean)
  if (!palabras.length) return true
  const pajar = normal([
    d.numero_completo, d.asunto, d.destinatario, ...d.destinatarios, ...d.instituciones, d.tipo_nombre,
    etiquetaEstado, d.fecha ?? '', d.responsable ?? '', d.procesado_por ?? '',
  ].join(' \u0001 '))
  return palabras.every((p) => pajar.includes(p))
}

/** Los documentos dirigidos a una institución (la ventana del directorio sobre un documento, 2026-10-28): su
 *  «Institución destino» de la bandeja (el nombre del directorio, a veces con las siglas entre paréntesis) la nombra. */
export function dirigidosA<T extends { instituciones: string[] }>(filas: readonly T[], inst: { nombre: string; siglas?: string }): T[] {
  const nombre = normal(inst.nombre)
  const siglas = normal(inst.siglas ?? '')
  if (!nombre) return []
  return filas.filter((d) => d.instituciones.some((x) => {
    const n = normal(x)
    return n === nombre || n.startsWith(`${nombre} (`) || (siglas.length > 1 && (n === siglas || n.endsWith(`(${siglas})`)))
  }))
}

/** Los documentos PROPIOS que una «Referencia» nombra por su número (2026-10-28, los documentos citados en la columna
 *  de la ficha): «Oficio N.° 0010-2026-…» → el oficio 10 de 2026. Pide la clase del documento (su primera palabra:
 *  oficio, memorando, informe…) y el número; el año, si viene, debe estar en su número completo. Lo elegido del
 *  autocompletado ya llega como relación; esto cubre lo escrito a mano. */
export function citadosEn<T extends { numero: number | null; tipo_nombre: string; numero_completo: string }>(filas: readonly T[], texto: string): T[] {
  const t = normal(texto ?? '').replace(/[.°º]/g, ' ')
  const vistos = new Set<T>()
  for (const m of t.matchAll(/\b([a-z]+(?: multiple)?)\s+(?:n\s+)?0*(\d{1,5})(?:\s*-\s*((?:19|20)\d{2}))?/g)) {
    const [, clase, numero, anio] = m
    if (clase.length < 3) continue
    for (const d of filas) {
      if (d.numero !== Number(numero) || !normal(d.tipo_nombre).startsWith(clase)) continue
      if (anio && !d.numero_completo.includes(anio)) continue
      vistos.add(d)
    }
  }
  return [...vistos]
}

/**
 * CÓMO LE FUE A LO BUSCADO en la bandeja (2026-12-09, Edison: salían «documentos que nada tienen que ver»). El
 * servidor (`GET /api/documentos/buscar-avanzado`) dice en cada fila con cuál de los cuatro ámbitos halló —la ficha,
 * el texto del documento, lo que cada uno cumpla o el parecido— y con qué otras formas buscó. Aquí solo se redacta.
 */
export type ModoBandeja = 'exacta' | 'texto' | 'aproximada' | 'parecida'

/** Lo que una fila cuenta de la búsqueda; falta cuando no se buscó o el servidor es viejo. */
export interface ConBusqueda {
  modo?: ModoBandeja
  tambien?: string[]
}

/** La línea que explica la lista, o '' si no hay nada que explicar (pura). Hallado en la ficha y sin formas
 *  añadidas, la lista habla sola. */
export function notaDeBusqueda(filas: readonly ConBusqueda[], consulta: string): string {
  const f = filas[0]
  if (!f?.modo) return ''
  const mas = f.tambien?.length ? `También se buscó ${f.tambien.slice(0, 3).map((x) => `«${x}»`).join(', ')}.` : ''
  if (f.modo === 'parecida') return `Nada decía «${consulta.trim()}»: esto se le parece.`
  if (f.modo === 'aproximada') return `Ninguno tiene todo lo buscado: primero los que más se acercan. ${mas}`.trim()
  if (f.modo === 'texto') return `Ninguna ficha lo dice: esto lo dice en el texto del documento. ${mas}`.trim()
  return mas
}

/** ¿La nota avisa (hubo que aflojar) o solo cuenta un dato? Decide su color. Pura. */
export const avisaLaBusqueda = (filas: readonly ConBusqueda[]): boolean =>
  filas[0]?.modo === 'texto' || filas[0]?.modo === 'aproximada' || filas[0]?.modo === 'parecida'
