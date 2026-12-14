// Qué se copia y cuándo toca revisar (2026-12-07, src/sync/pendientes.ts).
// Correr desde la raíz del repo: npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { DIAS_REVISION, partirRuta, repartir, vencioLaRevision } from '../src/sync/pendientes.ts'

const items = [
  { ruta: 'Oficios/OF-0263-20261203-pongo/OF-0263-2026-2027_Pongo.pdf', version: '100-1' },
  { ruta: 'Oficios/OF-0263-20261203-pongo/adjuntos/Anexo.pdf', version: '200-2' },
  { ruta: 'Recibidos/2026-12/Carta.pdf', version: '300-3' },
]
const alDiaTodo = {
  'Oficios/OF-0263-20261203-pongo/OF-0263-2026-2027_Pongo.pdf': '100-1',
  'Oficios/OF-0263-20261203-pongo/adjuntos/Anexo.pdf': '200-2',
  'Recibidos/2026-12/Carta.pdf': '300-3',
}

test('la ruta se parte en carpeta y nombre', () => {
  assert.deepEqual(partirRuta('Oficios/OF-1/a.pdf'), { carpeta: 'Oficios/OF-1', nombre: 'a.pdf' })
  assert.deepEqual(partirRuta('suelto.pdf'), { carpeta: '', nombre: 'suelto.pdf' })
})

test('con el índice al día no se copia nada y no se mira el disco', () => {
  const { alDia, pendientes } = repartir(items, alDiaTodo)
  assert.equal(alDia, 3)
  assert.equal(pendientes.length, 0)
})

test('un documento nuevo y uno cambiado: solo esos dos', () => {
  const indice = { ...alDiaTodo }
  delete (indice as Record<string, string>)['Recibidos/2026-12/Carta.pdf']   // nunca estuvo
  indice['Oficios/OF-0263-20261203-pongo/OF-0263-2026-2027_Pongo.pdf'] = '99-0'   // cambió en el servidor
  const { alDia, pendientes } = repartir(items, indice)
  assert.equal(alDia, 1)
  assert.deepEqual(
    pendientes.map((p) => [p.it.ruta.split('/').pop(), p.nuevo]),
    [['OF-0263-2026-2027_Pongo.pdf', false], ['Carta.pdf', true]],
  )
})

test('en la revisión a fondo, lo que falta en el disco vuelve a copiarse', () => {
  // Alguien borró el PDF a mano: el índice no se entera, el listado de la carpeta sí.
  const presentes = new Map<string, Set<string> | null>([
    ['Oficios/OF-0263-20261203-pongo', new Set<string>()],
    ['Oficios/OF-0263-20261203-pongo/adjuntos', new Set(['Anexo.pdf'])],
    ['Recibidos/2026-12', new Set(['Carta.pdf'])],
  ])
  const { alDia, pendientes } = repartir(items, alDiaTodo, presentes)
  assert.equal(alDia, 2)
  assert.equal(pendientes.length, 1)
  assert.equal(pendientes[0].it.ruta.endsWith('Pongo.pdf'), true)
  assert.equal(pendientes[0].nuevo, false)   // está en el índice: es una copia que se repone, no un documento nuevo
  // Sin revisión a fondo, ese archivo se da por bueno hasta la próxima (el precio de no abrir 1 172 archivos).
  assert.equal(repartir(items, alDiaTodo).pendientes.length, 0)
})

test('una carpeta entera que ya no está se vuelve a copiar', () => {
  const presentes = new Map<string, Set<string> | null>([
    ['Oficios/OF-0263-20261203-pongo', null],
    ['Oficios/OF-0263-20261203-pongo/adjuntos', null],
    ['Recibidos/2026-12', new Set(['Carta.pdf'])],
  ])
  assert.equal(repartir(items, alDiaTodo, presentes).pendientes.length, 2)
})

test('la revisión a fondo toca a los siete días, y siempre si nunca se hizo', () => {
  const ahora = Date.parse('2026-12-07T10:00:00Z')
  const hace = (dias: number) => new Date(ahora - dias * 24 * 60 * 60 * 1000).toISOString()
  assert.equal(vencioLaRevision('', ahora), true)
  assert.equal(vencioLaRevision('no es una fecha', ahora), true)
  assert.equal(vencioLaRevision(hace(1), ahora), false)
  assert.equal(vencioLaRevision(hace(DIAS_REVISION - 0.1), ahora), false)
  assert.equal(vencioLaRevision(hace(DIAS_REVISION), ahora), true)
})

// --- Lo que la persona tiene que saber al terminar (2026-12-11) ---
import { avisoDeProblemas, firmadosPorSaber, motivoDeFallo } from '../src/sync/pendientes.ts'

test('un archivo abierto en otro programa se dice con esas palabras', () => {
  const abierto = Object.assign(new Error('x'), { name: 'NoModificationAllowedError' })
  assert.match(motivoDeFallo(abierto), /abierto en otro programa/)
  assert.match(motivoDeFallo(Object.assign(new Error('x'), { name: 'NotFoundError' })), /USB/)
  assert.match(motivoDeFallo(new TypeError('Failed to fetch')), /conexión/)
  assert.equal(motivoDeFallo(new Error('No se pudo descargar (500).')), 'No se pudo descargar (500).')
  assert.equal(motivoDeFallo(null), 'no se pudo copiar')
})

const R = 'Oficios/OM-0019-20261212-reunion/OM-0019-2026-2027_Reunion[R].pdf'

test('de los firmados, solo piden atención los que no entraron o no se pudieron quitar', () => {
  const vistos = [
    { ruta: 'a[R].pdf', estado: 'incorporado', apartado: true },
    { ruta: 'b[R].pdf', estado: 'ya_estaba', apartado: true },
    { ruta: R, estado: 'anterior', apartado: true, motivos: ['Se firmó una versión anterior del documento.'] },
    { ruta: 'c[R].pdf', estado: 'incorporado', apartado: false },
    { ruta: 'd[R].pdf', estado: 'pendiente' },
  ]
  assert.deepEqual(firmadosPorSaber(vistos).map((f) => f.ruta), [R, 'c[R].pdf', 'd[R].pdf'])
})

test('el aviso corto nombra el archivo y dice qué hacer', () => {
  assert.equal(avisoDeProblemas([], [{ ruta: 'a[R].pdf', estado: 'incorporado', apartado: true }]), '')
  const texto = avisoDeProblemas(
    [{ ruta: 'Oficios/OM-0019-20261212-reunion/OM-0019-2026-2027_Reunion.pdf', motivo: 'está abierto en otro programa: ciérrelo y sincronice de nuevo' }],
    [{ ruta: R, estado: 'anterior', apartado: true, motivos: ['Se firmó una versión anterior del documento.'] }],
  )
  assert.match(texto, /No se pudo copiar «OM-0019-2026-2027_Reunion\.pdf» \(está abierto/)
  assert.match(texto, /«OM-0019-2026-2027_Reunion\[R\]\.pdf» no entró: Se firmó una versión anterior/)
  assert.match(avisoDeProblemas([], [{ ruta: R, estado: 'incorporado', apartado: false }]), /sigue en la carpeta/)
})
