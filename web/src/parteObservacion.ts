/**
 * A QUÉ PARTE DEL DOCUMENTO va cada observación de la revisión con IA (2026-10-26; la deducción, 2026-11-28).
 *
 * Aparte de `revisionIA.ts` porque es puro y se prueba solo: aquel módulo arrastra la API y el portapapeles.
 */

export interface ObservacionLote {
  texto: string
  tipo: 'observacion' | 'nota'
  seccion: string
}

/**
 * De qué parte HABLA una observación que llegó sin clave o con una que no existe. Es la red bajo el prompt 20
 * (Edison, 2026-11-28: «que el resultado de la IA ponga la observación en el lugar correcto, para tener la menor
 * equivocación posible»): el prompt ya exige la clave, pero cuando falla, la observación queda lejos del texto que
 * comenta. Solo decide si la palabra aparece Y esa parte existe en ESTE documento; si encajan dos, no adivina y la
 * deja general, que para eso está «Mover a…». Lo de dentro del texto —nota al pie, numeral, párrafo, cita— es del
 * cuerpo. Pura.
 */
export function parteQueMenciona(texto: string, claves: Set<string>): string {
  const t = texto.toLowerCase()
  const pistas: [RegExp, string][] = [
    [/nota al pie|notas al pie|numeral|párrafo|parrafo|inciso|literal|\bcuerpo\b|\bcita\b|\bcitas\b|\bcitar\b/, 'cuerpo'],
    [/\basunto\b|\bsumilla\b/, 'asunto'],
    [/\breferencia\b|\breferencias\b/, 'referencia'],
    [/con copia|\bcopia\b|\bcopias\b|c\.c\./, 'con_copia'],
    [/\banexo\b|\banexos\b|\badjunto\b|\badjuntos\b/, 'anexo'],
    [/cargo del destinatario/, 'destinatario_cargo'],
    [/\bdestinatario\b/, 'destinatario_nombre'],
    [/\bfecha\b/, 'fecha'],
  ]
  const encajan = [...new Set(pistas.filter(([re]) => re.test(t)).map(([, clave]) => clave))].filter((c) => claves.has(c))
  return encajan.length === 1 ? encajan[0] : ''
}

/** «asunto: …» → observación del campo `asunto`; sin clave conocida se deduce de lo que dice (`parteQueMenciona`) y,
 *  si tampoco así, queda del documento. Lo que la IA dice que ya CORRIGIÓ va como nota (sin pendiente) y solo si ese
 *  campo se aceptó; lo demás, como observación para el autor. Pura. */
export function observacionesPorCampo(lista: unknown, aceptadas: Set<string>, claves: Set<string>): ObservacionLote[] {
  const items = Array.isArray(lista) ? lista.map(String) : typeof lista === 'string' ? lista.split('\n') : []
  const out: ObservacionLote[] = []
  for (const crudo of items) {
    const linea = crudo.trim().replace(/^[-•*]\s+/, '')
    if (linea.length < 5) continue
    const m = /^([a-z_]+)\s*:\s*(.+)$/is.exec(linea)
    const clave = m && claves.has(m[1].toLowerCase()) ? m[1].toLowerCase() : ''
    const texto = (m && (clave || m[1].toLowerCase() === 'general') ? m[2] : linea).trim()
    if (/^corregid[oa]\b/i.test(texto)) {
      if (clave && aceptadas.has(clave)) out.push({ texto: `Revisión con IA: ${texto}`, tipo: 'nota', seccion: clave })
      continue
    }
    out.push({ texto: `Revisión con IA: ${texto}`, tipo: 'observacion', seccion: clave || parteQueMenciona(texto, claves) })
  }
  return out
}
