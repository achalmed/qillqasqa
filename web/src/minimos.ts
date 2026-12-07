/**
 * LO MÍNIMO PARA PASAR DE FASE (2026-10-29): la misma cuenta que `qillqasqa/servicios/minimos.py`, para avisar antes
 * de intentarlo. Edison: «no puede ser que un oficio casi sin nada llegue hasta revisión». Lo obligatorio sale del
 * esquema del tipo (lo no opcional, salvo lo oculto) más el cuerpo con texto; la moción dice lo suyo en el acuerdo.
 * El servidor manda: si esta cuenta y la suya difieren, rige su 422 `faltan_datos`.
 */
interface Campo { clave: string; etiqueta: string; tipo: string; opcional?: boolean }

const SIN_CUERPO_OBLIGATORIO = new Set(['mocion'])
const NOMBRE_CORTO: Record<string, string> = {
  destinatario_nombre: 'destinatario', para: 'destinatario (Para)', de: 'remitente (De)', asunto: 'asunto',
  sumilla_solicito: 'sumilla', destinatario_cargo: 'cargo del destinatario', fecha: 'fecha', tipo_mocion: 'tipo de moción',
  autores: 'autores', acuerdo: 'acuerdo', clase_sesion: 'clase de sesión', organo: 'órgano', presidente_nombre: 'presidente',
  secretario_nombre: 'secretario',
}

/** ¿Tiene el cuerpo (JSON de TipTap) algún texto? */
export function cuerpoConTexto(nodo: unknown): boolean {
  const pila = [nodo]
  while (pila.length) {
    const n = pila.pop() as { type?: string; text?: string; content?: unknown[] } | null
    if (!n || typeof n !== 'object') continue
    if (n.type === 'text' && (n.text ?? '').trim()) return true
    pila.push(...(n.content ?? []))
  }
  return false
}

/** Lo que falta, con su nombre corto, en el orden del formulario. Vacío = puede pasar. `conTexto`: el cuerpo tiene
 *  algún texto (el editor lo sabe sin serializar el documento: `cuerpoConTexto` para un JSON). */
// Un dato que se cumple con OTRO (2026-10-29): el destinatario, con su nombre, su cargo o su institución («Secretario
// General del Sindicato…» es válido sin nombre). Lo mismo que el servidor.
const BASTA_CON: Record<string, string[]> = { destinatario_nombre: ['destinatario_cargo', 'destinatario_institucion'] }
const lleno = (campos: Record<string, string>, clave: string) => Boolean(String(campos[clave] ?? '').trim())

export function faltantes(tipo: string, esquema: Campo[], campos: Record<string, string>, conTexto: boolean): string[] {
  const faltan = esquema
    .filter((c) => !c.opcional && c.tipo !== 'oculto' && !lleno(campos, c.clave) && !(BASTA_CON[c.clave] ?? []).some((o) => lleno(campos, o)))
    .map((c) => NOMBRE_CORTO[c.clave] ?? c.etiqueta.toLowerCase())
  if (!SIN_CUERPO_OBLIGATORIO.has(tipo) && !conTexto) faltan.push('cuerpo')
  return faltan
}

/** «asunto», «asunto y cuerpo», «destinatario, asunto y cuerpo». */
export const enumerar = (n: string[]): string => (n.length <= 1 ? n.join('') : `${n.slice(0, -1).join(', ')} y ${n[n.length - 1]}`)

/** El aviso breve: «Para enviar a revisión falta: asunto y cuerpo.» */
export const avisoFaltan = (accion: 'enviar a revisión' | 'numerar', faltan: string[]): string => `Para ${accion} falta: ${enumerar(faltan)}.`
