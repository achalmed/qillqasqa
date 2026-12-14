/**
 * POR DÓNDE SE DIRIGE UN DOCUMENTO (2026-10-31): lógica pura del destinatario y las copias elegidos del directorio,
 * probada en `pruebas/viasDestinatario.test.ts`. La usan `FormularioCampos.tsx` (la pregunta «Se dirige por») y la
 * ventana del directorio sobre el documento (poner a un contacto relacionado como destinatario o como copia).
 */

/** Por dónde se dirige un documento a una persona: por su institución o por su organización (2026-10-31, Edison: «me
 *  debería preguntar si pongo el nombre de la institución o el de la organización, porque no es lo mismo»). Cada vía
 *  trae la entidad que va en «Institución o entidad del destinatario» y el cargo que le corresponde (solo el cargo:
 *  «Secretario general», nunca «Secretario general del Sindicato…»). Sin entidad, la vía no existe. */
export type Por = 'institucion' | 'organizacion'
export interface Via { por: Por; entidad: string; cargo: string }

/** Una persona del directorio tal como la devuelve la ventana del directorio sobre el documento (un contacto relacionado
 *  que se pone como destinatario o como copia). */
export interface PersonaDirectorio {
  id: number
  /** Su institución en el Directorio (para guardar el número de la entidad cuando se dirige por ella). */
  institucion_id?: number | null
  nombre: string
  tratamiento?: string
  cargo?: string
  institucion_nombre?: string
  organizacion?: string
  organizacion_cargo?: string
}
export type Como = 'destinatario' | 'copia'

export function vias(p: { cargo?: string; institucion_nombre?: string; organizacion?: string; organizacion_cargo?: string }): Via[] {
  return ([
    { por: 'institucion', entidad: (p.institucion_nombre ?? '').trim(), cargo: (p.cargo ?? '').trim() },
    { por: 'organizacion', entidad: (p.organizacion ?? '').trim(), cargo: (p.organizacion_cargo ?? '').trim() },
  ] as Via[]).filter((v) => v.entidad)
}

/** La vía de partida: la institución si tiene cargo en ella; si no, la organización donde lo tiene. */
export function viaPorDefecto(lista: readonly Via[]): Via | undefined {
  return lista.find((v) => v.por === 'institucion' && v.cargo) ?? lista.find((v) => v.cargo) ?? lista[0]
}

/** El cargo de una copia con su entidad en el renglón de abajo (« / » parte los renglones de la copia). */
export const cargoDeCopia = (v: Via): string => [v.cargo, v.entidad].filter(Boolean).join(' / ')

// --- el número del Directorio que guarda el destinatario (2026-11-12) ------------------------------------------------
// Pendiente 2 de la auditoría de integraciones: al elegir el destinatario del Directorio se guardan cuatro campos ocultos,
// el número de la persona y el de la entidad, cada uno con el texto tal como quedó escrito al elegirlo. El servidor usa
// el número solo mientras el documento siga diciendo ese texto (`qillqasqa/servicios/destinatario_vinculo.py`): lo que
// cambie el nombre por otro camino lo deja sin efecto, sin borrarlo. Con varios destinatarios no hay número.

export interface Vinculo { persona_id: string; persona_texto: string; institucion_id: string; institucion_texto: string }
export const SIN_VINCULO: Vinculo = { persona_id: '', persona_texto: '', institucion_id: '', institucion_texto: '' }
const CAMPO: Record<keyof Vinculo, string> = {
  persona_id: 'destinatario_persona_id',
  persona_texto: 'destinatario_persona_texto',
  institucion_id: 'destinatario_institucion_id',
  institucion_texto: 'destinatario_institucion_texto',
}

/** La ficha elegida, en lo que importa aquí (`RefDir` de apoyo.ts o una persona de la ventana del directorio). */
export type FichaElegida =
  | { tipo: 'persona'; datos: { id: number; institucion_id?: number | null } }
  | { tipo: 'institucion'; datos: { id: number } }

/** El vínculo de una ficha elegida: `nombre` es lo que quedó escrito como destinatario; `via`, por dónde se dirige (su
 *  entidad es lo que quedó en «Institución o entidad»). Una institución elegida como destinataria es la entidad misma. */
export function vinculoDeEleccion(ficha: FichaElegida | undefined, nombre: string, via?: Via): Vinculo {
  if (!ficha || !nombre.trim()) return SIN_VINCULO
  if (ficha.tipo === 'institucion') return { ...SIN_VINCULO, institucion_id: String(ficha.datos.id), institucion_texto: nombre.trim() }
  const inst = via?.por === 'institucion' && via.entidad && ficha.datos.institucion_id ? ficha.datos.institucion_id : null
  return {
    persona_id: String(ficha.datos.id), persona_texto: nombre.trim(),
    institucion_id: inst ? String(inst) : '', institucion_texto: inst ? via!.entidad : '',
  }
}

/**
 * Dónde está el destinatario en el Directorio (2026-12-13): su ficha de contacto si el documento guarda su número; si
 * no, la de su entidad; y sin número, la búsqueda por su nombre. `null` si no hay a quién buscar o son varios.
 */
export function rutaDelDestinatario(valores: Record<string, string | undefined>): string | null {
  const nombre = (valores.destinatario_nombre ?? '').trim()
  if (!nombre || nombre.includes('\n')) return null
  if (valores.destinatario_persona_id) return `/directorio?contacto=${valores.destinatario_persona_id}`
  if (valores.destinatario_institucion_id) return `/directorio?pestana=instituciones&ver=${valores.destinatario_institucion_id}`
  return `/directorio?q=${encodeURIComponent(nombre.split(' — ')[0])}`
}

/** Decir a la plataforma qué hay que ver en el módulo relacionado (la vista dividida lo lleva a su panel; `abrir`: si
 *  ningún panel está en ese módulo, lo abre al lado). Sin vista dividida y sin `abrir`, no hace nada. */
export function mostrarRelacionado(ruta: string | null, abrir = false): void {
  if (ruta) window.dispatchEvent(new CustomEvent('qillqa:mostrar-relacionado', { detail: { ruta, abrir } }))
}

/** El vínculo que ya trae el documento (para no perderlo al editar otra cosa de la fila). */
export function vinculoGuardado(valores: Record<string, string | undefined>): Vinculo {
  return Object.fromEntries((Object.keys(CAMPO) as (keyof Vinculo)[]).map((k) => [k, valores[CAMPO[k]] ?? ''])) as unknown as Vinculo
}

/** Los campos que cambian para dejar `v` en el documento (solo los distintos de lo que ya hay). */
export function cambiosDeVinculo(v: Vinculo, valores: Record<string, string | undefined> = {}): [string, string][] {
  return (Object.keys(CAMPO) as (keyof Vinculo)[]).filter((k) => (valores[CAMPO[k]] ?? '') !== v[k]).map((k) => [CAMPO[k], v[k]])
}

/** Elegir del Directorio la «Institución o entidad del destinatario» (2026-11-12, pendiente 5): su nombre y, con un
 *  solo destinatario, su número (sin tocar el de la persona). Si lo elegido es una persona (un anfitrión que aún no
 *  filtra por instituciones), vale su institución; sin ella, no cambia nada. */
export function cambiosAlElegirInstitucion(valores: Record<string, string | undefined>, ficha: FichaElegida & { datos: { nombre?: string; institucion_nombre?: string } }): [string, string][] {
  const inst = ficha.tipo === 'institucion'
    ? { id: ficha.datos.id, nombre: ficha.datos.nombre ?? '' }
    : ficha.datos.institucion_id && ficha.datos.institucion_nombre ? { id: ficha.datos.institucion_id, nombre: ficha.datos.institucion_nombre } : null
  if (!inst || !inst.nombre.trim()) return []
  const varios = (valores.destinatario_nombre ?? '').includes('\n')
  const v = { ...vinculoGuardado(valores), institucion_id: varios ? '' : String(inst.id), institucion_texto: varios ? '' : inst.nombre.trim() }
  return [['destinatario_institucion', inst.nombre.trim()], ...cambiosDeVinculo(v, valores)]
}
