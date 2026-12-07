/**
 * PEGAR EL RESULTADO DE UN PROMPT en Gestión documental, Proyectos de ley y la Semana (Qillqasqa Q6b-2d, 2026-10-21):
 * los tipos de lo que devuelve `POST /api/<modulo>/pegar` y la parte pura, suyos (la tabla de diferencias en su copia
 * idéntica `pegado.ts`); la constancia del pegado (`pegado.registrar`) y el texto de un mensaje del chat
 * (`chat.texto_de_mensaje`) los da el anfitrión por nombre. Sola, sin ellos: no hay constancia ni «Registrar desde el
 * chat», y pegar sigue funcionando con el endpoint del módulo.
 */
import { useEffect, useState } from 'react'
import { ErrorApi, servicio } from '@qillqa/tiqsi'
import type { Diferencia } from './pegado'

export { textoValor, tipoDelBloque, valorDelBloque } from './pegado'
export type { Diferencia } from './pegado'

export interface LecturaPegado {
  tipo: string
  version: number | null
  titulo: string
  modulo: string
  fuente: 'yaml' | 'rotulos' | ''
  errores: string[]
  avisos: string[]
  /** clave → {valor, opciones}: lo que no casó con el vocabulario. */
  dudas: Record<string, { valor: string; opciones: string[] }>
}

export interface RespuestaPegado<P = Record<string, unknown>> {
  lectura: LecturaPegado
  campos: Record<string, unknown>
  informativos: Record<string, unknown>
  diferencias: Diferencia[]
  /** Lo que había fuera del bloque (el mensaje para el grupo). */
  resto: string
  propuestas?: P
}

/** Lo que la constancia necesita de un pegado aplicado sobre un formulario. */
export interface PegadoAplicado {
  tipo: string
  version: number | null
  fuente: string
  texto: string
  campos_propuestos: Record<string, unknown>
  aceptadas: Set<string>
  rechazadas: string[]
}

/** El 422 de un pegado que no es ningún formato: errores claros. */
const esPegadoInvalido = (e: unknown): e is ErrorApi & { detalle: { errores: string[] } } =>
  e instanceof ErrorApi && typeof e.detalle === 'object' && e.detalle !== null && (e.detalle as { codigo?: string }).codigo === 'pegado_invalido'

/** El mensaje para la persona cuando el pegado falla: la primera causa, en una frase. */
export function mensajePegado(e: unknown): string {
  if (esPegadoInvalido(e)) return e.detalle.errores[0] ?? 'No se reconoció el formato.'
  return e instanceof Error ? e.message : 'No se pudo leer lo pegado.'
}

/** Constancia del pegado aplicado (la del anfitrión; un fallo o su falta no deshacen el guardado). */
export async function registrarPegado(datos: {
  tipo: string
  version?: number | null
  fuente?: string
  texto: string
  campos_propuestos: Record<string, unknown>
  campos_aplicados: Record<string, unknown>
  rechazados: string[]
  entidad: string
}): Promise<void> {
  try {
    await servicio<(d: typeof datos) => Promise<void>>('pegado.registrar')?.(datos)
  } catch {
    /* la constancia es secundaria: el registro ya se hizo por el módulo */
  }
}

/** El texto de un mensaje del chat (`?pegar=<id>` desde «Registrar en …»); sin chat, vacío. */
export async function textoDeMensaje(mid: number | string): Promise<string> {
  return (await servicio<(m: number | string) => Promise<string>>('chat.texto_de_mensaje')?.(mid)) ?? ''
}

/** Copia un texto plano al portapapeles; sin portapapeles moderno (sin HTTPS) o sin permiso, a la antigua. */
export async function copiarTexto(texto: string): Promise<void> {
  if (typeof navigator.clipboard?.writeText === 'function' && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(texto)
      return
    } catch {
      // Sin permiso (un navegador embebido, la pestaña sin foco tras una espera): el respaldo de abajo (2026-10-31).
    }
  }
  const caja = document.createElement('textarea')
  caja.value = texto
  Object.assign(caja.style, { position: 'fixed', left: '-10000px', top: '0' })
  document.body.appendChild(caja)
  caja.select()
  const ok = document.execCommand('copy')
  caja.remove()
  if (!ok) throw new Error('No se pudo copiar.')
}

/** Pausa breve tras «Leer»: «Registrar» aparece donde estaba «Leer» y un doble toque en el celular registraba sin
 *  revisar. Devuelve `true` durante `ms` milisegundos desde que la vista previa queda lista. */
export function usePausaTrasLeer(listo: boolean, ms = 800): boolean {
  const [pausa, setPausa] = useState(false)
  useEffect(() => {
    if (!listo) return
    setPausa(true)
    const t = window.setTimeout(() => setPausa(false), ms)
    return () => window.clearTimeout(t)
  }, [listo, ms])
  return pausa
}
