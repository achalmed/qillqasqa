// La Mesa de revisión (src/mesaRevision.ts): piezas, cotejo y columnas.
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { alLado, columna, idsDeConsulta, piezasDe, resumenCotejo, traer, type Revision } from '../src/mesaRevision.ts'

const rev = (extra: Partial<Revision> = {}): Revision => ({
  documento: { id: 7, numero_completo: 'OF-0298-2026-2027', tipo_nombre: 'Oficio', asunto: 'Reunión', estado: 'FIRMADO', destinatario: 'Ana', tiene_pdf: true },
  firmado_id: null, firmas: [], cotejo_firmado: null, recepciones: [], recibidos: [], eventos: [], versiones: 3, puntos: [], resumen: 'bien',
  ...extra,
})

test('las piezas: cotejo, documento y cambios siempre; firmado, cargos, recibidos y eventos si los hay', () => {
  assert.deepEqual(piezasDe(rev()).map((p) => p.clave), ['cotejo', 'pdf', 'cambios'])
  const p = piezasDe(rev({
    firmado_id: 40, recepciones: [{ id: 41, etiqueta: 'MPH', fecha: '' }],
    recibidos: [{ id: 9, registro: 'REC-2026-00300', documento: '', asunto: '', remitente: '', remitente_cargo: '', fecha: '', vinculo: 'responde', pdf: '/api/entradas/9/pdf', enlace: '' }],
    eventos: [{ id: 5, titulo: 'Reunión en Huanta', estado: '', inicio: '', fin: '', todo_el_dia: false, lugar: '', modalidad: '', documentos: [] }],
  }))
  assert.deepEqual(p.map((x) => x.clave), ['cotejo', 'pdf', 'firmado', 'cambios', 'cargo:41', 'recibido:9', 'evento:5'])
  assert.equal(p.find((x) => x.clave === 'firmado')?.pdf, '/api/documentos/7/adjuntos/40')
  assert.equal(p.find((x) => x.clave === 'recibido:9')?.texto, 'Responde a · REC-2026-00300')
})

test('el resumen del cotejo', () => {
  assert.equal(resumenCotejo([{ clave: 'a', titulo: '', estado: 'bien', detalle: '' }]), 'Todo en orden')
  assert.equal(resumenCotejo([
    { clave: 'a', titulo: '', estado: 'revisar', detalle: '' }, { clave: 'b', titulo: '', estado: 'revisar', detalle: '' },
    { clave: 'c', titulo: '', estado: 'falta', detalle: '' },
  ]), '2 por revisar · 1 falta')
})

test('abrir al lado pone la pieza a la derecha sin pasar del máximo', () => {
  const [a, b, c] = [columna(1), columna(2), columna(3)]
  const n = columna(1, 'recibido:9')
  assert.deepEqual(alLado([a, b], 0, n, 3).map((x) => x.clave), [a.clave, n.clave, b.clave])
  assert.deepEqual(alLado([a, b, c], 0, n, 3).map((x) => x.clave), [a.clave, n.clave, b.clave])
  assert.deepEqual(alLado([a, b, c], 2, n, 3).map((x) => x.clave), [b.clave, c.clave, n.clave])
})

test('traer un documento: si está no cambia; si no cabe reemplaza la última', () => {
  const cols = [columna(1), columna(2)]
  assert.equal(traer(cols, 2, 2), cols)
  assert.deepEqual(traer(cols, 3, 2).map((x) => x.doc), [1, 3])
  assert.deepEqual(traer(cols, 3, 3).map((x) => x.doc), [1, 2, 3])
})

test('los ids de la consulta', () => {
  assert.deepEqual(idsDeConsulta('12, 13,x,12,0'), [12, 13])
  assert.deepEqual(idsDeConsulta(null), [])
})
