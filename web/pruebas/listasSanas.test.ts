// Las listas se mantienen sanas mientras se edita (2026-11-28). Las tres averías que Edison
// encontró probando el editor a conciencia, cada una con su reparación.
import { strict as assert } from 'node:assert'
import { test } from 'node:test'
import { Schema } from '@tiptap/pm/model'
import { EditorState } from '@tiptap/pm/state'
import { sanearListas } from '@qillqa/tiqsi/editor/ListasSanas.ts'

const esquema = new Schema({
  nodes: {
    doc: { content: 'block+' },
    paragraph: { group: 'block', content: 'inline*', toDOM: () => ['p', 0] },
    text: { group: 'inline' },
    bulletList: { group: 'block', content: 'listItem+', toDOM: () => ['ul', 0] },
    orderedList: {
      group: 'block',
      content: 'listItem+',
      attrs: { start: { default: 1 }, type: { default: null }, delim: { default: null }, prefijo: { default: null }, conPadre: { default: false } },
      toDOM: () => ['ol', 0],
    },
    listItem: { content: 'paragraph block*', toDOM: () => ['li', 0] },
  },
})
const { paragraph, bulletList, orderedList, listItem, doc: raiz } = esquema.nodes

const p = (t?: string) => paragraph.create(null, t ? esquema.text(t) : undefined)
const li = (...hijos: ReturnType<typeof p>[]) => listItem.create(null, hijos)
/** Un elemento SIN párrafo: lo que el editor llegó a guardar y no admitía cursor. */
const liVacio = () => listItem.create()
const ol = (attrs: Record<string, unknown>, ...items: ReturnType<typeof li>[]) => orderedList.create(attrs, items)

/** El documento saneado, y cuántos arreglos hicieron falta. */
function sanear(...bloques: ReturnType<typeof p>[]) {
  const estado = EditorState.create({ doc: raiz.create(null, bloques) })
  const tr = estado.tr
  const hechos = sanearListas(tr)
  return { doc: tr.doc, hechos }
}

test('a un elemento sin párrafo se le pone uno: ya admite cursor', () => {
  const { doc, hechos } = sanear(ol({}, li(p('uno')), liVacio(), li(p('tres'))))
  assert.equal(hechos, 1)
  const lista = doc.child(0)
  assert.equal(lista.childCount, 3)
  assert.equal(lista.child(1).childCount, 1)
  assert.equal(lista.child(1).firstChild?.type.name, 'paragraph')
})

test('dos listas hermanas iguales vuelven a ser una, y la numeración sigue', () => {
  const { doc, hechos } = sanear(
    ol({ delim: '°' }, li(p('uno')), li(p('dos'))),
    ol({ delim: '°' }, li(p('tres'))),
  )
  assert.equal(hechos, 1)
  assert.equal(doc.childCount, 1)
  assert.equal(doc.child(0).childCount, 3)
  assert.equal(doc.child(0).attrs.delim, '°')
})

test('dos listas con marca distinta no se mezclan', () => {
  const { doc, hechos } = sanear(
    ol({ delim: '.' }, li(p('uno')), li(p('dos'))),
    ol({ delim: ')' }, li(p('uno'))),
  )
  assert.equal(hechos, 0)
  assert.equal(doc.childCount, 2)
})

test('una lista cortada que declara su arranque se respeta', () => {
  const { doc } = sanear(
    ol({ delim: '.' }, li(p('uno')), li(p('dos'))),
    ol({ delim: '.', start: 7 }, li(p('siete'))),
  )
  assert.equal(doc.childCount, 2)
  assert.equal(doc.child(1).attrs.start, 7)
})

test('una lista que sigue justo donde acabó la anterior sí se une', () => {
  const { doc } = sanear(
    ol({ delim: '.' }, li(p('uno')), li(p('dos'))),
    ol({ delim: '.', start: 3 }, li(p('tres'))),
  )
  assert.equal(doc.childCount, 1)
  assert.equal(doc.child(0).childCount, 3)
})

test('una sublista huérfana vuelve al elemento al que pertenece', () => {
  // «2.» vacío con la sublista «2.1.» dentro: en pantalla se veían dos marcas seguidas.
  const sub = ol({ delim: '.', prefijo: '2.', conPadre: true }, li(p('la sublista')))
  const { doc } = sanear(ol({ delim: '.' }, li(p('el elemento')), listItem.create(null, [sub])))
  const lista = doc.child(0)
  assert.equal(lista.childCount, 1, 'el elemento huérfano se funde con el anterior')
  assert.equal(lista.child(0).childCount, 2)
  assert.equal(lista.child(0).child(0).textContent, 'el elemento')
  assert.equal(lista.child(0).child(1).type.name, 'orderedList')
})

test('dos listas de viñetas pegadas son una', () => {
  const { doc } = sanear(
    bulletList.create(null, [li(p('uno'))]),
    bulletList.create(null, [li(p('dos'))]),
  )
  assert.equal(doc.childCount, 1)
  assert.equal(doc.child(0).childCount, 2)
})

test('un documento sano no se toca', () => {
  const { hechos } = sanear(p('texto'), ol({ delim: '.' }, li(p('uno')), li(p('dos'))), p('cierre'))
  assert.equal(hechos, 0)
})

test('lo roto se repara dentro de una sublista, no solo arriba', () => {
  const sub = ol({ delim: ')' , type: 'a' }, li(p('a')), liVacio())
  const { doc, hechos } = sanear(ol({ delim: '.' }, li(p('uno'), sub)))
  assert.equal(hechos, 1)
  assert.equal(doc.child(0).child(0).child(1).child(1).firstChild?.type.name, 'paragraph')
})

// --- el nivel de la lista donde está el cursor --------------------------------------------------

test('el nivel se cuenta desde la lista de más afuera', async () => {
  const { listaEnElCursor, marcaDelNivel } = await import('@qillqa/tiqsi/editor/MarcaLista.ts')
  const hondo = ol({ delim: '.' }, li(p('uno'), ol({ delim: ')', type: 'a' }, li(p('dos'), ol({ delim: ')', type: 'i' }, li(p('tres')))))))
  const documento = raiz.create(null, [hondo])
  // La posición del texto «tres», en el tercer nivel.
  let pos = -1
  documento.descendants((n, p) => { if (n.isText && n.text === 'tres') pos = p })
  assert.ok(pos > 0)
  const hallada = listaEnElCursor(documento.resolve(pos))
  assert.equal(hallada?.nivel, 3)
  assert.equal(hallada?.nodo.attrs.type, 'i')
  // Y la marca que le toca a ese nivel es la de la cadena: 1. · a) · i).
  assert.deepEqual(marcaDelNivel(3), { tipo: 'i', delim: ')' })
  assert.deepEqual(marcaDelNivel(1), { tipo: null, delim: '.' })
  assert.deepEqual(marcaDelNivel(2), { tipo: 'a', delim: ')' })
})

test('un párrafo fuera de toda lista no tiene nivel', async () => {
  const { listaEnElCursor } = await import('@qillqa/tiqsi/editor/MarcaLista.ts')
  const documento = raiz.create(null, [p('suelto')])
  let pos = -1
  documento.descendants((n, x) => { if (n.isText) pos = x })
  assert.equal(listaEnElCursor(documento.resolve(pos)), null)
})

test('una lista nueva pegada debajo de otra la continúa, no vuelve a 1', () => {
  // Es la que nace del botón o del menú «+» de la barra: no declara marca propia. Dejarla aparte
  // hacía que la numeración volviera a empezar (Edison, 2026-11-28).
  const { doc } = sanear(
    ol({ delim: '.', type: 'I' }, li(p('uno')), li(p('dos'))),
    orderedList.create(null, [li(p('tres'))]),
  )
  assert.equal(doc.childCount, 1)
  assert.equal(doc.child(0).childCount, 3)
  assert.equal(doc.child(0).attrs.type, 'I', 'manda la marca de la lista de arriba')
})

test('pero una lista que sí declara su marca no se traga a la de arriba', () => {
  const { doc } = sanear(
    ol({ delim: '.', type: 'I' }, li(p('uno'))),
    ol({ delim: ')', type: 'a' }, li(p('a'))),
  )
  assert.equal(doc.childCount, 2)
})

// --- la numeración de varios niveles (Edison, 2026-11-28: «¿cómo se activa eso?») ----------------

test('«varios niveles» numera toda la lista compuesta: 1., 1.1., 1.1.1.', async () => {
  const { listaDeNiveles } = await import('@qillqa/tiqsi/editor/MarcaLista.ts')
  const hondo = ol({ delim: '.', type: 'I' },
    li(p('uno'), ol({ delim: ')', type: 'a' }, li(p('dos'), ol({ delim: ')', type: 'i' }, li(p('tres')))))))
  const documento = raiz.create(null, [hondo])
  let pos = -1
  documento.descendants((n, x) => { if (n.isText && n.text === 'tres') pos = x })
  const cambios = listaDeNiveles(documento, pos, true)!
  assert.equal(cambios.length, 3, 'la de más afuera y sus dos sublistas')
  // La de más afuera no tiene padre: es «1.» a secas, y pierde el romano.
  assert.deepEqual({ ...cambios[0].attrs, start: undefined }, { type: null, delim: '.', prefijo: null, conPadre: false, start: undefined })
  assert.equal(cambios[1].attrs.conPadre, true)
  assert.equal(cambios[2].attrs.conPadre, true)
  assert.equal(cambios[1].attrs.delim, '.')
  assert.equal(cambios[2].attrs.type, null)
})

test('«cada nivel con su marca» deshace lo compuesto y devuelve la cadena 1. · a) · i)', async () => {
  const { listaDeNiveles } = await import('@qillqa/tiqsi/editor/MarcaLista.ts')
  const hondo = ol({ delim: '.' },
    li(p('uno'), ol({ delim: '.', conPadre: true }, li(p('dos'), ol({ delim: '.', conPadre: true }, li(p('tres')))))))
  const documento = raiz.create(null, [hondo])
  let pos = -1
  documento.descendants((n, x) => { if (n.isText && n.text === 'uno') pos = x })
  const cambios = listaDeNiveles(documento, pos, false)!
  assert.equal(cambios.length, 3)
  assert.deepEqual(cambios.map((c) => [c.attrs.type, c.attrs.delim]), [[null, '.'], ['a', ')'], ['i', ')']])
  assert.ok(cambios.every((c) => c.attrs.conPadre === false))
})

test('fuera de una lista no hay nada que numerar', async () => {
  const { listaDeNiveles } = await import('@qillqa/tiqsi/editor/MarcaLista.ts')
  const documento = raiz.create(null, [p('suelto')])
  let pos = -1
  documento.descendants((n, x) => { if (n.isText) pos = x })
  assert.equal(listaDeNiveles(documento, pos, true), null)
})
