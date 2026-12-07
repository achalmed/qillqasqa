// Los paquetes enlazados (@qillqa/tiqsi) bajo Node, sin compilar (2026-11-12). Node sigue el enlace de node_modules hasta la
// carpeta real (~/Documents/tiqsi/web), y desde ahí no encuentra lo que el paquete declara como dependencia par (TipTap):
// esa carpeta no tiene node_modules, a propósito (una sola copia, la del anfitrión). Este gancho reintenta desde aquí lo que
// no se encontró: lo de npm se resuelve en el node_modules de Qillqasqa, como lo hacen vite y tsc con `preserveSymlinks`.
// Lo usan el servidor de edición simultánea (colab/servidor.ts, que carga el esquema DESPUÉS de importar este archivo) y
// las pruebas (`node --import ./web/enlazados.ts`). Se registra al importarlo; importarlo dos veces no hace nada más.
import { registerHooks } from 'node:module'

const AQUI = import.meta.url
const RELATIVO = /^(\.|\/|file:|node:|data:)/

registerHooks({
  resolve(especificador, contexto, siguiente) {
    try {
      return siguiente(especificador, contexto)
    } catch (e) {
      if ((e as { code?: string }).code !== 'ERR_MODULE_NOT_FOUND' || RELATIVO.test(especificador)) throw e
      return siguiente(especificador, { ...contexto, parentURL: AQUI })
    }
  },
})
