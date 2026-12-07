// El nombre de un adjunto (2026-10-22; 2026-10-31: nunca se bloquea, se limpia). Correr desde web/: node --test pruebas/*.test.ts
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { limpiarNombre, pareceArchivo } from '../src/nombresAdjunto.ts'

test('nombres de archivo (solo una sugerencia, ya no bloquean)', () => {
  for (const n of ['IMG_20261022_153012', 'WhatsApp Image 2026-10-22 at 10.15.32', 'scan0001', 'documento (1)', 'oficio_final_v2', 'Captura de pantalla 2026-10-22', 'PXL_20261022']) {
    assert.equal(pareceArchivo(n), true, n)
  }
})

test('nombres de documento', () => {
  for (const n of ['Relación de dirigentes participantes', 'Oficio N.° 045-2026-MINSA', 'Acta de la reunión del 12 de octubre', 'Documento nacional de identidad del solicitante', '']) {
    assert.equal(pareceArchivo(n), false, n)
  }
})

test('limpiar: extensión, guiones bajos, copia numerada y espacios', () => {
  const casos: [string, string][] = [
    ['Informe técnico N° 012-2026.pdf', 'Informe técnico N° 012-2026'],
    ['Padrón_de_afiliados_SOMPH', 'Padrón de afiliados SOMPH'],
    ['Acta de reunión – 27 de octubre.docx', 'Acta de reunión – 27 de octubre'],
    ['Carta de invitación (2)', 'Carta de invitación'],
    ['Carta de invitación (2).PDF', 'Carta de invitación'],
    ['  Relación   de sindicatos (Ayacucho) ', 'Relación de sindicatos (Ayacucho)'],
    ['Resolución Gerencial 20261029', 'Resolución Gerencial 20261029'],
    ['RUC 20452393493', 'RUC 20452393493'],
    ['Oficio N°0158-2026-2027-ABC-CD/CRP', 'Oficio N°0158-2026-2027-ABC-CD/CRP'],
    ['IMG_20261022_153012.jpg', 'IMG 20261022 153012'],
    ['Solicitud_de_información-SUNAFIL.xlsx', 'Solicitud de información-SUNAFIL'],
  ]
  for (const [entra, sale] of casos) assert.equal(limpiarNombre(entra), sale, entra)
})

test('los nombres de la convención del sistema quedan tal cual (el servidor los nombra «Copia del Oficio…»)', () => {
  for (const n of ['OF-0158-2026-2027_Solicitud de visita', 'FIRM-OF-0152-2026-2027_Informacion', 'CR-OM-0004-2026-2027_Cargo', 'ADJ-OF-0012-2026-2027_FIRM-OF-0152-2026-2027_Informe']) {
    assert.equal(limpiarNombre(`${n}.pdf`), n, n)
  }
})

test('nunca queda vacío por limpiar si había texto con letras', () => {
  assert.equal(limpiarNombre('_informe_.pdf'), 'informe')
  assert.equal(limpiarNombre(''), '')
})
