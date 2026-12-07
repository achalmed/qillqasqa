// Pruebas de cómo se lee cada norma citada en el editor (2026-11-14, src/normasCitadas.ts). Correr desde web/:
//   node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { lineaDe, tituloDe, tituloSinNumero, type NormaCitada } from '../src/normasCitadas.ts'

const base: NormaCitada = {
  clave: 'ley_30220', legible: 'Ley 30220', cita: 'Ley N° 30220', por: 'numero', en_acervo: true, titulo: 'Ley N.° 30220. Universitaria',
  vigencia: { estado: 'vigente', propuesto: null }, alerta: null, estudios: 2, cuadernos: 1, analisis: 1,
  ruta: '/inteligencia/norma/ley_30220', ruta_estudio: '/inteligencia/estudios?norma=ley_30220', ruta_buscar: '/inteligencia/buscar?q=Ley',
}

test('la línea dice la vigencia o la alerta y lo que hizo el equipo', () => {
  assert.equal(lineaDe(base), 'Vigente · 2 estudios · 1 análisis · 1 cuaderno')
  assert.equal(lineaDe({ ...base, alerta: { estado: 'derogada', texto: 'Derogada por la Ley 31000' }, estudios: 0, analisis: 0, cuadernos: 0 }),
    'Derogada por la Ley 31000 · sin estudios')
  assert.equal(lineaDe({ ...base, vigencia: { estado: 'sin_confirmar', propuesto: null }, estudios: null }), 'Vigencia sin confirmar')
  assert.equal(lineaDe({ ...base, en_acervo: false }), 'No está en el acervo · toque para buscarla')
  assert.equal(lineaDe({ ...base, en_acervo: false, ruta_buscar: '' }), 'No está en Yachay')
})

test('el título sin el número con que empieza y sin repetir el nombre', () => {
  assert.equal(tituloSinNumero('Ley N.° 32513. Presupuesto del sector público para el año fiscal 2026'), 'Presupuesto del sector público para el año fiscal 2026')
  assert.equal(tituloSinNumero('Texto Único Ordenado de la Ley N.° 27444. D.S. 004-2019-JUS'), 'Texto Único Ordenado de la Ley N.° 27444. D.S. 004-2019-JUS')
  assert.equal(tituloDe(base), 'Universitaria')
  assert.equal(tituloDe({ ...base, legible: 'Ley 15232', titulo: 'Ley 15232' }), '')
  const fuera = { ...base, clave: '', en_acervo: false, titulo: '', legible: 'Ley de Presupuesto del Sector Público para el Año Fiscal 2027' }
  assert.equal(tituloDe({ ...fuera, cita: fuera.legible }), '')
})
