// Pruebas de por dónde se dirige un documento a una persona del directorio (2026-10-31). Correr desde web/:
//   node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { cargoDeCopia, viaPorDefecto, vias } from '../src/viasDestinatario.ts'

const dirigente = { cargo: '', institucion_nombre: 'Municipalidad Provincial de Huamanga', organizacion: 'Sindicato de Serenos', organizacion_cargo: 'Secretario general' }

test('cada vía con su entidad y solo su cargo', () => {
  assert.deepEqual(vias(dirigente), [
    { por: 'institucion', entidad: 'Municipalidad Provincial de Huamanga', cargo: '' },
    { por: 'organizacion', entidad: 'Sindicato de Serenos', cargo: 'Secretario general' },
  ])
  // Sin organización, una sola vía; sin nada, ninguna.
  assert.deepEqual(vias({ cargo: 'Alcalde', institucion_nombre: 'MPH' }).map((v) => v.por), ['institucion'])
  assert.deepEqual(vias({ cargo: 'Alcalde' }), [])
})

test('la vía de partida es donde tiene cargo', () => {
  assert.equal(viaPorDefecto(vias(dirigente))?.por, 'organizacion')
  assert.equal(viaPorDefecto(vias({ ...dirigente, cargo: 'Sereno' }))?.por, 'institucion')
  assert.equal(viaPorDefecto(vias({ institucion_nombre: 'MPH', organizacion: 'SO' }))?.por, 'institucion')
  assert.equal(viaPorDefecto([]), undefined)
})

test('en la copia, la entidad va en el renglón de abajo', () => {
  assert.equal(cargoDeCopia(vias(dirigente)[1]), 'Secretario general / Sindicato de Serenos')
  assert.equal(cargoDeCopia(vias(dirigente)[0]), 'Municipalidad Provincial de Huamanga')
})

// --- el número del Directorio que guarda el destinatario (2026-11-12) ---
import { SIN_VINCULO, cambiosDeVinculo, vinculoDeEleccion, vinculoGuardado } from '../src/viasDestinatario.ts'

test('elegir a una persona guarda su número y, si se dirige por su institución, el de la entidad', () => {
  const ficha = { tipo: 'persona' as const, datos: { id: 7, institucion_id: 12 } }
  const porInstitucion = { por: 'institucion' as const, entidad: 'Municipalidad Provincial de Huamanga', cargo: 'Alcalde' }
  assert.deepEqual(vinculoDeEleccion(ficha, ' Ana Quispe ', porInstitucion), {
    persona_id: '7', persona_texto: 'Ana Quispe', institucion_id: '12', institucion_texto: 'Municipalidad Provincial de Huamanga',
  })
  // Por su organización (texto del Directorio sin número propio): solo la persona.
  const porOrganizacion = { por: 'organizacion' as const, entidad: 'Sindicato de Serenos', cargo: 'Secretario general' }
  assert.deepEqual(vinculoDeEleccion(ficha, 'Ana Quispe', porOrganizacion), { ...SIN_VINCULO, persona_id: '7', persona_texto: 'Ana Quispe' })
  assert.deepEqual(vinculoDeEleccion({ tipo: 'institucion', datos: { id: 3 } }, 'Municipalidad de Prueba'),
    { ...SIN_VINCULO, institucion_id: '3', institucion_texto: 'Municipalidad de Prueba' })
  assert.deepEqual(vinculoDeEleccion(undefined, 'Ana'), SIN_VINCULO)
  assert.deepEqual(vinculoDeEleccion(ficha, '  '), SIN_VINCULO)
})

test('solo cambian los campos distintos, y lo guardado se lee de vuelta', () => {
  const v = { persona_id: '7', persona_texto: 'Ana', institucion_id: '', institucion_texto: '' }
  assert.deepEqual(cambiosDeVinculo(v), [['destinatario_persona_id', '7'], ['destinatario_persona_texto', 'Ana']])
  const valores = { destinatario_persona_id: '7', destinatario_persona_texto: 'Ana' }
  assert.deepEqual(cambiosDeVinculo(v, valores), [])
  assert.deepEqual(vinculoGuardado(valores), v)
  assert.deepEqual(cambiosDeVinculo(SIN_VINCULO, valores), [['destinatario_persona_id', ''], ['destinatario_persona_texto', '']])
})

import { camposCambiados } from '../src/diferencias.ts'

test('el comparador de versiones no muestra los números del Directorio', () => {
  const antes = { destinatario_nombre: 'Ana', destinatario_persona_id: '', destinatario_institucion: 'MPH' }
  const despues = { destinatario_nombre: 'Ana Quispe', destinatario_persona_id: '7', destinatario_persona_texto: 'Ana Quispe',
    destinatario_institucion: 'MPH', destinatario_institucion_id: '3' }
  assert.deepEqual(camposCambiados(antes, despues).map((c) => c.clave), ['destinatario_nombre'])
})

import { cambiosAlElegirInstitucion } from '../src/viasDestinatario.ts'

test('elegir la institución del destinatario guarda su nombre y su número, sin tocar a la persona', () => {
  const valores = { destinatario_nombre: 'Ana Quispe', destinatario_persona_id: '7', destinatario_persona_texto: 'Ana Quispe' }
  assert.deepEqual(cambiosAlElegirInstitucion(valores, { tipo: 'institucion', datos: { id: 3, nombre: 'Municipalidad de Prueba' } }), [
    ['destinatario_institucion', 'Municipalidad de Prueba'],
    ['destinatario_institucion_id', '3'], ['destinatario_institucion_texto', 'Municipalidad de Prueba'],
  ])
  // Una persona elegida (anfitrión viejo): vale su institución; sin ella, nada.
  assert.deepEqual(cambiosAlElegirInstitucion(valores, { tipo: 'persona', datos: { id: 9, institucion_id: 4, institucion_nombre: 'DRE de Prueba' } })[0],
    ['destinatario_institucion', 'DRE de Prueba'])
  assert.deepEqual(cambiosAlElegirInstitucion(valores, { tipo: 'persona', datos: { id: 9 } }), [])
  // Con varios destinatarios, el nombre sí, el número no.
  assert.deepEqual(cambiosAlElegirInstitucion({ destinatario_nombre: 'Ana\nLuis' }, { tipo: 'institucion', datos: { id: 3, nombre: 'MP' } }),
    [['destinatario_institucion', 'MP']])
})
