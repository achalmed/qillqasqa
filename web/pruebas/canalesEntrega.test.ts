// Pruebas de los canales de una entrega (2026-12-11, src/canalesEntrega.ts): un documento por varias vías.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { canalesDe, destinatariosConConstancia, estadoDeCanal, medioLibre, textoDeEnvio } from '../src/canalesEntrega.ts'

const cargo = (id: number, medio: string, etiqueta = '', fecha = '2026-12-10') => ({ id, nombre: `CR-${id}.pdf`, etiqueta, medio, fecha_recepcion: fecha })
const envio = (id: number, via: string, estado: string, clave = '') =>
  ({ id, clave, via, estado, enviado_en: '2026-12-11T15:00:00+00:00', confirmado_en: estado === 'confirmado' ? '2026-12-12T15:00:00+00:00' : null })

test('cada vía es un canal, en orden, con su constancia o su envío', () => {
  const c = canalesDe([cargo(2, 'correo'), cargo(1, 'mesa_partes')], [envio(7, 'whatsapp', 'enviado'), envio(8, 'correo', 'confirmado')])
  assert.deepEqual(c.map((x) => [x.medio, x.estado]), [['mesa_partes', 'constancia'], ['correo', 'constancia'], ['whatsapp', 'enviado']])
  assert.equal(c[1].envio?.id, 8)                                   // el correo tiene su envío Y su cargo: un solo canal
  assert.equal(canalesDe([], [envio(1, 'correo', 'pendiente')]).length, 0)   // preparado no es un canal
  assert.equal(canalesDe([cargo(3, '')], [])[0].medio, '')          // un cargo de antes, sin medio
  assert.equal(canalesDe([], [envio(1, 'correo', 'confirmado')])[0].estado, 'confirmado')
})

test('la constancia que sigue se propone por el canal que aún no la tiene', () => {
  assert.equal(medioLibre([]), 'mesa_partes')
  assert.equal(medioLibre(canalesDe([cargo(1, 'mesa_partes')], [])), 'correo')
  assert.equal(medioLibre(canalesDe([cargo(1, 'mesa_partes')], [envio(7, 'whatsapp', 'enviado')])), 'whatsapp')
  const todos = canalesDe(['mesa_partes', 'correo', 'whatsapp', 'presencial'].map((m, i) => cargo(i + 1, m)), [])
  assert.equal(medioLibre(todos), 'mesa_partes')
})

test('se cuentan destinatarios, no cargos', () => {
  const dos = ['Ana Quispe', 'Luis Rojas']
  assert.equal(destinatariosConConstancia(dos, [cargo(1, 'mesa_partes', 'Ana Quispe'), cargo(2, 'correo', 'Ana Quispe')], []), 1)
  assert.equal(destinatariosConConstancia(dos, [cargo(1, 'mesa_partes', 'Ana Quispe')], [envio(7, 'correo', 'confirmado', 'Luis Rojas')]), 2)
  assert.equal(destinatariosConConstancia(dos, [cargo(1, 'mesa_partes', 'Ana Quispe')], [envio(7, 'correo', 'confirmado', 'Ana Quispe')]), 1)
  assert.equal(destinatariosConConstancia(dos, [], [envio(7, 'correo', 'enviado', 'Luis Rojas')]), 0)   // enviado no es constancia
  assert.equal(destinatariosConConstancia(['Ana Quispe'], [cargo(1, 'mesa_partes'), cargo(2, 'correo'), cargo(3, 'whatsapp')], []), 1)
  assert.equal(destinatariosConConstancia([], [], [envio(7, 'correo', 'confirmado')]), 1)
  assert.equal(destinatariosConConstancia(dos, [cargo(1, ''), cargo(2, ''), cargo(3, '')], []), 2)
})

test('lo que se lee de cada canal', () => {
  assert.equal(textoDeEnvio(envio(7, 'correo', 'enviado')), 'Enviado por correo el 11/12/2026')
  assert.equal(textoDeEnvio(envio(7, 'whatsapp', 'confirmado')), 'Recibido por WhatsApp el 12/12/2026 (lo confirmó el destinatario)')
  const [mesa, correo] = canalesDe([cargo(1, 'mesa_partes')], [envio(7, 'correo', 'enviado')])
  assert.equal(estadoDeCanal(mesa), 'Con constancia del 10/12/2026')
  assert.equal(estadoDeCanal(correo), 'Enviado el 11/12/2026; falta la constancia')
  assert.equal(estadoDeCanal(undefined), '')
})
