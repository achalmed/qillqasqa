/**
 * La línea que cuenta cómo le fue al buscador de referencias (2026-12-09, Edison: «no encuentra lo que se está
 * buscando; el usuario busca solo con palabras clave… con siglas, asunto, número o nombre incompletos»). El servidor
 * dice en cada resultado cómo lo halló (`modo`) y con qué otras formas buscó (`tambien`); aquí solo se convierte eso
 * en la línea que se lee bajo la lista.
 */
import test from 'node:test'
import assert from 'node:assert/strict'

import { notaDeBusqueda, tonoDeBusqueda } from '../src/componentes/qillqasqa/referencias.ts'
import type { ResultadoReferencia } from '../src/componentes/qillqasqa/referencias.ts'

const resultado = (extra: Partial<ResultadoReferencia> = {}): ResultadoReferencia => ({
  tipo: 'institucion', id: '1', texto: 'Ministerio de Educación', etiqueta: 'MINEDU',
  detalle: '', grupo: 'Instituciones', puntaje: 10, ...extra,
})

test('la búsqueda exacta y sin formas añadidas no dice nada', () => {
  assert.equal(notaDeBusqueda([resultado({ modo: 'exacta' })], 'minedu'), '')
  assert.equal(tonoDeBusqueda([resultado({ modo: 'exacta' })]), 'text.secondary')
})

test('dice con qué otras formas se buscó', () => {
  const nota = notaDeBusqueda([resultado({ modo: 'exacta', tambien: ['ministerio de educacion'] })], 'MINEDU')
  assert.equal(nota, 'También se buscó «ministerio de educacion».')
})

test('avisa cuando tuvo que aflojar', () => {
  const r = [resultado({ modo: 'aproximada', tambien: ['ministerio de educacion'] })]
  assert.match(notaDeBusqueda(r, 'minedu invitacion'), /^Ninguno tiene todo lo buscado/)
  assert.match(notaDeBusqueda(r, 'minedu invitacion'), /También se buscó/)
  assert.equal(tonoDeBusqueda(r), 'warning.main')
})

test('avisa cuando lo que sale solo se parece', () => {
  const r = [resultado({ modo: 'parecida' })]
  assert.equal(notaDeBusqueda(r, '@manrrique'), 'Nada decía «manrrique»: esto se le parece.')
  assert.equal(tonoDeBusqueda(r), 'warning.main')
})

test('sin resultados o con una respuesta vieja no inventa nada', () => {
  assert.equal(notaDeBusqueda([], 'minedu'), '')
  assert.equal(notaDeBusqueda([resultado()], 'minedu'), '')
})
