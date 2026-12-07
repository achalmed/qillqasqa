// El nombre con que un adjunto sale en la línea «Adj.» (2026-10-22): el de un documento, no el de un archivo.
/** ¿Es un nombre de archivo y no el de un documento? «IMG_20261022_1530», «WhatsApp Image 2026-10-22 at…»,
 *  «scan0001», «documento (1)», «oficio_final_v2»: guiones bajos, rachas de cifras o copias numeradas. */
export function pareceArchivo(nombre: string): boolean {
  const n = nombre.trim()
  if (!n) return false
  return /_/.test(n) || /\d{6,}/.test(n) || /\(\d+\)\s*$/.test(n)
    || /^(img|dsc|pxl|scan|escaneo|whatsapp|captura|screenshot|document|documento|doc|file|archivo|sin t[ií]tulo|untitled)[\s\d-]*$/i.test(n)
    || /^(img|dsc|pxl|scan|whatsapp image|screenshot|captura de pantalla)(\b|\d)/i.test(n)
}

// Las extensiones que trae un archivo al elegirlo (o al copiar su nombre).
const EXTENSION = /\.(pdf|docx?|xlsx?|pptx?|od[tsp]|rtf|txt|csv|jpe?g|png|heic|webp|gif|tiff?|zip|rar)$/i
// Un nombre de la convención del sistema («OF-0158-2026-2027_Asunto», «FIRM-…», «ADJ-OF-…»): el servidor lo convierte
// en «Copia del Oficio N°…»; se deja tal cual.
const CONVENCION = /^(?:ADJ-[A-Z]+-(?:\d{1,5}|SN)-\d{4}(?:-\d{4})?[_-])?(?:(?:FIRM|CR|RESP|ADJ)-)?[A-Z]{2,10}-\d{1,5}-\d{4}(?:-\d{4})?(?:[_\s-]|$)/

/**
 * El nombre con que se guarda un adjunto, limpio (2026-10-31, Edison: el diálogo le decía «parece el nombre de un
 * archivo» y no lo dejaba avanzar). Nunca rechaza: quita la extensión y la copia numerada («(2)»), cambia los guiones
 * bajos por espacios y junta los espacios; los nombres de la convención del sistema quedan tal cual. Pura.
 */
export function limpiarNombre(nombre: string): string {
  let n = (nombre ?? '').trim().replace(EXTENSION, '').trim()
  if (CONVENCION.test(n)) return n
  n = n.replace(/\s*\(\d{1,3}\)\s*$/, '').replace(/_+/g, ' ').replace(/\s+/g, ' ').trim()
  return n
}
