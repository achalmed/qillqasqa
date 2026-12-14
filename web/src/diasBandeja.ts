/**
 * Los separadores por día de la bandeja (2026-10-27, Edison: «una línea horizontal muy sutil que separe los
 * documentos por fechas, para ubicar los del día, los de ayer»). Cada fila cae en el día por el que va ordenada:
 * el orden «reciente», por su última modificación; los numerados, por su fecha oficial. Los borradores del orden por
 * número van por su identificador «#125» (2026-12-11, ordenBandeja.ts), así que ahí no hay días que separar, como
 * tampoco en el orden por tipo. Pruebas: pruebas/diasBandeja.test.ts.
 */

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
const DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado']

/** «2026-10-27» del instante en la hora local (la de la pantalla, no la UTC). */
export const diaLocal = (instante: string | Date): string => {
  const d = new Date(instante)
  if (Number.isNaN(d.getTime())) return ''
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** El día de la fila según el orden de la lista; '' cuando el orden no va por fecha. Pura. */
export function claveDia(doc: { numero: number | null; fecha: string | null; actualizado_en: string }, orden: string): string {
  if (orden === 'reciente') return diaLocal(doc.actualizado_en)
  if (orden === 'numero' && doc.numero == null) return ''
  if (orden === 'numero') return /^\d{4}-\d{2}-\d{2}/.test(doc.fecha ?? '') ? (doc.fecha as string).slice(0, 10) : diaLocal(doc.actualizado_en)
  return ''
}

/** «Hoy», «Ayer» o «jueves 22 de octubre» (con el año si no es el de hoy). Pura. */
export function etiquetaDia(clave: string, hoy: Date = new Date()): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(clave)
  if (!m) return ''
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  const base = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate())
  const dias = Math.round((base.getTime() - d.getTime()) / 86_400_000)
  if (dias === 0) return 'Hoy'
  if (dias === 1) return 'Ayer'
  const texto = `${DIAS[d.getDay()]} ${d.getDate()} de ${MESES[d.getMonth()]}`
  return d.getFullYear() === hoy.getFullYear() ? texto : `${texto} de ${d.getFullYear()}`
}

export type ConSeparador<T> = { tipo: 'seccion'; clave: string; n: number } | { tipo: 'dia'; clave: string } | { tipo: 'fila'; fila: T }

/** Las filas con el separador donde cambia el día (también antes de la primera). Con `seccion`, además un encabezado
 *  donde cambia la sección (con cuántas filas trae ese tramo) y los días vuelven a empezar dentro de ella
 *  (2026-11-17, Edison: los borradores y los numerados repetían «Ayer» y se confundían). Pura. */
export function conSeparadores<T>(filas: T[], clave: (f: T) => string, seccion?: (f: T) => string): ConSeparador<T>[] {
  const salida: ConSeparador<T>[] = []
  let anterior: string | null = null
  let tramo: string | null = null
  let encabezado: { tipo: 'seccion'; clave: string; n: number } | null = null
  for (const f of filas) {
    const s = seccion ? seccion(f) : ''
    if (s && s !== tramo) {
      encabezado = { tipo: 'seccion', clave: s, n: 0 }
      salida.push(encabezado)
      anterior = null
    }
    tramo = s
    if (encabezado) encabezado.n += 1
    const k = clave(f)
    if (k && k !== anterior) salida.push({ tipo: 'dia', clave: k })
    anterior = k
    salida.push({ tipo: 'fila', fila: f })
  }
  return salida
}

/** La sección de la bandeja en el orden por número: lo que aún no tiene número (borradores, en revisión, por firmar)
 *  va arriba, en su propio tramo; '' en los demás órdenes (sin secciones). Pura. */
export const seccionBandeja = (doc: { numero: number | null }, orden: string): string =>
  orden === 'numero' ? (doc.numero == null ? 'sin-numero' : 'numerados') : ''

export const TITULO_SECCION: Record<string, string> = { 'sin-numero': 'Sin número', numerados: 'Numerados' }
