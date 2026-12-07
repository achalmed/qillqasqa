// Pruebas del ida y vuelta de los datos entre Word y el formulario (2026-10-29, src/datosFormulario.ts).
// Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { cambiaronGuardados, traerGuardados } from '../src/datosFormulario.ts'

const abierto = { destinatario_nombre: 'Juan Pérez', destinatario_cargo: 'Director Regional', asunto: 'Visita' }

test('el caso de Edison: el cargo que Word guardó llega al formulario abierto antes', () => {
  const guardadoPorWord = { ...abierto, destinatario_cargo: 'Directora General' }
  const formulario = traerGuardados({ ...abierto }, abierto, guardadoPorWord)
  assert.equal(formulario.destinatario_cargo, 'Directora General')
})

test('lo que la persona está escribiendo no se pisa', () => {
  const guardado = { ...abierto, destinatario_cargo: 'Directora General', asunto: 'Visita (otra pestaña)' }
  const local = { ...abierto, asunto: 'Visita de trabajo' }
  const salida = traerGuardados(local, abierto, guardado)
  assert.equal(salida.asunto, 'Visita de trabajo')
  assert.equal(salida.destinatario_cargo, 'Directora General')
})

test('ida y vuelta Word ↔ formulario sin perder nada, en cualquier orden', () => {
  // Word cambia el cargo y guarda; el formulario trae; el formulario cambia la referencia y guarda; Word trae.
  let guardado: Record<string, string> = { ...abierto }
  let word = { ...guardado }
  let baseWord = { ...guardado }
  let formulario = { ...guardado }
  let baseFormulario = { ...guardado }
  word = { ...word, destinatario_cargo: 'Jefa de Gabinete' }
  guardado = { ...word }
  baseWord = { ...guardado }
  formulario = traerGuardados(formulario, baseFormulario, guardado)
  baseFormulario = { ...guardado }
  formulario = { ...formulario, referencia: 'Oficio 12-2026' }
  guardado = { ...guardado, referencia: 'Oficio 12-2026' }
  baseFormulario = { ...guardado }
  word = traerGuardados(word, baseWord, guardado)
  assert.deepEqual(word, { ...abierto, destinatario_cargo: 'Jefa de Gabinete', referencia: 'Oficio 12-2026' })
  assert.deepEqual(formulario, word)
})

test('tras guardar, lo no tocado desde el envío toma lo normalizado; lo escrito después se queda', () => {
  const enviados = { ...abierto, destinatario_nombre: 'juan pérez' }
  const guardados = { ...abierto, destinatario_nombre: 'Juan Pérez' }
  assert.equal(traerGuardados({ ...enviados }, enviados, guardados).destinatario_nombre, 'Juan Pérez')
  const siguioEscribiendo = { ...enviados, destinatario_nombre: 'juan pérez rojas' }
  assert.equal(traerGuardados(siguioEscribiendo, enviados, guardados).destinatario_nombre, 'juan pérez rojas')
})

test('un campo que otro vació o quitó se vacía aquí si no se tocó', () => {
  const sinAsunto = { destinatario_nombre: 'Juan Pérez', destinatario_cargo: 'Director Regional' }
  assert.ok(!('asunto' in traerGuardados({ ...abierto }, abierto, sinAsunto)))
})

test('ausente y vacío valen lo mismo', () => {
  assert.ok(!cambiaronGuardados({ referencia: '' }, {}))
  assert.ok(cambiaronGuardados(abierto, { ...abierto, asunto: 'Otro' }))
})
