// Pruebas del espacio de seguimiento de «Mi área», parte pura (2026-10-30, src/espacio.ts). Correr desde la raíz:
//   npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { destinoPara, documentosDe, envioDe, gruposDe, numeroCorto, vinculoNuevo, type ContactoMatriz, type FilaMatriz } from '../src/espacio.ts'

const fila = (x: Partial<FilaMatriz>): FilaMatriz => ({
  id: 'x', documento_id: 1, clave: 'A', numero_completo: 'Oficio N.° 0001', numero: 1, numerado: true, tipo: 'oficio',
  tipo_nombre: 'Oficio', asunto: 'Asunto', fecha: '', estado: 'ENVIADO', transiciones: [], envio: 'enviado', destinatario: 'A',
  cargo: '', personas: [], candidatos: [], vinculado_a_mano: false, organizacion: '', siglas: '', tipo_organizacion: '',
  provincia: '', distrito: '', etiquetas: [], mio: true, cargo_recepcion: null, ...x,
})
const contacto = (x: Partial<ContactoMatriz>): ContactoMatriz => ({
  id: 1, nombre: 'Ana', cargo: '', organizacion: '', siglas: '', tipo_organizacion: '', departamento: '', provincia: '',
  distrito: '', etiquetas: [], destacado: false, favorito: false, ...x,
})

test('las filas se juntan por documento y el envío es el paso más atrasado', () => {
  const docs = documentosDe([
    fila({ id: '1:A', clave: 'A', envio: 'recibido' }), fila({ id: '1:B', clave: 'B', envio: 'enviado' }),
    fila({ id: '2:*', documento_id: 2, clave: '*', numero: null, envio: 'redaccion' }),
  ])
  assert.equal(docs.length, 2)
  assert.equal(docs[0].destinos.length, 2)
  assert.deepEqual(envioDe(docs[0]), { envio: 'enviado', texto: '1 de 2 con cargo' })
  assert.deepEqual(envioDe(docs[1]), { envio: 'redaccion', texto: 'En redacción' })
  assert.equal(numeroCorto(docs[1]), 'S/N #2')
  assert.equal(numeroCorto(docs[0]), '0001')
})

test('soltar contactos: a una persona la reemplaza; a la organización, se suman', () => {
  assert.deepEqual(vinculoNuevo(fila({ destinatario: 'Ana', personas: [4] }), [7]), [7])
  assert.deepEqual(vinculoNuevo(fila({ clave: '*', destinatario: '', personas: [4] }), [7, 4]), [4, 7])
  assert.deepEqual(vinculoNuevo(fila({ clave: 'Sindicato X', destinatario: '', personas: [] }), [3]), [3])
})

test('un contacto soltado sobre el documento va a su destinatario por nombre u organización', () => {
  const [d] = documentosDe([
    fila({ id: '1:Ana', clave: 'Ana', destinatario: 'Ana', siglas: 'SOMH', organizacion: 'Sindicato de Obreros' }),
    fila({ id: '1:CAS', clave: 'CAS', destinatario: '', siglas: 'SITRACAS', organizacion: 'Sindicato CAS' }),
  ])
  assert.equal(destinoPara(d, contacto({ nombre: 'ANA' }))?.clave, 'Ana')
  assert.equal(destinoPara(d, contacto({ nombre: 'Rocío', siglas: 'sitracas' }))?.clave, 'CAS')
  assert.equal(destinoPara(d, contacto({ nombre: 'Luis' })), null)
  // Un destinatario con nombre que ya tiene su contacto no se reemplaza en silencio.
  const [uno] = documentosDe([fila({ clave: 'Ana', destinatario: 'Ana', personas: [4] })])
  assert.equal(destinoPara(uno, contacto({ id: 9, nombre: 'Luis' })), null)
  const [aOrg] = documentosDe([fila({ clave: '*', destinatario: '', personas: [4] })])
  assert.equal(destinoPara(aOrg, contacto({ id: 9, nombre: 'Luis' }))?.clave, '*')
})

test('los contactos por organización, destacados primero, con lo enviado sin contacto', () => {
  const grupos = gruposDe(
    [contacto({ id: 1, nombre: 'Zoila', siglas: 'SOMH', organizacion: 'Sindicato de Obreros' }),
      contacto({ id: 2, nombre: 'Beto', siglas: 'SOMH', organizacion: 'Sindicato de Obreros', destacado: true }),
      contacto({ id: 3, nombre: 'Sin org' })],
    [fila({ clave: '*', destinatario: '', siglas: 'SITRACAS', organizacion: 'Sindicato CAS' })],
    () => true, () => true,
  )
  assert.deepEqual(grupos.map((g) => g.clave), ['sitracas', 'somh', '~'])
  assert.deepEqual(grupos[1].contactos.map((c) => c.nombre), ['Beto', 'Zoila'])
  assert.equal(grupos[0].sueltos.length, 1)
})
