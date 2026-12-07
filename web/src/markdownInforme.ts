/**
 * El MARKDOWN MÍNIMO de los textos del informe de la Semana, de ida y vuelta al editor rico (2026-11-11; Edison: «el
 * editor del informe debe llegar al nivel del editor de gestión documental»).
 *
 * El generador (marco_documental/generadores/informe-sr, lib/latex.py::md_a_tex) imprime solo esto: párrafos separados
 * por una línea en blanco (las líneas seguidas se juntan con un espacio), listas con «- », **negrita**, *cursiva*,
 * ~~tachado~~ y, desde el 2026-11-12, tablas «| a | b |» (con «|---|» bajo el encabezado; las arma la misma barra de
 * tablas de Gestión documental, y se guardan sus valores: una fórmula queda como su resultado). El editor muestra el texto como saldrá en el PDF y guarda exactamente ese Markdown, ni más ni menos.
 *
 *   - `mdAHtml`: Markdown → HTML que TipTap lee. Aplica las marcas con las MISMAS expresiones y en el mismo orden que
 *     `_inline` del generador, así lo que se ve en el editor es lo que imprimirá.
 *   - `docAMd`: el documento del editor (JSON de ProseMirror) → Markdown. Una cita elegida (nodo `referencia`) se
 *     guarda como su texto: la relación con la semana ya quedó registrada al elegirla.
 *
 * Puro (sin DOM ni TipTap): lo prueban web/pruebas/markdownInforme.test.ts.
 */

interface Marca {
  type: string
}
export interface NodoJson {
  type?: string
  text?: string
  marks?: Marca[]
  attrs?: Record<string, unknown>
  content?: NodoJson[]
}

const escaparHtml = (t: string) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Las marcas en línea, como `_inline` de lib/latex.py (tachado, negrita y cursiva, en ese orden). */
export function enLinea(t: string): string {
  let s = escaparHtml(t)
  s = s.replace(/~~(.+?)~~/g, '<s>$1</s>')
  s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
  s = s.replace(/(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)/g, '<em>$1</em>')
  return s
}

const FILA_TABLA = /^\s*\|.*\|\s*$/
const SEPARADOR_TABLA = /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$/

/** Las celdas de una fila «| a | b |» (un «\|» es una barra dentro de la celda). */
export function celdasMd(linea: string): string[] {
  const cuerpo = linea.trim().slice(1, -1)
  return cuerpo.split(/(?<!\\)\|/).map((c) => c.replace(/\\\|/g, '|').trim())
}

function tablaHtml(lineas: string[]): string {
  const conEncabezado = lineas.length > 1 && SEPARADOR_TABLA.test(lineas[1])
  const filas = lineas.filter((l) => !SEPARADOR_TABLA.test(l)).map(celdasMd)
  const ancho = Math.max(1, ...filas.map((f) => f.length))
  return `<table><tbody>${filas.map((f, i) => `<tr>${Array.from({ length: ancho }, (_, j) => {
    const etiqueta = i === 0 && conEncabezado ? 'th' : 'td'
    return `<${etiqueta}><p>${enLinea(f[j] ?? '')}</p></${etiqueta}>`
  }).join('')}</tr>`).join('')}</tbody></table>`
}

/** Markdown del informe → HTML de párrafos, listas y tablas, con el mismo corte de bloques que `md_a_tex`. */
export function mdAHtml(texto: string | null | undefined): string {
  if (!texto) return ''
  const salida: string[] = []
  let parrafo: string[] = []
  let lista: string[] = []
  let tabla: string[] = []
  const cerrarTabla = () => {
    if (tabla.length) salida.push(tablaHtml(tabla))
    tabla = []
  }
  const cerrarLista = () => {
    if (lista.length) salida.push(`<ul>${lista.map((i) => `<li><p>${enLinea(i)}</p></li>`).join('')}</ul>`)
    lista = []
  }
  const cerrarParrafo = () => {
    if (parrafo.length) salida.push(`<p>${enLinea(parrafo.join(' '))}</p>`)
    parrafo = []
  }
  for (const cruda of texto.replace(/\r\n?/g, '\n').split('\n')) {
    const linea = cruda.trim()
    if (FILA_TABLA.test(cruda) || (tabla.length && SEPARADOR_TABLA.test(cruda))) {
      cerrarParrafo()
      cerrarLista()
      tabla.push(cruda)
      continue
    }
    cerrarTabla()
    if (linea.startsWith('- ')) {
      cerrarParrafo() // el párrafo que la precede va antes (md_a_tex lo hace igual desde el 2026-11-11)
      lista.push(linea.slice(2).trim())
      continue
    }
    cerrarLista()
    if (!linea) cerrarParrafo()
    else parrafo.push(linea)
  }
  cerrarTabla()
  cerrarLista()
  cerrarParrafo()
  return salida.join('')
}

// Orden de apertura: la de fuera primero. Cursiva dentro de negrita y ambas dentro del tachado, como las anida el generador.
const ORDEN = ['strike', 'bold', 'italic'] as const
const DELIM: Record<string, string> = { strike: '~~', bold: '**', italic: '*' }

/** El texto en línea de un párrafo, con sus marcas como Markdown. */
function lineaDe(nodos: NodoJson[] = []): string {
  let salida = ''
  let abiertas: string[] = []
  const cerrarHasta = (n: number) => {
    while (abiertas.length > n) salida += DELIM[abiertas.pop()!]
  }
  for (const n of nodos) {
    let texto = ''
    let marcas: string[] = []
    if (n.type === 'text') {
      texto = n.text ?? ''
      const tipos = new Set((n.marks ?? []).map((m) => m.type))
      marcas = ORDEN.filter((m) => tipos.has(m))
    } else if (n.type === 'referencia') {
      texto = String(n.attrs?.texto ?? '')
    } else if (n.type === 'hardBreak') {
      texto = ' '
    } else continue
    // Se cierra desde la primera marca abierta que ya no sigue (o que cambió de lugar en el orden).
    let comunes = 0
    while (comunes < abiertas.length && comunes < marcas.length && abiertas[comunes] === marcas[comunes]) comunes++
    cerrarHasta(comunes)
    for (const m of marcas.slice(comunes)) {
      salida += DELIM[m]
      abiertas.push(m)
    }
    salida += texto
  }
  cerrarHasta(0)
  abiertas = []
  return salida.replace(/\s+/g, ' ').trim()
}

/** Los puntos de una lista, aplanados (el informe no imprime listas anidadas). */
function puntosDe(lista: NodoJson): string[] {
  const puntos: string[] = []
  for (const item of lista.content ?? []) {
    const propios = (item.content ?? []).filter((c) => c.type === 'paragraph').map((p) => lineaDe(p.content)).filter(Boolean)
    if (propios.length) puntos.push(propios.join(' '))
    for (const sub of (item.content ?? []).filter((c) => c.type === 'bulletList' || c.type === 'orderedList')) puntos.push(...puntosDe(sub))
  }
  return puntos
}

/** El documento del editor → el Markdown que guarda la semana. */
export function docAMd(doc: NodoJson | null | undefined): string {
  const bloques: string[] = []
  for (const b of doc?.content ?? []) {
    if (b.type === 'table') {
      const filas = (b.content ?? []).filter((f) => f.type === 'tableRow')
      const celda = (c: NodoJson) => (c.content ?? []).map((p) => lineaDe(p.content)).filter(Boolean).join(' ').replace(/\|/g, '\\|')
      const lineas = filas.map((f) => `| ${(f.content ?? []).map(celda).join(' | ')} |`)
      const conEncabezado = Boolean(filas[0]?.content?.length) && (filas[0].content ?? []).every((c) => c.type === 'tableHeader')
      if (conEncabezado && lineas.length) lineas.splice(1, 0, `|${(filas[0].content ?? []).map(() => '---').join('|')}|`)
      if (lineas.length) bloques.push(lineas.join('\n'))
    } else if (b.type === 'bulletList' || b.type === 'orderedList') {
      const puntos = puntosDe(b)
      if (puntos.length) bloques.push(puntos.map((p) => `- ${p}`).join('\n'))
    } else {
      const t = lineaDe(b.content)
      if (t) bloques.push(t)
    }
  }
  return bloques.join('\n\n')
}

/** Palabras de un texto del informe (sin contar las marcas). */
export const palabrasMd = (t: unknown): number =>
  String(t ?? '').replace(/^\s*\|?\s*:?-{3,}.*$/gm, '').replace(/~~|\*\*|\*|\|/g, ' ').replace(/^\s*- /gm, '').split(/\s+/).filter(Boolean).length
