/**
 * LAS ENTIDADES DEL DIRECTORIO para la Semana (2026-11-12, auditoría de integraciones, pendiente 5): las de los pedidos
 * (`Pedidos.tsx`) y las de las fotos (`VisorFoto.tsx`, `Fotos.tsx`) se sugieren del mismo modo, con la misma forma
 * (sus siglas o, sin ellas, su nombre), para que una foto y un pedido nombren igual a la misma entidad. Sin Directorio
 * (la Semana sola), ninguna sugerencia: se escribe a mano.
 */
import { useRef, useState } from 'react'
import { api } from '@qillqa/tiqsi'
import { unirEntidades } from './unirEntidades'

export async function sugerirEntidades(q: string): Promise<string[]> {
  if (q.trim().length < 2) return []
  try {
    return (await api<{ nombre: string; siglas: string }[]>(`/api/directorio/instituciones?q=${encodeURIComponent(q.trim())}&limite=12`))
      .map((i) => i.siglas || i.nombre)
  } catch {
    return []
  }
}

/** Las opciones de un campo de entidades: `base` (las de la semana) y, al escribir, las del Directorio. */
export function useEntidades(base: readonly string[]) {
  const [delDirectorio, setDelDirectorio] = useState<string[]>([])
  const temporizador = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const buscar = (q: string) => {
    if (temporizador.current) clearTimeout(temporizador.current)
    temporizador.current = setTimeout(() => { void sugerirEntidades(q).then(setDelDirectorio) }, 250)
  }
  return { opciones: unirEntidades(base, delDirectorio), buscar }
}
