// El permiso de Chrome sobre la carpeta sincronizada y sus topes (2026-11-23, src/sync/permiso.ts).
// La secretaria se quedó días en «0 / 0»: requestPermission esperaba un aviso que nadie contestaba.
// Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { conTope, pedirPermiso, textoSinPermiso } from '../src/sync/permiso.ts'

type Estado = 'granted' | 'denied' | 'prompt'

/** Una carpeta de mentira: `pedir` decide qué hace requestPermission (null = nunca contesta). */
function carpeta(consulta: Estado, pedir: Estado | null | 'falla'): FileSystemDirectoryHandle {
  return {
    name: 'Qillqa',
    queryPermission: async () => consulta,
    requestPermission: () => {
      if (pedir === 'falla') return Promise.reject(new DOMException('Sin gesto', 'SecurityError'))
      return pedir === null ? new Promise<Estado>(() => {}) : Promise.resolve(pedir)
    },
  } as unknown as FileSystemDirectoryHandle
}

test('conTope: devuelve lo que resuelve a tiempo', async () => {
  assert.equal(await conTope(Promise.resolve('listo'), 50, 'vencido'), 'listo')
})

test('conTope: sin respuesta, devuelve el valor de vencimiento', async () => {
  assert.equal(await conTope(new Promise<string>(() => {}), 20, 'vencido'), 'vencido')
})

test('pedirPermiso: ya concedido no vuelve a preguntar', async () => {
  assert.equal(await pedirPermiso(carpeta('granted', null), 20), 'concedido')
})

test('pedirPermiso: la persona acepta', async () => {
  assert.equal(await pedirPermiso(carpeta('prompt', 'granted'), 20), 'concedido')
})

test('pedirPermiso: la persona rechaza', async () => {
  assert.equal(await pedirPermiso(carpeta('prompt', 'denied'), 20), 'negado')
})

test('pedirPermiso: un aviso que nadie contesta ya no deja la pantalla esperando', async () => {
  assert.equal(await pedirPermiso(carpeta('prompt', null), 20), 'sin_respuesta')
})

test('pedirPermiso: sin el gesto de la persona, Chrome falla y cuenta como negado', async () => {
  assert.equal(await pedirPermiso(carpeta('prompt', 'falla'), 20), 'negado')
})

test('textoSinPermiso: dice la carpeta y qué pulsar', () => {
  const t = textoSinPermiso('Qillqa', true)
  assert.match(t, /no respondió/)
  assert.match(t, /«Qillqa»/)
  assert.match(t, /«Cambiar carpeta»/)
  assert.match(textoSinPermiso('Qillqa', false), /no dio permiso/)
})
