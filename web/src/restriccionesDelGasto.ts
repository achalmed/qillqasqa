/**
 * LO QUE EL GASTO YA DECIDIÓ, leído del texto de las partes que lo analizaron (2026-12-02;
 * `../../../qillqa/docs/plataforma/propuesta-taller-de-produccion.md` §9.6).
 *
 * En el PL-2026-010 el paso del gasto dejó tres restricciones que ataban al articulado —ningún órgano, plaza ni
 * dedicación exclusiva; vigencia al día siguiente sin diferir nada a un reglamento; no tocar la carrera pública
 * docente— y los plazos que las disposiciones transitorias tenían que repetir con las mismas cifras. Estaban escritas
 * en la prosa de `financiamiento`, `necesidades` y `desc`: para enterarse había que leer dos secciones enteras.
 *
 * Aquí se leen de ese mismo texto, sin pedir nada al servidor: lo que la pantalla ya tiene cargado. Es una LECTURA,
 * no una verdad: señala las frases que atan y dice de qué parte salen, con un enlace para abrirla y leerla entera.
 *
 * Todo es puro (pruebas: `pruebas/restriccionesDelGasto.test.ts`).
 */

/** Las partes donde el paso del gasto deja lo que ata al articulado, en el orden en que se muestran. */
export const PARTES_DEL_GASTO = ['financiamiento', 'necesidades', 'desc', 'costo-beneficio']

/** Lo que hace falta de una parte para leerla. */
export interface ParteConTexto {
  clave: string
  titulo: string
  contenido: object
  borrador?: object | null
}

export interface Restriccion {
  parte: string
  parteTitulo: string
  /** La frase tal como está escrita. */
  texto: string
  clase: 'no-crear' | 'vigencia' | 'no-tocar' | 'reserva'
}

export interface Plazos {
  parte: string
  parteTitulo: string
  /** Las cifras tal como están escritas: «doce meses», «18 meses», «al cierre del segundo año». */
  cifras: string[]
}

/** Qué se mira en cada frase. El orden manda en el de la lista. */
const PATRONES: { clase: Restriccion['clase']; re: RegExp }[] = [
  { clase: 'no-crear', re: /\b(?:no\s+(?:crea|crear[áa]|irroga|irrogar[áa]|demanda|demandar[áa]|genera|generar[áa]|requiere|requerir[áa]|implica|implicar[áa]|supone|supondr[áa])\b|sin\s+(?:crear|creaci[oó]n\s+de|demandar|irrogar|generar|requerir)\b)/i },
  { clase: 'vigencia', re: /\b(?:vigencia|vigor)\b/i },
  { clase: 'no-tocar', re: /\bno\s+(?:modifica|modificar[áa]|altera|alterar[áa]|afecta|afectar[áa]|deroga|derogar[áa]|recorta|menoscaba|desnaturaliza)\b/i },
  // «Con cargo al presupuesto» NO entra: lo dice cada cifra del costo, y el panel se llenaba de montos (visto en el
  // PL-2026-010, 2026-12-02).
  { clase: 'reserva', re: /\b(?:reserva\s+expresa|queda\s+prohibid|no\s+podr[áa]\s)/i },
]

/** Lo que ata DE VERDAD al articulado: va primero, porque es lo que hay que tener delante al escribir. */
// `\b` se define sobre [A-Za-z0-9_]: «ó» no es carácter de palabra, así que `\b[oó]rgano` NUNCA casaba con
// «órgano» (2026-12-02). Con tildes la frontera se escribe mirando atrás.
const INICIO = '(?<![a-záéíóúñ])'
const ATA_DE_VERDAD = new RegExp(
  INICIO + '(?:[oó]rgano|plaza|oficina|dedicaci[oó]n\\s+exclusiva|pliego|reglament|d[ií]a\\s+siguiente|carrera\\s+p[uú]blica)', 'i')

/**
 * Lo que una restricción ata, para poder decirla en tres palabras. El orden manda en el del resumen, que es el de la
 * frase tipo: «no crea órgano, plaza ni pliego».
 */
const ATADOS: { nombre: string; re: RegExp }[] = [
  ['órgano', '[oó]rganos?\\b'],
  ['plaza', 'plazas?\\b'],
  ['oficina', 'oficinas?\\b'],
  ['dedicación exclusiva', 'dedicaci[oó]n\\s+exclusiva'],
  ['pliego', 'pliegos?\\b'],
  ['la carrera pública', 'carrera\\s+p[uú]blica'],
].map(([nombre, re]) => ({ nombre, re: new RegExp(INICIO + re, 'i') }))

/** Lo que no se dice nombrando una cosa, sino un momento: su forma corta ya es una frase. */
const ESPECIALES: { re: RegExp; corta: string }[] = [
  { re: /d[ií]a\s+siguiente/i, corta: 'vigencia al día siguiente' },
  { re: /reglament/i, corta: 'sin reglamento' },
]

/** Cuántas cosas atadas caben en una forma corta: con más de tres deja de ser corta. */
const MAX_ATADOS = 3
/** Cuántas formas cortas caben en la línea que acompaña al editor. */
const MAX_CORTAS = 4

/** Las primeras palabras de una frase, cuando no hay nada que nombrar. */
function primerasPalabras(texto: string, cuantas = 8): string {
  const palabras = texto.replace(/^[«“"(]/, '').split(/\s+/)
  return palabras.slice(0, cuantas).join(' ') + (palabras.length > cuantas ? '…' : '')
}

/**
 * LAS RESTRICCIONES EN SU FORMA MÁS CORTA, para la línea que acompaña al editor (Edison, 2026-12-02: la información
 * tiene que estar y no ocupar espacio). Las frases enteras, de qué parte salen y los plazos siguen en la tarjeta del
 * margen; esto es lo que queda delante de los ojos mientras se escribe el articulado.
 *
 * Se lee por CLÁUSULAS y sobre el conjunto, no frase por frase, porque en prosa de verdad una sola oración lleva las
 * tres restricciones: «esta ley no crea órgano, plaza ni pliego, no condiciona su ejecución a la publicación de un
 * reglamento y no modifica la carrera pública docente» (PL-2026-010, parte de derechos a garantizar). La cláusula que
 * no repite el verbo hereda el de la anterior, que es como se escribe una enumeración: «no crea órgano, | plaza ni
 * pliego».
 */
export function resumenDelGasto(restricciones: Restriccion[]): string[] {
  const noCrea = new Set<string>()
  const noToca = new Set<string>()
  const momentos = new Set<string>()
  for (const r of restricciones) {
    let verbo: Restriccion['clase'] | '' = ''
    for (const clausula of r.texto.split(/[,;:]|\s+y\s+/)) {
      const visto = PATRONES.find((x) => x.re.test(clausula))
      if (visto) verbo = visto.clase
      for (const e of ESPECIALES) if (e.re.test(clausula)) momentos.add(e.corta)
      for (const a of ATADOS) {
        if (!a.re.test(clausula)) continue
        const nombre = a.nombre === 'la carrera pública' && /docente/i.test(clausula) ? 'la carrera pública docente' : a.nombre
        ;(verbo === 'no-tocar' ? noToca : noCrea).add(nombre)
      }
    }
  }
  const salida: string[] = []
  if (noCrea.size) salida.push(`ni ${[...noCrea].slice(0, MAX_ATADOS).join(', ni ')}`)
  salida.push(...momentos)
  if (noToca.size) salida.push(`no toca ${[...noToca].slice(0, MAX_ATADOS).join(' ni ')}`)
  // Sin nada que nombrar la línea sigue diciendo algo: un hueco no se entiende.
  if (!salida.length && restricciones.length) salida.push(primerasPalabras(restricciones[0].texto))
  return salida.slice(0, MAX_CORTAS)
}

/** El nombre corto de cada parte del gasto, para decir de dónde sale una línea sin cortar su título a la mitad. */
export const NOMBRE_CORTO: Record<string, string> = {
  financiamiento: 'Financiamiento',
  necesidades: 'Necesidades',
  desc: 'Derechos a garantizar',
  'costo-beneficio': 'Costo-beneficio',
}

/** La de vigencia solo ata si dice cuándo entra o si se apoya en un reglamento. */
const VIGENCIA_ATA = /\b(?:d[ií]a\s+siguiente|publicaci[oó]n|reglament)/i

const CIFRAS = new RegExp(
  '\\b(?:\\d{1,3}|un|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|' +
  'diecis[eé]is|diecisiete|dieciocho|diecinueve|veinte|veinticuatro|treinta|sesenta|noventa|ciento\\s+ochenta)\\s+' +
  '(?:d[ií]as?(?:\\s+(?:h[áa]biles|calendario))?|meses|mes|a[ñn]os?)\\b', 'gi')
/** Los plazos que no se escriben con cifra: «al cierre del segundo año», «el primer semestre». */
const PLAZOS_EN_PALABRAS = /\b(?:al\s+(?:cierre|t[eé]rmino|final)\s+del\s+\w+\s+(?:a[ñn]o|semestre|trimestre)|al\s+(?:a[ñn]o|semestre)\s+siguiente)/gi

const MAX_POR_CLASE = 2
const MAX_RESTRICCIONES = 4
const MAX_CIFRAS = 6
/** Una frase más larga que esto es un párrafo entero: lo que coincide dentro ya no señala nada. */
const LARGO_MAXIMO = 320

/** El texto de un documento del editor, párrafo por párrafo (los bloques de TipTap). */
export function lineasDeDoc(doc: unknown): string[] {
  const salida: string[] = []
  const texto = (n: unknown): string => {
    const nodo = n as { type?: string; text?: string; content?: unknown[] } | null
    if (!nodo) return ''
    if (typeof nodo.text === 'string') return nodo.text
    return (nodo.content ?? []).map(texto).join('')
  }
  const recorrer = (n: unknown): void => {
    const nodo = n as { type?: string; content?: unknown[] } | null
    if (!nodo) return
    // Un bloque con hijos de bloque (lista, tabla, cita) se recorre; uno de texto se vuelca.
    const hijos = nodo.content ?? []
    const deBloque = hijos.some((h) => {
      const tipo = (h as { type?: string }).type ?? ''
      return tipo !== 'text' && tipo !== 'hardBreak'
    })
    if (nodo.type && nodo.type !== 'doc' && !deBloque) {
      const t = texto(nodo).replace(/\s+/g, ' ').trim()
      if (t) salida.push(t)
      return
    }
    for (const h of hijos) recorrer(h)
  }
  recorrer(doc)
  return salida
}

/** Las frases de un texto: se corta en punto, punto y coma y dos puntos. */
export function frasesDe(lineas: string[]): string[] {
  return lineas.flatMap((l) => l.split(/(?<=[.;:])\s+/)).map((f) => f.trim()).filter((f) => f.length > 20)
}

const normalizar = (t: string) => t.toLowerCase().replace(/[^a-záéíóúñ0-9 ]/gi, '').replace(/\s+/g, ' ').trim()

/**
 * Las frases que atan al articulado, leídas de las partes del gasto. Primero se recogen TODAS las candidatas y solo
 * después se ordena y se aplican los topes: al revés, las dos frases de trámite del financiamiento («no demanda
 * recursos adicionales del Tesoro Público») gastaban el cupo de su clase y la frase que reunía las tres restricciones
 * llegaba tarde y mal clasificada (visto en el PL-2026-010 en pantalla, 2026-12-02).
 */
export function restriccionesDe(partes: ParteConTexto[]): Restriccion[] {
  const candidatas: Restriccion[] = []
  const vistas = new Set<string>()
  for (const clave of PARTES_DEL_GASTO) {
    const parte = partes.find((x) => x.clave === clave)
    if (!parte) continue
    for (const frase of frasesDe(lineasDeDoc(parte.borrador ?? parte.contenido))) {
      if (frase.length > LARGO_MAXIMO) continue
      // Una frase entra una sola vez, con la primera clase que la reconoce.
      const visto = PATRONES.find(({ clase, re }) => re.test(frase) && (clase !== 'vigencia' || VIGENCIA_ATA.test(frase)))
      if (!visto) continue
      const huella = normalizar(frase).slice(0, 90)
      if (vistas.has(huella)) continue
      vistas.add(huella)
      candidatas.push({ parte: parte.clave, parteTitulo: parte.titulo, texto: frase, clase: visto.clase })
    }
  }
  // Lo que nombra un órgano, una plaza, un reglamento o la carrera docente va arriba: es lo que hay que tener delante.
  const peso = (x: Restriccion) => (ATA_DE_VERDAD.test(x.texto) ? 0 : 1)
  const porClase: Record<string, number> = {}
  const salida: Restriccion[] = []
  for (const x of [...candidatas].sort((a, b) => peso(a) - peso(b))) {
    if (salida.length >= MAX_RESTRICCIONES) break
    if ((porClase[x.clase] ?? 0) >= MAX_POR_CLASE) continue
    porClase[x.clase] = (porClase[x.clase] ?? 0) + 1
    salida.push(x)
  }
  return salida
}

/**
 * Los plazos escritos en las partes del gasto: lo que las transitorias tienen que repetir con las mismas cifras. Manda
 * `necesidades`, que es la parte que los fija (§9.6); solo si no dice ninguno se mira `financiamiento`, porque ahí los
 * años suelen ser el horizonte del costo y no un plazo que cumplir.
 */
export function plazosDe(partes: ParteConTexto[]): Plazos[] {
  const salida: Plazos[] = []
  for (const clave of ['necesidades', 'financiamiento']) {
    if (salida.length) break
    const parte = partes.find((x) => x.clave === clave)
    if (!parte) continue
    const texto = lineasDeDoc(parte.borrador ?? parte.contenido).join(' ')
    const cifras: string[] = []
    for (const re of [CIFRAS, PLAZOS_EN_PALABRAS]) {
      for (const m of texto.matchAll(re)) {
        const c = m[0].replace(/\s+/g, ' ').trim()
        if (!cifras.some((x) => normalizar(x) === normalizar(c))) cifras.push(c)
      }
    }
    if (cifras.length) salida.push({ parte: parte.clave, parteTitulo: parte.titulo, cifras: cifras.slice(0, MAX_CIFRAS) })
  }
  return salida
}
