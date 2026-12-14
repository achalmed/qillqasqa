// Pruebas del avance de una semana de representación. Correr desde la raíz del repo: npm run web:pruebas
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { avanceDeLista, avanceDePasos, cifrasDeSemana, contextoDeSemana, pasosDeSemana, periodoLargo, provinciasDe } from '../src/componentes/semana/avance.ts'
import type { Fila, SemanaDetalle } from '../src/componentes/semana/modelo.ts'

const fila = (codigo: string, datos: Record<string, unknown>): Fila => ({ id: 0, codigo, datos })
const semana = (extra: Partial<SemanaDetalle> = {}): SemanaDetalle => ({
  id: 1, codigo: 'SR-01', numero: 1, carpeta: 'SR-01_2030-01_ensayo', estado: 'activo', version: 1,
  expediente: { periodo: { inicio: '2030-01-07', fin: '2030-01-11' } }, informe: { estado: 'borrador', version: '0.1' },
  resto: { actividades: { dias: [{ fecha: '2030-01-07' }, { fecha: '2030-01-08' }] } },
  actividades: [], pedidos: [], fotos: [], isr: null, pendientes: [], textos_total: 4, pdfs: [], generacion: null, ...extra,
})

test('las provincias se agrupan sin tildes ni mayúsculas, de más a menos, y suman las actividades', () => {
  const acts = [
    fila('A-01', { provincia: 'Uno', distrito: 'Norte' }), fila('A-02', { provincia: ' uno ', distrito: 'Sur' }),
    fila('A-03', { provincia: 'Dos' }), fila('A-04', {}), fila('A-05', { provincia: 'Úno', distrito: 'norte' }),
  ]
  const p = provinciasDe(acts)
  assert.deepEqual(p.map((x) => [x.nombre, x.n]), [['Uno', 3], ['Dos', 1], ['Sin provincia', 1]])
  assert.deepEqual(p[0].distritos, ['Norte', 'Sur'])
  assert.equal(p.reduce((n, x) => n + x.n, 0), acts.length)
})

test('las cifras son las de cada sección', () => {
  const s = semana({
    actividades: [fila('A-01', { provincia: 'Uno' }), fila('A-02', { excluida: { motivo: 'x' } }), fila('A-03', { provincia: 'Dos' })],
    pedidos: [fila('P-01', { estado: 'registrado' }), fila('P-02', { estado: 'derivado' }), fila('P-03', { estado: 'respondido' }), fila('P-04', { estado: 'cerrado' })],
    fotos: [fila('F-01', { estado: 'publica', actividad: 'A-01' }), fila('F-02', { estado: 'revisar', actividad: 'A-01' }), fila('F-03', { estado: 'publica', actividad: 'A-99' })],
    pendientes: ['a'], textos_total: 4,
  })
  const c = cifrasDeSemana(s)
  assert.deepEqual(
    [c.actividades, c.conFoto, c.excluidas, c.sinProvincia, c.pedidos, c.atendidos, c.porDerivar, c.fotos, c.porRevisar, c.sinActividad, c.textos, c.textosListos, c.provincias],
    [3, 1, 1, 1, 4, 2, 1, 3, 1, 1, 4, 3, 2])
})

test('una semana recién creada: los datos hechos y las actividades como el paso de ahora', () => {
  const pasos = pasosDeSemana(semana())
  assert.deepEqual(pasos.map((p) => p.clave), ['datos', 'actividades', 'pedidos', 'fotos', 'textos', 'borrador', 'aprobado'])
  assert.equal(pasos.find((p) => p.actual)?.clave, 'actividades')
  assert.equal(pasos[0].hecho, true)
  assert.match(pasos[1].ayuda, /aún no hay actividades/)
  assert.equal(pasos.filter((p) => p.actual).length, 1)
})

test('la ayuda de cada paso dice qué falta; los pedidos no detienen el informe', () => {
  const s = semana({
    actividades: [fila('A-01', { provincia: 'Uno' }), fila('A-02', {}), fila('A-03', {})],
    fotos: [fila('F-01', { estado: 'revisar', actividad: 'A-01' })],
    pendientes: ['a', 'b'], textos_total: 4,
  })
  const pasos = Object.fromEntries(pasosDeSemana(s).map((p) => [p.clave, p]))
  assert.equal(pasos.actividades.hecho, true)
  assert.match(pasos.actividades.ayuda, /3 registradas, 2 actividades sin provincia/)
  assert.equal(pasos.pedidos.opcional, true)
  assert.equal(pasos.pedidos.actual, false)
  assert.equal(pasos.fotos.actual, true)
  assert.match(pasos.fotos.ayuda, /1 foto por revisar, 2 actividades sin foto/)
  assert.match(pasos.textos.ayuda, /2 de 4 listos, 2 faltan/)
})

test('aprobado: todo hecho, sin paso de ahora, y el avance completo', () => {
  const s = semana({
    actividades: [fila('A-01', { provincia: 'Uno' })], fotos: [fila('F-01', { estado: 'publica', actividad: 'A-01' })],
    informe: { estado: 'aprobado', version: '1.0' }, isr: { id: 9, codigo: 'ISR-01', estado: 'generado', serie: 'ISR', numero: 1 },
    pdfs: [{ nombre: 'x.pdf', version: '1.0', estado: 'aprobado', una_columna: false, tamano: 1 }],
  })
  const pasos = pasosDeSemana(s)
  assert.equal(pasos.some((p) => p.actual), false)
  assert.match(pasos[6].ayuda, /registrado como ISR-01/)
  // Sin pedidos, el paso opcional no cuenta: 6 de 6.
  assert.deepEqual(avanceDePasos(pasos), { hechos: 6, total: 6 })
})

test('el avance de la lista usa solo lo que la lista trae; una carpeta sin importar no tiene anillo', () => {
  assert.equal(avanceDeLista({ inicio: '2030-01-07', fin: '2030-01-11', pdfs: [] }), null)
  const a = avanceDeLista({ inicio: '2030-01-07', fin: '2030-01-11', actividades: 3, estado_informe: 'borrador', documento_id: null, pdfs: [{ estado: 'borrador' }] })
  assert.deepEqual([a?.hechos, a?.total], [3, 5])
  assert.match(a?.ayuda ?? '', /Falta aprobarlo, registrarlo/)
  assert.equal(avanceDeLista({ inicio: 'a', fin: 'b', actividades: 1, estado_informe: 'aprobado', documento_id: 4, pdfs: [{ estado: 'aprobado' }] })?.hechos, 5)
})

test('el periodo y la línea de contexto', () => {
  assert.equal(periodoLargo('2030-01-07', '2030-01-11'), '7 al 11 de enero de 2030')
  assert.equal(periodoLargo('2030-01-28', '2030-02-01'), '28 de enero al 1 de febrero de 2030')
  assert.equal(periodoLargo('', ''), '')
  const s = semana({ actividades: [fila('A-01', { provincia: 'Uno' }), fila('A-02', { provincia: 'Dos' }), fila('A-03', {})] })
  assert.equal(contextoDeSemana(s), '7 al 11 de enero de 2030 · 3 actividades · en 2 provincias')
})
