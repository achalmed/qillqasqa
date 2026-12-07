// El sustento de cada componente del proyecto de ley (2026-12-02): partir el texto en unidades, saber en cuál está el
// cursor y juntar matriz, fuentes y citas. Lógica pura de src/sustento.ts. Desde la raíz:  npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  citasDeDoc, claveDeCita, claveDeUnidad, entradaBreve, explicacionDeFila, fuentesParaNota, nombraUnidad, resumenDeParte,
  sustentoDeUnidad, unidadEnBloque, unidadesDeDoc, type FuenteBasica, type Unidad,
} from '../src/sustento.ts'

const h = (text: string) => ({ type: 'heading', attrs: { level: 3 }, content: [{ type: 'text', text }] })
const p = (...hijos: object[]) => ({ type: 'paragraph', content: hijos })
const txt = (text: string) => ({ type: 'text', text })
const cita = (tipo: string, id: string, texto: string, nota = '') => ({ type: 'referencia', attrs: { tipo, id, texto, nota } })

// Un articulado como el del PL-2026-010: cabecera de nivel 3 y su texto.
const DOC = {
  type: 'doc',
  content: [
    h('Artículo 1. Objeto de la ley'),
    p(txt('Esta ley establece el estatuto de derechos del estudiante.')),
    h('Artículo 2. Finalidad'),
    p(txt('Garantizar la permanencia y la conclusión de los estudios.')),
    h('Artículo 3. Ámbito de aplicación'),
    p(txt('Se aplica al estudiante matriculado en las instituciones de la '), cita('zotero', '9YI6ZRAR', 'Ley 30512'), txt(' y de la '), cita('norma', '27942', 'Ley 27942'), txt('.')),
    p(txt('También a los institutos privados.')),
  ],
}

const MATRIZ = [
  { problema: 'El estudiante no tiene a quién reclamar.', causa: 'No hay una vía administrativa propia.', objetivo: 'Crear la vía de reclamo', articulo: 'Artículo 3', indicador: 'Reclamos atendidos al año' },
  { problema: 'Sin estatuto único.', causa: 'Dispersión normativa', objetivo: 'Reunir los derechos', articulo: 'Artículos 1 y 2', indicador: 'Instituciones con estatuto' },
]
const COTEJADAS = [
  { clave: '1', numero: '1', clase: 'articulo', epigrafe: 'Objeto de la ley', parte: 'sustantiva', linea: 1, filas: [2] },
  { clave: '2', numero: '2', clase: 'articulo', epigrafe: 'Finalidad', parte: 'sustantiva', linea: 3, filas: [2] },
  { clave: '3', numero: '3', clase: 'articulo', epigrafe: 'Ámbito de aplicación', parte: 'sustantiva', linea: 5, filas: [1] },
]
const FUENTES = [
  { id: 1, tipo: 'estudio', referencia: 'Congreso de la República. (2021). Manual de técnica legislativa.', clave_externa: 'zotero:KXIBB9FZ', seccion: '', nota: '' },
  { id: 2, tipo: 'norma', referencia: 'Ley 30512, Ley de institutos y escuelas de educación superior.', clave_externa: 'zotero:9YI6ZRAR', seccion: 'sustantiva', nota: 'Sustenta el artículo 3 y el literal b).' },
]

test('el texto se parte en artículos, con su epígrafe y sus bloques', () => {
  const u = unidadesDeDoc(DOC)
  assert.deepEqual(u.map((x) => x.numero), ['1', '2', '3'])
  assert.deepEqual(u.map((x) => x.epigrafe), ['Objeto de la ley', 'Finalidad', 'Ámbito de aplicación'])
  assert.deepEqual(u.map((x) => [x.desde, x.hasta]), [[0, 1], [2, 3], [4, 6]])
  assert.ok(u.every((x) => x.clase === 'articulo'))
})

test('las disposiciones se reconocen por su ordinal, y el romano del preliminar por su número', () => {
  const doc = { type: 'doc', content: [h('PRIMERA. Vigencia'), p(txt('Rige al día siguiente.')), h('SEGUNDA.- Financiamiento'), p(txt('Con cargo al presupuesto.'))] }
  const u = unidadesDeDoc(doc)
  assert.deepEqual(u.map((x) => [x.clase, x.numero, x.epigrafe]), [['disposicion', 'PRIMERA', 'Vigencia'], ['disposicion', 'SEGUNDA', 'Financiamiento']])
  const prel = unidadesDeDoc({ type: 'doc', content: [h('Artículo II.- Principios'), p(txt('El estatuto se rige por…'))] })
  assert.deepEqual(prel.map((x) => x.numero), ['II'])
})

test('una frase que empieza como un artículo no es una cabecera', () => {
  const doc = { type: 'doc', content: [p(txt('Artículo 3 de la Ley 30512, que esta ley no modifica en ninguno de sus extremos ni en su reglamento vigente.'))] }
  assert.deepEqual(unidadesDeDoc(doc), [])
})

test('el cursor cae en la unidad que lo contiene', () => {
  const u = unidadesDeDoc(DOC)
  assert.equal(unidadEnBloque(u, 0)?.numero, '1')
  assert.equal(unidadEnBloque(u, 3)?.numero, '2')
  assert.equal(unidadEnBloque(u, 6)?.numero, '3')
  assert.equal(unidadEnBloque(u, -1), null)
})

test('las citas se leen del texto de la unidad, no de la parte entera', () => {
  const u = unidadesDeDoc(DOC)
  assert.deepEqual(citasDeDoc(DOC, u[0].desde, u[0].hasta), [])
  const c = citasDeDoc(DOC, u[2].desde, u[2].hasta)
  assert.deepEqual(c.map((x) => x.texto), ['Ley 30512', 'Ley 27942'])
  assert.equal(claveDeCita(c[0]), 'zotero:9YI6ZRAR')
  assert.equal(claveDeCita(c[1]), 'norma:27942')
  assert.equal(claveDeCita({ tipo: 'inventado', id: '1', texto: '', nota: '' }), '')
})

test('la nota de una fuente nombra el artículo que sustenta', () => {
  const u = unidadesDeDoc(DOC)[2]
  assert.ok(nombraUnidad('Sustenta el artículo 3 y el literal b).', u))
  assert.ok(nombraUnidad('arts. 2 y 3', u))
  assert.ok(!nombraUnidad('Ley 30512, artículo 13', u))      // 13 no es 3
  assert.ok(!nombraUnidad('Citada en el texto (automática).', u))
  const disp = unidadesDeDoc({ type: 'doc', content: [h('PRIMERA. Vigencia')] })[0]
  assert.ok(nombraUnidad('Sustenta la PRIMERA disposición final', disp))
})

test('el sustento junta matriz, fuentes y citas, y dice lo que falta', () => {
  const u = unidadesDeDoc(DOC)
  const s = sustentoDeUnidad({ unidad: u[2], parte: 'sustantiva', doc: DOC, cotejadas: COTEJADAS, matriz: MATRIZ, fuentes: FUENTES })
  assert.deepEqual(s.filas.map((f) => f.n), [1])
  assert.equal(s.filas[0].fila.objetivo, 'Crear la vía de reclamo')
  assert.deepEqual(s.fuentesPropias.map((f) => f.id), [2])
  assert.deepEqual(s.citas.map((c) => [c.cita.texto, Boolean(c.fuente)]), [['Ley 30512', true], ['Ley 27942', false]])
  // La Ley 27942 se cita y no está en el expediente: eso se dice, no se calla.
  assert.equal(s.falta.length, 1)
  assert.ok(s.falta[0].includes('Ley 27942'))
})

test('un artículo sin fila en la matriz lo dice, y uno que la matriz no coteja también', () => {
  const u = unidadesDeDoc(DOC)
  const sinFila = sustentoDeUnidad({ unidad: u[0], parte: 'sustantiva', doc: DOC, matriz: MATRIZ, fuentes: FUENTES,
    cotejadas: COTEJADAS.map((c) => (c.clave === '1' ? { ...c, filas: [] } : c)) })
  assert.ok(sinFila.falta[0].includes('Ninguna fila de la matriz'))
  const sinCotejo = sustentoDeUnidad({ unidad: u[0], parte: 'sustantiva', doc: DOC, matriz: MATRIZ, fuentes: FUENTES,
    cotejadas: [{ clave: '9', numero: '9', clase: 'articulo', epigrafe: '', parte: 'sustantiva', linea: 1, filas: [1] }] })
  assert.ok(sinCotejo.falta[0].includes('no está en el articulado'))
})

test('la matriz que no llega a una parte se dice así, y no como un descuido', () => {
  // Producción, 2026-12-02: la matriz solo lee la parte sustantiva, así que ninguna fila puede sustentar una
  // disposición complementaria. Eso no es lo mismo que una fila que falta.
  const disp = unidadesDeDoc({ type: 'doc', content: [h('PRIMERA. Designación del responsable'), p(txt('En doce meses.'))] })[0]
  const s = sustentoDeUnidad({ unidad: disp, parte: 'dct', doc: DOC, cotejadas: COTEJADAS, matriz: MATRIZ, fuentes: FUENTES })
  assert.ok(s.falta[0].includes('no llega a esta parte'))
  // Y las fuentes de todo el proyecto valen cuando la parte no tiene ninguna suya.
  assert.deepEqual(s.fuentesDelProyecto.map((f) => f.id), [1])
  assert.ok(s.falta[1].includes('sustentan todo el proyecto'))
  // Sin cotejo ninguno, el panel no acusa a nadie.
  const sinNada = sustentoDeUnidad({ unidad: disp, parte: 'dct', doc: DOC, cotejadas: [], matriz: [], fuentes: FUENTES })
  assert.ok(sinNada.falta[0].includes('todavía no tiene con qué cotejar'))
})

test('la fila se lee de corrido: cada cosa con su entrada y su texto', () => {
  assert.deepEqual(explicacionDeFila(MATRIZ[0]), [
    { rotulo: 'Responde al problema', texto: 'El estudiante no tiene a quién reclamar.' },
    { rotulo: 'Cuya causa es', texto: 'No hay una vía administrativa propia.' },
    { rotulo: 'Persigue', texto: 'Crear la vía de reclamo' },
    { rotulo: 'Se medirá con', texto: 'Reclamos atendidos al año' },
  ])
  assert.deepEqual(explicacionDeFila({}), [])
  assert.deepEqual(explicacionDeFila({ indicador: 'Reclamos' }), [{ rotulo: 'Se medirá con', texto: 'Reclamos' }])
  // Sin problema, la causa se presenta sola.
  assert.deepEqual(explicacionDeFila({ causa: 'Dispersión' }), [{ rotulo: 'Atiende la causa', texto: 'Dispersión' }])
})

test('la entrada de cada cosa tiene su forma corta para leerla al costado', () => {
  assert.deepEqual(explicacionDeFila(MATRIZ[0]).map((x) => entradaBreve(x.rotulo)),
    ['El problema', 'Su causa', 'Qué busca', 'Cómo se mide'])
  assert.equal(entradaBreve('Atiende la causa'), 'La causa')
  // Lo que no reconoce se queda como está: una entrada nueva se lee igual, aunque sea larga.
  assert.equal(entradaBreve('Otra cosa'), 'Otra cosa')
})

test('el resumen de la parte cuenta lo que está sustentado y lo que no', () => {
  const u = unidadesDeDoc(DOC)
  assert.deepEqual(resumenDeParte(u, 'sustantiva', COTEJADAS), { total: 3, conFila: 3, sinFila: [] })
  const r = resumenDeParte(u, 'sustantiva', COTEJADAS.map((c) => (c.clave === '2' ? { ...c, filas: [] } : c)))
  assert.equal(r.conFila, 2)
  assert.deepEqual(r.sinFila.map((x) => x.numero), ['2'])
})

// --- las fuentes que se le ofrecen a una nota al pie (2026-12-03) ---------------------------------------------------

const APA_MANUAL = 'Congreso de la República del Perú. (2021). Manual de técnica legislativa (3.a ed.). Oficialía Mayor.'
const APA_LEY = 'Congreso de la República del Perú. (2016). Ley 30512, Ley de Institutos y Escuelas de Educación Superior.'

const fuente = (id: number, extra: Record<string, unknown> = {}) => ({
  id, tipo: 'estudio', referencia: APA_MANUAL, url: '', clave_externa: '', seccion: '', nota: '', ...extra,
} as FuenteBasica)

const art = (numero: string): Unidad => ({ clase: 'articulo', numero, epigrafe: '', desde: 0, hasta: 0 })

test('la clave de una unidad es la del backend', () => {
  assert.equal(claveDeUnidad(art('7'), 'sustantiva'), '7')
  assert.equal(claveDeUnidad({ clase: 'disposicion', numero: 'PRIMERA', epigrafe: '', desde: 0, hasta: 0 }, 'dcf'), 'dcf:PRIMERA')
})

test('primero la fuente enganchada al artículo del cursor, y dice por qué', () => {
  const fuentes = [
    fuente(1, { referencia: APA_LEY, seccion: '' }),
    fuente(2, { referencia: APA_MANUAL, seccion: 'sustantiva', sustenta: ['7'] }),
  ]
  const salida = fuentesParaNota({ fuentes, parte: 'sustantiva', unidad: art('7') })
  assert.deepEqual(salida.map((f) => f.id), [2, 1])
  assert.equal(salida[0].porque, 'Sustenta el artículo 7')
  assert.equal(salida[0].referencia, APA_MANUAL)
  assert.equal(salida[1].porque, 'Fuente del proyecto')
})

test('sin cursor en ninguna unidad, manda la parte y después el proyecto', () => {
  const fuentes = [fuente(1, { seccion: '' }), fuente(2, { referencia: APA_LEY, seccion: 'sustantiva' })]
  const salida = fuentesParaNota({ fuentes, parte: 'sustantiva', unidad: null })
  assert.deepEqual(salida.map((f) => f.id), [2, 1])
  assert.equal(salida[0].porque, 'Fuente de esta parte')
})

test('no se ofrece la misma obra dos veces ni una fuente sin referencia', () => {
  const fuentes = [
    fuente(1, { clave_externa: 'zotero:ABCD1234' }),
    fuente(2, { clave_externa: 'zotero:ABCD1234' }),   // la misma obra, otra fila
    fuente(3, { referencia: '' }),
  ]
  assert.deepEqual(fuentesParaNota({ fuentes, parte: 'sustantiva', unidad: null }).map((f) => f.id), [1])
})
