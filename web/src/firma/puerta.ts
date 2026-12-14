// La puerta de firma, del lado de la página (2026-12-11): lo puro, sin red ni React.
// Las reglas viven en el servidor (qillqasqa/servicios/puerta_firma.py); aquí solo se ayuda a escribir el código
// y a decir cuánto falta. Lo prueba web/pruebas/puertaFirma.test.ts.

/** El mismo alfabeto del servidor: sin 0/O ni 1/I/L, que se confunden al copiar de una pantalla a otra. */
export const ALFABETO = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
export const LARGO = 12
const GRUPO = 4

/** La cabecera en que viaja el código: nunca en la dirección, que queda en el registro del servidor. */
export const CABECERA = 'X-Puerta-Firma'

/** Lo tecleado, como se muestra: mayúsculas, solo letras y cifras del alfabeto, en grupos de cuatro. */
export function formatearCodigo(texto: string): string {
  const crudo = [...texto.toUpperCase()].filter((c) => ALFABETO.includes(c)).slice(0, LARGO).join('')
  return crudo.replace(new RegExp(`(.{${GRUPO}})(?=.)`, 'g'), '$1-')
}

export function codigoCompleto(texto: string): boolean {
  return formatearCodigo(texto).replace(/-/g, '').length === LARGO
}

/** «24 min», «1 h 05 min», «40 s»: lo que falta para que la puerta se cierre sola. */
export function tiempoRestante(segundos: number): string {
  const s = Math.max(0, Math.floor(segundos))
  if (s < 60) return `${s} s`
  const min = Math.floor(s / 60)
  if (min < 60) return `${min} min`
  return `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, '0')} min`
}

/** Cuánto falta ahora, dado cuánto faltaba al entrar y cuándo se entró (el reloj de la laptop puede estar mal:
 *  se cuenta desde lo que dijo el servidor, no desde la hora de vencimiento). */
export function restanteAhora(segundosAlEntrar: number, entroEn: number, ahora: number): number {
  return Math.max(0, Math.floor(segundosAlEntrar - (ahora - entroEn) / 1000))
}

/** El nombre que el firmador le pone al firmado: «…[R].pdf» junto al PDF. */
export function nombreDelFirmado(nombrePdf: string): string {
  const punto = nombrePdf.toLowerCase().endsWith('.pdf') ? nombrePdf.length - 4 : nombrePdf.length
  return `${nombrePdf.slice(0, punto)}[R].pdf`
}

export interface DocumentoDePuerta {
  id: number
  numero: string
  asunto: string
  nombre: string
  paginas: number | null
  firmado: boolean
}

/** «2 de 3 firmados» o «Todo firmado»: el resumen de la puerta en una línea. */
export function avance(documentos: Pick<DocumentoDePuerta, 'firmado'>[]): string {
  const listos = documentos.filter((d) => d.firmado).length
  if (!documentos.length) return 'Sin documentos'
  if (listos === documentos.length) return 'Todo firmado'
  return `${listos} de ${documentos.length} firmados`
}

/** El nombre de archivo que trae `Content-Disposition` (`filename*=utf-8''…` manda sobre `filename="…"`), o ''. */
export function nombreEnCabecera(cabecera: string | null): string {
  if (!cabecera) return ''
  const extendido = /filename\*\s*=\s*(?:utf-8|UTF-8)''([^;]+)/.exec(cabecera)
  if (extendido) {
    try {
      return decodeURIComponent(extendido[1].trim())
    } catch {
      return ''
    }
  }
  const simple = /filename\s*=\s*"([^"]+)"/.exec(cabecera) ?? /filename\s*=\s*([^;]+)/.exec(cabecera)
  return simple ? simple[1].trim() : ''
}
