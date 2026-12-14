// Quién ve un borrador, en palabras (2026-12-11, src/quienLoVe.ts).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { alternarPersona, detalleQuienLoVe, equipoParaCompartir, rotuloQuienLoVe } from '../src/quienLoVe.ts'

test('el rótulo dice quién lo ve a quien mira', () => {
  assert.equal(rotuloQuienLoVe({}, 7), 'Todos')
  assert.equal(rotuloQuienLoVe({ privado: true }, 7), 'Solo usted')
  assert.equal(rotuloQuienLoVe({ privado: true, privado_con: [8, 9] }, 7), 'Usted y 2 más')
  assert.equal(rotuloQuienLoVe({ privado: true, privado_con: [8, 9] }, 8), 'Compartido con usted')
  // Al mostrarlo a todos, la lista ya no cuenta.
  assert.equal(rotuloQuienLoVe({ privado: false, privado_con: [8] }, 7), 'Todos')
})

test('el detalle nombra a las personas', () => {
  const nombres = new Map([[8, 'Ana Quispe'], [9, 'Luis Rojas'], [10, 'Rosa Huamán']])
  assert.equal(detalleQuienLoVe({ privado: true, privado_con: [8] }, nombres), 'Compartido con Ana Quispe.')
  assert.equal(detalleQuienLoVe({ privado: true, privado_con: [8, 9, 10] }, nombres), 'Compartido con Ana Quispe, Luis Rojas y Rosa Huamán.')
  assert.equal(detalleQuienLoVe({ privado: true, privado_con: [99] }, nombres), '')
  assert.equal(detalleQuienLoVe({ privado: true }, nombres), '')
})

test('el equipo para elegir: sin uno mismo, los elegidos arriba, el resto por nombre', () => {
  const equipo = [{ id: 7, nombre_completo: 'Yo Misma' }, { id: 9, nombre_completo: 'Luis' }, { id: 8, nombre_completo: 'Ana' }, { id: 10, nombre_completo: 'Álvaro' }]
  assert.deepEqual(equipoParaCompartir(equipo, [9], 7).map((m) => m.id), [9, 10, 8])
  assert.deepEqual(alternarPersona([8], 9), [8, 9])
  assert.deepEqual(alternarPersona([8, 9], 8), [9])
})
