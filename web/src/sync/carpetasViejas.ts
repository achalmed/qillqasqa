// LAS CARPETAS VIEJAS DE LA CARPETA SINCRONIZADA (2026-10-28, Edison: en las laptops quedaban «tres carpetas con el
// mismo nombre», OF-0178 del 27 y del 28, y no era la primera vez). En el servidor la carpeta de un documento cambia de
// nombre cuando cambian su fecha, su asunto o su número (un borrador que se numera); la sincronización bajaba la nueva
// y apartaba los archivos viejos, pero dejaba la carpeta vieja. Aquí se decide cuáles sobran; sincronizador.ts las
// aparta a `.qillqa-retirados/` (nunca las borra). Puro: lo prueba pruebas/carpetasViejas.test.ts.

/** El nombre de la carpeta de un documento: «OF-0178-20261028-asunto…», «OF-BORRADOR0375-20261026-…». Lo que no lo
 *  parece (una carpeta del usuario, los meses de Recibidos) nunca se toca. */
const CARPETA_DOCUMENTO = /^[A-Z]{2,6}-(?:\d{2,6}|BORRADOR\d+)-\d{8}(?:-|$)/

/**
 * Las carpetas de documento que ya no vienen del servidor: las que están en la carpeta local (`locales`, rutas
 * «Clasificación/Carpeta» del segundo nivel) bajo una clasificación que el manifiesto usa y no son carpeta de ningún
 * archivo del manifiesto.
 */
export function carpetasViejas(locales: readonly string[], rutasManifiesto: readonly string[]): string[] {
  const vigentes = new Set<string>()
  const clasificaciones = new Set<string>()
  for (const r of rutasManifiesto) {
    const partes = r.split('/').filter(Boolean)
    if (partes.length < 2) continue
    clasificaciones.add(partes[0])
    for (let i = 1; i < partes.length; i++) vigentes.add(partes.slice(0, i).join('/'))
  }
  return locales.filter((ruta) => {
    const [clasificacion, nombre, ...resto] = ruta.split('/').filter(Boolean)
    return !resto.length && !!nombre && clasificaciones.has(clasificacion) && CARPETA_DOCUMENTO.test(nombre) && !vigentes.has(ruta)
  })
}

type Entradas = { entries: () => AsyncIterable<[string, FileSystemHandle]> }

/** Las carpetas del segundo nivel («Oficios/OF-0178-…»), sin las ocultas (`.qillqa-…`). */
async function carpetasLocales(dir: FileSystemDirectoryHandle): Promise<string[]> {
  const salida: string[] = []
  for await (const [clase, h] of (dir as unknown as Entradas).entries()) {
    if (h.kind !== 'directory' || clase.startsWith('.')) continue
    for await (const [nombre, h2] of (h as unknown as Entradas).entries()) {
      if (h2.kind === 'directory' && !nombre.startsWith('.')) salida.push(`${clase}/${nombre}`)
    }
  }
  return salida
}

/** Los archivos de una carpeta, con su subruta, para apartarlos. */
async function archivosDe(carpeta: FileSystemDirectoryHandle, base: string, salida: { ruta: string; carpeta: FileSystemDirectoryHandle; nombre: string }[]) {
  for await (const [nombre, h] of (carpeta as unknown as Entradas).entries()) {
    if (h.kind === 'directory') await archivosDe(h as FileSystemDirectoryHandle, `${base}/${nombre}`, salida)
    else salida.push({ ruta: `${base}/${nombre}`, carpeta, nombre })
  }
}

/**
 * Aparta las carpetas de documento que el servidor renombró (2026-10-28, Edison: «tres carpetas con el mismo nombre»
 * en las laptops): sus archivos van a `.qillqa-retirados/<misma subruta>` y la carpeta vacía se quita. Una carpeta con
 * un firmado «…[R].pdf» que no se pudo incorporar se deja: es de la persona hasta que se resuelva.
 */
export async function apartarCarpetasViejas(dir: FileSystemDirectoryHandle, rutasManifiesto: readonly string[], retirados: string): Promise<number> {
  if (!rutasManifiesto.length) return 0
  let n = 0
  for (const ruta of carpetasViejas(await carpetasLocales(dir), rutasManifiesto)) {
    try {
      const [clase, nombre] = ruta.split('/')
      const padre = await dir.getDirectoryHandle(clase)
      const vieja = await padre.getDirectoryHandle(nombre)
      const archivos: { ruta: string; carpeta: FileSystemDirectoryHandle; nombre: string }[] = []
      await archivosDe(vieja, ruta, archivos)
      if (archivos.some((a) => /\[\s*R\s*\]\.pdf$/i.test(a.nombre))) continue
      for (const a of archivos) {
        const partes = a.ruta.split('/')
        partes.pop()
        let destino = await dir.getDirectoryHandle(retirados, { create: true })
        for (const p of partes) destino = await destino.getDirectoryHandle(p, { create: true })
        const original = await (await a.carpeta.getFileHandle(a.nombre)).getFile()
        const w = await (await destino.getFileHandle(a.nombre, { create: true })).createWritable()
        await w.write(await original.arrayBuffer())
        await w.close()
        await a.carpeta.removeEntry(a.nombre)
      }
      await padre.removeEntry(nombre, { recursive: true })
      n += 1
    } catch {
      /* la que no se pudo apartar queda para la próxima vez */
    }
  }
  return n
}
