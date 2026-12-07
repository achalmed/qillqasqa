/**
 * LAS ENTIDADES DE UNA FOTO O DE UN PEDIDO, unidas (2026-11-12, auditoría de integraciones, pendiente 5). Pura: la
 * prueba `pruebas/unirEntidades.test.ts`. Primero lo que ya se usa en la semana (las de sus pedidos), después lo que el
 * Directorio sugiere para lo escrito, sin repetir la misma entidad escrita con otras mayúsculas o tildes.
 */
const plano = (t: string) => t.normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/\s+/g, ' ').trim().toLowerCase()

export function unirEntidades(base: readonly string[], delDirectorio: readonly string[]): string[] {
  const vistos = new Set<string>()
  const salida: string[] = []
  for (const x of [...base, ...delDirectorio]) {
    const k = plano(x)
    if (!k || vistos.has(k)) continue
    vistos.add(k)
    salida.push(x.trim())
  }
  return salida
}
