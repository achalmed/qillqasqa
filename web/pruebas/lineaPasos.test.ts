// Pruebas de la línea de pasos de la ficha y del sello del visor. Correr desde la raíz del repo: npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ayudaDePaso, nombreCorto, selloDe, situacion } from '../src/lineaPasos.ts'
import type { Etapa } from '../src/flujo.ts'

const paso = (extra: Partial<Etapa>): Etapa => ({
  clave: 'revisar', titulo: 'Enviar a revisión', accion: 'revision', ayuda: 'Pasarlo al diputado o al asesor.', orden: 3,
  hecho: false, actual: false, ...extra,
})

test('cada paso del servidor tiene su nombre corto; uno desconocido conserva su título', () => {
  for (const clave of ['redactar', 'previsualizar', 'revisar', 'generado', 'firmado', 'enviado', 'constancia', 'std']) {
    assert.ok(nombreCorto({ clave, titulo: 'Título largo' }).length <= 12, clave)
  }
  assert.equal(nombreCorto({ clave: 'nuevo', titulo: 'Paso nuevo' }), 'Paso nuevo')
})

test('la situación de un paso: observado manda sobre actual y hecho', () => {
  assert.equal(situacion(paso({ estado: 'observado', actual: true })), 'observado')
  assert.equal(situacion(paso({ actual: true })), 'es lo que toca ahora')
  assert.equal(situacion(paso({ hecho: true })), 'hecho')
  assert.equal(situacion(paso({ opcional: true })), 'opcional')
  assert.equal(situacion(paso({})), 'pendiente')
})

test('el title cuenta el paso, su ayuda mientras falta y quién lo tiene', () => {
  const t = ayudaDePaso(paso({ actual: true }), { responsable: 'Ana Prueba' })
  assert.match(t, /^Paso 3 · Enviar a revisión: es lo que toca ahora\./)
  assert.match(t, /Pasarlo al diputado/)
  assert.match(t, /A cargo: Ana Prueba\./)
  // Hecho: sin la ayuda (ya no hay nada que hacer) ni el responsable.
  assert.equal(ayudaDePaso(paso({ hecho: true }), { responsable: 'Ana Prueba' }), 'Paso 3 · Enviar a revisión: hecho.')
})

test('el title del STD y del cargo llevan el dato que ya se tiene', () => {
  const std = paso({ clave: 'std', titulo: 'Registrar en el STD', orden: 8, hecho: true })
  assert.match(ayudaDePaso(std, { stdNumero: '123-2026', stdFecha: '2026-12-01' }), /Registro 123-2026 del 2026-12-01\./)
  const cargo = paso({ clave: 'constancia', titulo: 'Cargo de recepción', orden: 7 })
  assert.match(ayudaDePaso(cargo, { recepciones: 1, recepcionesRequeridas: 3 }), /Cargos: 1 de 3\./)
  assert.doesNotMatch(ayudaDePaso(cargo, { recepciones: 0, recepcionesRequeridas: 1 }), /Cargos:/)
})

test('el sello: borrador sin número, firmado, enviado; observado con color; lo demás, ninguno', () => {
  assert.equal(selloDe({ estado: 'BORRADOR', numero: null })?.texto, 'Borrador')
  assert.equal(selloDe({ estado: 'EN_REVISION', numero: null })?.texto, 'Borrador')
  assert.equal(selloDe({ estado: 'APROBADO', numero: 6 }), null)
  assert.equal(selloDe({ estado: 'APROBADO', numero: 6, tramite: { firmado: true } })?.texto, 'Firmado')
  assert.equal(selloDe({ estado: 'FIRMADO', numero: 6 })?.texto, 'Firmado')
  assert.equal(selloDe({ estado: 'ENVIADO', numero: 6 })?.texto, 'Enviado')
  assert.equal(selloDe({ estado: 'ARCHIVADO', numero: null })?.texto, 'Archivado')
  for (const estado of ['OBSERVADO', 'OBSERVADO_ENVIADO']) {
    assert.deepEqual([selloDe({ estado, numero: null })?.texto, selloDe({ estado, numero: null })?.tono], ['Observado', 'aviso'], estado)
  }
  assert.equal(selloDe({ estado: 'ENVIADO', numero: 6 })?.tono, 'tinta')
})
