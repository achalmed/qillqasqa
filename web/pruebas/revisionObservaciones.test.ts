// A qué parte va a parar cada observación de la revisión con IA (2026-11-28, src/parteObservacion.ts). La clave que
// manda es la que trae la línea; cuando no la trae —o trae una inventada— se deduce de lo que dice, y si no hay
// nada claro queda general, para llevarla a mano con «Mover a…». Correr desde web/:
//   node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { observacionesPorCampo, parteQueMenciona } from '../src/parteObservacion.ts'

const CLAVES = new Set(['cuerpo', 'asunto', 'referencia', 'anexo', 'con_copia', 'fecha', 'destinatario_nombre'])
const SIN_ACEPTAR = new Set<string>()

test('la parte que menciona: lo de dentro del texto es del cuerpo', () => {
  assert.equal(parteQueMenciona('La nota al pie conserva su texto; confirmar la cita del literal e).', CLAVES), 'cuerpo')
  assert.equal(parteQueMenciona('El numeral 4 no precisa el plazo.', CLAVES), 'cuerpo')
})

test('la parte que menciona: reconoce las del formulario por su nombre', () => {
  assert.equal(parteQueMenciona('El asunto no resume el pedido.', CLAVES), 'asunto')
  assert.equal(parteQueMenciona('No se recibieron referencias que cotejar.', CLAVES), 'referencia')
  assert.equal(parteQueMenciona('Confirmar si debe figurar en copia.', CLAVES), 'con_copia')
})

test('la parte que menciona: no adivina si encajan dos', () => {
  assert.equal(parteQueMenciona('El asunto no coincide con la referencia citada.', CLAVES), '')
})

test('la parte que menciona: no inventa una que el documento no tiene', () => {
  assert.equal(parteQueMenciona('El asunto no resume el pedido.', new Set<string>()), '')
})

test('la parte que menciona: sin pista, general', () => {
  assert.equal(parteQueMenciona('Revisar el tono del escrito antes de firmarlo.', CLAVES), '')
})

test('la clave de la línea manda sobre lo que el texto mencione', () => {
  const [o] = observacionesPorCampo(['referencia: el asunto quedó largo'], SIN_ACEPTAR, CLAVES)
  assert.equal(o.seccion, 'referencia')
})

test('una línea sin clave se coloca por lo que dice', () => {
  const [o] = observacionesPorCampo(['La nota al pie cita una norma derogada.'], SIN_ACEPTAR, CLAVES)
  assert.equal(o.seccion, 'cuerpo')
  assert.equal(o.tipo, 'observacion')
  assert.equal(o.texto, 'Revisión con IA: La nota al pie cita una norma derogada.')
})

test('«general:» deja de ser un cajón de sastre: también se deduce', () => {
  const [o] = observacionesPorCampo(['general: el asunto no resume el pedido'], SIN_ACEPTAR, CLAVES)
  assert.equal(o.seccion, 'asunto')
})

test('lo ya corregido va como nota, y solo si ese campo se aceptó', () => {
  const aceptadas = new Set(['asunto'])
  assert.equal(observacionesPorCampo(['asunto: corregido "a" → "b" (tildes)'], aceptadas, CLAVES)[0].tipo, 'nota')
  assert.equal(observacionesPorCampo(['asunto: corregido "a" → "b" (tildes)'], SIN_ACEPTAR, CLAVES).length, 0)
})
