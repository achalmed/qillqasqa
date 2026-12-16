// Pruebas de los separadores por día de la bandeja (2026-10-27, src/diasBandeja.ts). Correr desde web/:
//   node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { claveDia, conSeparadores, etiquetaDia, seccionBandeja } from '../src/diasBandeja.ts'

test('etiquetas del día', () => {
  const hoy = new Date(2026, 9, 27, 10)
  assert.equal(etiquetaDia('2026-10-27', hoy), 'Hoy')
  assert.equal(etiquetaDia('2026-10-26', hoy), 'Ayer')
  assert.equal(etiquetaDia('2026-10-22', hoy), 'jueves 22 de octubre')
  assert.equal(etiquetaDia('2025-12-31', hoy), 'miércoles 31 de diciembre de 2025')
})

test('el día sigue al orden', () => {
  const numerado = { numero: 5, fecha: '2026-10-20', actualizado_en: '2026-10-27T15:00:00Z' }
  const borrador = { numero: null, fecha: '2026-10-20', actualizado_en: '2026-10-25T15:00:00Z' }
  assert.equal(claveDia(numerado, 'numero'), '2026-10-20')
  // Los borradores del orden por número también van por día, el de su fecha (2026-12-15, «Mi área de trabajo»).
  assert.equal(claveDia(borrador, 'numero'), '2026-10-20')
  assert.equal(claveDia(borrador, 'reciente'), '2026-10-25')
  assert.equal(claveDia(numerado, 'tipo'), '')
})

test('un separador donde cambia el día', () => {
  const filas = conSeparadores(['a1', 'a2', 'b1'], (f) => (f.startsWith('a') ? '2026-10-27' : '2026-10-26'))
  assert.deepEqual(filas.map((x) => (x.tipo === 'dia' ? x.clave : x.fila)), ['2026-10-27', 'a1', 'a2', '2026-10-26', 'b1'])
  assert.equal(conSeparadores(['a'], () => '').length, 1)
})

test('los borradores en su tramo y los numerados en el suyo, cada uno con sus días (2026-11-17, 2026-12-15)', () => {
  const docs = [
    { id: 'b1', numero: null, fecha: '2026-11-17', actualizado_en: '2026-11-17T15:00:00Z' },
    { id: 'b2', numero: null, fecha: '2026-11-17', actualizado_en: '2026-11-16T15:00:00Z' },
    { id: 'n1', numero: 236, fecha: '2026-11-16', actualizado_en: '2026-11-16T15:00:00Z' },
  ]
  const filas = conSeparadores(docs, (d) => claveDia(d, 'numero'), (d) => seccionBandeja(d, 'numero'))
  assert.deepEqual(filas.map((x) => (x.tipo === 'fila' ? x.fila.id : x.tipo === 'seccion' ? `${x.clave}:${x.n}` : x.clave)), [
    'sin-numero:2', '2026-11-17', 'b1', 'b2', 'numerados:1', '2026-11-16', 'n1',
  ])
  assert.equal(conSeparadores(docs, () => '', (d) => seccionBandeja(d, 'tipo')).length, 3)
})

test('dentro de cada día, un rótulo por tipo con cuántos trae (2026-12-15)', () => {
  const docs = [
    { id: 1, numero: 304, tipo_nombre: 'Oficio', fecha: '2026-12-15', actualizado_en: '2026-12-15T15:00:00Z' },
    { id: 2, numero: 303, tipo_nombre: 'Oficio', fecha: '2026-12-15', actualizado_en: '2026-12-15T15:00:00Z' },
    { id: 3, numero: 20, tipo_nombre: 'Oficio múltiple', fecha: '2026-12-15', actualizado_en: '2026-12-15T15:00:00Z' },
    { id: 4, numero: 302, tipo_nombre: 'Oficio', fecha: '2026-12-14', actualizado_en: '2026-12-14T15:00:00Z' },
  ]
  const filas = conSeparadores(docs, (d) => claveDia(d, 'numero'), (d) => seccionBandeja(d, 'numero'), (d) => d.tipo_nombre)
  assert.deepEqual(filas.map((x) => (x.tipo === 'fila' ? x.fila.id : x.tipo === 'dia' ? x.clave : `${x.clave}:${x.n}`)), [
    'numerados:4', '2026-12-15', 'Oficio:2', 1, 2, 'Oficio múltiple:1', 3, '2026-12-14', 'Oficio:1', 4,
  ])
})
