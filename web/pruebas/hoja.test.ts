// La hoja de cálculo de las tablas dentro del esquema de Qillqasqa (2026-11-12). La lógica y sus casos compartidos viven en
// Tiqsi (@qillqa/tiqsi/hoja, web/pruebas/hoja.test.ts); aquí, que el esquema de los documentos la monte y la escriba en las
// celdas. Corre con el gancho de los enlazados: `npm run web:pruebas` (node --import ./web/enlazados.ts).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { getSchema } from '@tiptap/core'
import { EditorState, TextSelection } from '@tiptap/pm/state'
import { completarHojas } from '@qillqa/tiqsi/hoja'
import { extensionesDocumento } from '../src/extensiones/esquema.ts'

const esquema = getSchema(extensionesDocumento({ historial: false }))
const celda = (texto: string, tipo = 'tableCell', attrs: Record<string, unknown> = {}) =>
  ({ type: tipo, attrs, content: [{ type: 'paragraph', content: texto ? [{ type: 'text', text: texto }] : [] }] })
const docTabla = (attrs: Record<string, unknown>, filas: unknown[]) =>
  esquema.nodeFromJSON({ type: 'doc', content: [{ type: 'table', attrs, content: filas }, { type: 'paragraph' }] })
const textos = (d: ReturnType<typeof docTabla>) => {
  const salida: string[][] = []
  d.firstChild!.forEach((f) => { const fila: string[] = []; f.forEach((c) => fila.push(c.textContent)); salida.push(fila) })
  return salida
}

test('el editor numera, suma y da formato en las celdas; lo de siempre no se toca', () => {
  const d = docTabla({ numerar: true }, [
    { type: 'tableRow', content: [celda('', 'tableHeader'), celda('Proyecto', 'tableHeader'), celda('CUI', 'tableHeader'), celda('Monto', 'tableHeader', { formato: 'moneda' })] },
    { type: 'tableRow', content: [celda(''), celda('A'), celda('2502788'), celda('1500')] },
    { type: 'tableRow', content: [celda('9'), celda('B'), celda('2611223'), celda('250.5')] },
    { type: 'tableRow', attrs: { tipo: 'total' }, content: [celda(''), celda('Total'), celda(''), celda('')] },
  ])
  // El cursor en el párrafo de después: ninguna celda está en edición.
  const estado = EditorState.create({ doc: d, selection: TextSelection.create(d, d.content.size - 1) })
  const tr = estado.tr
  assert.ok(completarHojas(estado, tr))
  assert.deepEqual(textos(tr.doc), [['N.°', 'Proyecto', 'CUI', 'Monto'], ['1', 'A', '2502788', 'S/ 1,500.00'], ['2', 'B', '2611223', 'S/ 250.50'], ['', 'Total', '', 'S/ 1,750.50']])
  const alineaciones: string[] = []
  tr.doc.firstChild!.child(1).forEach((c) => alineaciones.push(c.attrs.align))
  assert.deepEqual(alineaciones, ['center', 'left', 'left', 'right'])
  // Ya al día: nada más que hacer.
  const despues = EditorState.create({ doc: tr.doc, selection: TextSelection.create(tr.doc, tr.doc.content.size - 1) })
  assert.ok(!completarHojas(despues, despues.tr))
  // Una tabla sin nada de la hoja: intacta.
  const comun = docTabla({}, [{ type: 'tableRow', content: [celda('1500'), celda('x')] }, { type: 'tableRow', content: [celda('2'), celda('y')] }])
  const e2 = EditorState.create({ doc: comun })
  assert.ok(!completarHojas(e2, e2.tr))
})

