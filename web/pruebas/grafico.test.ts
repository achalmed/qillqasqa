// Gráfico estadístico (web/src/grafico.ts, 2026-11-18): la misma regla que el PDF (qillqasqa/latex/grafico.py).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ajuste, avisosGrafico, cifra, conReferencias, desdeTexto, escala, escribirDatos, filasOrdenadas, leerDatos, numero, rango, seriesFijas, svgGrafico, tipoGrafico } from '../src/grafico.ts'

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

// --- los tipos que llegaron de Consolidados y del Observatorio (2026-12-07) -------------------------------------------

test('las clases de datafw se leen como un tipo de aquí', () => {
  assert.equal(tipoGrafico('barras_apiladas'), 'columnas_apiladas')
  assert.equal(tipoGrafico('puntos'), 'dispersion')
  assert.equal(tipoGrafico('no-existe'), 'barras')
  assert.equal(seriesFijas('dispersion'), 2)
  assert.equal(seriesFijas('calor'), null)
})

test('la recta de tendencia es la de mínimos cuadrados', () => {
  const r = ajuste([[0, 1], [1, 3], [2, 5], [3, 7]])!
  assert.ok(Math.abs(r.b - 2) < 1e-9 && Math.abs(r.a - 1) < 1e-9 && Math.abs(r.r - 1) < 1e-9)
  assert.equal(ajuste([[0, 1], [1, 1]]), null)
})

test('cada tipo nuevo dibuja su vista previa y escapa el texto', () => {
  const datos = escribirDatos({ series: ['A', 'B', 'C'], filas: [{ etiqueta: 'Puno <b>', valores: [40, 67, 3] }, { etiqueta: 'Lima', valores: [25, 30, 5] }, { etiqueta: 'Cusco', valores: [20, 53, null] }], referencias: [{ valor: 50, etiqueta: 'Meta' }], eje2: '%', tendencia: true })
  for (const tipo of ['columnas_apiladas', 'area', 'combinado', 'dispersion', 'pendiente', 'calor'] as const) {
    const svg = svgGrafico({ tipo, titulo: 't', fuente: 'f', nota: '', eje: '', unidad: '', ordenar: '', datos })
    assert.ok(svg.startsWith('<svg'), tipo)
    assert.ok(!svg.includes('<b>') && svg.includes('Puno &lt;b&gt;'), tipo)
  }
})

test('las referencias se guardan y la matriz no las dibuja', () => {
  const d = leerDatos(escribirDatos({ series: [], filas: [{ etiqueta: 'A', valores: [1] }], referencias: [{ valor: 9, etiqueta: 'Meta' }] }))
  assert.deepEqual(d.referencias, [{ valor: 9, etiqueta: 'Meta' }])
  assert.ok(svgGrafico({ tipo: 'columnas', titulo: '', fuente: '', nota: '', eje: '', unidad: '', ordenar: '', datos: escribirDatos(d) }).includes('Meta: 9'))
  assert.equal(conReferencias('calor'), false)
})
