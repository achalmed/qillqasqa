// Pruebas de «A mi cargo» (2026-10-27, src/encargo.ts). Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { esAMiCargo } from '../src/encargo.ts'

const yo = { id: 7, nombre: 'Ana Quispe' }

test('el encargo manda', () => {
  assert.ok(esAMiCargo({ responsable_id: 7, procesado_por_id: 3 }, yo))
  assert.ok(!esAMiCargo({ responsable_id: 3, procesado_por_id: 7 }, yo))
  assert.ok(esAMiCargo({ responsable: 'Ana Quispe' }, { id: null, nombre: 'Ana Quispe' }))
})

test('sin encargo, quien lo procesó', () => {
  assert.ok(esAMiCargo({ responsable_id: null, procesado_por_id: 7 }, yo))
  assert.ok(!esAMiCargo({ responsable_id: null, procesado_por_id: 3 }, yo))
  assert.ok(esAMiCargo({ procesado_por: 'Ana Quispe' }, yo))
  assert.ok(!esAMiCargo({}, yo))
})
