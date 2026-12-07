/**
 * Las filas de «Normas citadas» del editor (2026-11-14; componentes/NormasCitadas.tsx): lo que llega de Inteligencia
 * Legislativa por `POST /api/referencias/normas` y cómo se lee cada norma. Puro (web/pruebas/normasCitadas.test.ts).
 */

export interface NormaCitada {
  clave: string
  legible: string
  cita: string
  por: 'enlace' | 'numero' | 'nombre' | 'presupuesto'
  en_acervo: boolean
  titulo: string
  vigencia: { estado: string; propuesto: string | null } | null
  alerta: { estado: string; texto: string } | null
  /** Las cuentas son del equipo: con otro rol, null. */
  estudios: number | null
  cuadernos: number | null
  analisis: number | null
  ruta: string
  ruta_estudio: string
  /** Buscarla en los textos de Yachay (la que no está puede estar en un proyecto del Congreso). */
  ruta_buscar?: string
}
export interface Respuesta { disponible: boolean; normas: NormaCitada[]; error?: string }

const VIGENCIA: Record<string, string> = {
  vigente: 'Vigente', modificada: 'Modificada', suspendida: 'Suspendida', derogada: 'Derogada', sin_confirmar: 'Vigencia sin confirmar',
}
const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`

/** Lo que se lee bajo la norma: su vigencia (o la alerta) y lo que el equipo hizo sobre ella. Puro. */
export function lineaDe(n: NormaCitada): string {
  if (!n.en_acervo) return n.ruta_buscar ? 'No está en el acervo · toque para buscarla' : 'No está en Yachay'
  const partes = [n.alerta?.texto || VIGENCIA[n.vigencia?.estado ?? ''] || '']
  if (n.estudios != null) {
    partes.push(n.estudios ? plural(n.estudios, 'estudio', 'estudios') : 'sin estudios')
    if (n.analisis) partes.push(plural(n.analisis, 'análisis', 'análisis'))
    if (n.cuadernos) partes.push(plural(n.cuadernos, 'cuaderno', 'cuadernos'))
  }
  return partes.filter(Boolean).join(' · ')
}

/** El título sin el «Ley N.° 32513.» con que empieza (ya va en el nombre). Puro. */
export const tituloSinNumero = (t: string) =>
  t.replace(/^(?:Ley|Decreto(?: Legislativo| Supremo| de Urgencia| Ley)?|Resoluci[oó]n \p{L}+)\s+N\.?\s*[°º]\s*[\w-]+\.\s*/u, '').trim()

const comparable = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()

/** Lo que va junto al nombre: el título (sin repetir el nombre) o, si no está en el acervo, cómo se citó. Puro. */
export function tituloDe(n: NormaCitada): string {
  const t = n.titulo ? tituloSinNumero(n.titulo) : n.cita
  return t && comparable(t) !== comparable(n.legible) ? t : ''
}
