/** Cuántas notas al pie van antes de una parte (2026-12-03). */
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { notasAntesDe, notasEn } from '../src/notasDelProyecto.ts'

const nota = () => ({ type: 'footnote', attrs: { texto: 'Cámara de Diputados…' } })
const p = (...hijos: object[]) => ({ type: 'paragraph', content: hijos })
const doc = (...hijos: object[]) => ({ type: 'doc', content: hijos })
const txt = (text: string) => ({ type: 'text', text })

test('las notas se cuentan a cualquier profundidad', () => {
  assert.equal(notasEn(doc(p(txt('a'), nota()), p(txt('b'), nota(), nota()))), 3)
  assert.equal(notasEn(doc(p(txt('sin notas')))), 0)
  // Dentro de una lista, una tabla o una cita también cuentan.
  assert.equal(notasEn(doc({ type: 'bulletList', content: [{ type: 'listItem', content: [p(nota())] }] })), 1)
  assert.equal(notasEn(null), 0)
})

test('antes de una parte van las de las partes que se imprimen antes', () => {
  const partes = [
    { clave: 'titulo', contenido: doc(p(nota())) },
    { clave: 'problema', contenido: doc(p(nota(), nota())) },
    { clave: 'antecedentes', contenido: doc(p(nota())) },
  ]
  assert.equal(notasAntesDe(partes, 'titulo'), 0)
  assert.equal(notasAntesDe(partes, 'problema'), 1)
  assert.equal(notasAntesDe(partes, 'antecedentes'), 3)
  // Una parte apagada no se imprime: sus notas no cuentan.
  const conApagada = [{ ...partes[0] }, { ...partes[1], apagada: true }, { ...partes[2] }]
  assert.equal(notasAntesDe(conApagada, 'antecedentes'), 1)
  // Lo que se está escribiendo (el borrador) manda sobre lo guardado.
  const conBorrador = [{ clave: 'titulo', contenido: doc(p(nota())), borrador: doc(p(nota(), nota())) }, partes[2]]
  assert.equal(notasAntesDe(conBorrador, 'antecedentes'), 2)
  // Una clave que no está: cuentan todas.
  assert.equal(notasAntesDe(partes, 'otra'), 4)
})
