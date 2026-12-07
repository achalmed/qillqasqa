/**
 * EL SUSTENTO DE CADA COMPONENTE DEL PROYECTO DE LEY (2026-12-02; encargo de Edison para revisar el PL-2026-010 con
 * el diputado: «mostrar el sustento de cada cosa, del título, de un artículo, de un párrafo», uno por uno).
 *
 * No hay almacén nuevo: el porqué ya está escrito en cuatro sitios y lo que faltaba era la puerta.
 *
 *   · la MATRIZ DE TRAZABILIDAD (pieza `matriz` del Taller): problema → causa → objetivo → artículo → indicador;
 *     el cotejo artículo ⇄ fila lo hace el backend (`GET /api/inteligencia/taller/ley/articulado`, que devuelve cada
 *     unidad del articulado con los números de las filas que la sustentan);
 *   · las FUENTES DEL EXPEDIENTE (`proyecto_fuentes`), que traen su `seccion` y, en la `nota`, el artículo o el
 *     literal al que corresponden (lo llenó el paso 6 y ninguna pantalla lo mostraba);
 *   · las CITAS DEL PROPIO TEXTO (nodos `referencia` del editor), que se leen del documento, no de la base: así se
 *     sabe qué cita ESTE artículo y no la parte entera;
 *   · el DISEÑO Y EL GASTO (piezas `alternativas` y el escenario de costo), que explican el porqué de la forma.
 *
 * Aquí está la lógica pura: partir el texto en sus unidades, saber en cuál está el cursor, leer sus citas y juntar
 * las cuatro cosas, diciendo con claridad lo que NO tiene sustento registrado, que es información y no una celda
 * vacía. Pruebas: `pruebas/sustento.test.ts`.
 */

import type { Editor } from '@tiptap/core'
import type { FuenteDeNota } from '@qillqa/tiqsi/editor/fuenteDeNota.ts'
import { referenciaDeFuente } from './fuentesApa.ts'

/** En qué bloque de primer nivel del texto está el cursor del editor; -1 cuando no se sabe. */
export function bloqueDelCursor(editor: Editor): number {
  const { $to } = editor.state.selection
  return $to.depth > 0 ? $to.index(0) : -1
}

/** Una unidad del texto de una parte: un artículo (o el romano del preliminar) o una disposición. */
export interface Unidad {
  clase: 'articulo' | 'disposicion'
  /** Como está escrito: «3», «15-A», «II», «PRIMERA». */
  numero: string
  epigrafe: string
  /** Índices de los bloques de primer nivel que la componen: su cabecera y lo que sigue hasta la próxima. */
  desde: number
  hasta: number
}

/** Una fila de la pieza `matriz` del Taller. */
export interface FilaMatriz {
  problema?: string
  causa?: string
  objetivo?: string
  articulo?: string
  indicador?: string
}

/** Una unidad tal como la devuelve `GET /taller/ley/articulado`, con las filas de la matriz que la sustentan. */
export interface UnidadCotejada {
  clave: string
  numero: string
  clase: string
  epigrafe: string
  parte: string
  linea: number
  filas: number[]
}

/** Un nodo `referencia` del editor. */
export interface Cita {
  tipo: string
  id: string
  texto: string
  nota: string
}

/** Lo que hace falta de una fuente del expediente para nombrarla. */
export interface FuenteBasica {
  id: number
  tipo: string
  referencia: string
  url?: string
  clave_externa?: string
  seccion?: string
  nota?: string
  resuelta?: { origen: string; titulo: string; detalle: string; ruta?: string; cita?: string } | null
  /** Los artículos y las disposiciones que sustenta, por su clave («7», «II», «dcf:PRIMERA»); se engancha a mano en
   *  el Taller y viaja en `GET /api/proyectos/{pid}` (2026-12-02, §9.7.C). */
  sustenta?: string[]
}

// Las mismas formas que `estructuraLey.ts` usa para numerar, que son las del Manual de Técnica Legislativa.
const ORDINALES = ['PRIMERA', 'SEGUNDA', 'TERCERA', 'CUARTA', 'QUINTA', 'SEXTA', 'SÉPTIMA', 'OCTAVA', 'NOVENA', 'DÉCIMA',
  'UNDÉCIMA', 'DUODÉCIMA', 'DECIMOTERCERA', 'DECIMOCUARTA', 'DECIMOQUINTA', 'DECIMOSEXTA', 'DECIMOSÉPTIMA',
  'DECIMOCTAVA', 'DECIMONOVENA', 'VIGÉSIMA', 'SEPTIMA', 'DECIMA', 'ÚNICA', 'UNICA']
const RE_ARTICULO = /^Art[íi]culo\s+([0-9]+[A-Za-z-]*|[IVXLC]+|[ÚU]nico)\s*[.\-–—:)]*\s*(.*)$/i
const RE_DISPOSICION = new RegExp(`^(${ORDINALES.join('|')})\\s*[.\\-–—:)]*\\s*(.*)$`, 'i')

/** El texto de un nodo del editor, en una línea. */
export function textoDe(nodo: unknown): string {
  const n = nodo as { text?: string; content?: unknown[] } | null
  if (!n) return ''
  if (typeof n.text === 'string') return n.text
  return (n.content ?? []).map(textoDe).join('')
}

const limpio = (t: string) => t.replace(/\s+/g, ' ').trim()

/**
 * Las unidades del texto de una parte, en orden, con los bloques que ocupan. Se reconocen por su cabecera, como la
 * reconoce el resto del sistema (`estructuraLey.ts` al numerar y `yachay/tecnica.py` al verificar).
 */
export function unidadesDeDoc(doc: unknown): Unidad[] {
  const bloques = ((doc as { content?: unknown[] } | null)?.content ?? [])
  const salida: Unidad[] = []
  bloques.forEach((b, i) => {
    const t = limpio(textoDe(b))
    if (!t) return
    const art = RE_ARTICULO.exec(t)
    const disp = art ? null : RE_DISPOSICION.exec(t)
    const m = art ?? disp
    if (!m) return
    // Una cabecera de más de doce palabras es prosa que empieza como un artículo, no una cabecera.
    if (t.split(' ').length > 12 && !((b as { type?: string }).type === 'heading')) return
    if (salida.length) salida[salida.length - 1].hasta = i - 1
    const numero = limpio(m[1])
    salida.push({
      clase: art ? 'articulo' : 'disposicion',
      // El ordinal de una disposición se guarda en mayúsculas, que es como la nombra la técnica legislativa y como
      // viene la clave del backend («dcf:PRIMERA»); el número de un artículo, tal como está escrito («15-A», «II»).
      numero: art ? numero : numero.toUpperCase(),
      epigrafe: limpio(m[2] ?? '').replace(/[.;:]$/, ''),
      desde: i,
      hasta: bloques.length - 1,
    })
  })
  return salida
}

/** La clave con que el backend nombra esta unidad del articulado: el número o el romano de un artículo («7», «II»)
 *  y «<parte>:<ORDINAL>» para una disposición complementaria («dcf:PRIMERA»). La calcula `ley_taller.articulos` de
 *  Yachay y es la que guarda `relaciones` al enganchar un sustento. Pura. */
export function claveDeUnidad(unidad: Unidad, parte: string): string {
  return unidad.clase === 'disposicion' ? `${parte}:${unidad.numero.toUpperCase()}` : unidad.numero
}

/** Cómo se lee una unidad en una frase corta: «el artículo 7», «la PRIMERA disposición complementaria». Pura. */
export function nombreCortoDeUnidad(unidad: Unidad): string {
  return unidad.clase === 'disposicion'
    ? `la ${unidad.numero} disposición complementaria`
    : `el artículo ${unidad.numero}`
}

/** La unidad en la que cae un bloque del texto (el del cursor), o `null` si está antes de la primera. */
export function unidadEnBloque(unidades: Unidad[], bloque: number): Unidad | null {
  if (bloque < 0) return null
  return unidades.find((u) => bloque >= u.desde && bloque <= u.hasta) ?? null
}

/** Las citas (nodos `referencia`) de unos bloques del texto, sin repetir. */
export function citasDeDoc(doc: unknown, desde = 0, hasta = Number.MAX_SAFE_INTEGER): Cita[] {
  const bloques = ((doc as { content?: unknown[] } | null)?.content ?? []).slice(desde, hasta + 1)
  const salida: Cita[] = []
  const vistas = new Set<string>()
  const recorrer = (n: unknown): void => {
    const nodo = n as { type?: string; attrs?: Record<string, unknown>; content?: unknown[] } | null
    if (!nodo) return
    if (nodo.type === 'referencia') {
      const c: Cita = {
        tipo: String(nodo.attrs?.tipo ?? ''),
        id: String(nodo.attrs?.id ?? ''),
        texto: limpio(String(nodo.attrs?.texto ?? '')),
        nota: limpio(String(nodo.attrs?.nota ?? '')),
      }
      const clave = `${c.tipo}:${c.id}`
      if (c.tipo && c.id && !vistas.has(clave)) { vistas.add(clave); salida.push(c) }
      return
    }
    for (const h of nodo.content ?? []) recorrer(h)
  }
  for (const b of bloques) recorrer(b)
  return salida
}

/** Prefijos de `clave_externa` por tipo de cita (espejo de `servicios/referencias.py::PREFIJO`). */
const PREFIJO: Record<string, string> = {
  documento: 'doc', proyecto: 'pl', semana: 'sr', pedido: 'pedido', persona: 'persona', institucion: 'inst',
  norma: 'norma', libro: 'calibre', zotero: 'zotero', entrada: 'entrada',
}

/** La clave con que una cita se busca entre las fuentes del expediente; '' si esa cita no se guarda como fuente. */
export function claveDeCita(c: Cita): string {
  const p = PREFIJO[c.tipo]
  return p ? `${p}:${c.id}` : ''
}

/** ¿La `nota` o la referencia de una fuente nombra esta unidad? («art. 3», «Artículo 3 b)», «PRIMERA»). */
export function nombraUnidad(texto: string, u: Unidad): boolean {
  const t = ` ${limpio(texto).toLowerCase()} `
  if (!t.trim()) return false
  if (u.clase === 'disposicion') return t.includes(u.numero.toLowerCase())
  const n = u.numero.toLowerCase()
  // «art. 3», «artículo 3», «arts. 3 y 4», «3.1», pero no «30512» ni «13» cuando se busca «3».
  return new RegExp(`(art[íi]culos?|arts?\\.?|numerales?)[^.;]{0,40}?\\b${n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(t)
}

export interface SustentoDeUnidad {
  unidad: Unidad
  /** La unidad tal como el backend la coteja, si la matriz la cubre. */
  cotejada: UnidadCotejada | null
  /** Las filas de la matriz que la sustentan, con su número de fila como se ve. */
  filas: { n: number; fila: FilaMatriz }[]
  /** Fuentes del expediente que la nombran en su nota, las de su parte y las de todo el proyecto. */
  fuentesPropias: FuenteBasica[]
  fuentesDeLaParte: FuenteBasica[]
  fuentesDelProyecto: FuenteBasica[]
  /** Las citas de su texto, cada una con la fuente del expediente que la respalda (o ninguna). */
  citas: { cita: Cita; fuente: FuenteBasica | null }[]
  /** Lo que NO tiene sustento registrado, dicho en frases. */
  falta: string[]
}

/** El sustento de una unidad: las cuatro cosas juntas y lo que falta. */
export function sustentoDeUnidad({ unidad, parte, doc, cotejadas, matriz, fuentes }: {
  unidad: Unidad
  /** Clave de la parte donde vive («sustantiva», «dcf»…). */
  parte: string
  doc: unknown
  cotejadas: UnidadCotejada[]
  matriz: FilaMatriz[]
  fuentes: FuenteBasica[]
}): SustentoDeUnidad {
  const clave = claveDeUnidad(unidad, parte)
  const cotejada = cotejadas.find((c) => c.clave === clave || (c.parte === parte && c.numero === unidad.numero)) ?? null
  const filas = (cotejada?.filas ?? []).map((n) => ({ n, fila: matriz[n - 1] })).filter((x) => Boolean(x.fila))
  const deLaParte = fuentes.filter((f) => (f.seccion ?? '') === parte)
  // Las que no se pegan a ninguna parte sustentan todo el proyecto (el Reglamento, los manuales): valen cuando la
  // parte no tiene ninguna suya, que es lo que pasa con las disposiciones complementarias.
  const delProyecto = fuentes.filter((f) => !(f.seccion ?? ''))
  const fuentesPropias = deLaParte.filter((f) => nombraUnidad(`${f.nota ?? ''} ${f.referencia ?? ''}`, unidad))
  const citas = citasDeDoc(doc, unidad.desde, unidad.hasta).map((cita) => {
    const k = claveDeCita(cita)
    return { cita, fuente: (k ? fuentes.find((f) => f.clave_externa === k) : undefined) ?? null }
  })
  const falta: string[] = []
  if (!cotejadas.length) {
    falta.push('La matriz de trazabilidad todavía no tiene con qué cotejar el articulado.')
  } else if (!cotejada && !cotejadas.some((c) => c.parte === parte)) {
    // Hoy la matriz solo lee la parte sustantiva: ninguna fila puede sustentar una disposición complementaria ni un
    // artículo del título preliminar, y eso no es un descuido de quien escribió (comprobado contra producción).
    falta.push('La matriz no llega a esta parte: ninguna fila puede sustentar este componente, ni aunque se escriba.')
  } else if (!cotejada) {
    falta.push('Este componente no está en el articulado que la matriz leyó: su cabecera puede no estar reconocida.')
  } else if (!filas.length) {
    falta.push('Ninguna fila de la matriz lo sustenta: nada registra a qué problema responde ni qué objetivo persigue.')
  }
  if (!fuentesPropias.length && !deLaParte.length) {
    falta.push(delProyecto.length
      ? `No hay fuentes anotadas a su parte; solo las ${delProyecto.length} que sustentan todo el proyecto.`
      : 'No hay fuentes del expediente anotadas para su parte.')
  }
  const sinRespaldo = citas.filter((c) => !c.fuente && claveDeCita(c.cita))
  if (sinRespaldo.length) {
    falta.push(`Cita ${sinRespaldo.length === 1 ? 'una norma u obra que no está' : `${sinRespaldo.length} normas u obras que no están`} en el expediente: ${sinRespaldo.map((c) => c.cita.texto || c.cita.id).join(' · ')}.`)
  }
  return { unidad, cotejada, filas, fuentesPropias, fuentesDeLaParte: deLaParte, fuentesDelProyecto: delProyecto, citas, falta }
}

/**
 * Cómo se lee una fila de la matriz: cada cosa con su entrada y su texto, para leerse de corrido y no como una tabla.
 * Cada campo va aparte porque en un proyecto real traen un párrafo entero (el PL-2026-010 tiene problemas de cuarenta
 * palabras): metidos entre comillas dentro de una frase se vuelven ilegibles (visto en pantalla, 2026-12-02).
 */
export function explicacionDeFila(f: FilaMatriz): { rotulo: string; texto: string }[] {
  const problema = limpio(f.problema ?? '')
  const causa = limpio(f.causa ?? '')
  const objetivo = limpio(f.objetivo ?? '')
  const indicador = limpio(f.indicador ?? '')
  const salida: { rotulo: string; texto: string }[] = []
  if (problema) salida.push({ rotulo: 'Responde al problema', texto: problema })
  if (causa) salida.push({ rotulo: problema ? 'Cuya causa es' : 'Atiende la causa', texto: causa })
  if (objetivo) salida.push({ rotulo: 'Persigue', texto: objetivo })
  if (indicador) salida.push({ rotulo: 'Se medirá con', texto: indicador })
  return salida
}

/**
 * La entrada de una fila de la matriz, en dos o tres palabras, para leerla como etiqueta al costado del texto y no
 * como el comienzo de una frase (2026-12-03, Edison: el panel «está muy abrumador y no da ganas de leer»; con la
 * entrada corta a la izquierda, el ojo salta de una a otra sin leerlo todo). Lo que no reconoce se queda como está.
 * Pura.
 */
export function entradaBreve(rotulo: string): string {
  const breves: Record<string, string> = {
    'Responde al problema': 'El problema',
    'Cuya causa es': 'Su causa',
    'Atiende la causa': 'La causa',
    Persigue: 'Qué busca',
    'Se medirá con': 'Cómo se mide',
  }
  return breves[rotulo] ?? rotulo
}

/** El texto entre comillas de la casa, sin repetirlas si ya las trae y sin el punto final. */
export function comillas(t: string): string {
  const limpio_ = t.replace(/^[«"“']+|[»"”']+$/g, '').replace(/\.$/, '').trim()
  return `«${limpio_}»`
}

/** El resumen de una parte entera: cuántas unidades tiene y cuántas están sustentadas. */
export function resumenDeParte(unidades: Unidad[], parte: string, cotejadas: UnidadCotejada[]): {
  total: number
  conFila: number
  sinFila: Unidad[]
} {
  const sinFila = unidades.filter((u) => {
    const clave = claveDeUnidad(u, parte)
    const c = cotejadas.find((x) => x.clave === clave || (x.parte === parte && x.numero === u.numero))
    return !c || !c.filas.length
  })
  return { total: unidades.length, conFila: unidades.length - sinFila.length, sinFila }
}

/**
 * LAS FUENTES QUE SE LE OFRECEN A UNA NOTA AL PIE (2026-12-03).
 *
 * La referencia ya está escrita en el expediente, en APA 7: no hay que teclearla otra vez en la nota. Lo que decide
 * esta función es el ORDEN, que es lo único que el diálogo de la nota no puede saber: primero la que ya está
 * enganchada al artículo donde está el cursor, después la que su `nota` nombra, después las de su parte y, al final,
 * las del proyecto entero. Dos filas con la misma clave externa son la misma obra: se ofrece una sola.
 *
 * `referenciaDeFuente` es la misma que pinta «Fuentes y archivos», así que la nota dice exactamente lo que el
 * expediente dice. Una fuente sin referencia no se ofrece: no hay nada que poner. Pura.
 */
export function fuentesParaNota({ fuentes, parte, unidad }: {
  fuentes: FuenteBasica[]
  /** Clave de la parte que se está escribiendo («sustantiva», «dcf»…). */
  parte: string
  /** La unidad donde está el cursor, si se sabe (`unidadEnBloque` con `bloqueDelCursor`). */
  unidad: Unidad | null
}): FuenteDeNota[] {
  const clave = unidad ? claveDeUnidad(unidad, parte) : ''
  const nombre = unidad ? nombreCortoDeUnidad(unidad) : ''
  const rango = (f: FuenteBasica): { orden: number; porque: string } => {
    if (clave && (f.sustenta ?? []).includes(clave)) return { orden: 0, porque: `Sustenta ${nombre}` }
    if (unidad && nombraUnidad(`${f.nota ?? ''} ${f.referencia ?? ''}`, unidad)) return { orden: 1, porque: `Anotada para ${nombre}` }
    if ((f.seccion ?? '') === parte) return { orden: 2, porque: 'Fuente de esta parte' }
    if (!(f.seccion ?? '')) return { orden: 3, porque: 'Fuente del proyecto' }
    return { orden: 4, porque: 'Fuente del expediente' }
  }
  const vistas = new Set<string>()
  const apa = (f: FuenteBasica) => referenciaDeFuente({
    tipo: f.tipo, referencia: f.referencia, url: f.url ?? '', clave_externa: f.clave_externa ?? '', resuelta: f.resuelta,
  }).texto
  return fuentes
    .map((f) => ({ id: f.id, referencia: apa(f), ...rango(f) }))
    .filter((x) => {
      if (!x.referencia) return false      // sin referencia no hay nada que poner en la nota
      const k = String(x.referencia)
      if (vistas.has(k)) return false      // la misma obra en dos filas se ofrece una vez
      vistas.add(k)
      return true
    })
    // `sort` es estable: dentro del mismo rango queda el orden en que están en el expediente.
    .sort((a, b) => a.orden - b.orden)
    .map(({ id, referencia, porque }) => ({ id, referencia, porque }))
}

/**
 * Las fuentes que se le ofrecen a la nota al pie que se va a escribir en ESTE editor: las del expediente, en el orden
 * que manda la unidad donde está el cursor. Es el atajo que usa quien monta la barra (`BarraFormato fuentesDeNota`),
 * para que las dos pantallas del editor de partes digan lo mismo. Se llama al ABRIR el diálogo, no al pintar.
 */
export function fuentesDeLaNota(editor: Editor | null, fuentes: FuenteBasica[], parte: string): FuenteDeNota[] {
  if (!editor) return []
  return fuentesParaNota({ fuentes, parte, unidad: unidadEnBloque(unidadesDeDoc(editor.getJSON()), bloqueDelCursor(editor)) })
}
