// Pruebas de la unión de lo guardado por otra persona con lo escrito en la pestaña (2026-11-11, src/unionInforme.ts).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { leer, poner, unir } from '../src/unionInforme.ts'

test('lo que solo cambió la otra persona entra; lo mío se queda', () => {
  const base = { resumen: 'a', conclusiones: 'x' }
  const mio = { resumen: 'a y más', conclusiones: 'x' }
  const suyo = { resumen: 'a', conclusiones: 'x corregida' }
  const r = unir(mio, base, suyo)
  assert.deepEqual(r.unido, { resumen: 'a y más', conclusiones: 'x corregida' })
  assert.deepEqual(r.choques, [])
})

test('si las dos cambiaron el mismo texto, es un choque y se queda lo mío hasta elegir', () => {
  const r = unir({ resumen: 'mío' }, { resumen: 'a' }, { resumen: 'suyo' })
  assert.deepEqual(r.choques, [['resumen']])
  assert.equal(r.unido.resumen, 'mío')
})

test('el mismo cambio en las dos no es choque', () => {
  assert.deepEqual(unir({ resumen: 'b' }, { resumen: 'a' }, { resumen: 'b' }).choques, [])
})

test('las crónicas se unen por día y por campo', () => {
  const base = { dias: [{ fecha: '2026-10-12', relato: 'uno' }, { fecha: '2026-10-13', relato: 'dos' }] }
  const mio = { dias: [{ fecha: '2026-10-12', relato: 'uno, mío' }, { fecha: '2026-10-13', relato: 'dos' }] }
  const suyo = { dias: [{ fecha: '2026-10-12', relato: 'uno', titular: 'Titular suyo' }, { fecha: '2026-10-13', relato: 'dos, suyo' }] }
  const r = unir(mio, base, suyo)
  assert.deepEqual(r.choques, [])
  assert.deepEqual(r.unido.dias, [
    { fecha: '2026-10-12', relato: 'uno, mío', titular: 'Titular suyo' },
    { fecha: '2026-10-13', relato: 'dos, suyo' },
  ])
})

test('una crónica nueva de la otra persona entra, y el choque en un día dice cuál', () => {
  const base = { dias: [{ fecha: '2026-10-12', relato: 'uno' }] }
  const mio = { dias: [{ fecha: '2026-10-12', relato: 'mío' }] }
  const suyo = { dias: [{ fecha: '2026-10-12', relato: 'suyo' }, { fecha: '2026-10-14', relato: 'nueva' }] }
  const r = unir(mio, base, suyo)
  assert.deepEqual(r.choques, [['dias', '2026-10-12', 'relato']])
  assert.equal((r.unido.dias as { fecha: string }[]).length, 2)
})

test('la cita de cierre se une por parte', () => {
  const r = unir({ cita_cierre: { texto: 't', autor: 'Arguedas' } }, { cita_cierre: { texto: 't' } }, { cita_cierre: { texto: 't', contexto: '1965' } })
  assert.deepEqual(r.unido.cita_cierre, { texto: 't', autor: 'Arguedas', contexto: '1965' })
})

test('leer y poner en una ruta, también la de un día', () => {
  const d = { dias: [{ fecha: '2026-10-12', relato: 'uno' }], cita_cierre: { autor: 'A' } }
  assert.equal(leer(d, ['dias', '2026-10-12', 'relato']), 'uno')
  assert.deepEqual(poner(d, ['dias', '2026-10-12', 'relato'], 'otro').dias, [{ fecha: '2026-10-12', relato: 'otro' }])
  assert.deepEqual(poner(d, ['cita_cierre', 'autor'], 'B').cita_cierre, { autor: 'B' })
  assert.equal(leer(d, ['cita_cierre', 'autor']), 'A')
})
