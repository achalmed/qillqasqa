// El orden de la bandeja, el paso al anterior y al siguiente de la ficha y los documentos de una institución
// (2026-10-28, src/ordenBandeja.ts). Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { dirigidosA, guardarLista, leerLista, ordenar, ordenPorOmision, posicionEn } from '../src/ordenBandeja.ts'

const fila = (id: number, numero: number | null, extra: Partial<{ estado: string; oculto: boolean; actualizado_en: string; tipo_nombre: string }> = {}) => ({
  id, numero, tipo: 'oficio', tipo_nombre: extra.tipo_nombre ?? 'Oficio', fecha: '2026-10-20',
  actualizado_en: extra.actualizado_en ?? `2026-10-2${id % 10}T10:00:00Z`, estado: extra.estado ?? 'ENVIADO', oculto: extra.oculto ?? false,
})

test('por número: borradores primero, luego de mayor a menor; archivados y ocultos al final', () => {
  const filas = [fila(1, 10), fila(2, null), fila(3, 12), fila(4, 11, { estado: 'ARCHIVADO' }), fila(5, 13, { oculto: true }), fila(6, 9)]
  assert.deepEqual(ordenar(filas, 'numero', 'desc').map((d) => d.id), [2, 3, 1, 6, 5, 4])
  // Al invertir, los borradores siguen arriba (y los relegados se invierten entre sí).
  assert.deepEqual(ordenar(filas, 'numero', 'asc').map((d) => d.id), [2, 6, 1, 3, 4, 5])
})

test('los borradores van por su identificador, en la dirección del orden (2026-12-11)', () => {
  // Por última modificación salían revueltos (#600, #601, #621, #620): ahora, como los numerados.
  const filas = [fila(600, null, { actualizado_en: '2026-12-11T10:04:00Z' }), fila(601, null, { actualizado_en: '2026-12-11T10:03:00Z' }),
    fila(621, null, { actualizado_en: '2026-12-11T10:02:00Z' }), fila(620, null, { actualizado_en: '2026-12-11T10:01:00Z' }), fila(7, 214)]
  assert.deepEqual(ordenar(filas, 'numero', 'desc').map((d) => d.id), [621, 620, 601, 600, 7])
  assert.deepEqual(ordenar(filas, 'numero', 'asc').map((d) => d.id), [600, 601, 620, 621, 7])
  // «Reciente» sigue siendo por lo último tocado.
  assert.deepEqual(ordenar(filas, 'reciente', 'desc').map((d) => d.id).slice(0, 2), [600, 601])
})

test('el orden por omisión: lo guardado o, si no, por número de mayor a menor', () => {
  assert.deepEqual(ordenPorOmision(null), { orden: 'numero', dir: 'desc' })
  const almacen = { getItem: (k: string) => ({ qillqa_orden2: 'reciente', qillqa_orden_dir2: 'asc' } as Record<string, string>)[k] ?? null }
  assert.deepEqual(ordenPorOmision(almacen), { orden: 'reciente', dir: 'asc' })
  assert.deepEqual(ordenPorOmision({ getItem: () => 'cualquiera' }), { orden: 'numero', dir: 'desc' })
})

test('anterior y siguiente, sin dar la vuelta', () => {
  assert.deepEqual(posicionEn([7, 3, 9], 3), { anterior: 7, siguiente: 9, posicion: 2, total: 3 })
  assert.deepEqual(posicionEn([7, 3, 9], 7), { anterior: null, siguiente: 3, posicion: 1, total: 3 })
  assert.deepEqual(posicionEn([7, 3, 9], 9), { anterior: 3, siguiente: null, posicion: 3, total: 3 })
  assert.deepEqual(posicionEn([7, 3, 9], 5), { anterior: null, siguiente: null, posicion: 0, total: 3 })
})

test('la lista de la bandeja va y vuelve por la sesión', () => {
  const datos = new Map<string, string>()
  const almacen = { getItem: (k: string) => datos.get(k) ?? null, setItem: (k: string, v: string) => void datos.set(k, v) }
  assert.equal(leerLista(almacen), null)
  guardarLista([4, 8, 15], almacen)
  assert.deepEqual(leerLista(almacen), [4, 8, 15])
  guardarLista([], almacen)
  assert.equal(leerLista(almacen), null)
  assert.equal(leerLista({ getItem: () => { throw new Error('bloqueado') } }), null)
})

test('los documentos dirigidos a una institución, por su nombre o sus siglas', () => {
  const filas = [
    { id: 1, instituciones: ['Fondo Editorial del Congreso de la República'] },
    { id: 2, instituciones: ['Ministerio de Educación (MINEDU)'] },
    { id: 3, instituciones: ['MINEDU'] },
    { id: 4, instituciones: ['Ministerio de Educación del Perú, sede Ayacucho'] },
    { id: 5, instituciones: [] },
  ]
  assert.deepEqual(dirigidosA(filas, { nombre: 'fondo editorial del congreso de la republica' }).map((d) => d.id), [1])
  assert.deepEqual(dirigidosA(filas, { nombre: 'Ministerio de Educación', siglas: 'MINEDU' }).map((d) => d.id), [2, 3])
  assert.deepEqual(dirigidosA(filas, { nombre: '' }), [])
})

test('por fecha de cambio: «Descendente» es del más reciente al más antiguo', () => {
  const filas = [fila(1, 10), fila(3, 12), fila(2, 11)]
  assert.deepEqual(ordenar(filas, 'reciente', 'desc').map((d) => d.id), [3, 2, 1])
  assert.deepEqual(ordenar(filas, 'reciente', 'asc').map((d) => d.id), [1, 2, 3])
})

test('los documentos que nombra una referencia: clase, número y, si viene, año', async () => {
  const { citadosEn } = await import('../src/ordenBandeja.ts')
  const docs = [
    { id: 1, numero: 10, tipo_nombre: 'Oficio', numero_completo: 'Oficio N.º 0010-2026-2027-ABC' },
    { id: 2, numero: 10, tipo_nombre: 'Memorando', numero_completo: 'Memorando N.º 0010-2026-2027-ABC' },
    { id: 3, numero: 7, tipo_nombre: 'Oficio', numero_completo: 'Oficio N.º 0007-2025-2026-ABC' },
  ]
  assert.deepEqual(citadosEn(docs, 'Oficio N.° 0010-2026-2027-ABC-CD/CRP').map((d) => d.id), [1])
  assert.deepEqual(citadosEn(docs, 'a) Memorando 10\nb) Oficio N.º 7-2025').map((d) => d.id), [2, 3])
  assert.deepEqual(citadosEn(docs, 'Oficio N.º 7-2024; Ley 27806').map((d) => d.id), [])
})

test('buscador de la bandeja: sin tildes, palabra por palabra y por responsable (2026-11-13)', async () => {
  const { coincideBusqueda } = await import('../src/ordenBandeja.ts')
  const d = {
    numero_completo: 'OF-0148-2026', asunto: 'Pedido de información presupuestal', destinatario: 'Rosa García Ñahui',
    destinatarios: ['Rosa García Ñahui'], instituciones: ['Gobierno Regional de Ayacucho'], tipo_nombre: 'Oficio',
    fecha: '2026-11-12', responsable: 'Luis Quispe', procesado_por: '',
  }
  assert.equal(coincideBusqueda(d, 'garcia'), true, 'sin tildes')
  assert.equal(coincideBusqueda(d, 'NAHUI'), true, 'sin eñe ni mayúsculas')
  assert.equal(coincideBusqueda(d, 'ayacucho oficio'), true, 'palabras en cualquier orden y de campos distintos')
  assert.equal(coincideBusqueda(d, 'quispe'), true, 'por responsable')
  assert.equal(coincideBusqueda(d, 'garcia lima'), false, 'todas las palabras deben estar')
  assert.equal(coincideBusqueda(d, '   '), true, 'vacío no filtra')
})
