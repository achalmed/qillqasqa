// Pruebas de lo mínimo para pasar de fase (2026-10-29, src/minimos.ts; el espejo de tests/test_minimos.py).
// Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { avisoFaltan, cuerpoConTexto, faltantes } from '../src/minimos.ts'

const OFICIO = [
  { clave: 'destinatario_tratamiento', etiqueta: 'Tratamiento', tipo: 'oculto' },
  { clave: 'destinatario_nombre', etiqueta: 'Destinatario(s)', tipo: 'destinatarios' },
  { clave: 'destinatario_cargo', etiqueta: 'Cargo', tipo: 'oculto', opcional: true },
  { clave: 'destinatario_institucion', etiqueta: 'Institución', tipo: 'texto', opcional: true },
  { clave: 'asunto', etiqueta: 'Asunto', tipo: 'area' },
  { clave: 'fecha', etiqueta: 'Fecha', tipo: 'fecha' },
]
const VACIO = { type: 'doc', content: [{ type: 'paragraph' }] }
const CUERPO = { type: 'doc', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Me dirijo a usted.' }] }] }

test('el oficio sin nada no pasa, y el aviso dice qué falta', () => {
  const faltan = faltantes('oficio', OFICIO, { fecha: '2026-10-27' }, cuerpoConTexto(VACIO))
  assert.deepEqual(faltan, ['destinatario', 'asunto', 'cuerpo'])
  assert.equal(avisoFaltan('enviar a revisión', faltan), 'Para enviar a revisión falta: destinatario, asunto y cuerpo.')
})

test('con destinatario, asunto, fecha y cuerpo, pasa', () => {
  assert.deepEqual(faltantes('oficio', OFICIO, { destinatario_nombre: 'Juan', asunto: 'Visita', fecha: '2026-10-29' }, cuerpoConTexto(CUERPO)), [])
})

test('la moción no exige cuerpo', () => {
  assert.deepEqual(faltantes('mocion', [{ clave: 'acuerdo', etiqueta: 'Acuerdo', tipo: 'area' }], {}, false), ['acuerdo'])
})

test('el destinatario vale con su cargo o su institución, sin nombre (SOMUN-SJB)', () => {
  const campos = { destinatario_cargo: 'Secretario General', asunto: 'Visita', fecha: '2026-10-29' }
  assert.deepEqual(faltantes('oficio', OFICIO, campos, true), [])
  assert.deepEqual(faltantes('oficio', OFICIO, { destinatario_institucion: 'SOMUN', asunto: 'V', fecha: 'x' }, true), [])
  assert.deepEqual(faltantes('oficio', OFICIO, { asunto: 'V', fecha: 'x' }, true), ['destinatario'])
  assert.deepEqual(faltantes('oficio', OFICIO, campos, false), ['cuerpo'])
})
