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

// --- Lo que la persona tiene que saber al terminar (2026-12-11) --------------------------------------------------
// Edison: «la secretaria dice: no sincroniza, se duplica, no actualiza». Un archivo que no se pudo reemplazar solo
// sumaba «1 con error», sin decir cuál ni por qué, y el PDF viejo seguía en la carpeta como si fuera el bueno.

export interface FalloDeCopia {
  ruta: string
  motivo: string
}

/** Por qué no se pudo escribir o quitar un archivo, en palabras de quien sincroniza. Pura. */
export function motivoDeFallo(e: unknown): string {
  const nombre = (e as { name?: string } | null)?.name ?? ''
  const mensaje = e instanceof Error ? e.message : ''
  // Windows no deja reemplazar ni borrar un PDF que está abierto (el visor, el firmador): Chrome lo dice así.
  if (nombre === 'NoModificationAllowedError' || nombre === 'InvalidStateError' || nombre === 'InvalidModificationError') {
    return 'está abierto en otro programa: ciérrelo y sincronice de nuevo'
  }
  if (nombre === 'NotAllowedError' || nombre === 'SecurityError') return 'la carpeta no dejó escribir: vuelva a dar el permiso'
  if (nombre === 'NotFoundError') return 'la carpeta ya no está (¿se desconectó el USB?)'
  if (nombre === 'QuotaExceededError') return 'no queda espacio en el disco'
  if (nombre === 'TypeError' || /fetch|network|red/i.test(mensaje)) return 'se cortó la conexión al descargarlo'
  return mensaje || 'no se pudo copiar'
}

export interface FirmadoVisto {
  ruta: string
  estado: string
  motivos?: string[]
  apartado?: boolean
}

/** Los firmados de la carpeta que piden algo de la persona: los que no entraron y los que no se pudieron quitar. Pura. */
export function firmadosPorSaber<T extends FirmadoVisto>(firmados: readonly T[]): T[] {
  return firmados.filter((f) => f.estado === 'anterior' || f.estado === 'pendiente' || f.estado === 'error'
    || f.estado === 'retirado' || f.apartado === false)
}

/** «OF-0019…[R].pdf»: el nombre del archivo de una ruta, para los avisos cortos. Pura. */
const nombreDe = (ruta: string) => partirRuta(ruta).nombre

/**
 * Lo que se dice en una línea al terminar (el aviso de la bandeja no tiene sitio para más): primero lo que quedó
 * sin copiar, después los firmados que no entraron. Vacío si no hay nada que decir. Pura.
 */
export function avisoDeProblemas(fallos: readonly FalloDeCopia[], firmados: readonly FirmadoVisto[]): string {
  const partes: string[] = []
  if (fallos.length) {
    const f = fallos[0]
    partes.push(`No se pudo copiar «${nombreDe(f.ruta)}» (${f.motivo})${fallos.length > 1 ? ` ni ${fallos.length - 1} más` : ''}.`)
  }
  const anteriores = firmados.filter((f) => f.estado === 'anterior')
  if (anteriores.length) {
    partes.push(`«${nombreDe(anteriores[0].ruta)}»${anteriores.length > 1 ? ` y ${anteriores.length - 1} más` : ''} no entró: ${anteriores[0].motivos?.[0] ?? 'se firmó una versión anterior.'}`)
  }
  const sinQuitar = firmados.filter((f) => f.apartado === false)
  if (sinQuitar.length) partes.push(`«${nombreDe(sinQuitar[0].ruta)}» sigue en la carpeta: ciérrelo y sincronice de nuevo.`)
  const pendientes = firmados.filter((f) => f.estado === 'pendiente' || f.estado === 'error')
  if (pendientes.length) partes.push(`${pendientes.length} firmado${pendientes.length === 1 ? '' : 's'} por revisar en «Sincronizar».`)
  return partes.join(' ')
}
