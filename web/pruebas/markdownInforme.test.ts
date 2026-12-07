// Pruebas del Markdown mínimo del informe de la Semana (2026-11-11, src/markdownInforme.ts). Correr desde la raíz: npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { docAMd, enLinea, mdAHtml, palabrasMd, type NodoJson } from '../src/markdownInforme.ts'

const p = (...content: NodoJson[]): NodoJson => ({ type: 'paragraph', content })
const t = (text: string, ...marcas: string[]): NodoJson => ({ type: 'text', text, marks: marcas.map((type) => ({ type })) })
const doc = (...content: NodoJson[]): NodoJson => ({ type: 'doc', content })

test('las marcas en línea, como _inline del generador', () => {
  assert.equal(enLinea('Una **reunión** con *gremios* y ~~esto no~~.'), 'Una <strong>reunión</strong> con <em>gremios</em> y <s>esto no</s>.')
  assert.equal(enLinea('a < b & c'), 'a &lt; b &amp; c')
  assert.equal(enLinea('sin cierre *aquí'), 'sin cierre *aquí')
})

test('párrafos: la línea en blanco separa y las líneas seguidas se juntan', () => {
  assert.equal(mdAHtml('Uno\ndos\n\nTres'), '<p>Uno dos</p><p>Tres</p>')
  assert.equal(mdAHtml(''), '')
  assert.equal(mdAHtml(null), '')
})

test('las listas con «- », y un párrafo que sigue sin línea en blanco', () => {
  assert.equal(mdAHtml('Pedidos:\n- agua\n- **luz**\nY más.'), '<p>Pedidos:</p><ul><li><p>agua</p></li><li><p><strong>luz</strong></p></li></ul><p>Y más.</p>')
})

test('del editor al Markdown: párrafos, marcas y listas', () => {
  const d = doc(
    p(t('Del 2 al 6 de noviembre recorrí '), t('Huamanga', 'bold'), t(' con '), t('los gremios', 'italic'), t('.')),
    { type: 'bulletList', content: [{ type: 'listItem', content: [p(t('agua'))] }, { type: 'listItem', content: [p(t('luz', 'strike'))] }] },
    p(),
    p(t('Fin.')),
  )
  assert.equal(docAMd(d), 'Del 2 al 6 de noviembre recorrí **Huamanga** con *los gremios*.\n\n- agua\n- ~~luz~~\n\nFin.')
})

test('marcas anidadas: la cursiva dentro de la negrita', () => {
  assert.equal(docAMd(doc(p(t('a ', 'bold'), t('b', 'bold', 'italic'), t(' c', 'bold')))), '**a *b* c**')
})

test('una cita elegida se guarda como su texto', () => {
  const d = doc(p(t('Según la '), { type: 'referencia', attrs: { texto: 'Ley N.º 31953' } }, t(' vigente.')))
  assert.equal(docAMd(d), 'Según la Ley N.º 31953 vigente.')
})

test('las listas anidadas se aplanan: el informe no las imprime', () => {
  const d = doc({ type: 'bulletList', content: [{ type: 'listItem', content: [p(t('uno')), { type: 'bulletList', content: [{ type: 'listItem', content: [p(t('uno a'))] }] }] }] })
  assert.equal(docAMd(d), '- uno\n- uno a')
})

test('ida y vuelta: lo que se guarda vuelve igual', () => {
  const md = 'Me reuní con **trabajadores** de *educación* y ~~salud~~.\n\n- Primero\n- Segundo\n\nCierre.'
  // El HTML que se lee devuelve los mismos bloques; aquí, su forma en JSON.
  const d = doc(
    p(t('Me reuní con '), t('trabajadores', 'bold'), t(' de '), t('educación', 'italic'), t(' y '), t('salud', 'strike'), t('.')),
    { type: 'bulletList', content: [{ type: 'listItem', content: [p(t('Primero'))] }, { type: 'listItem', content: [p(t('Segundo'))] }] },
    p(t('Cierre.')),
  )
  assert.equal(docAMd(d), md)
  assert.equal(mdAHtml(md), '<p>Me reuní con <strong>trabajadores</strong> de <em>educación</em> y <s>salud</s>.</p><ul><li><p>Primero</p></li><li><p>Segundo</p></li></ul><p>Cierre.</p>')
})

test('las palabras no cuentan las marcas', () => {
  assert.equal(palabrasMd('**Hola** *mundo*\n- uno'), 3)
  assert.equal(palabrasMd(null), 0)
})

test('las tablas del informe van y vuelven como Markdown «| a | b |»', () => {
  const md = 'Antes.\n\n| Distrito | Monto |\n|---|---|\n| Huanta | **1,250.00** |\n| A\\|B | 30 |\n\nDespués.'
  const html = mdAHtml(md)
  assert.ok(html.includes('<table><tbody><tr><th><p>Distrito</p></th>'))
  assert.ok(html.includes('<td><p><strong>1,250.00</strong></p></td>') && html.includes('<td><p>A|B</p></td>'))
  const doc = { type: 'doc', content: [
    { type: 'paragraph', content: [{ type: 'text', text: 'Antes.' }] },
    { type: 'table', content: [
      { type: 'tableRow', content: [{ type: 'tableHeader', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Distrito' }] }] }, { type: 'tableHeader', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Monto' }] }] }] },
      { type: 'tableRow', content: [{ type: 'tableCell', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Huanta' }] }] }, { type: 'tableCell', content: [{ type: 'paragraph', content: [{ type: 'text', text: '1,250.00', marks: [{ type: 'bold' }] }] }] }] },
      { type: 'tableRow', content: [{ type: 'tableCell', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'A|B' }] }] }, { type: 'tableCell', content: [{ type: 'paragraph', content: [{ type: 'text', text: '30' }] }] }] },
    ] },
    { type: 'paragraph', content: [{ type: 'text', text: 'Después.' }] },
  ] }
  assert.equal(docAMd(doc), md)
  assert.ok(palabrasMd(md) >= 8)
})
