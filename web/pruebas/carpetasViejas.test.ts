// Las carpetas viejas de la carpeta sincronizada (2026-10-28, src/sync/carpetasViejas.ts).
// Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { carpetasViejas } from '../src/sync/carpetasViejas.ts'

const manifiesto = [
  'Oficios/OF-0178-20261028-justificacion-de-inasistencia/OF-0178-2026-2027_Justificacion.pdf',
  'Oficios/OF-0177-20261028-pongo-de-conocimiento/OF-0177-2026-2027_Pongo.pdf',
  'Oficios/OF-0177-20261028-pongo-de-conocimiento/anexos/ADJ-1.pdf',
  'Recibidos/2026-10/Carta-123.pdf',
]

test('las carpetas que el servidor renombró sobran; las vigentes no', () => {
  const locales = [
    'Oficios/OF-0178-20261027-justificacion-de-inasistencia',
    'Oficios/OF-0178-20261027-solicito-licencia-para',
    'Oficios/OF-0178-20261028-justificacion-de-inasistencia',
    'Oficios/OF-BORRADOR0375-20261026-ambiente',
    'Oficios/OF-0177-20261028-pongo-de-conocimiento',
  ]
  assert.deepEqual(carpetasViejas(locales, manifiesto), [
    'Oficios/OF-0178-20261027-justificacion-de-inasistencia',
    'Oficios/OF-0178-20261027-solicito-licencia-para',
    'Oficios/OF-BORRADOR0375-20261026-ambiente',
  ])
})

test('lo que no parece carpeta de documento, o está fuera de una clasificación del sistema, no se toca', () => {
  const locales = ['Oficios/Mis notas', 'Recibidos/2026-09', 'Personal/OF-0001-20260101-algo', 'Oficios/OF-0178-20261027-x/sub']
  assert.deepEqual(carpetasViejas(locales, manifiesto), [])
})

test('con el manifiesto vacío (sin servidor) no sobra nada', () => {
  assert.deepEqual(carpetasViejas(['Oficios/OF-0178-20261027-x'], []), [])
})

// Una carpeta en memoria con lo que usa apartarCarpetasViejas de la API de archivos del navegador.
class Dir {
  kind = 'directory' as const
  hijos = new Map<string, Dir | Arch>()
  name: string
  constructor(name: string) { this.name = name }
  async *entries() { yield* this.hijos.entries() }
  async getDirectoryHandle(n: string, o?: { create?: boolean }) {
    const h = this.hijos.get(n)
    if (h instanceof Dir) return h
    if (h || !o?.create) throw new Error('NotFound')
    const d = new Dir(n); this.hijos.set(n, d); return d
  }
  async getFileHandle(n: string, o?: { create?: boolean }) {
    const h = this.hijos.get(n)
    if (h instanceof Arch) return h
    if (h || !o?.create) throw new Error('NotFound')
    const a = new Arch(n); this.hijos.set(n, a); return a
  }
  async removeEntry(n: string, o?: { recursive?: boolean }) {
    const h = this.hijos.get(n)
    if (h instanceof Dir && h.hijos.size && !o?.recursive) throw new Error('NotEmpty')
    this.hijos.delete(n)
  }
}
class Arch {
  kind = 'file' as const
  datos = ''
  name: string
  constructor(name: string) { this.name = name }
  async getFile() { const d = this.datos; return { arrayBuffer: async () => d } }
  async createWritable() { return { write: async (x: string) => { this.datos = x }, close: async () => {} } }
}
async function poner(raiz: Dir, ruta: string, datos: string) {
  const partes = ruta.split('/'); const nombre = partes.pop() as string
  let d = raiz
  for (const p of partes) d = await d.getDirectoryHandle(p, { create: true })
  ;(await d.getFileHandle(nombre, { create: true })).datos = datos
}
function arbol(d: Dir, base = ''): string[] {
  return [...d.hijos].flatMap(([n, h]) => (h instanceof Dir ? arbol(h, `${base}${n}/`) : [`${base}${n}=${h.datos}`])).sort()
}

test('aparta las carpetas viejas enteras a .qillqa-retirados y deja las vigentes y las ajenas', async () => {
  const { apartarCarpetasViejas } = await import('../src/sync/carpetasViejas.ts')
  const raiz = new Dir('Qillqa')
  await poner(raiz, 'Oficios/OF-0178-20261028-justificacion-de-inasistencia/OF-0178-2026-2027_Justificacion.pdf', 'nuevo')
  await poner(raiz, 'Oficios/OF-0178-20261027-justificacion-de-inasistencia/OF-0178-2026-2027_Justificacion.pdf', 'viejo')
  await poner(raiz, 'Oficios/OF-0178-20261027-solicito-licencia-para/anexos/ADJ-1.pdf', 'anexo')
  await poner(raiz, 'Oficios/OF-BORRADOR0375-20261026-ambiente/borrador.pdf', 'b')
  await poner(raiz, 'Oficios/OF-0170-20261020-con-firmado/OF-0170[R].pdf', 'firmado')
  await poner(raiz, 'Oficios/Mis notas/nota.txt', 'mía')
  const n = await apartarCarpetasViejas(raiz as unknown as FileSystemDirectoryHandle, manifiesto, '.qillqa-retirados')
  assert.equal(n, 3)
  assert.deepEqual(arbol(raiz), [
    '.qillqa-retirados/Oficios/OF-0178-20261027-justificacion-de-inasistencia/OF-0178-2026-2027_Justificacion.pdf=viejo',
    '.qillqa-retirados/Oficios/OF-0178-20261027-solicito-licencia-para/anexos/ADJ-1.pdf=anexo',
    '.qillqa-retirados/Oficios/OF-BORRADOR0375-20261026-ambiente/borrador.pdf=b',
    'Oficios/Mis notas/nota.txt=mía',
    'Oficios/OF-0170-20261020-con-firmado/OF-0170[R].pdf=firmado',
    'Oficios/OF-0178-20261028-justificacion-de-inasistencia/OF-0178-2026-2027_Justificacion.pdf=nuevo',
  ])
  // Una segunda pasada ya no encuentra nada que apartar.
  assert.equal(await apartarCarpetasViejas(raiz as unknown as FileSystemDirectoryHandle, manifiesto, '.qillqa-retirados'), 0)
})
