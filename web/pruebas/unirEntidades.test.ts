// Las entidades de una foto o un pedido: las de la semana primero, después las del Directorio, sin repetir (2026-11-12).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { unirEntidades } from '../src/componentes/semana/unirEntidades.ts'

test('primero las de la semana, sin repetir la misma entidad escrita distinto', () => {
  assert.deepEqual(unirEntidades(['MINSA', 'Municipalidad de Huanta'], ['minsa', 'Municipalidad de Huánta ', 'DRE Ayacucho']),
    ['MINSA', 'Municipalidad de Huanta', 'DRE Ayacucho'])
  assert.deepEqual(unirEntidades([], ['  ', 'UGEL']), ['UGEL'])
})
