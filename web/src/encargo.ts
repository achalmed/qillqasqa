/**
 * «A mi cargo» (2026-10-27): una sola regla para la bandeja y el Formato Word. Es mío lo que me encargaron y, si
 * nadie tiene el encargo, lo que procesé yo (Edison: «cuando uno procesa y no dio encargo a nadie, es el
 * encargado»). Pruebas: pruebas/encargo.test.ts.
 */
import { miId } from './sesion.ts'

export interface ConEncargo {
  responsable_id?: number | null
  responsable?: string
  procesado_por_id?: number | null
  procesado_por?: string
}

/** ¿Está a cargo de `yo`? El encargo manda; sin encargo, quien lo procesó. Pura. */
export function esAMiCargo(d: ConEncargo, yo: { id: number | null; nombre: string | null }): boolean {
  if (d.responsable_id != null) return d.responsable_id === yo.id
  if (d.responsable) return Boolean(yo.nombre) && d.responsable === yo.nombre
  if (d.procesado_por_id != null) return d.procesado_por_id === yo.id
  return Boolean(yo.nombre) && Boolean(d.procesado_por) && d.procesado_por === yo.nombre
}

/** La regla con la sesión de este navegador. */
export const esMio = (d: ConEncargo): boolean => esAMiCargo(d, { id: miId(), nombre: localStorage.getItem('qillqa_nombre') })
