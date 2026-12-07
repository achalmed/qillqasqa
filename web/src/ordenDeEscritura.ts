/**
 * EL ORDEN EN QUE SE ESCRIBE UN PROYECTO DE LEY, que no es el orden en que sale el PDF
 * (2026-12-02; `../../../qillqa/docs/plataforma/propuesta-taller-de-produccion.md` §9.6).
 *
 * Edison, al ver el editor: «se ve toda su estructura y comienza a llenarse por partes, se comienza en costo, luego
 * pasa al otro, y eso a veces es confuso y uno no sabe por dónde comenzar». La causa, que dio el primer proyecto
 * completo (PL-2026-010): la pantalla mostraba las veintitrés partes en el ORDEN DE IMPRESIÓN, todas vacías y todas
 * igual de disponibles. El orden de impresión lo fija la técnica legislativa (art. 106 del Reglamento de la Cámara) y
 * vive en el backend (`qillqasqa/servicios/proyectos_plantillas.py::SECCIONES_PL`): de ahí sale el `.tex` y no se toca.
 * Lo de aquí es otra cosa: una VISTA del mismo dato, el orden en que la mano escribe.
 *
 * Ese orden, según quien escribió el articulado del PL-2026-010: la parte sustantiva primero, porque el articulado es
 * el esqueleto; el título preliminar después, porque los principios solo se saben cuando ya se sabe qué dicen los
 * artículos; las complementarias al final, porque remiten a artículos concretos; y la exposición de motivos al final
 * de todo, porque describe la fórmula ya escrita.
 *
 * Todo lo de este archivo es puro (pruebas: `pruebas/ordenDeEscritura.test.ts`).
 */
import type { ParteBasica } from './partesProyecto'

/** Un tramo del orden de escritura: un puñado de partes y la razón de que vayan ahí. */
export interface Tramo {
  clave: string
  nombre: string
  /** Por qué este tramo va aquí y no antes: se muestra tenue bajo su nombre. */
  porque: string
  claves: string[]
  /** Lo que traen los pasos anteriores del Taller: se lee, no se escribe aquí. */
  heredado?: boolean
}

/**
 * Los tramos, en orden. Las claves son las de `SECCIONES_PL`; una parte añadida a mano (clave desconocida) cae en el
 * tramo que corresponde a su grupo (`TRAMO_DE_GRUPO`), de modo que ninguna parte se pierde de la lista.
 */
export const TRAMOS: Tramo[] = [
  {
    clave: 'heredado',
    nombre: 'Lo que ya decidieron los pasos',
    porque: 'Viene del camino (problema, evidencia, objetivos, gasto). Se lee antes de escribir; aquí no se inventa.',
    claves: ['problema', 'evidencia', 'objetivos', 'costo-beneficio', 'desc', 'financiamiento', 'necesidades'],
    heredado: true,
  },
  {
    clave: 'esqueleto',
    nombre: 'El esqueleto: el articulado',
    porque: 'El articulado es la ley: se escribe primero. El título puede ser de trabajo y se afina al cerrar.',
    claves: ['titulo', 'sustantiva'],
  },
  {
    clave: 'principios',
    nombre: 'Los principios, con los artículos a la vista',
    porque: 'El título preliminar solo se sabe cuando ya se sabe qué dicen los artículos.',
    claves: ['preliminar'],
  },
  {
    clave: 'remiten',
    nombre: 'Lo que remite a artículos y a plazos',
    porque: 'Las complementarias apuntan a un artículo concreto y repiten plazos: se escriben cuando ya existen.',
    claves: ['dcf', 'dct', 'dcm', 'dcd', 'comparativo'],
  },
  {
    clave: 'exposicion',
    nombre: 'La exposición, que describe la fórmula ya escrita',
    porque: 'Describe lo que la ley dice. Escrita antes, termina contradiciendo al articulado.',
    claves: ['preambulo', 'fundamentos', 'antecedentes', 'sectores', 'efecto', 'ambiental', 'agenda', 'conclusion'],
  },
  {
    clave: 'cierre',
    nombre: 'Al cerrar',
    porque: 'Los listados que la ley invoca, una vez fijado a quién alcanza.',
    claves: ['anexos'],
  },
]

/** Dónde cae una parte añadida a mano, según su grupo. */
const TRAMO_DE_GRUPO: Record<string, string> = { formula: 'esqueleto', exposicion: 'exposicion', final: 'cierre' }

/** Lo que alimenta a una parte y lo que esa parte obliga a honrar (§9.6, tabla de dependencias). */
export interface Dependencia {
  /** Claves de las partes que la alimentan. */
  de?: string[]
  /** Lo que la alimenta y no es una parte, sino una pieza del Taller (se nombra, no se abre). */
  piezas?: string[]
  /** Lo que esa parte queda obligada a honrar. */
  obliga?: string
}

/**
 * Las dependencias reales entre partes, tal como las dejó el PL-2026-010. El «artículo de la defensa del estudiante»
 * de la tabla es un artículo DENTRO de la parte sustantiva: aquí la dependencia se declara de la parte, que es la
 * unidad que la pantalla conoce.
 */
export const DEPENDE: Record<string, Dependencia> = {
  sustantiva: {
    de: ['objetivos', 'financiamiento'],
    piezas: ['la alternativa elegida (paso 3)'],
    obliga: 'honrar la reserva del financiamiento: ni órgano, ni plaza, ni dedicación exclusiva que el gasto descartó',
  },
  preliminar: { de: ['sustantiva'] },
  dcf: { de: ['sustantiva'], obliga: 'citar el artículo por su número, no «el artículo anterior»' },
  dct: { de: ['necesidades', 'sustantiva'], obliga: 'repetir las mismas cifras de los plazos, sin redondearlas ni cambiarlas' },
  dcm: { de: ['sustantiva'], obliga: 'una sola ley modificada, y cada modificación en su artículo' },
  dcd: { de: ['sustantiva'] },
  comparativo: { de: ['dcm'] },
  efecto: { de: ['dcm', 'dcd'] },
  sectores: { de: ['sustantiva'] },
  fundamentos: { de: ['sustantiva', 'evidencia'] },
  antecedentes: { de: ['evidencia'] },
  conclusion: { de: ['fundamentos'] },
  anexos: { de: ['sustantiva'] },
  titulo: { de: ['sustantiva'], obliga: 'nombrar lo que el articulado hace, no lo que se quería hacer' },
}

/** El reverso de `DEPENDE`: clave → las partes a las que alimenta. */
export const ALIMENTA_A: Record<string, string[]> = (() => {
  const r: Record<string, string[]> = {}
  for (const [clave, d] of Object.entries(DEPENDE)) for (const origen of d.de ?? []) (r[origen] ??= []).push(clave)
  return r
})()

/** Un tramo con las partes que el proyecto tiene de verdad (las que no están, no se nombran). */
export interface TramoConPartes<P extends ParteBasica> extends Tramo { partes: P[] }

/**
 * Las partes del proyecto repartidas en los tramos del orden de escritura. Dentro de cada tramo se respeta el orden
 * de `TRAMOS.claves` y, al final, el orden de impresión para lo que llegó por grupo. Un tramo sin partes no sale.
 */
export function enOrdenDeEscritura<P extends ParteBasica>(partes: P[]): TramoConPartes<P>[] {
  const porClave = new Map(partes.map((p) => [p.clave, p]))
  const colocadas = new Set<string>()
  const salida = TRAMOS.map((t) => {
    const suyas = t.claves.map((c) => porClave.get(c)).filter((p): p is P => Boolean(p))
    for (const p of suyas) colocadas.add(p.clave)
    return { ...t, partes: suyas }
  })
  // Las añadidas a mano, al final del tramo de su grupo y en el orden de impresión.
  for (const p of partes) {
    if (colocadas.has(p.clave)) continue
    const destino = salida.find((t) => t.clave === (TRAMO_DE_GRUPO[p.grupo] ?? 'cierre')) ?? salida[salida.length - 1]
    destino.partes.push(p)
  }
  return salida.filter((t) => t.partes.length > 0)
}

/** Las partes en orden de escritura, sin tramos. */
export function partesEnOrden<P extends ParteBasica>(partes: P[]): P[] {
  return enOrdenDeEscritura(partes).flatMap((t) => t.partes)
}

/**
 * Por dónde empezar (o seguir): la primera parte OBLIGATORIA que sigue vacía, en orden de escritura y sin contar lo que
 * heredó de los pasos anteriores, que se lee y no se escribe aquí. `null` cuando no queda ninguna.
 *
 * Solo obligatorias: una parte opcional vacía puede ser que el proyecto no la necesite, y decirle «siga aquí» es
 * empujarlo a escribir lo que no va. En el PL-2026-010, que es ley nueva y no modificatoria, la marca caía en las
 * disposiciones complementarias modificatorias, que ese proyecto no quiere (visto en pantalla, 2026-12-02).
 */
export function porDondeEmpezar<P extends ParteBasica>(partes: P[]): P | null {
  for (const t of enOrdenDeEscritura(partes)) {
    if (t.heredado) continue
    for (const p of t.partes) if (!p.palabras && p.obligatoria) return p
  }
  return null
}

/** Lo que alimenta a `clave` y está todavía vacío: lo que conviene escribir antes. */
export function faltanAntes<P extends ParteBasica>(partes: P[], clave: string): P[] {
  const porClave = new Map(partes.map((p) => [p.clave, p]))
  return (DEPENDE[clave]?.de ?? []).map((c) => porClave.get(c)).filter((p): p is P => p !== undefined && !p.palabras)
}

/** Las dos líneas de una parte: qué la alimenta y a qué alimenta, con lo que la obliga. */
export interface Dependencias<P> {
  alimentan: P[]
  piezas: string[]
  alimentaA: P[]
  obliga: string
}

export function dependenciasDe<P extends ParteBasica>(partes: P[], clave: string): Dependencias<P> {
  const porClave = new Map(partes.map((p) => [p.clave, p]))
  const d = DEPENDE[clave] ?? {}
  const vivas = (claves: string[]) => claves.map((c) => porClave.get(c)).filter((p): p is P => Boolean(p))
  return { alimentan: vivas(d.de ?? []), piezas: d.piezas ?? [], alimentaA: vivas(ALIMENTA_A[clave] ?? []), obliga: d.obliga ?? '' }
}
