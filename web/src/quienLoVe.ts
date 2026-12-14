/**
 * QUIÉN VE UN BORRADOR, en palabras (2026-12-11; servicios/visibilidad.py). Un borrador sin número lo ven todos, solo
 * su autor, o su autor y las personas que eligió («para que me revisen, solo a algunos, sin antes publicar a todos»).
 * Aquí, lo puro: el rótulo de la fila y la lista del equipo con sus marcas. Pruebas: pruebas/quienLoVe.test.ts.
 */

export interface ConVisibilidad {
  privado?: boolean
  /** Ids de las cuentas con las que su autor lo comparte. */
  privado_con?: number[]
  /** Esta cuenta es su autora y el borrador sigue siendo privable. */
  puede_privar?: boolean
}

/** El rótulo de quién lo ve, dicho a quien mira: «Todos», «Solo usted», «Usted y 2 más» o «Compartido con usted». */
export function rotuloQuienLoVe(doc: ConVisibilidad, yo: number | null): string {
  if (!doc.privado) return 'Todos'
  const con = doc.privado_con ?? []
  if (!con.length) return 'Solo usted'
  if (yo != null && con.includes(yo)) return 'Compartido con usted'
  return `Usted y ${con.length} más`
}

/** Quién más lo ve, con nombres, para el título que sale al pasar: «Lo ven usted, Ana Quispe y Luis Rojas.» */
export function detalleQuienLoVe(doc: ConVisibilidad, nombres: Map<number, string>): string {
  const con = (doc.privado_con ?? []).map((id) => nombres.get(id)).filter((n): n is string => Boolean(n))
  if (!doc.privado || !con.length) return ''
  const lista = con.length === 1 ? con[0] : `${con.slice(0, -1).join(', ')} y ${con[con.length - 1]}`
  return `Compartido con ${lista}.`
}

/** El equipo entre el que se elige: sin uno mismo, los ya elegidos arriba y el resto por nombre. */
export function equipoParaCompartir<T extends { id: number; nombre_completo: string }>(equipo: readonly T[], elegidos: readonly number[], yo: number | null): T[] {
  const puesto = (m: T) => (elegidos.includes(m.id) ? 0 : 1)
  return equipo.filter((m) => m.id !== yo).sort((a, b) => puesto(a) - puesto(b) || a.nombre_completo.localeCompare(b.nombre_completo, 'es'))
}

/** La lista tras marcar o desmarcar a alguien. */
export const alternarPersona = (elegidos: readonly number[], id: number): number[] =>
  elegidos.includes(id) ? elegidos.filter((x) => x !== id) : [...elegidos, id]
