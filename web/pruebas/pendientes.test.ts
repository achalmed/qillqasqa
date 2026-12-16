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
  assert.match(avisoDeProblemas([], [{ ruta: R, estado: 'retirado', apartado: false }]), /sigue en la carpeta/)
})

// --- Buscar firmados cuesta lo que espera firma, y lo contestado no vuelve a subirse (2026-12-14) ---
import { carpetasQueEsperan, hayProblemas, madresDe, queHacerConFirmado } from '../src/sync/pendientes.ts'

test('los prefijos del servidor se agrupan por carpeta madre, que se lista una sola vez', () => {
  const madres = madresDe(['Oficios/OF-0300-', 'Oficios/OF-0299-', 'Cartas/CARTA-0007-', 'Emisores/JP/JPOF-0003-', 'Oficios/'])
  assert.deepEqual([...madres.keys()], ['Oficios', 'Cartas', 'Emisores/JP'])
  assert.deepEqual(madres.get('Oficios'), ['OF-0300-', 'OF-0299-'])
})

test('de 335 carpetas se miran las del documento que espera firma, también con su nombre de antes', () => {
  const hijas = ['OF-0030-20260901-otro', 'OF-0300-20261213-solicita-reunion', 'OF-0300-20261212-asunto-anterior', 'OF-0301-20261214-x']
  assert.deepEqual(carpetasQueEsperan(hijas, ['OF-0300-']), ['OF-0300-20261213-solicita-reunion', 'OF-0300-20261212-asunto-anterior'])
  assert.deepEqual(carpetasQueEsperan(hijas, []), [])
})

test('un firmado ya contestado no vuelve a subirse: solo se quita, y si lo firman de nuevo sí viaja', () => {
  const visto = { huella: '900-1', estado: 'ya_estaba', sello: 's1' }
  assert.equal(queHacerConFirmado(undefined, '900-1', 's1'), 'subir')
  assert.equal(queHacerConFirmado(visto, '900-1', 's2'), 'quitar')          // aunque el servidor haya cambiado
  assert.equal(queHacerConFirmado(visto, '950-2', 's1'), 'subir')           // otro archivo con el mismo nombre
  assert.equal(queHacerConFirmado(visto, '900-1', 's1', true), 'subir')     // «Revisar todo» pregunta de nuevo
})

test('un pendiente se repite sin subirlo mientras nada cambie en el servidor', () => {
  const visto = { huella: '900-1', estado: 'pendiente', motivos: ['El texto no coincide.'], sello: 's1' }
  assert.equal(queHacerConFirmado(visto, '900-1', 's1'), 'recordar')
  assert.equal(queHacerConFirmado(visto, '900-1', 's2'), 'subir')           // el documento pudo corregirse
  assert.equal(queHacerConFirmado({ ...visto, sello: '' }, '900-1', ''), 'subir')   // sin sello no hay cómo saberlo
})

test('el firmado que ya entró y sigue abierto se dice, pero no es un problema', () => {
  const abierto = [{ ruta: R, estado: 'ya_estaba', apartado: false }]
  assert.equal(hayProblemas([], abierto), false)
  assert.match(avisoDeProblemas([], abierto), /ya está en Qillqa; saldrá de la carpeta cuando lo cierre/)
  assert.equal(hayProblemas([], [{ ruta: R, estado: 'anterior', apartado: true }]), true)
  assert.equal(hayProblemas([], [{ ruta: R, estado: 'retirado', apartado: false }]), true)
  assert.equal(hayProblemas([{ ruta: 'a.pdf', motivo: 'x' }], []), true)
  assert.equal(hayProblemas([], [{ ruta: R, estado: 'incorporado', apartado: true }]), false)
})
