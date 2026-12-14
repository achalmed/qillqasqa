/**
 * Lo puro de la ventana «Enviar» (2026-10-31, componentes/DialogoEnviar.tsx), probado en pruebas/mensajeEnvio.test.ts.
 */

/** Lo que se recuerda para los documentos siguientes (el propósito es de cada documento). */
export const RECORDABLES = ['saludo', 'presentacion', 'coordinacion', 'agradecimiento', 'despedida'] as const

/** El número para WhatsApp con su código de país: «+51987654321» (se pega en un chat nuevo o en los contactos). */
export function numeroParaCopiar(texto: string): string {
  const d = texto.replace(/\D/g, '')
  if (!d) return ''
  return `+${d.length === 9 && d.startsWith('9') ? `51${d}` : d}`
}

/** ¿El formulario difiere de la plantilla en lo que se recuerda? Con reunión, la coordinación es del documento. */
export function difiereDeFabrica(valores: Record<string, string>, fabrica: Record<string, string>, conReunion: boolean): boolean {
  return RECORDABLES.some((k) => !(k === 'coordinacion' && conReunion) && (valores[k] ?? '').trim() !== (fabrica[k] ?? '').trim())
}

/** El enlace `mailto:` de un mensaje. La dirección va con su «@» (RFC 6068): codificada como `%40`, Outlook la deja como
 *  un destinatario sin resolver («a@b.pe <a@b.pe>», 2026-12-11). Varias direcciones, separadas por coma. */
export function enlaceCorreo(para: string, asunto: string, cuerpo: string): string {
  const direcciones = para.split(/[;,]/).map((d) => d.trim()).filter(Boolean)
    .map((d) => encodeURIComponent(d).replace(/%40/gi, '@')).join(',')
  return `mailto:${direcciones}?subject=${encodeURIComponent(asunto)}&body=${encodeURIComponent(cuerpo)}`
}
