/**
 * LA REVISIÓN CON IA (2026-10-26, Edison: «antes de mandar a firmar, que pase una revisión con prompt de la redacción
 * y su estructura; fácil copiar la información del documento junto con el prompt, pegar en la IA de su preferencia,
 * pegar el resultado y que el sistema ya sepa dónde va cada uno, con sus observaciones»).
 *
 * Tres piezas puras y una de copiar:
 *  - `unidadesDeCuerpo`: el cuerpo del editor como párrafos de texto (lo que va a la IA) con dónde está cada uno.
 *  - `aplicarCuerpoPorParrafos`: lo que la IA devolvió, párrafo por párrafo, sobre el MISMO documento TipTap. Un
 *    párrafo llano se reemplaza; en uno con negrita, cursiva, nota al pie o referencia solo se cambia el tramo de texto
 *    donde cae la corrección (reemplazarlo entero perdía la nota del art. 159); si la corrección cruza tramos, no se
 *    toca y su propuesta vuelve como observación del cuerpo.
 *  - `observacionesPorCampo`: «asunto: …» → una observación anclada a ese campo (`seccion`).
 *  - `copiarPromptConDocumento`: el prompt del formato (o su variante) y, debajo, el documento (`POST …/contexto-ia`).
 */
import { api } from '@qillqa/tiqsi'
import { copiarTexto } from './componentes/qillqasqa/pegar'

interface Nodo {
  type: string
  text?: string
  marks?: unknown[]
  attrs?: Record<string, unknown>
  content?: Nodo[]
}

export interface Unidad {
  /** Índices desde la raíz hasta el nodo de bloque (párrafo o título). */
  ruta: number[]
  /** «- » o «3. » en una lista; '' en un párrafo. */
  prefijo: string
  texto: string
  /** Solo texto sin marcas (y saltos de línea): se puede reemplazar sin perder nada. */
  llano: boolean
}

const enLinea = (n: Nodo): string => {
  if (n.type === 'text') return n.text ?? ''
  if (n.type === 'footnote') return ` [nota al pie: ${String(n.attrs?.texto ?? '')}]`
  if (n.type === 'referencia') return String(n.attrs?.texto ?? '')
  if (n.type === 'hardBreak') return ' '
  return (n.content ?? []).map(enLinea).join('')
}

const esLlano = (n: Nodo): boolean =>
  (n.content ?? []).every((h) => h.type === 'hardBreak' || (h.type === 'text' && !(h.marks && h.marks.length)))

/** El cuerpo como unidades y como el texto que se manda a la IA: párrafos separados por una línea en blanco; los
 *  elementos de una lista, seguidos, con «- » o «1. ». Una tabla va como texto y nunca se reemplaza. Pura. */
export function unidadesDeCuerpo(doc: unknown): { unidades: Unidad[]; texto: string } {
  const unidades: Unidad[] = []
  const bloques: string[][] = []
  const raiz = (doc as Nodo | null)?.content ?? []
  raiz.forEach((n, i) => {
    if (n.type === 'bulletList' || n.type === 'orderedList') {
      const inicio = Number(n.attrs?.start ?? 1)
      const lineas: string[] = []
      ;(n.content ?? []).forEach((li, k) => {
        const p = li.content?.[0]
        if (!p) return
        const prefijo = n.type === 'bulletList' ? '- ' : `${inicio + k}. `
        const texto = enLinea(p).trim()
        unidades.push({ ruta: [i, k, 0], prefijo, texto, llano: esLlano(p) && (li.content?.length ?? 0) === 1 })
        lineas.push(prefijo + texto)
      })
      if (lineas.length) bloques.push(lineas)
    } else if (n.type === 'paragraph' || n.type === 'heading') {
      const texto = enLinea(n).trim()
      if (!texto) return
      unidades.push({ ruta: [i], prefijo: '', texto, llano: esLlano(n) })
      bloques.push([texto])
    } else if (n.type === 'table') {
      const filas = (n.content ?? []).map((f) => (f.content ?? []).map((c) => enLinea(c).trim()).join(' | '))
      unidades.push({ ruta: [i], prefijo: '', texto: `[tabla] ${filas.join(' / ')}`, llano: false })
      bloques.push([`[tabla] ${filas.join(' / ')}`])
    }
  })
  return { unidades, texto: bloques.map((b) => b.join('\n')).join('\n\n') }
}

/** Lo que devolvió la IA, partido igual: un párrafo por bloque; en un bloque de «- …» o «1. …», un elemento por
 *  línea. Pura. */
export function partirTexto(texto: string): string[] {
  const out: string[] = []
  for (const b of (texto ?? '').replace(/\r\n/g, '\n').split(/\n{2,}/).map((x) => x.trim()).filter(Boolean)) {
    const lineas = b.split('\n').map((l) => l.trim()).filter(Boolean)
    if (lineas.length > 1 && lineas.every((l) => /^([-•*]|\d+[.)])\s+/.test(l))) out.push(...lineas)
    else out.push(lineas.join(' '))
  }
  return out
}

const sinPrefijo = (t: string) => t.replace(/^([-•*]|\d+[.)])\s+/, '').trim()

/** Un párrafo con formato (negrita, nota al pie…): si todo lo que cambia cae dentro de UN tramo de texto, se cambia
 *  solo ese tramo y lo demás queda igual (la nota, la negrita). Devuelve false si el cambio cruza tramos. */
function cambiarDentroDeUnTramo(bloque: Nodo, antes: string, despues: string): boolean {
  const hijos = bloque.content ?? []
  const crudo = hijos.map(enLinea).join('')
  const lead = crudo.length - crudo.trimStart().length
  let p = 0
  while (p < antes.length && p < despues.length && antes[p] === despues[p]) p++
  let q = 0
  while (q < antes.length - p && q < despues.length - p && antes[antes.length - 1 - q] === despues[despues.length - 1 - q]) q++
  const ini = lead + p
  const fin = lead + antes.length - q
  const medio = despues.slice(p, despues.length - q)
  let pos = 0
  for (const h of hijos) {
    const largo = enLinea(h).length
    if (h.type === 'text' && ini >= pos && fin <= pos + largo) {
      const t = h.text ?? ''
      h.text = t.slice(0, ini - pos) + medio + t.slice(fin - pos)
      return true
    }
    pos += largo
  }
  return false
}

export interface ResultadoCuerpo {
  /** El documento con los párrafos llanos corregidos (null: no se pudo alinear y no se tocó). */
  doc: unknown | null
  aplicados: number
  /** Párrafos con formato que la IA propuso cambiar: quedan como observación para hacerlos a mano. */
  pendientes: { antes: string; despues: string }[]
}

/** Aplica el cuerpo corregido sobre el documento, párrafo por párrafo, sin perder el formato. Si la IA unió, partió o
 *  reordenó párrafos (el número no coincide), no se toca nada. Pura. */
export function aplicarCuerpoPorParrafos(doc: unknown, nuevoTexto: string): ResultadoCuerpo {
  const { unidades } = unidadesDeCuerpo(doc)
  const nuevos = partirTexto(nuevoTexto)
  if (nuevos.length !== unidades.length) return { doc: null, aplicados: 0, pendientes: [] }
  const copia = JSON.parse(JSON.stringify(doc)) as Nodo
  let aplicados = 0
  const pendientes: ResultadoCuerpo['pendientes'] = []
  unidades.forEach((u, i) => {
    const despues = sinPrefijo(nuevos[i])
    if (despues === u.texto) return
    let nodo: Nodo | undefined = copia
    for (const k of u.ruta) nodo = nodo?.content?.[k]
    if (!nodo) return
    if (u.llano) nodo.content = despues ? [{ type: 'text', text: despues }] : []
    else if (u.texto.startsWith('[tabla]') || !cambiarDentroDeUnTramo(nodo, u.texto, despues)) {
      pendientes.push({ antes: u.texto, despues })
      return
    }
    aplicados += 1
  })
  return { doc: copia, aplicados, pendientes }
}

export { observacionesPorCampo, parteQueMenciona, type ObservacionLote } from './parteObservacion.ts'

interface PromptDeFormato {
  texto: string
  disponible: boolean
  ruta: string
}

/** Copia el prompt del formato `tipo` (o su `variante`) y, debajo, el documento. Devuelve el aviso para la persona. */
export async function copiarPromptConDocumento(opciones: {
  tipo: string
  variante?: string
  documentoId: string | number
  para: 'revision' | 'seguimiento'
  campos?: Record<string, string>
  cuerpoTexto?: string
}): Promise<string> {
  const q = opciones.variante ? `?variante=${encodeURIComponent(opciones.variante)}` : ''
  const [prompt, contexto] = await Promise.all([
    api<PromptDeFormato>(`/api/pegar/prompt/${encodeURIComponent(opciones.tipo)}${q}`),
    api<{ texto: string }>(`/api/documentos/${opciones.documentoId}/contexto-ia`, {
      method: 'POST',
      body: JSON.stringify({ para: opciones.para, campos: opciones.campos ?? null, cuerpo_texto: opciones.cuerpoTexto ?? null }),
    }),
  ])
  if (!prompt.disponible) throw new Error(`El prompt no está en este equipo. En el vault: ${prompt.ruta}`)
  await copiarTexto(`${prompt.texto.trimEnd()}\n\n${contexto.texto}`)
  return 'Copiado el prompt con el documento. Péguelo en la IA que prefiera y traiga su respuesta.'
}
