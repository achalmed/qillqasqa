/**
 * ANÁLISIS DEL TEXTO de una parte de un proyecto de ley (2026-12-01, pedido de Edison: «una nube de palabras
 * y otras herramientas similares» en el editor). Lógica pura, sin React, para `componentes/AnalisisTexto.tsx`
 * y sus pruebas (`pruebas/analisisTexto.test.ts`).
 *
 * Cada herramienta responde UNA pregunta de quien redacta, no una métrica por tenerla:
 *
 *   nube          ¿de qué habla lo que acabo de escribir?
 *   expresiones   ¿llamo siempre igual a lo mismo? (técnica legislativa: «el lenguaje de la ley prescinde
 *                 de sinónimos», un concepto un término)
 *   legibilidad   ¿esto se entiende de una lectura? ¿qué frase hay que partir?
 *   unidades      ¿algún artículo quedó recargado y se debe partir en dos?
 *   soloEnUna     ¿la exposición de motivos justifica lo que el articulado manda?
 *
 * Tildes y mayúsculas NO parten una palabra: se agrupa por su forma llana (sin tildes, en minúsculas) y se
 * muestra la forma escrita más frecuente. Medir cuesta: `analizar` memoriza por contenido (ver CACHE abajo).
 */

/** La forma con que se comparan dos palabras: sin tildes y en minúsculas. «Educación» y «EDUCACION» son una. */
export const llano = (t: string): string => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

/**
 * Las palabras vacías del español: no dicen de qué habla un texto. En forma llana, que es como se consultan.
 * Artículos, preposiciones, pronombres, conjunciones, los verbos de todo uso (ser, estar, haber, tener, hacer,
 * poder, deber) y los cuantificadores.
 */
export const VACIAS: ReadonlySet<string> = new Set([
  'el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas', 'lo', 'al', 'del', 'de', 'a', 'ante', 'bajo', 'con',
  'contra', 'desde', 'durante', 'en', 'entre', 'hacia', 'hasta', 'mediante', 'para', 'por', 'segun', 'sin',
  'so', 'sobre', 'tras', 'y', 'e', 'ni', 'o', 'u', 'pero', 'sino', 'mas', 'aunque', 'porque', 'pues', 'que',
  'como', 'cuando', 'donde', 'cuanto', 'cual', 'cuales', 'quien', 'quienes', 'cuyo', 'cuya', 'cuyos', 'cuyas',
  'si', 'no', 'se', 'su', 'sus', 'mi', 'mis', 'tu', 'tus', 'nuestro', 'nuestra', 'nuestros', 'nuestras',
  'me', 'te', 'le', 'les', 'nos', 'os', 'yo', 'ella', 'ellos', 'ellas', 'usted', 'ustedes',
  'este', 'esta', 'estos', 'estas', 'ese', 'esa', 'esos', 'esas', 'aquel', 'aquella', 'aquellos', 'aquellas',
  'esto', 'eso', 'aquello', 'ello', 'mismo', 'misma', 'mismos', 'mismas',
  'ser', 'es', 'son', 'sea', 'sean', 'era', 'eran', 'fue', 'fueron', 'fuera', 'fueren', 'siendo', 'sido',
  'estar', 'estan', 'esten', 'estaba', 'estuvo', 'estado',
  'haber', 'ha', 'han', 'hay', 'haya', 'hayan', 'habia', 'habra', 'hubiere', 'hubiera', 'habiendo',
  'tener', 'tiene', 'tienen', 'tenga', 'tengan', 'tenia', 'tendra', 'tuviere',
  'hacer', 'hace', 'hacen', 'haga', 'hagan', 'hizo', 'hecho',
  'poder', 'puede', 'pueden', 'pueda', 'puedan', 'podra', 'podran', 'pudiere',
  'deber', 'debe', 'deben', 'debera', 'deberan', 'debido',
  'mucho', 'mucha', 'muchos', 'muchas', 'poco', 'poca', 'pocos', 'pocas', 'todo', 'toda', 'todos', 'todas',
  'otro', 'otra', 'otros', 'otras', 'cada', 'alguno', 'alguna', 'algunos', 'algunas', 'algun', 'algo',
  'ningun', 'ninguno', 'ninguna', 'nada', 'ambos', 'ambas', 'demas', 'tal', 'tales', 'tanto', 'tanta',
  'muy', 'ya', 'aun', 'tambien', 'tampoco', 'solo', 'solamente', 'asi', 'ademas', 'entonces', 'luego',
  'antes', 'despues', 'siempre', 'nunca', 'mientras', 'etc',
])

/**
 * Las palabras con que la ley se nombra a sí misma: son su FORMA, no su tema. Sin quitarlas, la nube de la
 * parte sustantiva dice «artículo, ley, inciso» y la de las disposiciones, «complementaria, transitoria».
 * Aparte de VACIAS para que se vea y se discuta cuál es cuál.
 */
export const DE_FORMA: ReadonlySet<string> = new Set([
  'ley', 'leyes', 'articulo', 'articulos', 'art', 'inciso', 'incisos', 'literal', 'literales', 'numeral',
  'numerales', 'parrafo', 'parrafos', 'capitulo', 'capitulos', 'titulo', 'titulos', 'seccion', 'secciones',
  'disposicion', 'disposiciones', 'complementaria', 'complementarias', 'final', 'finales', 'transitoria',
  'transitorias', 'modificatoria', 'modificatorias', 'derogatoria', 'derogatorias', 'unica', 'presente',
  'siguiente', 'siguientes', 'conforme', 'respectivo', 'respectiva', 'dicho', 'dicha', 'dichos', 'dichas',
])

const esVacia = (p: string) => VACIAS.has(p) || DE_FORMA.has(p)

/** Un bloque del documento: un párrafo, un título o un texto citado, con su texto en una línea. */
export interface Bloque {
  tipo: string
  texto: string
}

type Nodo = { type?: string; text?: string; content?: unknown[] }

/**
 * Los bloques de un documento de TipTap. A diferencia de `textoPlano` de `paginas/Proyecto.tsx` (que lo deja
 * todo en una línea, y le sirve para el título de la ley), aquí se CONSERVA el corte de bloque: es lo que dice
 * dónde acaba un artículo y dónde acaba una frase.
 */
export function bloques(doc: unknown): Bloque[] {
  const salida: Bloque[] = []
  // `blockquote` y `listItem` no abren bloque: sus párrafos de dentro ya lo hacen.
  const DE_BLOQUE = new Set(['paragraph', 'heading', 'tableCell', 'tableHeader'])
  const recorrer = (n: Nodo, dentro: string | null) => {
    if (n?.type === 'text') {
      if (dentro && salida.length) salida[salida.length - 1].texto += n.text ?? ''
      return
    }
    const abre = n?.type && DE_BLOQUE.has(n.type) ? n.type : null
    if (abre) salida.push({ tipo: abre, texto: '' })
    for (const h of (n?.content ?? []) as Nodo[]) recorrer(h, abre ?? dentro)
  }
  recorrer((doc ?? {}) as Nodo, null)
  return salida.map((b) => ({ ...b, texto: b.texto.replace(/\s+/g, ' ').trim() })).filter((b) => b.texto)
}

/** Las palabras de un texto, tal como se escribieron (sin cifras sueltas: no son palabras). */
export function palabras(texto: string): string[] {
  return texto.split(/[^\p{L}\p{N}]+/u).filter((p) => /\p{L}/u.test(p))
}

/** Una palabra de la nube: su forma más escrita, cuántas veces y en qué paso de la escala se muestra. */
export interface PalabraDeNube {
  palabra: string
  veces: number
  paso: number
}

/** Los seis pasos de la escala tipográfica (`qillqa/frontend/src/diseno.ts`) que la nube usa: 11 no se lee y
 *  24 está reservado a un título grande. Cinco tamaños medidos, nada interpolado ni a medio píxel. */
export const PASOS_NUBE: readonly number[] = [12, 13, 14, 16, 20]

/**
 * La nube: las palabras que más REPITE el texto, sin las vacías ni las de forma de la ley, agrupadas por su
 * forma llana y mostradas con la escritura más frecuente. El paso de cada una sale de la raíz de su frecuencia
 * (el área crece con la cuenta, no el alto), llevada a los cinco pasos de `PASOS_NUBE`.
 *
 * Una palabra que sale UNA sola vez no entra: no es de lo que habla el texto. Sin este mínimo, en una parte
 * corta —los fundamentos del proyecto 10, 332 palabras— se acababan las repetidas y la cola se llenaba con
 * cuarenta palabras de una vez puestas en orden alfabético («Ayacucho, Ayala, bachiller, cambio…»), que es el
 * abecedario, no el tema. Con un texto largo no se notaba: nunca se llegaba a la cola.
 */
export function nube(texto: string, cuantas = 40, minimoLargo = 4, minimoVeces = 2): PalabraDeNube[] {
  const grupos = new Map<string, { veces: number; formas: Map<string, number> }>()
  for (const p of palabras(texto)) {
    const k = llano(p)
    if (k.length < minimoLargo || esVacia(k)) continue
    const g = grupos.get(k) ?? { veces: 0, formas: new Map() }
    g.veces += 1
    g.formas.set(p, (g.formas.get(p) ?? 0) + 1)
    grupos.set(k, g)
  }
  // La forma que se muestra: la más escrita; a igualdad, la que empieza en minúscula (en medio de la frase).
  const elegidas = [...grupos.values()]
    .filter((g) => g.veces >= minimoVeces)
    .map((g) => {
      const formas = [...g.formas.entries()].sort((a, b) => b[1] - a[1] || Number(/^\p{Lu}/u.test(a[0])) - Number(/^\p{Lu}/u.test(b[0])))
      return { palabra: formas[0][0], veces: g.veces }
    })
    .sort((a, b) => b.veces - a.veces || a.palabra.localeCompare(b.palabra, 'es'))
    .slice(0, cuantas)
  if (!elegidas.length) return []
  const alto = Math.sqrt(elegidas[0].veces)
  const bajo = Math.sqrt(elegidas[elegidas.length - 1].veces)
  const tope = PASOS_NUBE.length - 1
  // Todas igual de frecuentes (un texto corto): ninguna manda, así que van todas al paso del medio. Ponerlas
  // en el mayor hacía una nube a gritos que no decía nada.
  const medio = Math.round(tope / 2)
  return elegidas.map((x) => ({
    ...x,
    paso: alto === bajo ? medio : Math.round(((Math.sqrt(x.veces) - bajo) / (alto - bajo)) * tope),
  }))
}

/** Una expresión que se repite: el término tal como se escribe, de cuántas palabras y cuántas veces sale. */
export interface Expresion {
  expresion: string
  palabras: number
  veces: number
}

/**
 * Las expresiones de dos a cuatro palabras que el texto repite: el vocabulario técnico que la parte fija
 * («educación superior no universitaria», «debido procedimiento»). Es con esto que se comprueba si un mismo
 * concepto se llama siempre igual.
 *
 * UN TÉRMINO NO EMPIEZA NI ACABA EN PALABRA VACÍA: a cada ventana se le recortan las vacías de los dos
 * extremos antes de contarla. Así «la institución educativa», «de la institución educativa» e «institución
 * educativa» son UNA (y su cuenta es la verdadera, 30, no tres cuentas repartidas), mientras «del estudiante»
 * y «de educación» se quedan en una sola palabra y salen de la lista: eran sintaxis, no términos. Las vacías
 * de en medio se conservan: «educación superior NO universitaria» es el término de esta ley.
 *
 * Se descarta además la expresión corta que solo aparece dentro de una más larga igual de frecuente: la larga
 * ya lo dice.
 */
export function expresiones(texto: string, minimo = 2, cuantas = 12): Expresion[] {
  // Las expresiones no cruzan de un bloque a otro, de una frase a otra ni por encima de un signo suelto: el
  // punto corta el término, y también lo cortan la «S» de «S/ 1 000» y la cifra de una lista («a) 1 …»). Una
  // letra sola que SÍ pasa es la conjunción: quitarla del tramo dejaba «institutos escuelas» y «Ministerio de
  // Economía Finanzas», sin su «y».
  const CONJUNCIONES = new Set(['y', 'e', 'o', 'u', 'a'])
  const partir = (ps: string[]): string[][] => {
    const salida: string[][] = [[]]
    for (const p of ps) {
      if (p.length === 1 && !CONJUNCIONES.has(llano(p))) salida.push([])
      else salida[salida.length - 1].push(p)
    }
    return salida.filter((t) => t.length >= 2)
  }
  const tramos = texto.split(/[\n.;:!?()]+|,\s/u).flatMap((t) => partir(palabras(t)))
  const cuenta = new Map<string, { veces: number; forma: string; n: number }>()
  const vistas = new Set<string>()
  for (const tramo of tramos) {
    const llanas = tramo.map(llano)
    // Ventanas de 2 a 6 palabras escritas; tras recortar las vacías de los extremos ha de quedar un término
    // de 2 a 5. Una misma posición puede dar la misma clave con varias ventanas («institución educativa» sale
    // de ella sola y de «la institución educativa»): `vistas` la cuenta una vez por donde empieza el término.
    for (let n = 2; n <= 6; n += 1) {
      for (let i = 0; i + n <= tramo.length; i += 1) {
        let desde = i
        let hasta = i + n - 1
        while (desde <= hasta && esVacia(llanas[desde])) desde += 1
        while (hasta >= desde && esVacia(llanas[hasta])) hasta -= 1
        const largo = hasta - desde + 1
        if (largo < 2 || largo > 5) continue
        const k = llanas.slice(desde, hasta + 1).join(' ')
        const donde = `${desde}:${k}`
        if (vistas.has(donde)) continue
        vistas.add(donde)
        const escrita = tramo.slice(desde, hasta + 1).join(' ')
        const e = cuenta.get(k) ?? { veces: 0, forma: escrita, n: largo }
        e.veces += 1
        // Se muestra como se escribe en medio de la frase, no como quedó la vez que abría una («Institución
        // educativa» era solo el comienzo de un artículo).
        if (/^\p{Ll}/u.test(escrita) && /^\p{Lu}/u.test(e.forma)) e.forma = escrita
        cuenta.set(k, e)
      }
    }
    vistas.clear()
  }
  const vivas = [...cuenta.entries()].filter(([, e]) => e.veces >= minimo)
  // Contenida en otra más larga y con la misma cuenta: la larga ya lo dice.
  const sobra = (clave: string, veces: number) =>
    vivas.some(([otra, e]) => otra !== clave && e.veces >= veces && (` ${otra} `).includes(` ${clave} `))
  const ordenadas = vivas
    .filter(([k, e]) => !sobra(k, e.veces))
    .sort((a, b) => b[1].veces - a[1].veces || b[1].n - a[1].n || a[1].forma.localeCompare(b[1].forma, 'es'))
  // Un nombre más largo que el término más largo que se mira sale en rodajas que se pisan y cuentan lo mismo
  // («Sistema Nacional de Programación Multianual», «Nacional de Programación Multianual Gestión»…). De varias
  // rodajas de la misma cuenta se queda la primera, que es la más larga.
  const parejas = (k: string) => k.split(' ').slice(0, -1).map((p, i) => `${p} ${k.split(' ')[i + 1]}`)
  const aceptadas: [string, { veces: number; forma: string; n: number }][] = []
  for (const candidata of ordenadas) {
    const suyas = new Set(parejas(candidata[0]))
    const sePisa = aceptadas.some(([k, e]) => e.veces === candidata[1].veces && parejas(k).some((p) => suyas.has(p)))
    if (!sePisa) aceptadas.push(candidata)
    if (aceptadas.length >= cuantas) break
  }
  return aceptadas.map(([, e]) => ({ expresion: e.forma, palabras: e.n, veces: e.veces }))
}

const FUERTES = new Set(['a', 'e', 'o', 'á', 'é', 'ó'])
const DEBILES_TILDE = new Set(['í', 'ú'])
const VOCALES = new Set([...FUERTES, ...DEBILES_TILDE, 'i', 'u', 'ü'])

/**
 * Las sílabas de una palabra, contando núcleos vocálicos: dos vocales seguidas son una sola sílaba (diptongo)
 * salvo que ambas sean fuertes o una débil lleve tilde, que es hiato («le-í-do», «ca-os»). Es la cuenta que
 * pide el índice de legibilidad; no separa para partir con guion.
 */
export function silabas(palabra: string): number {
  const letras = [...palabra.toLowerCase()]
  let n = 0
  let previa: string | null = null
  for (const l of letras) {
    if (!VOCALES.has(l)) { previa = null; continue }
    if (previa === null) n += 1
    else if (FUERTES.has(previa) && FUERTES.has(l)) n += 1
    else if (DEBILES_TILDE.has(previa) || DEBILES_TILDE.has(l)) n += 1
    previa = l
  }
  return Math.max(n, 1)
}

const ORDINALES = 'primera|segunda|tercera|cuarta|quinta|sexta|septima|octava|novena|decima|unica|undecima|duodecima'
// El artículo EXIGE su puntuación detrás («Artículo 5.», «Artículo 7-A.-», «Artículo I:»), igual que la
// disposición, o un párrafo que se abre nombrando un artículo se cuenta como si lo rotulara: «Artículo 12 de la
// Ley 30512 se modifica…», que es el comienzo de una modificatoria, salía como el rótulo del «Artículo 12 d»
// (la bandera de mayúsculas y minúsculas hacía que `[A-Z]` tomara la «d» de «de»). Un rótulo sin nada detrás
// («Artículo 1») sí vale: es el final del bloque.
// El número va en cifras o, SOLO en el título preliminar, en romanos (Manual de Técnica Legislativa, cap. VI,
// p. 61: «salvo los artículos del título preliminar que se identifican con números romanos»), que es como se
// escribió el preliminar del PL-2026-010 y como el generador del `.tex` los compone desde el 2026-12-01. La
// puntuación obligatoria es también la que distingue «Artículo I.» de «Artículo Importante».
const RE_ARTICULO = /^\s*(?:art[íi]culo|art\.)\s*(\d+[-\s]?[A-Z]?|[IVXLC]+)\s*(?:[.\-–—:]|$)/iu
// La disposición exige su puntuación detrás («Primera.—», «ÚNICA.»): así un párrafo que empieza en «Única
// forma de…» no se cuenta como una disposición.
const RE_DISPOSICION = new RegExp(`^\\s*(${ORDINALES})\\s*[.\\-–—:]`, 'i')
const RE_PRIMERA_PALABRA = /^\s*(\p{L}+)/u

const ABREVIATURAS = new Set(['art', 'arts', 'inc', 'num', 'pag', 'pags', 'cf', 'cfr', 'vid', 'etc', 'sr', 'sra', 'dr', 'dra', 'op', 'cit', 'ss', 'ed', 'vol', 'fj'])

/**
 * Las frases de un texto. Corta en `. ; : ! ?` seguido de espacio y de un comienzo de frase (mayúscula, cifra
 * o apertura). NO corta tras una abreviatura conocida, tras una letra sola («N.° 11», «D. S.») ni tras una
 * cifra de hasta tres dígitos, que es la del rótulo del artículo («Artículo 12. Objeto»); sí tras una más
 * larga, que es el número de una ley («la Ley 30512. El artículo…»).
 *
 * UN ENCABEZADO NO ES UNA FRASE, MIDA LO QUE MIDA. Un bloque que es solo el rótulo y su epígrafe («Artículo 2.
 * Finalidad», «PRIMERA. Concordancia con el comité de defensa del estudiante») queda fuera por lo que ES, no
 * por lo que mide: lo reconoce `esEncabezado`, por el rótulo del artículo o de la disposición, igual que
 * `unidades`. Antes la regla era solo «menos de tres palabras no es una frase», y era un mal sustituto: medido
 * sobre el articulado del PL-2026-010, de sus dieciséis rótulos solo caían los dos de dos palabras («Artículo
 * 2. Finalidad», «Artículo 10. Sanciones») y los otros CATORCE sobrevivían como frases de tres a ocho palabras,
 * cada una tirando del promedio hacia abajo. El filtro de longitud dejaba pasar justo el caso que venía a
 * evitar, y el índice salía MEJOR de lo que es, que es el error que más engaña: un texto se declara legible por
 * tener muchos epígrafes. Lo que pesa no son los rótulos, son los epígrafes.
 *
 * El mínimo de TRES palabras se queda de red abajo, para lo que no lleva rótulo y tampoco es una frase: el
 * epígrafe suelto en su propio bloque («Supletoriedad») y la marca de una lista.
 *
 * Las dos reglas se prueban en `pruebas/analisisTexto.test.ts`, que es donde una cifra se vuelve a comprobar
 * sola; aquí no va ninguna, porque la de un documento vivo cambia con él y deja de poder reproducirse (la
 * bitácora sí guarda la medición, con su parte, su fecha y sobre qué texto se hizo).
 *
 * LÍMITE CONOCIDO, estrecho a propósito: cuando el rótulo, su epígrafe y la prosa vienen en UN SOLO bloque
 * («Artículo 12. Ámbito. La presente ley se aplica…»), el bloque no es encabezado y la recursión de abajo pega
 * al rótulo el primer trozo que sobrevivió al mínimo, así que el epígrafe («Ámbito») se pierde y la frase se
 * queda con las palabras del rótulo. El editor no lo produce —cada rótulo es su propio bloque—, y mientras sea
 * así no vale la pena más maquinaria; si algún día lo produce, aquí está dicho dónde mirar.
 */
/**
 * ¿El bloque es SOLO un encabezado, el rótulo con su epígrafe? Lo es si abre con el rótulo de un artículo o de
 * una disposición y detrás no queda puntuación de frase: el epígrafe de una ley no acaba en punto. Así
 * «Artículo 2. Finalidad» y «PRIMERA. Supletoriedad» son encabezados, y «Artículo 12. Ámbito. La presente ley
 * se aplica…» no lo es, porque detrás del rótulo viene prosa con su puntuación.
 */
export function esEncabezado(bloque: string): boolean {
  const m = bloque.match(RE_ARTICULO) ?? bloque.match(RE_DISPOSICION)
  return Boolean(m) && !/[.;:!?]/.test(bloque.slice(m![0].length))
}

export function frases(texto: string): string[] {
  const salida: string[] = []
  for (const bloque of texto.split(/\n+/)) {
    if (esEncabezado(bloque)) continue
    let resto = bloque.trim()
    while (resto) {
      const m = resto.match(/[.;:!?]+[\s—–]+(?=[\p{Lu}\d«¿¡])/u)
      if (!m || m.index === undefined) { salida.push(resto); break }
      const corte = m.index + m[0].length
      const previa = resto.slice(0, m.index).match(/[\p{L}\d]+$/u)?.[0] ?? ''
      // Una cifra de hasta tres dígitos es el número del artículo («Artículo 12. Objeto»); una más larga es el
      // de una ley, y ahí sí acaba la frase («la Ley 30512. El artículo…»).
      const seSalta = previa.length === 1 || ABREVIATURAS.has(llano(previa)) || /^\d{1,3}$/.test(previa)
      if (seSalta) {
        // Se mira más allá del punto que no cortaba, sin perder lo de antes.
        const sigue = frases(resto.slice(corte))
        salida.push((resto.slice(0, corte) + (sigue.shift() ?? '')).trim(), ...sigue)
        break
      }
      salida.push(resto.slice(0, corte).trim())
      resto = resto.slice(corte)
    }
  }
  return salida.map((f) => f.trim()).filter((f) => palabras(f).length >= 3)
}

/** Cómo se lee el texto: el índice, su grado, y los dos números con que se arregla. */
export interface Legibilidad {
  /** OJO: no es el total de palabras del texto, sino las que caen DENTRO de una frase; las de los rótulos y
   *  epígrafes que `frases` deja fuera no se cuentan. El total del texto es `palabras(texto).length`. */
  palabras: number
  frases: number
  /** Índice de perspicuidad de Szigriszt-Pazos, en la escala INFLESZ (0 a 100; la ley suele caer bajo). */
  inflesz: number
  grado: string
  palabrasPorFrase: number
  silabasPorPalabra: number
  /** La frase que más conviene partir: su largo y su comienzo, para ir a buscarla. */
  masLarga: { palabras: number; comienzo: string } | null
}

/** La escala INFLESZ (Barrio-Cantalejo), que es la validada para el español. */
export const GRADOS_INFLESZ: readonly [number, string][] = [
  [80, 'muy fácil'], [65, 'bastante fácil'], [55, 'normal'], [40, 'algo difícil'], [0, 'muy difícil'],
]

export const gradoInflesz = (p: number): string => GRADOS_INFLESZ.find(([desde]) => p >= desde)?.[1] ?? 'muy difícil'

/**
 * La legibilidad por el índice de perspicuidad de Szigriszt-Pazos, `206,835 − 62,3 · (sílabas/palabras) −
 * (palabras/frase)`, leído en la escala INFLESZ. Se eligió este y no el de Flesch porque está hecho para el
 * español, donde la palabra es más larga y el de Flesch castiga de más.
 */
export function legibilidad(texto: string): Legibilidad {
  const fs = frases(texto)
  const porFrase = fs.map((f) => palabras(f))
  const total = porFrase.reduce((n, p) => n + p.length, 0)
  const sil = porFrase.reduce((n, ps) => n + ps.reduce((m, p) => m + silabas(p), 0), 0)
  if (!total || !fs.length) {
    return { palabras: 0, frases: 0, inflesz: 0, grado: gradoInflesz(0), palabrasPorFrase: 0, silabasPorPalabra: 0, masLarga: null }
  }
  const ppf = total / fs.length
  const spp = sil / total
  const indice = Math.max(0, Math.min(100, 206.835 - 62.3 * spp - ppf))
  let peor = 0
  for (let i = 1; i < porFrase.length; i += 1) if (porFrase[i].length > porFrase[peor].length) peor = i
  return {
    palabras: total,
    frases: fs.length,
    inflesz: Math.round(indice * 10) / 10,
    grado: gradoInflesz(indice),
    palabrasPorFrase: Math.round(ppf * 10) / 10,
    silabasPorPalabra: Math.round(spp * 100) / 100,
    masLarga: { palabras: porFrase[peor].length, comienzo: porFrase[peor].slice(0, 9).join(' ') },
  }
}

/** Una unidad del texto de la ley: un artículo o una disposición, con su rótulo y cuánto dice. */
export interface Unidad {
  rotulo: string
  palabras: number
}


/**
 * Los artículos y las disposiciones del texto, con lo que dice cada uno. Sirve para una sola cosa: ver de un
 * golpe si una unidad quedó recargada frente a las demás, que es la que se parte en dos (técnica legislativa:
 * un artículo, una regla).
 */
export function unidades(bs: Bloque[]): Unidad[] {
  const salida: Unidad[] = []
  for (const b of bs) {
    const art = b.texto.match(RE_ARTICULO)
    const dis = RE_DISPOSICION.test(llano(b.texto)) ? b.texto.match(RE_PRIMERA_PALABRA) : null
    const abre = art ? `Artículo ${art[1].trim()}` : dis ? dis[1] : null
    if (abre) salida.push({ rotulo: abre, palabras: 0 })
    if (!salida.length) continue
    salida[salida.length - 1].palabras += palabras(b.texto).length
  }
  return salida
}

/** Una palabra que una parte dice y la otra no. */
export interface SoloEnUna {
  palabra: string
  veces: number
}

/**
 * Lo que la parte `a` dice y la parte `b` no menciona ni una vez. Responde a la pregunta que importa entre la
 * exposición de motivos y el articulado: si la sustantiva crea una «defensoría» que los fundamentos no nombran,
 * la motivación no sustenta lo que la ley manda; y al revés, lo prometido que no se mandó.
 */
export function soloEnUna(a: string, b: string, cuantas = 10, minimoVeces = 2): SoloEnUna[] {
  const deB = new Set(palabras(b).map(llano))
  const cuenta = new Map<string, { veces: number; forma: string }>()
  for (const p of palabras(a)) {
    const k = llano(p)
    if (k.length < 5 || esVacia(k) || deB.has(k)) continue
    const e = cuenta.get(k) ?? { veces: 0, forma: p }
    e.veces += 1
    if (/^\p{Ll}/u.test(p)) e.forma = p
    cuenta.set(k, e)
  }
  return [...cuenta.values()]
    .filter((e) => e.veces >= minimoVeces)
    .sort((x, y) => y.veces - x.veces || x.forma.localeCompare(y.forma, 'es'))
    .slice(0, cuantas)
    .map((e) => ({ palabra: e.forma, veces: e.veces }))
}

/** Todo lo que el panel muestra de una parte. */
export interface Analisis {
  palabras: number
  parrafos: number
  nube: PalabraDeNube[]
  expresiones: Expresion[]
  legibilidad: Legibilidad
  unidades: Unidad[]
  /** El texto en una línea por bloque: lo que `soloEnUna` compara con otra parte. */
  texto: string
}

/**
 * MEMORIA POR CONTENIDO: analizar las 2 000 palabras de la parte sustantiva no se hace en cada pulsación. La
 * clave es una firma barata del texto (largo + dispersión de sus caracteres) y la entrada guarda el texto para
 * confirmar la coincidencia: una firma igual con texto distinto no devuelve un análisis ajeno. Caben ocho
 * entradas, las de las partes que se están mirando; al llenarse sale la más antigua.
 */
const CACHE = new Map<string, { texto: string; analisis: Analisis }>()
const CABEN = 8

/** Firma de un texto: FNV-1a de 32 bits con su largo. Barata y estable. */
export function firma(texto: string): string {
  let h = 0x811c9dc5
  for (let i = 0; i < texto.length; i += 1) {
    h ^= texto.charCodeAt(i)
    h = Math.imul(h, 0x01000193)
  }
  return `${texto.length}:${(h >>> 0).toString(36)}`
}

/** El análisis de un documento de TipTap, memorizado por contenido. */
export function analizar(doc: unknown): Analisis {
  const bs = bloques(doc)
  const texto = bs.map((b) => b.texto).join('\n')
  const clave = firma(texto)
  const guardado = CACHE.get(clave)
  if (guardado && guardado.texto === texto) {
    // Recién usada: vuelve al final para que no la saque la próxima.
    CACHE.delete(clave)
    CACHE.set(clave, guardado)
    return guardado.analisis
  }
  const analisis: Analisis = {
    palabras: palabras(texto).length,
    parrafos: bs.filter((b) => b.tipo === 'paragraph').length,
    nube: nube(texto),
    expresiones: expresiones(texto),
    legibilidad: legibilidad(texto),
    unidades: unidades(bs),
    texto,
  }
  CACHE.set(clave, { texto, analisis })
  if (CACHE.size > CABEN) CACHE.delete(CACHE.keys().next().value as string)
  return analisis
}

/** Cuántos análisis hay memorizados (solo para las pruebas). */
export const memorizados = (): number => CACHE.size
