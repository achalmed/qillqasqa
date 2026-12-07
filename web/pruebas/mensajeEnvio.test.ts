// Pruebas de lo puro de la ventana «Enviar» (2026-10-31, src/mensajeEnvio.ts). Correr desde web/:
//   node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { difiereDeFabrica, numeroParaCopiar } from '../src/mensajeEnvio.ts'

test('el número de WhatsApp se copia con su código de país', () => {
  assert.equal(numeroParaCopiar('51987654321'), '+51987654321')
  assert.equal(numeroParaCopiar('987 654 321'), '+51987654321')
  assert.equal(numeroParaCopiar('+34 600 123 456'), '+34600123456')
  assert.equal(numeroParaCopiar(''), '')
  assert.equal(numeroParaCopiar('sin número'), '')
})

test('restablecer se ofrece solo si algo recordable difiere de la plantilla', () => {
  const fabrica = { saludo: '', presentacion: 'Me comunico', coordinacion: 'Coordinemos', despedida: 'Saludos', proposito: 'a' }
  assert.equal(difiereDeFabrica({ ...fabrica, proposito: 'otro' }, fabrica, false), false)
  assert.equal(difiereDeFabrica({ ...fabrica, despedida: 'Un abrazo' }, fabrica, false), true)
  assert.equal(difiereDeFabrica({ ...fabrica, saludo: 'Estimado' }, fabrica, false), true)
  // Con reunión, la coordinación es del documento: no cuenta.
  assert.equal(difiereDeFabrica({ ...fabrica, coordinacion: 'La reunión es el 12' }, fabrica, true), false)
})
