// El orden en que se ESCRIBE un proyecto de ley, que no es el de impresión (2026-12-02, §9.6 del diagnóstico del
// PL-2026-010). Lógica pura de src/ordenDeEscritura.ts. Desde la raíz:  npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ALIMENTA_A, DEPENDE, TRAMOS, dependenciasDe, enOrdenDeEscritura, faltanAntes, partesEnOrden, porDondeEmpezar } from '../src/ordenDeEscritura.ts'

const parte = (clave: string, grupo: string, palabras = 0, obligatoria = false) => ({ clave, titulo: clave, grupo, obligatoria, palabras })

// Un proyecto como nace: las dieciséis partes con que arranca, en el orden de impresión de SECCIONES_PL.
const NACE = [
  parte('titulo', 'formula', 0, true), parte('preliminar', 'formula'), parte('sustantiva', 'formula', 0, true),
  parte('dcf', 'formula'), parte('dct', 'formula'), parte('dcm', 'formula'), parte('dcd', 'formula'),
  parte('problema', 'exposicion'), parte('evidencia', 'exposicion'), parte('objetivos', 'exposicion'),
  parte('fundamentos', 'exposicion'), parte('antecedentes', 'exposicion'), parte('sectores', 'exposicion'),
  parte('efecto', 'exposicion'), parte('costo-beneficio', 'exposicion'), parte('ambiental', 'exposicion'),
  parte('comparativo', 'final'),
]

// Las claves de SECCIONES_PL (qillqasqa/servicios/proyectos_plantillas.py). Si allá nace una parte nueva, aquí falla:
// hay que decirle en qué tramo del orden de escritura va.
const TODAS = ['titulo', 'preliminar', 'sustantiva', 'dcf', 'dct', 'dcm', 'dcd', 'preambulo', 'problema', 'evidencia',
  'objetivos', 'fundamentos', 'antecedentes', 'sectores', 'efecto', 'costo-beneficio', 'ambiental', 'agenda', 'desc',
  'financiamiento', 'necesidades', 'conclusion', 'comparativo', 'anexos']

test('cada parte de la plantilla tiene su tramo, y ninguna está en dos', () => {
  const enTramos = TRAMOS.flatMap((t) => t.claves)
  assert.deepEqual([...new Set(enTramos)].length, enTramos.length)
  for (const clave of TODAS) assert.ok(enTramos.includes(clave), `sin tramo: ${clave}`)
  for (const clave of enTramos) assert.ok(TODAS.includes(clave), `tramo con una clave que no existe: ${clave}`)
})

test('el articulado se escribe antes del preliminar, de las complementarias y de la exposición', () => {
  const orden = partesEnOrden(NACE).map((p) => p.clave)
  const i = (clave: string) => orden.indexOf(clave)
  assert.ok(i('sustantiva') < i('preliminar'))
  assert.ok(i('preliminar') < i('dcf'))
  assert.ok(i('dcf') < i('fundamentos'))
  assert.ok(i('dct') < i('efecto'))
  // Lo que traen los pasos anteriores va primero, para leerlo.
  assert.deepEqual(orden.slice(0, 4), ['problema', 'evidencia', 'objetivos', 'costo-beneficio'])
  // Ninguna parte se pierde al cambiar de orden.
  assert.deepEqual([...orden].sort(), NACE.map((p) => p.clave).sort())
})

test('una parte añadida a mano cae en el tramo de su grupo, al final', () => {
  const con = [...NACE, parte('p-9', 'formula'), parte('p-10', 'exposicion'), parte('p-11', 'final')]
  const tramos = enOrdenDeEscritura(con)
  const en = (clave: string) => tramos.find((t) => t.partes.some((p) => p.clave === clave))?.clave
  assert.equal(en('p-9'), 'esqueleto')
  assert.equal(en('p-10'), 'exposicion')
  assert.equal(en('p-11'), 'cierre')
  assert.equal(tramos.find((t) => t.clave === 'esqueleto')?.partes.at(-1)?.clave, 'p-9')
})

test('un tramo sin partes no sale (la exposición es opcional parte por parte)', () => {
  const tramos = enOrdenDeEscritura([parte('titulo', 'formula'), parte('sustantiva', 'formula')])
  assert.deepEqual(tramos.map((t) => t.clave), ['esqueleto'])
})

test('por dónde empezar: la primera parte obligatoria que sigue vacía', () => {
  assert.equal(porDondeEmpezar(NACE)?.clave, 'titulo')
  const conTitulo = NACE.map((p) => (p.clave === 'titulo' ? { ...p, palabras: 15 } : p))
  assert.equal(porDondeEmpezar(conTitulo)?.clave, 'sustantiva')
  // Una parte OPCIONAL vacía no se marca: puede ser que el proyecto no la necesite (una ley nueva no lleva
  // disposiciones modificatorias, y la marca caía ahí).
  const conEsqueleto = conTitulo.map((p) => (p.clave === 'sustantiva' ? { ...p, palabras: 2249 } : p))
  assert.equal(porDondeEmpezar(conEsqueleto), null)
  // Lo heredado de los pasos anteriores, vacío o no, nunca es «por dónde empezar».
  const obligatorio = [parte('problema', 'exposicion', 0, true), ...NACE]
  assert.equal(porDondeEmpezar(obligatorio)?.clave, 'titulo')
  assert.equal(porDondeEmpezar(NACE.map((p) => ({ ...p, palabras: 10 }))), null)
})

test('qué la alimenta, a qué alimenta y qué queda obligada a honrar', () => {
  const d = dependenciasDe(NACE, 'sustantiva')
  assert.deepEqual(d.alimentan.map((p) => p.clave), ['objetivos'])      // financiamiento no está en este proyecto
  assert.ok(d.piezas[0].includes('alternativa elegida'))
  assert.ok(d.alimentaA.map((p) => p.clave).includes('preliminar'))
  assert.ok(d.obliga.includes('reserva'))
  assert.deepEqual(dependenciasDe(NACE, 'inventada'), { alimentan: [], piezas: [], alimentaA: [], obliga: '' })
  // Las transitorias repiten las cifras de «necesidades»: la dependencia está declarada en los dos sentidos.
  assert.ok(DEPENDE.dct.de?.includes('necesidades'))
  assert.ok(ALIMENTA_A.necesidades.includes('dct'))
})

test('lo que conviene escribir antes es lo que la alimenta y sigue vacío', () => {
  assert.deepEqual(faltanAntes(NACE, 'preliminar').map((p) => p.clave), ['sustantiva'])
  const escrito = NACE.map((p) => (p.clave === 'sustantiva' ? { ...p, palabras: 420 } : p))
  assert.deepEqual(faltanAntes(escrito, 'preliminar'), [])
  assert.deepEqual(faltanAntes(NACE, 'dct').map((p) => p.clave), ['sustantiva'])   // «necesidades» no está en este proyecto
})
