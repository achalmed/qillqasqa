// Cómo le fue a lo buscado en la bandeja y el orden por relevancia (2026-12-09, Edison: salían «documentos que nada
// tienen que ver»; src/ordenBandeja.ts). El servidor dice en cada fila con cuál de los cuatro ámbitos la halló y con
// qué otras formas buscó; aquí solo se redacta la línea y se ordena. Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { avisaLaBusqueda, notaDeBusqueda, ordenar } from '../src/ordenBandeja.ts'

const fila = (id: number, puntaje: number, numero: number | null = id) => ({
  id, numero, tipo: 'oficio', tipo_nombre: 'Oficio', fecha: '2026-12-01',
  actualizado_en: '2026-12-01T10:00:00Z', estado: 'ENVIADO', oculto: false, puntaje,
})

test('por relevancia manda el puntaje, no el número ni la fecha', () => {
  const filas = [fila(1, 2), fila(2, 8), fila(3, 4)]
  assert.deepEqual(ordenar(filas, 'relevancia', 'desc').map((d) => d.id), [2, 3, 1])
  // La dirección NO invierte la relevancia: lo que más se acerca va siempre primero.
  assert.deepEqual(ordenar(filas, 'relevancia', 'asc').map((d) => d.id), [2, 3, 1])
})

test('a igual puntaje, el orden de siempre', () => {
  assert.deepEqual(ordenar([fila(1, 5, 10), fila(2, 5, null), fila(3, 5, 12)], 'relevancia', 'desc').map((d) => d.id), [2, 3, 1])
})

test('hallado en la ficha y sin formas añadidas, la lista habla sola', () => {
  assert.equal(notaDeBusqueda([{ modo: 'exacta' }], 'agua'), '')
  assert.equal(avisaLaBusqueda([{ modo: 'exacta' }]), false)
})

test('avisa cuando lo que halló no está en ninguna ficha', () => {
  const nota = notaDeBusqueda([{ modo: 'texto' }], 'agua')
  assert.match(nota, /^Ninguna ficha lo dice: esto lo dice en el texto del documento\.$/)
  assert.equal(avisaLaBusqueda([{ modo: 'texto' }]), true)
})

test('avisa cuando tuvo que aflojar o buscar por parecido', () => {
  assert.match(notaDeBusqueda([{ modo: 'aproximada' }], 'agua potable'), /^Ninguno tiene todo lo buscado/)
  assert.equal(notaDeBusqueda([{ modo: 'parecida' }], ' manrrique '), 'Nada decía «manrrique»: esto se le parece.')
  assert.equal(avisaLaBusqueda([{ modo: 'parecida' }]), true)
})

test('dice con qué otras formas se buscó', () => {
  assert.equal(notaDeBusqueda([{ modo: 'exacta', tambien: ['ministerio de educacion'] }], 'minedu'),
    'También se buscó «ministerio de educacion».')
})

test('con la lista vacía o un servidor viejo no inventa nada', () => {
  assert.equal(notaDeBusqueda([], 'agua'), '')
  assert.equal(notaDeBusqueda([{}], 'agua'), '')
  assert.equal(avisaLaBusqueda([]), false)
})
