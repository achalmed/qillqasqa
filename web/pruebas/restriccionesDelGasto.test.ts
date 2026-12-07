// Lo que el gasto ya decidió, leído del texto de las partes que lo analizaron (2026-12-02, §9.6). Las frases de prueba
// son las del PL-2026-010, el primer proyecto que recorrió el camino entero. Desde la raíz:  npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { frasesDe, lineasDeDoc, plazosDe, restriccionesDe, resumenDelGasto } from '../src/restriccionesDelGasto.ts'

/** Un documento del editor con un párrafo por texto. */
const doc = (...parrafos: string[]) => ({
  type: 'doc',
  content: parrafos.map((t) => ({ type: 'paragraph', content: [{ type: 'text', text: t }] })),
})

const FINANCIAMIENTO = doc(
  'La presente ley no crea ningún órgano, plaza, oficina ni dedicación exclusiva: la defensa del estudiante se asigna a la unidad de bienestar y empleabilidad existente.',
  'La ley entra en vigencia al día siguiente de su publicación en el diario oficial El Peruano, sin diferir su ejecución a un reglamento.',
  'El costo de cumplirla se atiende con cargo al presupuesto institucional de cada pliego, sin demandar recursos adicionales al Tesoro Público.',
)
const NECESIDADES = doc(
  'Las instituciones designan al órgano responsable y publican su estatuto en un plazo de doce meses contado desde la vigencia de la ley.',
  'La representación estudiantil se constituye en dieciocho meses y el primer informe se presenta al cierre del segundo año.',
)
const DESC = doc('Esta ley no modifica la carrera pública docente ni los derechos de los docentes y del personal administrativo.')

const PARTES = [
  { clave: 'financiamiento', titulo: 'Identificación expresa de la fuente de financiamiento', contenido: FINANCIAMIENTO },
  { clave: 'necesidades', titulo: 'Necesidades sociales básicas que se atienden', contenido: NECESIDADES },
  { clave: 'desc', titulo: 'Derechos económicos, sociales y culturales a garantizar', contenido: DESC },
]

test('el texto del editor se lee párrafo por párrafo, listas y tablas incluidas', () => {
  assert.deepEqual(lineasDeDoc(doc('Uno.', 'Dos.')), ['Uno.', 'Dos.'])
  const conLista = {
    type: 'doc',
    content: [{ type: 'bulletList', content: [{ type: 'listItem', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'a) acceso' }] }] }] }],
  }
  assert.deepEqual(lineasDeDoc(conLista), ['a) acceso'])
  assert.deepEqual(lineasDeDoc(null), [])
  assert.deepEqual(frasesDe(['Una frase corta. Otra frase bastante más larga que la anterior.']).length, 1)
})

test('una cifra del costo con cargo al presupuesto no es una restricción', () => {
  const conCifras = [{ clave: 'financiamiento', titulo: 'F', contenido: doc(
    'S/ 1 569 355 el primer año y S/ 1 060 375 al año desde el segundo, con cargo al presupuesto institucional vigente de cada institución.',
    'Esta ley no crea órgano, plaza ni pliego, ni condiciona su ejecución a la publicación de un reglamento.') }]
  const r = restriccionesDe(conCifras)
  assert.equal(r.length, 1)
  assert.ok(r[0].texto.includes('no crea órgano'))
})

test('lo que nombra un órgano, un reglamento o la carrera docente va primero', () => {
  const r = restriccionesDe(PARTES)
  assert.ok(/[oó]rgano|reglament|carrera/i.test(r[0].texto), r[0].texto)
})

test('las tres restricciones del PL-2026-010 salen de la prosa, cada una con su parte', () => {
  const r = restriccionesDe(PARTES)
  const clases = r.map((x) => x.clase)
  assert.ok(clases.includes('no-crear'))
  assert.ok(clases.includes('vigencia'))
  assert.ok(clases.includes('no-tocar'))
  assert.ok(r.find((x) => x.clase === 'no-crear')?.texto.includes('dedicación exclusiva'))
  assert.equal(r.find((x) => x.clase === 'no-tocar')?.parte, 'desc')
  assert.ok(r.find((x) => x.clase === 'vigencia')?.texto.includes('día siguiente'))
  assert.ok(r.length <= 4)
})

test('«vigencia» sola no es una restricción: ata cuando dice cuándo entra o se apoya en un reglamento', () => {
  const suelta = [{ clave: 'financiamiento', titulo: 'F', contenido: doc('El cuadro muestra la vigencia de cada medida comparada en el periodo analizado.') }]
  assert.deepEqual(restriccionesDe(suelta).filter((x) => x.clase === 'vigencia'), [])
})

test('las cifras de los plazos salen tal como están escritas, sin repetirse', () => {
  const p = plazosDe(PARTES)
  assert.equal(p.length, 1)
  assert.equal(p[0].parte, 'necesidades')
  assert.ok(p[0].cifras.includes('doce meses'))
  assert.ok(p[0].cifras.includes('dieciocho meses'))
  assert.ok(p[0].cifras.some((c) => /cierre del segundo año/i.test(c)))
  // «18 meses» y «dieciocho meses» son dos escrituras, y las dos se nombran: la transitoria tiene que decir la misma.
  const conNumero = plazosDe([{ clave: 'necesidades', titulo: 'N', contenido: doc('Plazo de 12 meses, y 12 MESES para el informe final del año.') }])
  assert.deepEqual(conNumero[0].cifras, ['12 meses'])
})

test('manda «necesidades»: los años del financiamiento suelen ser el horizonte del costo, no un plazo', () => {
  const dos = [
    { clave: 'necesidades', titulo: 'N', contenido: doc('El estatuto se publica en un plazo de doce meses.') },
    { clave: 'financiamiento', titulo: 'F', contenido: doc('El flujo se proyecta a diez años con la tasa social de descuento.') },
  ]
  assert.deepEqual(plazosDe(dos).map((p) => p.parte), ['necesidades'])
  // Si «necesidades» no dice ninguno, se mira el financiamiento.
  assert.deepEqual(plazosDe([dos[1]]).map((p) => p.parte), ['financiamiento'])
})

test('sin partes del gasto no se inventa nada', () => {
  assert.deepEqual(restriccionesDe([]), [])
  assert.deepEqual(plazosDe([]), [])
  assert.deepEqual(restriccionesDe([{ clave: 'sustantiva', titulo: 'S', contenido: FINANCIAMIENTO }]), [])
})

test('la forma corta nombra lo que ata, leyendo por cláusulas la frase que lleva las tres restricciones', () => {
  // La frase es la del PL-2026-010 (derechos a garantizar), tal como está escrita: una sola oración con las tres.
  const reales = restriccionesDe([{ clave: 'desc', titulo: 'Derechos a garantizar', contenido: doc(
    'Para no reabrir ese frente, esta ley no crea órgano, plaza ni pliego, no condiciona su ejecución a la publicación de un reglamento y no modifica la carrera pública docente ni los derechos del personal.') }])
  assert.deepEqual(resumenDelGasto(reales), ['ni órgano, ni plaza, ni pliego', 'sin reglamento', 'no toca la carrera pública docente'])
  // Ninguna forma corta es un párrafo: si lo fuera, volvería a robarle sitio al texto.
  for (const c of resumenDelGasto(restriccionesDe(PARTES))) assert.ok(c.length <= 48, c)
})

test('lo que ata de verdad no lo desplazan las frases de trámite del Tesoro', () => {
  // Visto en pantalla el 2026-12-02: «no demanda recursos adicionales» gastaba el cupo de «no-crear» y la frase que
  // reúne las tres restricciones entraba clasificada como «no-tocar».
  const r = restriccionesDe([
    { clave: 'financiamiento', titulo: 'F', contenido: doc(
      'Esta ley no demanda recursos adicionales del Tesoro Público.',
      'No requiere crédito suplementario ni transferencia de partidas.',
      'Al no irrogar gasto de inversión, no entra al Sistema Nacional de Programación Multianual.') },
    { clave: 'desc', titulo: 'D', contenido: doc(
      'Esta ley no crea órgano, plaza ni pliego y no modifica la carrera pública docente.') },
  ])
  assert.equal(r[0].parte, 'desc')
  assert.equal(r[0].clase, 'no-crear')
  assert.deepEqual(resumenDelGasto(r), ['ni órgano, ni plaza, ni pliego', 'no toca la carrera pública docente'])
})

test('sin nada que nombrar, la forma corta son las primeras palabras de la frase, no un hueco', () => {
  const r = restriccionesDe([{ clave: 'financiamiento', titulo: 'F', contenido: doc('Queda prohibido condicionar la matrícula al pago de conceptos no autorizados por el estatuto.') }])
  assert.deepEqual(resumenDelGasto(r), ['Queda prohibido condicionar la matrícula al pago de…'])
  assert.deepEqual(resumenDelGasto([]), [])
})
