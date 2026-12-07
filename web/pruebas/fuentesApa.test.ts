// La referencia APA 7 de una fuente de un proyecto de ley (src/fuentesApa.ts, 2026-11-16). Desde la raíz de qillqasqa:
//   node --import ./web/enlazados.ts --test --experimental-strip-types web/pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { referenciaDeFuente } from '../src/fuentesApa.ts'

const f = (tipo: string, referencia: string, url = '', cita = '') => ({ tipo, referencia, url, clave_externa: '', resuelta: cita ? { cita } : null })

test('la cita de Zotero manda y se muestra entera', () => {
  const cita = 'Pérez, J. (2020). Técnica legislativa en el Perú. Fondo Editorial del Congreso.'
  assert.deepEqual(referenciaDeFuente(f('estudio', 'Técnica legislativa', '', cita)), { texto: cita, apa: true })
})

test('una referencia que ya es APA se deja; una norma y un dato se componen', () => {
  const apa = 'Instituto Nacional de Estadística e Informática. (2025). Encuesta Nacional de Hogares [Conjunto de datos].'
  assert.deepEqual(referenciaDeFuente(f('otro', apa)), { texto: apa, apa: true })
  assert.equal(referenciaDeFuente(f('norma', 'Ley N° 27506, Ley de Canon')).texto, 'Ley N° 27506, Ley de Canon. (s. f.). Diario Oficial El Peruano.')
  assert.equal(referenciaDeFuente(f('norma', 'Decreto Supremo N° 004-2019-JUS')).texto, 'Decreto Supremo N° 004-2019-JUS. (2019). Diario Oficial El Peruano.')
  assert.equal(referenciaDeFuente(f('dato', 'INEI, Pobreza monetaria', 'https://inei.gob.pe')).texto,
    'Instituto Nacional de Estadística e Informática. (s. f.). Pobreza monetaria [Conjunto de datos]. https://inei.gob.pe')
})

test('una página se compone; lo demás queda como se escribió y se marca', () => {
  assert.deepEqual(referenciaDeFuente(f('prensa', 'Consulta amigable', 'https://apps5.mineco.gob.pe')),
    { texto: 'Consulta amigable. (s. f.). https://apps5.mineco.gob.pe', apa: true })
  assert.deepEqual(referenciaDeFuente(f('otro', 'Entrevista con el alcalde')), { texto: 'Entrevista con el alcalde', apa: false })
})
