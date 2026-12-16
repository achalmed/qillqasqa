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

// El firmado ya está registrado en Qillqa: que siga en la carpeta (abierto en el firmador) no le quita nada.
const YA_EN_QILLQA = new Set(['incorporado', 'ya_estaba'])

/**
 * ¿Hay algo que la persona tenga que resolver? (2026-12-14). Un firmado que ya entró y no se pudo sacar de la carpeta
 * porque sigue abierto NO lo es: antes salía como error, la secretaria volvía a sincronizar y el error volvía. Pura.
 */
export function hayProblemas(fallos: readonly FalloDeCopia[], firmados: readonly FirmadoVisto[]): boolean {
  return fallos.length > 0 || firmados.some((f) => f.estado === 'anterior' || f.estado === 'pendiente' || f.estado === 'error'
    || (f.apartado === false && !YA_EN_QILLQA.has(f.estado)))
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
  const sinQuitar = firmados.filter((f) => f.apartado === false && !YA_EN_QILLQA.has(f.estado))
  if (sinQuitar.length) partes.push(`«${nombreDe(sinQuitar[0].ruta)}» sigue en la carpeta: ciérrelo y sincronice de nuevo.`)
  // El que ya entró y solo falta sacarlo de la carpeta no es un problema: se dice, sin alarma (2026-12-14).
  const porCerrar = firmados.filter((f) => f.apartado === false && YA_EN_QILLQA.has(f.estado))
  if (porCerrar.length) partes.push(`«${nombreDe(porCerrar[0].ruta)}»${porCerrar.length > 1 ? ` y ${porCerrar.length - 1} más` : ''} ya está en Qillqa; saldrá de la carpeta cuando lo cierre.`)
  const pendientes = firmados.filter((f) => f.estado === 'pendiente' || f.estado === 'error')
  if (pendientes.length) partes.push(`${pendientes.length} firmado${pendientes.length === 1 ? '' : 's'} por revisar en «Sincronizar».`)
  return partes.join(' ')
}

// --- Buscar firmados cuesta lo que espera firma, no el árbol entero (2026-12-14) ---------------------------------
// Edison: «sincronizar funcionaba muy bien, incluso rápido, y ahora demora y hay problemas». Dos cosas, medidas en el
// registro de la API: (1) cada sincronización listaba las 360 carpetas de documento para buscar «…[R].pdf», y cada
// documento nuevo sumaba una; (2) un firmado que no se pudo quitar de la carpeta volvía a subirse entero en cada
// sincronización para recibir la misma respuesta. Ahora el servidor dice qué documentos esperan firma (unos cuarenta)
// y la carpeta recuerda lo que ya se contestó.

/**
 * De los prefijos que manda el servidor («Oficios/OF-0300-»), la carpeta donde hay que mirar y cómo empieza el nombre.
 * Agrupado por carpeta madre: cada una se lista UNA vez. Pura.
 */
export function madresDe(prefijos: readonly string[]): Map<string, string[]> {
  const salida = new Map<string, string[]>()
  for (const p of prefijos) {
    const { carpeta, nombre } = partirRuta(p)
    if (!nombre) continue
    salida.set(carpeta, [...(salida.get(carpeta) ?? []), nombre])
  }
  return salida
}

/** Las carpetas de `hijas` que son de un documento que espera firma: las que empiezan por alguno de sus prefijos
 *  (así entra también la que quedó con el nombre de antes de un cambio de asunto). Pura. */
export function carpetasQueEsperan(hijas: readonly string[], comienzos: readonly string[]): string[] {
  return hijas.filter((h) => comienzos.some((c) => h.startsWith(c)))
}

/** Lo que la carpeta recuerda de un «…[R].pdf» que el servidor ya contestó. */
export interface FirmadoRecordado {
  /** tamaño-fecha del archivo: si lo firman de nuevo, cambia y se vuelve a mandar. */
  huella: string
  estado: string
  motivos?: string[]
  /** El sello del manifiesto cuando se contestó: un «pendiente» solo se reintenta si algo cambió en el servidor. */
  sello: string
}

// Lo que ya tiene respuesta definitiva del servidor: solo falta sacarlo de la carpeta, no volver a subirlo.
export const SE_APARTAN: ReadonlySet<string> = new Set(['incorporado', 'ya_estaba', 'retirado', 'anterior'])

/**
 * Qué hacer con un «…[R].pdf» hallado en la carpeta. `subir`: mandarlo al servidor. `quitar`: ya se contestó, solo
 * falta apartarlo (no viaja otra vez). `recordar`: sigue pendiente y nada cambió en el servidor, se repite lo dicho.
 * En la revisión a fondo todo se vuelve a mandar. Pura.
 */
export function queHacerConFirmado(
  visto: FirmadoRecordado | undefined, huella: string, sello: string, aFondo = false,
): 'subir' | 'quitar' | 'recordar' {
  if (aFondo || !visto || visto.huella !== huella) return 'subir'
  if (SE_APARTAN.has(visto.estado)) return 'quitar'
  return visto.estado === 'pendiente' && !!sello && visto.sello === sello ? 'recordar' : 'subir'
}
