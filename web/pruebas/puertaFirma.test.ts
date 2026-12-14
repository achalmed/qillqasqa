// La puerta de firma, lo puro de la página (2026-12-11).
import assert from 'node:assert/strict'
import test from 'node:test'

import {
  avance, codigoCompleto, formatearCodigo, nombreDelFirmado, nombreEnCabecera, restanteAhora, tiempoRestante,
} from '../src/firma/puerta.ts'

test('el código se agrupa solo mientras se escribe', () => {
  assert.equal(formatearCodigo('k7qf2m9xtb4h'), 'K7QF-2M9X-TB4H')
  assert.equal(formatearCodigo(' k7qf 2m9x-tb4h '), 'K7QF-2M9X-TB4H')
  assert.equal(formatearCodigo('k7qf2'), 'K7QF-2')
  assert.equal(formatearCodigo('k7qf'), 'K7QF')
  assert.equal(formatearCodigo('K7QF-2M9X-TB4H-SOBRA'), 'K7QF-2M9X-TB4H')
})

test('las letras que se confunden no entran', () => {
  assert.equal(formatearCodigo('O0I1L'), '')
  assert.equal(codigoCompleto('K7QF-2M9X-TB4H'), true)
  assert.equal(codigoCompleto('K7QF-2M9X-TB4'), false)
  assert.equal(codigoCompleto('K7QF-2M9X-TB40'), false)
})

test('lo que falta se dice corto', () => {
  assert.equal(tiempoRestante(1799), '29 min')
  assert.equal(tiempoRestante(59), '59 s')
  assert.equal(tiempoRestante(3900), '1 h 05 min')
  assert.equal(tiempoRestante(-4), '0 s')
})

test('la cuenta sale de lo que dijo el servidor, no del reloj de la laptop', () => {
  assert.equal(restanteAhora(1800, 1_000_000, 1_000_000 + 60_000), 1740)
  assert.equal(restanteAhora(30, 1_000_000, 1_000_000 + 90_000), 0)
})

test('el firmado se llama como lo deja el firmador', () => {
  assert.equal(nombreDelFirmado('OM-0019-2026-2027_Reunion.pdf'), 'OM-0019-2026-2027_Reunion[R].pdf')
  assert.equal(nombreDelFirmado('OM-0019.PDF'), 'OM-0019[R].pdf')
})

test('el avance de la puerta, en una línea', () => {
  assert.equal(avance([]), 'Sin documentos')
  assert.equal(avance([{ firmado: true }]), 'Todo firmado')
  assert.equal(avance([{ firmado: true }, { firmado: false }, { firmado: false }]), '1 de 3 firmados')
  assert.equal(avance([{ firmado: true }, { firmado: true }]), 'Todo firmado')
})

test('el PDF se guarda con el nombre que tiene ahora en el servidor', () => {
  assert.equal(nombreEnCabecera('attachment; filename="OF-0006-2026-2027_Prueba-con-ajuste.pdf"'), 'OF-0006-2026-2027_Prueba-con-ajuste.pdf')
  assert.equal(nombreEnCabecera("attachment; filename=\"x.pdf\"; filename*=utf-8''OM-0019_Reuni%C3%B3n.pdf"), 'OM-0019_Reunión.pdf')
  assert.equal(nombreEnCabecera(null), '')
  assert.equal(nombreEnCabecera('inline'), '')
})
