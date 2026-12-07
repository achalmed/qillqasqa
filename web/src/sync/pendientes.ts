// QUÉ HAY QUE COPIAR Y CUÁNDO TOCA REVISAR (2026-12-07). Sin dependencias, para probarlo con node --test
// (pruebas/pendientes.test.ts): es la decisión que hace rápida o lenta cada sincronización.
//
// Antes, «¿este archivo ya está?» se preguntaba al disco una vez por archivo: 1 172 viajes en un USB aunque
// no hubiera nada nuevo. Ahora lo contesta el índice que la carpeta guarda, y el disco solo habla en la
// revisión a fondo, que llega aquí ya resuelta en `presentes` (un listado por carpeta, no uno por archivo).

/** Cada cuántos días se comprueba en el disco que no falte nada. Entre revisiones manda el índice. */
export const DIAS_REVISION = 7

export interface ItemPendiente {
  ruta: string
  version: string
}

/** ¿Toca la revisión a fondo? Sin fecha (índice de antes del 2026-12-07), sí: es la primera. Pura. */
export function vencioLaRevision(revisado: string, ahora = Date.now(), dias = DIAS_REVISION): boolean {
  const t = Date.parse(revisado)
  return Number.isNaN(t) || ahora - t >= dias * 24 * 60 * 60 * 1000
}

/** La carpeta y el nombre de una ruta del manifiesto («Oficios/OF-1/a.pdf» → «Oficios/OF-1» + «a.pdf»). Pura. */
export function partirRuta(ruta: string): { carpeta: string; nombre: string } {
  const corte = ruta.lastIndexOf('/')
  return corte < 0 ? { carpeta: '', nombre: ruta } : { carpeta: ruta.slice(0, corte), nombre: ruta.slice(corte + 1) }
}

/**
 * Reparte el manifiesto entre lo que ya está al día y lo que hay que copiar.
 *
 * `archivos`: el índice de la carpeta (ruta → versión de lo que esta sincronización dejó ahí).
 * `presentes`: solo en la revisión a fondo, los nombres que de verdad tiene cada carpeta en el disco
 * (`null` o ausente: la carpeta no está, así que todo lo suyo hay que copiarlo). Sin ella, manda el índice.
 * `nuevo` distingue el documento que nunca estuvo del que cambió, para el resumen de la pantalla. Pura.
 */
export function repartir<T extends ItemPendiente>(
  items: readonly T[],
  archivos: Readonly<Record<string, string>>,
  presentes?: ReadonlyMap<string, ReadonlySet<string> | null> | null,
): { alDia: number; pendientes: { it: T; nuevo: boolean }[] } {
  const pendientes: { it: T; nuevo: boolean }[] = []
  let alDia = 0
  for (const it of items) {
    const { carpeta, nombre } = partirRuta(it.ruta)
    const enDisco = !presentes || !!presentes.get(carpeta)?.has(nombre)
    if (archivos[it.ruta] === it.version && enDisco) alDia += 1
    else pendientes.push({ it, nuevo: !archivos[it.ruta] })
  }
  return { alDia, pendientes }
}
