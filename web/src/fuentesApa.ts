// La referencia APA 7 de una fuente de un proyecto de ley, para mostrarla entera en «Fuentes y archivos» (2026-11-16,
// Edison: «las fuentes deben ser estrictamente en sistema APA, en todo el sistema Qillqa»). No escribe otro formateador:
// la cita de Zotero manda; una referencia que ya tiene la forma APA se deja; una norma, un dato o una página se componen
// con los de Tiqsi (`@qillqa/tiqsi/apa`). Lo demás queda como se escribió y `apa` dice si falta la forma. Puro.
import { pareceApa, referenciaApa, referenciaNorma, referenciaPagina } from '@qillqa/tiqsi/apa'

export interface FuenteProyecto {
  tipo: string
  referencia: string
  url: string
  clave_externa: string
  resuelta?: { cita?: string } | null
}

// «004-2019-JUS», «013-2023-PCM»: el año va en el número de la norma.
const ANIO_EN_NUMERO = /\b\d{1,4}-((?:19|20)\d{2})-[A-ZÁÉÍÓÚÑ]/i

/** La referencia APA de la fuente y si la tiene de verdad (`apa: false` = como se escribió, sin la forma APA). */
export function referenciaDeFuente(f: FuenteProyecto): { texto: string; apa: boolean } {
  const ref = String(f.referencia ?? '').trim()
  const url = String(f.url ?? '').trim()
  const cita = String(f.resuelta?.cita ?? '').trim()
  if (cita) return { texto: cita, apa: true }
  if (pareceApa(ref)) return { texto: ref, apa: true }
  if (!ref) return { texto: '', apa: false }
  if (f.tipo === 'norma') return { texto: referenciaNorma(ref, '', ANIO_EN_NUMERO.exec(ref)?.[1] ?? null, '', url), apa: true }
  if (f.tipo === 'dato') return { texto: referenciaApa(ref, url), apa: true }
  if (url) return { texto: referenciaPagina(ref, '', '', '', url), apa: true }
  return { texto: ref, apa: false }
}
