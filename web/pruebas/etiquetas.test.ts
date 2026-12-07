// Pruebas de las etiquetas de los documentos (2026-10-29, src/etiquetas.ts). Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { autosDisponibles, deDocumento, pasaEtiquetas, porGrupo, type Etiqueta } from '../src/etiquetas.ts'

const e = (id: number, nombre: string, grupo: string, orden: number, activa = true): Etiqueta => ({ id, nombre, grupo, color: '#000000', orden, activa })
const CAT = [e(1, 'Urgente', 'Prioridad', 10), e(2, 'Importante', 'Prioridad', 20), e(3, 'Semana de representación', 'Actividad', 30), e(4, 'Obreros', 'Tipo de sindicato', 40), e(5, 'Suelta', '', 50), e(6, 'Vieja', 'Actividad', 60, false)]

test('el filtro combina: Semana de representación Y Urgente', () => {
  assert.ok(pasaEtiquetas([3, 1, 4], [3, 1]))
  assert.ok(!pasaEtiquetas([3], [3, 1]))
  assert.ok(pasaEtiquetas(undefined, []))
  assert.ok(!pasaEtiquetas(undefined, [1]))
})

test('las de un documento, en el orden del catálogo y sin las retiradas', () => {
  assert.deepEqual(deDocumento([4, 1, 6], CAT).map((x) => x.nombre), ['Urgente', 'Obreros'])
})

test('por grupo, con las sueltas al final como «Otras»', () => {
  assert.deepEqual(porGrupo(CAT).map((g) => g.grupo), ['Prioridad', 'Actividad', 'Tipo de sindicato', 'Otras'])
  assert.deepEqual(porGrupo(CAT).find((g) => g.grupo === 'Actividad')?.etiquetas.map((x) => x.id), [3])
})

const auto = (clave: string, nombre: string, grupo: string, apagada = false) => ({ clave, nombre, grupo, color: '#000', auto: true as const, apagada })

test('el filtro combina etiquetas a mano y automáticas; las apagadas no cuentan', () => {
  const autos = [auto('auto:destinatario:Municipalidad', 'Municipalidad', 'Destinatario'), auto('auto:siglas:MPH', 'MPH', 'Siglas', true)]
  assert.ok(pasaEtiquetas([3], [3, 'auto:destinatario:Municipalidad'], autos))
  assert.ok(!pasaEtiquetas([3], ['auto:siglas:MPH'], autos))
  assert.ok(!pasaEtiquetas([3], ['auto:destinatario:Sindicato'], autos))
})

test('las automáticas disponibles para el filtro, una vez cada una y sin las apagadas', () => {
  const a = [auto('auto:siglas:MPH', 'MPH', 'Siglas'), auto('auto:destinatario:Municipalidad', 'Municipalidad', 'Destinatario')]
  const b = [auto('auto:siglas:MPH', 'MPH', 'Siglas'), auto('auto:siglas:SUNAFIL', 'SUNAFIL', 'Siglas', true)]
  assert.deepEqual(autosDisponibles([a, b, undefined]).map((x) => x.clave), ['auto:destinatario:Municipalidad', 'auto:siglas:MPH'])
})
