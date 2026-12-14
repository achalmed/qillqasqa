// Pruebas de las etapas de un proyecto de ley (tablero y línea de la ficha). Desde la raíz del repo: npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { CAMINO, ETAPAS_TABLERO, TRAMOS, contextoDeLista, destinosDe, fechasDeEtapas, motivoDeNoMover, pasosDeEtapas, tramoDe } from '../src/etapasProyecto.ts'

const ETIQ: Record<string, string> = { idea: 'Idea', en_elaboracion: 'En elaboración', presentado: 'Presentado', archivado: 'Archivado' }

test('toda etapa cae en un tramo y los tramos suman el total', () => {
  const cuenta = TRAMOS.map((t) => ETAPAS_TABLERO.filter((e) => tramoDe(e) === t.v).length)
  assert.deepEqual(cuenta, [4, 4, 2, 2])
  assert.equal(cuenta.reduce((a, b) => a + b, 0), ETAPAS_TABLERO.length)
})

test('presentar no se hace arrastrando; lo demás, sí', () => {
  assert.ok(motivoDeNoMover('en_elaboracion', 'presentado'))
  assert.ok(motivoDeNoMover('listo_para_presentar', 'en_comision'))
  assert.ok(motivoDeNoMover('idea', 'idea'))
  assert.equal(motivoDeNoMover('idea', 'en_revision'), '')
  assert.equal(motivoDeNoMover('presentado', 'en_comision'), '')
  assert.equal(motivoDeNoMover('en_comision', 'en_elaboracion'), '')
  assert.equal(motivoDeNoMover('en_revision', 'archivado'), '')
  assert.ok(!destinosDe('en_elaboracion').some((d) => ['presentado', 'en_pleno', 'ley_publicada', 'en_elaboracion'].includes(d)))
  assert.equal(destinosDe('presentado').length, ETAPAS_TABLERO.length - 1)
})

test('los pasos: lo recorrido hecho, la etapa de ahora actual y una sola', () => {
  const pasos = pasosDeEtapas('en_comision', ETIQ)
  assert.equal(pasos.length, CAMINO.length)
  assert.deepEqual(pasos.filter((p) => p.actual).map((p) => p.clave), ['en_comision'])
  assert.deepEqual(pasos.filter((p) => p.hecho).map((p) => p.clave), ['idea', 'en_elaboracion', 'en_revision', 'listo_para_presentar', 'presentado'])
  assert.deepEqual(pasos.map((p) => p.orden), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
})

test('un proyecto archivado muestra hasta dónde llegó y su cierre al final', () => {
  const pasos = pasosDeEtapas('archivado', ETIQ, { anterior: 'en_elaboracion' })
  assert.equal(pasos.length, CAMINO.length + 1)
  assert.deepEqual(pasos.filter((p) => p.hecho).map((p) => p.clave), ['idea', 'en_elaboracion'])
  assert.equal(pasos.at(-1)?.clave, 'archivado')
  assert.equal(pasos.at(-1)?.actual, true)
  // Sin bitácora que diga de dónde venía, nada se da por recorrido.
  assert.equal(pasosDeEtapas('retirado', ETIQ).filter((p) => p.hecho).length, 0)
})

test('las fechas salen de la bitácora (la última entrada a cada etapa) y la de presentación manda', () => {
  const { fechas, anterior } = fechasDeEtapas([
    { tipo: 'estado', texto: 'Estado del proyecto: en elaboración → presentado.', creado_en: '2026-11-03T10:00:00+00:00' },
    { tipo: 'edito', texto: 'Actualizó ficha.', creado_en: '2026-11-02T10:00:00+00:00' },
    { tipo: 'estado', texto: 'Estado del proyecto: idea → en elaboración.', creado_en: '2026-10-01T10:00:00+00:00' },
    { tipo: 'estado', texto: 'Estado del proyecto: algo raro → otra cosa.', creado_en: '2026-12-01T10:00:00+00:00' },
  ])
  assert.equal(fechas.presentado, '2026-11-03T10:00:00+00:00')
  assert.equal(fechas.en_elaboracion, '2026-10-01T10:00:00+00:00')
  assert.equal(anterior, 'en_elaboracion')
  const pasos = pasosDeEtapas('presentado', ETIQ, { fechas, fechaPresentacion: '2026-11-05' })
  assert.match(pasos[4].ayuda, /Presentado: es la etapa de ahora, desde el 5 de noviembre de 2026\./)
  assert.match(pasos[1].ayuda, /recorrida, desde el 1 de octubre de 2026/)
  assert.match(pasos[0].ayuda, /^Idea: recorrida\.$/)
})

test('la línea de contexto de la lista', () => {
  assert.equal(contextoDeLista([]), '')
  assert.equal(contextoDeLista(['idea']), '1 proyecto · 1 en el despacho')
  assert.equal(contextoDeLista(['idea', 'en_revision', 'en_pleno', 'ley_publicada', 'archivado', 'retirado']),
    '6 proyectos · 2 en el despacho · 1 en el Congreso · 1 aprobado · 2 cerrados')
})
