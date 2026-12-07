// Gráfico estadístico (web/src/grafico.ts, 2026-11-18): la misma regla que el PDF (qillqasqa/latex/grafico.py).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { avisosGrafico, cifra, desdeTexto, escala, filasOrdenadas, leerDatos, numero, rango, svgGrafico } from '../src/grafico.ts'

test('cifras escritas a mano y en español', () => {
  assert.equal(numero('1.250,5'), 1250.5)
  assert.equal(numero('3 533'), 3533)
  assert.equal(numero('n.d.'), null)
  assert.equal(cifra(81.7), '81,7')
  assert.equal(cifra(10000), '10 000')
  assert.equal(cifra(100, 'S/'), 'S/ 100')
  assert.equal(rango(10, 20, 'días'), 'de 10 a 20 días')
})

test('escala redonda, igual que el PDF', () => {
  assert.deepEqual(escala(0, 21), [0, 5, 10, 15, 20, 25])
  assert.deepEqual(escala(0, 954), [0, 200, 400, 600, 800, 1000])
})

test('barras de mayor a menor salvo que se pida otro orden', () => {
  const filas = [{ etiqueta: 'Lima', valores: [1] }, { etiqueta: 'Puno', valores: [21] }]
  assert.deepEqual(filasOrdenadas('barras', '', filas).map((f) => f.etiqueta), ['Puno', 'Lima'])
  assert.deepEqual(filasOrdenadas('barras', 'no', filas).map((f) => f.etiqueta), ['Lima', 'Puno'])
  assert.deepEqual(filasOrdenadas('lineas', '', filas).map((f) => f.etiqueta), ['Lima', 'Puno'])
})

test('pegar desde Excel, con series en el encabezado', () => {
  const d = desdeTexto('Año\tPIM\tDevengado\n2024\t560\t400\n2025\t600\t420', 'lineas')
  assert.deepEqual(d.series, ['PIM', 'Devengado'])
  assert.deepEqual(d.filas[1].valores, [600, 420])
  assert.equal(desdeTexto('22 jun;Marcha en Huanta', 'cronologia').filas[0].texto, 'Marcha en Huanta')
})

test('la vista previa escapa el texto y avisa lo que falta', () => {
  const datos = JSON.stringify({ filas: [{ etiqueta: '<script>', valores: [3] }] })
  const svg = svgGrafico({ tipo: 'barras', titulo: '', fuente: '', nota: '', eje: '', unidad: '', ordenar: '', datos })
  assert.ok(svg.includes('&lt;script&gt;') && !svg.includes('<script>'))
  assert.equal(avisosGrafico({ tipo: 'barras', titulo: '', fuente: '', datos }).length, 2)
  assert.deepEqual(leerDatos('no es json'), { series: [], filas: [] })
})
