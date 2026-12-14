/**
 * LO QUE DICEN la línea de pasos de la ficha y el sello del visor (2026-12-13). Puro, sin pantalla: qué nombre corto
 * lleva cada paso, qué cuenta su `title` y qué sello corresponde a un documento. Los pasos no se inventan aquí: son
 * `tramite.etapas`, que calcula el servidor (`servicios/tramite.py::ETAPAS`); este módulo solo los nombra en breve.
 * Pruebas en `pruebas/lineaPasos.test.ts`.
 */
import type { Etapa } from './flujo'

/** El paso en una palabra, para una sola línea: el título completo («Enviar a revisión») sigue en el `title`. */
const NOMBRE_CORTO: Record<string, string> = {
  redactar: 'Redacción',
  previsualizar: 'Vista previa',
  revisar: 'Revisión',
  generado: 'Número',
  firmado: 'Firma',
  enviado: 'Envío',
  constancia: 'Cargo',
  std: 'STD',
}

export const nombreCorto = (e: Pick<Etapa, 'clave' | 'titulo'>): string => NOMBRE_CORTO[e.clave] ?? e.titulo

/** Lo que se sabe del documento y que un paso puede contar en su `title`. */
export interface DatosPaso {
  /** Quién lo tiene a cargo ahora. */
  responsable?: string
  /** N.º y fecha del registro en el STD. */
  stdNumero?: string
  stdFecha?: string
  /** Cargos recibidos y los que hacen falta. */
  recepciones?: number
  recepcionesRequeridas?: number
}

/** En qué va un paso, en palabras. */
export function situacion(e: Pick<Etapa, 'hecho' | 'actual' | 'estado' | 'opcional'>): string {
  if (e.estado === 'observado') return 'observado'
  if (e.actual) return 'es lo que toca ahora'
  if (e.hecho) return 'hecho'
  return e.opcional ? 'opcional' : 'pendiente'
}

/** El `title` de un paso: su número y nombre completos, en qué va, su ayuda y el dato que ya se tenga. */
export function ayudaDePaso(e: Etapa, d: DatosPaso = {}): string {
  const partes = [`Paso ${e.orden} · ${e.titulo}: ${situacion(e)}.`]
  if (!e.hecho && e.ayuda) partes.push(e.ayuda)
  if ((e.actual || e.estado === 'observado') && d.responsable) partes.push(`A cargo: ${d.responsable}.`)
  if (e.clave === 'std' && e.hecho && (d.stdNumero || d.stdFecha)) {
    partes.push(`Registro${d.stdNumero ? ` ${d.stdNumero}` : ''}${d.stdFecha ? ` del ${d.stdFecha}` : ''}.`)
  }
  if (e.clave === 'constancia' && (d.recepcionesRequeridas ?? 0) > 1) {
    partes.push(`Cargos: ${d.recepciones ?? 0} de ${d.recepcionesRequeridas}.`)
  }
  return partes.join(' ')
}

export interface Sello {
  texto: string
  /** Solo lo observado lleva color: lo demás, en tinta. */
  tono: 'tinta' | 'aviso'
  ayuda: string
}

/**
 * El sello que se ve de un vistazo sobre el visor, o `null` si el estado no pide ninguno (en revisión, o numerado y a la
 * espera de la firma: la línea de pasos ya lo dice). No toca el PDF: es una marca de la pantalla.
 */
export function selloDe(doc: { estado: string; numero: number | null; tramite?: { firmado?: boolean } | null }): Sello | null {
  switch (doc.estado) {
    case 'OBSERVADO':
    case 'OBSERVADO_ENVIADO':
      return { texto: 'Observado', tono: 'aviso', ayuda: 'Tiene observaciones por atender.' }
    case 'ARCHIVADO':
      return { texto: 'Archivado', tono: 'tinta', ayuda: 'Trámite cerrado.' }
    case 'ENVIADO':
      return { texto: 'Enviado', tono: 'tinta', ayuda: 'Salió de la entidad.' }
    case 'FIRMADO':
      return { texto: 'Firmado', tono: 'tinta', ayuda: 'Firmado, listo para salir.' }
  }
  if (doc.numero == null) return { texto: 'Borrador', tono: 'tinta', ayuda: 'Aún no tiene número oficial.' }
  if (doc.tramite?.firmado) return { texto: 'Firmado', tono: 'tinta', ayuda: 'Firmado, listo para salir.' }
  return null
}
