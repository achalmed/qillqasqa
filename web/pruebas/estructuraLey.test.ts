// Numeración del proyecto de ley en el editor (2026-12-01): el título preliminar va en números romanos y el
// articulado en cifras. Lógica pura de src/estructuraLey.ts, la misma que usa «Renumerar» (un editor de TipTap
// necesita un DOM que estas pruebas no tienen: se mira `renumeracionDe`, que hace la cuenta y el recorte iguales).
// Correr desde la raíz del repo:  npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { plantillaParte, renumeracionDe } from '../src/estructuraLey.ts'

// El preliminar del proyecto 10 (PL-2026-010), que es donde apareció el defecto: tres artículos en romanos, uno
// con el separador «.» y otro con «.-», como quedaron escritos.
const PRELIMINAR_10 = [
  'Artículo I. Principios del estatuto',
  'Artículo II.- Aplicación inmediata',
  'Artículo III. Interpretación',
]

test('el preliminar en romanos no se mueve: ni el número, ni el separador, ni el epígrafe', () => {
  assert.deepEqual(renumeracionDe(PRELIMINAR_10, 'preliminar'), PRELIMINAR_10)
})

test('el articulado en cifras no se mueve', () => {
  const sustantiva = [
    'TÍTULO I',
    'DISPOSICIONES GENERALES',
    'Artículo 1.- Objeto de la ley',
    'Artículo 2.- Finalidad',
    'CAPÍTULO I',
    'Artículo 3.- Ámbito de aplicación',
  ]
  assert.deepEqual(renumeracionDe(sustantiva, 'sustantiva'), sustantiva)
})

test('un romano en el articulado no es un artículo: ni se renumera ni corre la cuenta', () => {
  // Fuera del preliminar el romano es el defecto que el verificador señala («preliminar_romanos» al revés): el
  // editor lo deja tal cual, y los artículos en cifras siguen su propia cuenta.
  assert.deepEqual(
    renumeracionDe(['Artículo 1.- Objeto', 'Artículo IV.- Algo', 'Artículo 2.- Finalidad'], 'sustantiva'),
    ['Artículo 1.- Objeto', 'Artículo IV.- Algo', 'Artículo 2.- Finalidad'],
  )
})

test('«Renumerar» pasa a romanos el preliminar escrito en cifras, y rehace el orden', () => {
  // Es el defecto que el verificador observa desde el 2026-11-30 (regla «preliminar_romanos», que mira si el
  // número son dígitos): «Renumerar todo» lo corrige en los proyectos ya escritos.
  assert.deepEqual(renumeracionDe(['Artículo 1.- Objeto', 'Artículo 2.- Ámbito'], 'preliminar'),
                   ['Artículo I.- Objeto', 'Artículo II.- Ámbito'])
  // Huecos y desorden: la cuenta es por posición, no por el número escrito.
  assert.deepEqual(renumeracionDe(['Artículo I. Uno', 'Artículo V. Dos', 'Artículo 7. Tres'], 'preliminar'),
                   ['Artículo I. Uno', 'Artículo II. Dos', 'Artículo III. Tres'])
  assert.deepEqual(renumeracionDe(Array.from({ length: 9 }, (_, i) => `Artículo ${i + 1}. x`), 'preliminar').at(-1),
                   'Artículo IX. x')
})

test('las divisiones y las disposiciones no cambian de alfabeto en el preliminar', () => {
  assert.deepEqual(renumeracionDe(['TÍTULO PRELIMINAR', 'CAPÍTULO 2', 'Artículo 1. Objeto'], 'preliminar'),
                   ['TÍTULO PRELIMINAR', 'CAPÍTULO I', 'Artículo I. Objeto'])
  assert.deepEqual(renumeracionDe(['PRIMERA.- Reglamentación', 'SEGUNDA.- Financiamiento'], 'dcf'),
                   ['PRIMERA.- Reglamentación', 'SEGUNDA.- Financiamiento'])
})

test('lo que no es un artículo se queda donde está', () => {
  // «Artículo Importante» no es el artículo I: detrás del romano no puede venir otra letra (igual que en el
  // generador, latex/proyecto_ley.py). Y el número con letra se queda en cifras: «Artículo IA» no lo volvería a
  // leer como artículo ni el editor ni el generador.
  for (const clave of ['preliminar', 'sustantiva']) {
    assert.deepEqual(renumeracionDe(['Artículo Importante de la ley'], clave), ['Artículo Importante de la ley'])
    assert.deepEqual(renumeracionDe(['Artículo 1A.- Añadido'], clave), ['Artículo 1A.- Añadido'])
  }
})

test('la estructura base del preliminar nace en romanos', () => {
  const titulos = (clave: string) =>
    ((plantillaParte(clave) as { content?: { type: string; content?: { text?: string }[] }[] } | null)?.content ?? [])
      .filter((n) => n.type === 'heading')
      .map((n) => n.content?.[0]?.text ?? '')
  assert.deepEqual(titulos('preliminar'), ['Artículo I.- [Principio]'])
  // El articulado sigue en cifras.
  assert.deepEqual(titulos('sustantiva'),
                   ['Artículo 1.- Objeto de la ley', 'Artículo 2.- Finalidad', 'Artículo 3.- Ámbito de aplicación'])
})
