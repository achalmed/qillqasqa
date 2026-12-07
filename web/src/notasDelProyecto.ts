/**
 * CUÁNTAS NOTAS AL PIE VAN ANTES DE UNA PARTE (2026-12-03). En el PDF las notas se numeran de corrido en todo el
 * documento: la parte V del PL-2026-010 empieza en la 16. En el editor cada parte arrancaba en 1, así que el número
 * que se veía al escribir no era el que iba a salir impreso (Edison: «debería salir con el número respectivo del
 * PDF»).
 *
 * Aquí se cuentan, recorriendo el contenido de las partes que se imprimen ANTES de la que se está escribiendo, en el
 * orden en que se imprimen. Una parte apagada no se imprime y no cuenta. Puro: pruebas en `pruebas/notas.test.ts`.
 */

/** Las notas al pie que hay dentro de un documento del editor (nodos `footnote`, a cualquier profundidad). */
export function notasEn(contenido: unknown): number {
  if (Array.isArray(contenido)) return contenido.reduce((n: number, x) => n + notasEn(x), 0)
  if (!contenido || typeof contenido !== 'object') return 0
  const nodo = contenido as { type?: string; content?: unknown }
  return (nodo.type === 'footnote' ? 1 : 0) + notasEn(nodo.content)
}

/** Lo que una parte necesita para contarse: su clave, si se imprime y su texto. */
export interface ParteConNotas { clave: string; apagada?: boolean; contenido?: object; borrador?: object | null }

/**
 * Cuántas notas van antes de `clave`, en el orden en que llegan las partes (el de impresión). La parte apagada no
 * cuenta, ni la propia; si la clave no está, cuentan todas las anteriores que haya.
 */
export function notasAntesDe(partes: ParteConNotas[], clave: string): number {
  let antes = 0
  for (const p of partes) {
    if (p.clave === clave) break
    if (p.apagada) continue
    antes += notasEn(p.borrador ?? p.contenido)
  }
  return antes
}
