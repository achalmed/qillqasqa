// Pruebas del comparador de versiones, parte pura (2026-11-28, src/diferencias.ts). Correr desde web/:
//   node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { compararEnFilas, compararTextos, type FilaComparada } from '../src/diferencias.ts'

/** El texto de un lado, tal como lo pintarían los paneles. */
const lado = (filas: FilaComparada[], cual: 'izquierda' | 'derecha') =>
  filas
    .map((f) => f[cual])
    .filter((t): t is NonNullable<typeof t> => t !== null)
    .map((trozos) => trozos.map((t) => t.texto).join(''))
    .join('\n')

/** Lo marcado en un lado: lo que la pantalla tacha o subraya. */
const marcado = (filas: FilaComparada[], cual: 'izquierda' | 'derecha') =>
  filas.flatMap((f) => (f[cual] ?? []).filter((t) => t.tipo !== 'igual').map((t) => t.texto))

test('cada panel reconstruye su versión completa', () => {
  const antes = 'Primero.\nSegundo párrafo con error.\nTercero.'
  const despues = 'Primero.\nSegundo párrafo con acierto.\nCuarto.\nTercero.'
  const filas = compararEnFilas(antes, despues)
  assert.equal(lado(filas, 'izquierda'), antes)
  assert.equal(lado(filas, 'derecha'), despues)
})

test('una palabra cambiada se marca sola, y cada lado solo ve lo suyo', () => {
  const filas = compararEnFilas('Se remite el informe final.', 'Se remite el informe preliminar.')
  assert.equal(filas.length, 1)
  // El punto viaja pegado a la palabra: la pieza es «final.», no «final».
  assert.deepEqual(marcado(filas, 'izquierda'), [' final.'])
  assert.deepEqual(marcado(filas, 'derecha'), [' preliminar.'])
})

test('un párrafo agregado deja el panel de antes en blanco, y al revés', () => {
  const agregado = compararEnFilas('Uno.', 'Uno.\nDos.')
  assert.deepEqual(agregado[1], { izquierda: null, derecha: [{ tipo: 'agregado', texto: 'Dos.' }] })
  const quitado = compararEnFilas('Uno.\nDos.', 'Uno.')
  assert.deepEqual(quitado[1], { izquierda: [{ tipo: 'quitado', texto: 'Dos.' }], derecha: null })
})

test('las líneas iguales van en la misma fila, lado a lado', () => {
  const filas = compararEnFilas('a\nb\nc', 'a\nB\nc')
  assert.equal(filas.length, 3)
  assert.deepEqual(filas[0], { izquierda: [{ tipo: 'igual', texto: 'a' }], derecha: [{ tipo: 'igual', texto: 'a' }] })
  assert.deepEqual(marcado(filas, 'izquierda'), ['b'])
  assert.deepEqual(marcado(filas, 'derecha'), ['B'])
  assert.deepEqual(filas[2].izquierda, [{ tipo: 'igual', texto: 'c' }])
})

test('sin texto no hay filas, y un texto igual no marca nada', () => {
  assert.deepEqual(compararEnFilas('', ''), [])
  const filas = compararEnFilas('Igual.', 'Igual.')
  assert.deepEqual(marcado(filas, 'izquierda'), [])
  assert.deepEqual(marcado(filas, 'derecha'), [])
})

test('la vista en línea sigue dando un solo texto con las dos marcas', () => {
  const trozos = compararTextos('uno dos', 'uno tres')
  assert.equal(trozos.map((t) => t.texto).join(''), 'uno dos tres')
  assert.deepEqual(
    trozos.map((t) => t.tipo),
    ['igual', 'quitado', 'agregado'],
  )
})
