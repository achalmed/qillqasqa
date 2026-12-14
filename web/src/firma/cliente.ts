// La puerta de firma: las llamadas de la página PÚBLICA (2026-12-11). No usa `api()` de Tiqsi a propósito: ese pone la
// ficha de sesión, guarda lecturas y, ante un 401, cierra la sesión y manda al ingreso. Aquí no hay sesión: hay un
// código, que viaja en una cabecera y vive solo en la memoria de la página (ni en la dirección ni en el almacén del
// navegador: al cerrar la pestaña no queda con qué volver a entrar).
import { CABECERA, nombreEnCabecera, type DocumentoDePuerta } from './puerta'

const BASE = '/api/publico/firma'

export class ErrorPuerta extends Error {
  estado: number
  constructor(mensaje: string, estado = 0) {
    super(mensaje)
    this.estado = estado
  }
}

/** La puerta ya no abre (venció, se cerró o el código no es): la página vuelve a pedir el código. */
export const noAbre = (e: unknown): boolean => e instanceof ErrorPuerta && e.estado === 404

async function error(r: Response): Promise<ErrorPuerta> {
  const cuerpo = await r.json().catch(() => null)
  const d = (cuerpo as { detail?: unknown } | null)?.detail
  if (typeof d === 'string') return new ErrorPuerta(d, r.status)
  if (r.status === 429) return new ErrorPuerta('Demasiados intentos. Espere unos minutos.', 429)
  if (r.status === 413) return new ErrorPuerta('El archivo pesa demasiado.', 413)
  if (r.status >= 500) return new ErrorPuerta('El sistema no responde ahora. Intente de nuevo en un momento.', r.status)
  return new ErrorPuerta(`No se pudo completar (error ${r.status}).`, r.status)
}

async function pedir(codigo: string, ruta: string, init: RequestInit = {}): Promise<Response> {
  let r: Response
  try {
    r = await fetch(`${BASE}${ruta}`, {
      ...init, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer',
      headers: { ...(init.headers as Record<string, string> | undefined), [CABECERA]: codigo },
    })
  } catch {
    throw new ErrorPuerta('No hay conexión con el sistema. Revise el internet e intente de nuevo.')
  }
  if (!r.ok) throw await error(r)
  return r
}

export interface Entrada {
  segundos: number
  documentos: (DocumentoDePuerta & { disponible: boolean })[]
  /** Lo que esta puerta ya dejó en la laptop antes de esta entrada (otra pestaña, una recarga). */
  por_borrar?: string[]
}

export async function entrar(codigo: string): Promise<Entrada> {
  return (await (await pedir(codigo, '/entrar', { method: 'POST' })).json()) as Entrada
}

/** Baja el PDF vigente y lo guarda con el nombre que tiene AHORA en el servidor (si el documento cambió de asunto, su
 *  PDF se llama distinto que al entrar). Cada vez lo pide de nuevo: nunca sale de una copia. Devuelve ese nombre. */
export async function descargar(codigo: string, documento: number, nombre: string): Promise<string> {
  const r = await pedir(codigo, `/documentos/${documento}/pdf`)
  const vigente = nombreEnCabecera(r.headers.get('content-disposition')) || nombre || `documento-${documento}.pdf`
  const url = URL.createObjectURL(await r.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = vigente
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 30_000)
  return vigente
}

export interface Recibido {
  estado: 'incorporado' | 'ya_estaba' | 'retirado' | 'anterior' | 'pendiente'
  documento: number
  motivos: string[]
}

export async function subirFirmado(codigo: string, documento: number, archivo: File): Promise<Recibido> {
  const cuerpo = new FormData()
  cuerpo.append('archivo', archivo, archivo.name)
  return (await (await pedir(codigo, `/documentos/${documento}/firmado`, { method: 'POST', body: cuerpo })).json()) as Recibido
}

export async function terminar(codigo: string): Promise<string[]> {
  const r = (await (await pedir(codigo, '/terminar', { method: 'POST' })).json()) as { por_borrar?: string[] }
  return r.por_borrar ?? []
}
