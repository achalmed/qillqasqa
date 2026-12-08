/**
 * GRÁFICO ESTADÍSTICO del texto: la lógica pura que comparten el nodo del editor (extensiones/Grafico.ts), el diálogo
 * (componentes/BotonGrafico.tsx) y sus pruebas (2026-11-18). Es la MISMA regla que el PDF (qillqasqa/latex/grafico.py):
 * barras desde cero y de mayor a menor, cifras en español, rango claro-oscuro, lo estimado rayado y el acento solo en lo
 * destacado. La vista previa es un SVG sencillo: el dibujo que se firma es el del PDF.
 */

export type TipoGrafico = 'barras' | 'columnas' | 'columnas_apiladas' | 'lineas' | 'area' | 'combinado' | 'dispersion' | 'pendiente' | 'calor' | 'cronologia'
/** Los tipos, en el orden del menú. Desde el 2026-12-07 también los de Consolidados y del Observatorio (las clases de
 *  figura de datafw): «el mejor lugar para el formato de tablas y figuras va a ser el módulo Hojas». */
export const TIPOS_GRAFICO: { valor: TipoGrafico; texto: string; ayuda: string }[] = [
  { valor: 'barras', texto: 'Barras horizontales', ayuda: 'Comparar categorías con nombres largos (departamentos, fuentes); un rango con «hasta».' },
  { valor: 'columnas', texto: 'Columnas (agrupadas)', ayuda: 'Comparar pocos grupos, o varias series por grupo.' },
  { valor: 'columnas_apiladas', texto: 'Columnas apiladas', ayuda: 'Las partes de un total por categoría (fuentes de un presupuesto), con el total encima.' },
  { valor: 'lineas', texto: 'Líneas', ayuda: 'Una o varias series en el tiempo (años, meses).' },
  { valor: 'area', texto: 'Áreas', ayuda: 'Una serie en el tiempo con su superficie; con varias, apiladas: cómo se compone el total.' },
  { valor: 'combinado', texto: 'Columnas y líneas', ayuda: 'La primera serie en columnas y las demás en líneas (el monto y su avance); con eje derecho si miden distinto.' },
  { valor: 'dispersion', texto: 'Dispersión', ayuda: 'Dos variables por caso (pobreza y anemia por departamento), con la recta de tendencia.' },
  { valor: 'pendiente', texto: 'Pendiente (antes y después)', ayuda: 'El cambio de cada categoría entre dos momentos.' },
  { valor: 'calor', texto: 'Mapa de calor', ayuda: 'Una matriz (categorías por meses o trimestres): el tono según la cifra.' },
  { valor: 'cronologia', texto: 'Cronología', ayuda: 'Hitos con su fecha, en una línea de tiempo.' },
]

/** Las clases de figura de datafw que se leen como un tipo de aquí (latex/grafico.py: ALIAS). */
export const ALIAS_GRAFICO: Record<string, TipoGrafico> = {
  barras_h: 'barras', barras_agrupadas: 'columnas', barras_apiladas: 'columnas_apiladas', apiladas: 'columnas_apiladas',
  linea: 'lineas', area_apilada: 'area', puntos: 'dispersion', barras_linea: 'combinado', horizontal: 'barras', rango: 'barras', divergente: 'barras',
}
export function tipoGrafico(t: string | undefined | null): TipoGrafico {
  const x = (t && ALIAS_GRAFICO[t]) || t
  return TIPOS_GRAFICO.some((o) => o.valor === x) ? (x as TipoGrafico) : 'barras'
}
/** Cuántas series pide un tipo: una (barras, cronología), dos (dispersión: x e y; pendiente: antes y después) o las que
 *  se escriban (hasta doce). */
export const MAX_SERIES = 12
export function seriesFijas(tipo: TipoGrafico): number | null {
  return tipo === 'barras' || tipo === 'cronologia' ? 1 : tipo === 'dispersion' || tipo === 'pendiente' ? 2 : null
}
export const conReferencias = (tipo: TipoGrafico) => !['cronologia', 'dispersion', 'pendiente', 'calor'].includes(tipo)

export interface FilaGrafico {
  etiqueta: string
  valores: (number | null)[]
  hasta?: number | null
  rotulo?: string
  texto?: string
  destacado?: boolean
  estimado?: boolean
}

export interface ReferenciaGrafico { valor: number; etiqueta: string }

export interface DatosGrafico {
  series: string[]
  filas: FilaGrafico[]
  /** Líneas de referencia (una meta, el promedio), como en Consolidados. */
  referencias?: ReferenciaGrafico[]
  /** Combinado: el título del eje derecho (vacío: un solo eje). */
  eje2?: string
  /** Dispersión: la recta de tendencia (mínimos cuadrados) con su r. */
  tendencia?: boolean
}

export interface AtributosGrafico {
  tipo: TipoGrafico
  titulo: string
  fuente: string
  nota: string
  eje: string
  unidad: string
  ordenar: 'desc' | 'asc' | 'no' | ''
  datos: string
}

/** Una cifra escrita a mano: «81,7», «3 533», «1.250,5», «1,250.5». Lo que no es número, null. */
export function numero(v: unknown): number | null {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null
  if (typeof v !== 'string') return null
  let t = v.replace(/[\s   ]/g, '')
  if (!t) return null
  if (t.includes(',') && t.includes('.')) t = t.lastIndexOf(',') > t.lastIndexOf('.') ? t.replace(/\./g, '').replace(',', '.') : t.replace(/,/g, '')
  else if (t.includes(',')) t = t.replace(',', '.')
  else if ((t.match(/\./g) ?? []).length > 1) t = t.replace(/\./g, '')
  if (!/^-?\d*\.?\d+$/.test(t)) return null
  const x = Number(t)
  return Number.isFinite(x) ? x : null
}

/** Los datos del atributo `datos` (JSON en texto), normalizados; nunca falla. */
export function leerDatos(texto: string | undefined | null): DatosGrafico {
  let crudo: unknown = {}
  try { crudo = texto ? JSON.parse(texto) : {} } catch { crudo = {} }
  const o = (crudo && typeof crudo === 'object' ? crudo : {}) as { series?: unknown; filas?: unknown; referencias?: unknown; eje2?: unknown; tendencia?: unknown }
  const series = Array.isArray(o.series) ? o.series.map(String).filter((s) => s.trim()).slice(0, MAX_SERIES) : []
  const filas: FilaGrafico[] = (Array.isArray(o.filas) ? o.filas : []).slice(0, 60).filter((f) => f && typeof f === 'object').map((f: Record<string, unknown>) => ({
    etiqueta: String(f.etiqueta ?? ''),
    valores: (Array.isArray(f.valores) ? f.valores : [f.valor]).slice(0, MAX_SERIES).map(numero),
    hasta: numero(f.hasta),
    rotulo: String(f.rotulo ?? ''),
    texto: String(f.texto ?? ''),
    destacado: Boolean(f.destacado),
    estimado: Boolean(f.estimado),
  }))
  const referencias = (Array.isArray(o.referencias) ? o.referencias : []).slice(0, 3)
    .map((r: Record<string, unknown>) => ({ valor: numero(r?.valor), etiqueta: String(r?.etiqueta ?? '') }))
    .filter((r): r is ReferenciaGrafico => r.valor !== null)
  return {
    series, filas,
    ...(referencias.length ? { referencias } : {}),
    ...(o.eje2 ? { eje2: String(o.eje2) } : {}),
    ...(o.tendencia ? { tendencia: true } : {}),
  }
}

export const escribirDatos = (d: DatosGrafico) => JSON.stringify(d)

/** La cifra en español (RAE): coma decimal, espacio fino entre millares desde las cinco cifras; moneda delante. */
export function cifra(v: number | null | undefined, unidad = ''): string {
  if (v === null || v === undefined) return 's. d.'
  const dec = Number.isInteger(v) ? 0 : Math.abs(v * 10 - Math.round(v * 10)) < 1e-9 ? 1 : 2
  const [ent, frac] = Math.abs(v).toFixed(dec).split('.')
  const entero = ent.length <= 4 ? ent : ent.replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
  const t = (v < 0 ? '-' : '') + entero + (frac ? `,${frac}` : '')
  const u = unidad.trim()
  if (!u) return t
  if (['S/', 'S/.', 'US$', '$', '€'].includes(u)) return `${u} ${t}`
  return u === '%' ? `${t} %` : `${t} ${u}`
}

export function rango(a: number, b: number, unidad = ''): string {
  return ['S/', 'S/.', 'US$', '$', '€'].includes(unidad.trim()) ? `de ${cifra(a, unidad)} a ${cifra(b, unidad)}` : `de ${cifra(a)} a ${cifra(b, unidad)}`
}

/** Las marcas «redondas» del eje (paso 1, 2, 2,5 o 5 por potencia de diez). */
export function escala(minimo: number, maximo: number, marcas = 5): number[] {
  let [lo, hi] = minimo <= maximo ? [minimo, maximo] : [maximo, minimo]
  if (hi === lo) hi = lo + (Math.abs(lo) || 1)
  let paso = (hi - lo) / marcas
  const base = 10 ** Math.floor(Math.log10(paso))
  paso = [1, 2, 2.5, 5, 10].map((m) => m * base).find((m) => m >= paso - 1e-12) ?? paso
  const piso = Math.floor(lo / paso + 1e-9) * paso
  const tope = Math.ceil(hi / paso - 1e-9) * paso
  const n = Math.round((tope - piso) / paso)
  return Array.from({ length: n + 1 }, (_, i) => Math.round((piso + paso * i) * 1e10) / 1e10)
}

/** La recta de mínimos cuadrados y = a + b·x y la correlación r (la misma que latex/grafico.py y el Observatorio). */
export function ajuste(puntos: [number, number][]): { a: number; b: number; r: number } | null {
  const n = puntos.length
  if (n < 3) return null
  const mx = puntos.reduce((s, p) => s + p[0], 0) / n
  const my = puntos.reduce((s, p) => s + p[1], 0) / n
  let sxx = 0; let syy = 0; let sxy = 0
  for (const [x, y] of puntos) { sxx += (x - mx) ** 2; syy += (y - my) ** 2; sxy += (x - mx) * (y - my) }
  if (!sxx || !syy) return null
  const b = sxy / sxx
  return { a: my - b * mx, b, r: sxy / Math.sqrt(sxx * syy) }
}

/** Las filas en el orden en que se dibujan: las barras, de mayor a menor salvo que se pida otro orden. */
export function filasOrdenadas(tipo: TipoGrafico, orden: string, filas: FilaGrafico[]): FilaGrafico[] {
  const o = orden || (tipo === 'barras' ? 'desc' : 'no')
  if (tipo !== 'barras' || o === 'no') return filas
  const v = (f: FilaGrafico) => (f.hasta ?? f.valores[0] ?? 0)
  return [...filas].sort((a, b) => (o === 'desc' ? v(b) - v(a) : v(a) - v(b)))
}

/** Lo que le falta a la figura (el PDF avisa lo mismo). */
export function avisosGrafico(a: Pick<AtributosGrafico, 'titulo' | 'fuente' | 'datos' | 'tipo'>): string[] {
  const d = leerDatos(a.datos)
  const salida: string[] = []
  if (!a.titulo.trim()) salida.push('Falta el título (va encima de la figura).')
  if (!a.fuente.trim()) salida.push('Falta la fuente (APA 7: toda figura la lleva debajo).')
  if (!d.filas.length) salida.push('Faltan los datos.')
  else if (a.tipo !== 'cronologia' && d.filas.every((f) => f.valores.every((v) => v === null))) salida.push('Faltan las cifras.')
  else if (tipoGrafico(a.tipo) === 'dispersion' && d.filas.filter((f) => f.valores[0] != null && f.valores[1] != null).length < 2) salida.push('La dispersión necesita al menos dos casos con sus dos cifras (x e y).')
  return salida
}

/** Filas pegadas de Excel o de una tabla (tabulador o punto y coma): etiqueta, valor[, valor…]. La primera fila, si no
 *  trae cifras, da los nombres de las series. En la cronología: fecha y hecho. */
export function desdeTexto(texto: string, tipo: TipoGrafico): DatosGrafico {
  const lineas = texto.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).map((l) => l.split(l.includes('\t') ? '\t' : ';').map((c) => c.trim()))
  if (tipo === 'cronologia') return { series: [], filas: lineas.map(([etiqueta = '', ...resto]) => ({ etiqueta, valores: [null], texto: resto.join(' ') })) }
  let series: string[] = []
  if (lineas.length && lineas[0].slice(1).every((c) => numero(c) === null) && lineas[0].length > 1) series = lineas.shift()!.slice(1)
  return { series, filas: lineas.map(([etiqueta = '', ...resto]) => ({ etiqueta, valores: (resto.length ? resto : ['']).map(numero) })) }
}

// --- la vista previa en SVG -----------------------------------------------------------------------------------------

// El diseño de las figuras de Qillqa (2026-12-07, Edison: las figuras ya tienen su diseño, el de Consolidados y el
// Observatorio): la paleta de `qillqa/backend/app/servicios/graficos.py` y del PDF (latex/grafico.py: COLORES), que es la de
// paleta.ts. El azul de acento para la serie principal y lo destacado, tonos apagados para las demás, la tinta en las
// cifras, el gris en ejes y rótulos, la rejilla en hairline y la referencia gris oscura discontinua. Sin el vino del marco.
export const PALETA_GRAFICO = ['#0061D0', '#88888C', '#346F70', '#4A5C7A', '#377245', '#AD4146', '#48484A', '#46679A']
const ACENTO = PALETA_GRAFICO[0]
const ACENTO_CLARO = '#B3D0F1'   // el acento al 30 % (qgserie1!30): el tramo «desde» de un rango
const APAGADO = PALETA_GRAFICO[1] // lo que no se destaca
const EJE = '#66666B'             // cifras y rótulos de los ejes
const REJILLA = '#E5E5EA'
const REFERENCIA = '#515154'
const CIFRA = '#1D1D1F'
const SERIES = PALETA_GRAFICO
const colorSerie = (k: number) => SERIES[k % SERIES.length]
/** El tono del acento de un mapa de calor (p entre 0 y 100, mezclado con blanco, como `qgserie1!p` en el PDF). */
function tonoAcento(p: number): string {
  const [r, g, b] = [0x00, 0x61, 0xD0].map((c) => Math.round(255 - (255 - c) * p / 100))
  return `rgb(${r},${g},${b})`
}
const esc = (t: string) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** El SVG de la vista previa (texto). Ancho fijo de 640: se escala al recuadro. */
export function svgGrafico(atributos: AtributosGrafico): string {
  const a = { ...atributos, tipo: tipoGrafico(atributos.tipo) }
  const d = leerDatos(a.datos)
  const filas = filasOrdenadas(a.tipo, a.ordenar, d.filas)
  if (!filas.length) return ''
  const W = 640
  const p: string[] = []
  let H = 0
  const refs = conReferencias(a.tipo) ? d.referencias ?? [] : []
  const rotRef = (r: ReferenciaGrafico) => esc(r.etiqueta ? `${r.etiqueta}: ${cifra(r.valor, a.unidad)}` : cifra(r.valor, a.unidad))
  const nuevo = svgNuevos(a, d, filas)
  if (nuevo) return envolver(nuevo.p, W, nuevo.H)
  const destacados = filas.some((f) => f.destacado)
  const color = (f: FilaGrafico) => (f.destacado || !destacados ? ACENTO : APAGADO)
  if (a.tipo === 'barras') {
    const vals = [...filas.flatMap((f) => [f.valores[0], f.hasta]), ...refs.map((r) => r.valor)].filter((v): v is number => v !== null && v !== undefined)
    const m = escala(Math.min(0, ...vals, 0), Math.max(0, ...vals, 0))
    const x0 = 210; const ancho = 340
    const u = (v: number) => x0 + ancho * (v - m[0]) / (m[m.length - 1] - m[0])
    let y = 6
    for (const f of filas) {
      const alto = Math.max(30, 15 * Math.ceil(f.etiqueta.length / 30) + 12)
      const yc = y + alto / 2
      p.push(`<text x="${x0 - 8}" y="${yc + 4}" text-anchor="end" font-size="12">${esc(f.etiqueta.length > 60 ? f.etiqueta.slice(0, 58) + '…' : f.etiqueta)}</text>`)
      const v = f.valores[0]
      let fin = u(0); let rot = f.rotulo || 's. d.'
      if (v !== null && f.hasta !== null && f.hasta !== undefined) {
        const [lo, hi] = [Math.min(v, f.hasta), Math.max(v, f.hasta)]
        p.push(`<rect x="${u(0)}" y="${yc - 9}" width="${u(lo) - u(0)}" height="18" fill="${ACENTO_CLARO}"/>`, `<rect x="${u(lo)}" y="${yc - 9}" width="${u(hi) - u(lo)}" height="18" fill="${color(f)}"/>`)
        fin = u(hi); rot = f.rotulo || rango(lo, hi, a.unidad)
      } else if (v !== null) {
        const relleno = f.estimado ? 'url(#rayado)' : color(f)
        p.push(`<rect x="${Math.min(u(0), u(v))}" y="${yc - 9}" width="${Math.abs(u(v) - u(0))}" height="18" fill="${relleno}"${f.estimado ? ` stroke="${ACENTO}" stroke-opacity=".6"` : ''}/>`)
        fin = u(v); rot = f.rotulo || cifra(v, a.unidad)
      }
      p.push(`<text x="${fin + 5}" y="${yc + 4}" font-size="12" fill="${CIFRA}">${esc(rot)}</text>`)
      y += alto
    }
    for (const r of refs) p.push(`<line x1="${u(r.valor)}" y1="0" x2="${u(r.valor)}" y2="${y}" stroke="${REFERENCIA}" stroke-width="1.4" stroke-dasharray="3 2"/><text x="${u(r.valor) + 3}" y="10" font-size="10" font-weight="600" fill="${REFERENCIA}">${rotRef(r)}</text>`)
    p.push(`<line x1="${u(0)}" y1="0" x2="${u(0)}" y2="${y}" stroke="${EJE}"/>`, `<line x1="${x0}" y1="${y}" x2="${x0 + ancho}" y2="${y}" stroke="${EJE}"/>`)
    for (const t of m) p.push(`<text x="${u(t)}" y="${y + 15}" text-anchor="middle" font-size="10" fill="${EJE}">${cifra(t)}</text>`)
    if (a.eje) p.push(`<text x="${x0 + ancho / 2}" y="${y + 32}" text-anchor="middle" font-size="10" fill="${EJE}">${esc(a.eje)}</text>`)
    H = y + 40
  } else if (a.tipo === 'columnas' || a.tipo === 'lineas') {
    const k = Math.max(1, d.series.length, ...filas.map((f) => f.valores.length))
    const vals = [...filas.flatMap((f) => f.valores), ...refs.map((r) => r.valor)].filter((v): v is number => v !== null)
    const m = a.tipo === 'columnas' ? escala(Math.min(0, ...vals, 0), Math.max(0, ...vals, 0)) : escala(Math.min(...vals), Math.max(...vals))
    const arriba = k > 1 ? 40 : 24; const alto = 200; const x0 = 50; const ancho = 560
    const y = (v: number) => arriba + alto - alto * (v - m[0]) / (m[m.length - 1] - m[0])
    const n = filas.length
    if (k > 1) p.push(...leyenda(d.series.length ? d.series : Array.from({ length: k }, (_, i) => `Serie ${i + 1}`), x0, () => a.tipo === 'lineas'))
    if (a.eje) p.push(`<text x="0" y="${arriba - 8}" font-size="10" fill="${EJE}">${esc(a.eje)}</text>`)
    for (const t of m) p.push(`<line x1="${x0}" y1="${y(t)}" x2="${x0 + ancho}" y2="${y(t)}" stroke="${REJILLA}"/><text x="${x0 - 4}" y="${y(t) + 3}" text-anchor="end" font-size="10" fill="${EJE}">${cifra(t)}</text>`)
    const xc = (i: number) => (a.tipo === 'lineas' ? x0 + 20 + (ancho - 80) * (n > 1 ? i / (n - 1) : 0.5) : x0 + ancho * (i + 0.5) / n)
    filas.forEach((f, i) => {
      p.push(`<text x="${xc(i)}" y="${arriba + alto + 15}" text-anchor="middle" font-size="10">${esc(f.etiqueta.slice(0, 18))}</text>`)
      if (a.tipo === 'columnas') {
        const w = (ancho / n) * 0.8 / k
        f.valores.forEach((v, s) => {
          if (v === null) return
          const x = x0 + ancho * i / n + (ancho / n) * 0.1 + s * w
          p.push(`<rect x="${x}" y="${Math.min(y(v), y(0))}" width="${w * 0.92}" height="${Math.abs(y(0) - y(v))}" fill="${k > 1 ? colorSerie(s) : f.estimado ? 'url(#rayado)' : color(f)}"/>`)
          p.push(`<text x="${x + w * 0.46}" y="${y(v) - 3}" text-anchor="middle" font-size="10">${esc(k === 1 && f.rotulo ? f.rotulo : cifra(v, k === 1 ? a.unidad : ''))}</text>`)
        })
      }
    })
    for (const r of refs) p.push(`<line x1="${x0}" y1="${y(r.valor)}" x2="${x0 + ancho}" y2="${y(r.valor)}" stroke="${REFERENCIA}" stroke-width="1.4" stroke-dasharray="3 2"/><text x="${x0 + ancho}" y="${y(r.valor) - 3}" text-anchor="end" font-size="10" font-weight="600" fill="${REFERENCIA}">${rotRef(r)}</text>`)
    if (a.tipo === 'columnas') p.push(`<line x1="${x0}" y1="${y(0)}" x2="${x0 + ancho}" y2="${y(0)}" stroke="${EJE}"/>`)
    else for (let s = 0; s < k; s++) {
      const pts = filas.map((f, i) => (f.valores[s] ?? null) === null ? null : `${xc(i)},${y(f.valores[s] as number)}`)
      let tramo: string[] = []
      for (const q of [...pts, null]) {
        if (q) tramo.push(q)
        else { if (tramo.length > 1) p.push(`<polyline points="${tramo.join(' ')}" fill="none" stroke="${colorSerie(s)}" stroke-width="2"/>`); tramo = [] }
      }
      pts.forEach((q) => { if (q) { const [cx, cy] = q.split(','); p.push(`<circle cx="${cx}" cy="${cy}" r="2.5" fill="${colorSerie(s)}"/>`) } })
    }
    H = arriba + alto + 26
  } else {
    let y = 12
    let ultimoPunto = y + 4
    filas.forEach((f) => {
      const c = f.destacado ? ACENTO : EJE
      // El hecho, partido en renglones de unas 75 letras (el PDF lo parte solo; el SVG no).
      const renglones: string[] = []
      for (const palabra of (f.texto || '').split(/\s+/).filter(Boolean)) {
        const ultimo = renglones[renglones.length - 1]
        if (ultimo !== undefined && (ultimo + ' ' + palabra).length <= 75) renglones[renglones.length - 1] = ultimo + ' ' + palabra
        else renglones.push(palabra)
      }
      ultimoPunto = y + 4
      p.push(`<circle cx="110" cy="${y + 4}" r="7" fill="${c}"/><text x="94" y="${y + 9}" text-anchor="end" font-size="12" font-weight="700" fill="${c}">${esc(f.etiqueta)}</text>`)
      p.push(`<text x="128" y="${y + 9}" font-size="12">${renglones.map((r, i) => `<tspan x="128" dy="${i ? 15 : 0}">${esc(r)}</tspan>`).join('')}</text>`)
      y += 15 * Math.max(1, renglones.length) + 16
    })
    p.unshift(`<line x1="110" y1="16" x2="110" y2="${ultimoPunto}" stroke="${REJILLA}" stroke-width="2"/>`)
    H = y
  }
  return envolver(p, W, H)
}

function envolver(p: string[], W: number, H: number): string {
  const defs = `<defs><pattern id="rayado" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#E6EFFA"/><line x1="0" y1="0" x2="0" y2="6" stroke="${ACENTO}" stroke-opacity=".6" stroke-width="1.5"/></pattern></defs>`
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="100%" font-family="Inter, 'Noto Sans', system-ui, sans-serif" fill="${CIFRA}">${defs}${p.join('')}</svg>`
}

/** La leyenda en renglones de arriba: cada casilla mide lo que pide el nombre más largo. */
function leyenda(series: string[], x0: number, enLinea: (i: number) => boolean = () => false): string[] {
  const salto = Math.max(110, 22 + 7 * Math.max(...series.map((s) => s.length)))
  const porRenglon = Math.max(1, Math.floor((620 - x0) / salto))
  return series.map((s, i) => {
    const x = x0 + salto * (i % porRenglon); const y = 6 + 16 * Math.floor(i / porRenglon)
    // Como Consolidados: un cuadrito para la serie en barras y un trazo corto para la que va en línea.
    const marca = enLinea(i)
      ? `<line x1="${x - 1}" y1="${y + 5}" x2="${x + 11}" y2="${y + 5}" stroke="${colorSerie(i)}" stroke-width="2.4"/>`
      : `<rect x="${x}" y="${y}" width="10" height="10" fill="${colorSerie(i)}"/>`
    return `${marca}<text x="${x + 14}" y="${y + 9}" font-size="11" fill="${EJE}">${esc(s)}</text>`
  })
}

/** Los tipos que llegaron de Consolidados y del Observatorio (2026-12-07); los demás, null (los dibuja svgGrafico). */
function svgNuevos(a: AtributosGrafico, d: DatosGrafico, filas: FilaGrafico[]): { p: string[]; H: number } | null {
  const p: string[] = []
  const n = filas.length
  const k = Math.max(1, d.series.length, ...filas.map((f) => f.valores.length))
  const nombres = d.series.length ? d.series : Array.from({ length: k }, (_, i) => `Serie ${i + 1}`)
  const refs = conReferencias(a.tipo) ? d.referencias ?? [] : []
  const rotRef = (r: ReferenciaGrafico) => esc(r.etiqueta ? `${r.etiqueta}: ${cifra(r.valor, a.unidad)}` : cifra(r.valor, a.unidad))
  const lineaRef = (y: (v: number) => number, x0: number, x1: number) => refs.map((r) => `<line x1="${x0}" y1="${y(r.valor)}" x2="${x1}" y2="${y(r.valor)}" stroke="${REFERENCIA}" stroke-width="1.4" stroke-dasharray="3 2"/><text x="${x1}" y="${y(r.valor) - 3}" text-anchor="end" font-size="10" font-weight="600" fill="${REFERENCIA}">${rotRef(r)}</text>`)
  const ejeY = (m: number[], y: (v: number) => number, x: number, x1: number, ancla = 'end') => m.map((t) => `<line x1="${x}" y1="${y(t)}" x2="${x1}" y2="${y(t)}" stroke="${REJILLA}"/><text x="${ancla === 'end' ? x - 4 : x1 + 4}" y="${y(t) + 3}" text-anchor="${ancla}" font-size="10" fill="${EJE}">${cifra(t)}</text>`)
  const arriba = k > 1 ? 24 + 16 * Math.ceil(k / 4) : 24
  const alto = 200

  if (a.tipo === 'columnas_apiladas') {
    const pos = filas.map((f) => f.valores.reduce<number>((s, v) => s + (v !== null && v > 0 ? v : 0), 0))
    const neg = filas.map((f) => f.valores.reduce<number>((s, v) => s + (v !== null && v < 0 ? v : 0), 0))
    const m = escala(Math.min(0, ...neg, ...refs.map((r) => r.valor)), Math.max(0, ...pos, ...refs.map((r) => r.valor)))
    const x0 = 50; const ancho = 560
    const y = (v: number) => arriba + alto - alto * (v - m[0]) / (m[m.length - 1] - m[0])
    if (k > 1) p.push(...leyenda(nombres, x0))
    p.push(...ejeY(m, y, x0, x0 + ancho))
    filas.forEach((f, i) => {
      const w = (ancho / n) * 0.6; const x = x0 + ancho * (i + 0.5) / n - w / 2
      let sp = 0; let sn = 0
      f.valores.forEach((v, s) => {
        if (v === null || v === 0) return
        const base = v > 0 ? sp : sn; const cima = base + v
        p.push(`<rect x="${x}" y="${Math.min(y(base), y(cima))}" width="${w}" height="${Math.abs(y(cima) - y(base))}" fill="${colorSerie(s)}" stroke="#fff"/>`)
        if (Math.abs(y(cima) - y(base)) > 14) p.push(`<text x="${x + w / 2}" y="${y((base + cima) / 2) + 3}" text-anchor="middle" font-size="9" fill="#fff">${cifra(v)}</text>`)
        if (v > 0) sp = cima; else sn = cima
      })
      const total = f.valores.reduce<number>((s, v) => s + (v ?? 0), 0)
      p.push(`<text x="${x + w / 2}" y="${y(sp) - 3}" text-anchor="middle" font-size="10">${esc(f.rotulo || cifra(total, a.unidad))}</text>`)
      p.push(`<text x="${x + w / 2}" y="${arriba + alto + 15}" text-anchor="middle" font-size="10">${esc(f.etiqueta.slice(0, 18))}</text>`)
    })
    p.push(`<line x1="${x0}" y1="${y(0)}" x2="${x0 + ancho}" y2="${y(0)}" stroke="${EJE}"/>`, ...lineaRef(y, x0, x0 + ancho))
    if (a.eje) p.push(`<text x="0" y="${arriba - 6}" font-size="10" fill="${EJE}">${esc(a.eje)}</text>`)
    return { p, H: arriba + alto + 26 }
  }

  if (a.tipo === 'area') {
    const acum: number[][] = [filas.map(() => 0)]
    for (let s = 0; s < k; s++) acum.push(filas.map((f, i) => acum[s][i] + Math.max(0, f.valores[s] ?? 0)))
    const m = escala(0, Math.max(0, ...acum[k], ...refs.map((r) => r.valor)))
    const x0 = 50; const x1 = 520
    const y = (v: number) => 24 + alto - alto * (v - m[0]) / (m[m.length - 1] - m[0])
    const x = (i: number) => x0 + (x1 - x0) * (n > 1 ? i / (n - 1) : 0.5)
    p.push(...ejeY(m, y, x0, x1))
    for (let s = 0; s < k; s++) {
      const borde = filas.map((_, i) => `${x(i)},${y(acum[s + 1][i])}`)
      const regreso = filas.map((_, i) => `${x(i)},${y(acum[s][i])}`).reverse()
      p.push(`<polygon points="${[...borde, ...regreso].join(' ')}" fill="${colorSerie(s)}" fill-opacity=".82"/><polyline points="${borde.join(' ')}" fill="none" stroke="${colorSerie(s)}" stroke-width="1.5"/>`)
      const medio = (acum[s + 1][n - 1] + acum[s][n - 1]) / 2
      p.push(`<text x="${x1 + 5}" y="${y(medio) + 4}" font-size="10" font-weight="700" fill="${colorSerie(s)}">${esc((k > 1 ? nombres[s] + ': ' : '') + cifra(filas[n - 1].valores[s] ?? null, a.unidad))}</text>`)
    }
    filas.forEach((f, i) => p.push(`<text x="${x(i)}" y="${24 + alto + 15}" text-anchor="middle" font-size="10">${esc(f.etiqueta.slice(0, 12))}</text>`))
    p.push(...lineaRef(y, x0, x1))
    if (a.eje) p.push(`<text x="0" y="16" font-size="10" fill="${EJE}">${esc(a.eje)}</text>`)
    return { p, H: 24 + alto + 26 }
  }

  if (a.tipo === 'combinado') {
    const v1 = filas.map((f) => f.valores[0]).filter((v): v is number => v !== null)
    const v2 = filas.flatMap((f) => f.valores.slice(1)).filter((v): v is number => v !== null)
    const doble = Boolean(d.eje2) && v2.length > 0
    const rv = refs.map((r) => r.valor)
    const m1 = doble ? escala(Math.min(0, ...v1, ...rv), Math.max(0, ...v1, ...rv)) : escala(Math.min(0, ...v1, ...v2, ...rv), Math.max(0, ...v1, ...v2, ...rv))
    const m2 = doble ? escala(Math.min(0, ...v2), Math.max(0, ...v2)) : m1
    const x0 = 50; const x1 = doble ? 580 : 610
    const y1 = (v: number) => arriba + alto - alto * (v - m1[0]) / (m1[m1.length - 1] - m1[0])
    const y2 = (v: number) => arriba + alto - alto * (v - m2[0]) / (m2[m2.length - 1] - m2[0])
    const xc = (i: number) => x0 + (x1 - x0) * (i + 0.5) / n
    if (k > 1) p.push(...leyenda(nombres, x0, (i) => i > 0))
    p.push(...ejeY(m1, y1, x0, x1))
    if (doble) {
      p.push(...m2.map((t) => `<text x="${x1 + 4}" y="${y2(t) + 3}" font-size="10" fill="${EJE}">${cifra(t)}</text>`))
      p.push(`<text x="${W_SVG}" y="${arriba - 6}" text-anchor="end" font-size="10" fill="${EJE}">${esc(d.eje2 ?? '')}</text>`)
    }
    filas.forEach((f, i) => {
      const v = f.valores[0]; const w = (x1 - x0) / n * 0.6
      if (v !== null) p.push(`<rect x="${xc(i) - w / 2}" y="${Math.min(y1(v), y1(0))}" width="${w}" height="${Math.abs(y1(0) - y1(v))}" fill="${colorSerie(0)}"/>${k > 1 && Math.abs(y1(0) - y1(v)) > 22 ? `<text x="${xc(i)}" y="${y1(v) + (v >= 0 ? 12 : -5)}" text-anchor="middle" font-size="9" fill="#fff">${cifra(v)}</text>` : `<text x="${xc(i)}" y="${y1(v) - 3}" text-anchor="middle" font-size="9">${cifra(v)}</text>`}`)
      p.push(`<text x="${xc(i)}" y="${arriba + alto + 15}" text-anchor="middle" font-size="10" fill="${EJE}">${esc(f.etiqueta.slice(0, 12))}</text>`)
    })
    for (let s = 1; s < k; s++) {
      const y = doble ? y2 : y1
      const pts = filas.map((f, i) => (f.valores[s] ?? null) === null ? null : [xc(i), y(f.valores[s] as number)] as const)
      let tramo: string[] = []
      for (const q of [...pts, null]) {
        if (q) tramo.push(`${q[0]},${q[1]}`)
        else { if (tramo.length > 1) p.push(`<polyline points="${tramo.join(' ')}" fill="none" stroke="${colorSerie(s)}" stroke-width="2.2"/>`); tramo = [] }
      }
      pts.forEach((q) => { if (q) p.push(`<circle cx="${q[0]}" cy="${q[1]}" r="3" fill="${colorSerie(s)}" stroke="#fff"/>`) })
      const u = [...pts].reverse().find(Boolean)
      const iu = pts.lastIndexOf(u ?? null)
      if (u) p.push(`<text x="${u[0] + (x1 - x0) / n * 0.3 + 3}" y="${u[1] + 4}" font-size="10" font-weight="700" fill="${colorSerie(s)}">${cifra(filas[iu].valores[s] ?? null)}</text>`)
    }
    p.push(`<line x1="${x0}" y1="${y1(0)}" x2="${x1}" y2="${y1(0)}" stroke="${EJE}"/>`, ...lineaRef(y1, x0, x1))
    if (a.eje) p.push(`<text x="0" y="${arriba - 6}" font-size="10" fill="${EJE}">${esc(a.eje)}</text>`)
    return { p, H: arriba + alto + 26 }
  }

  if (a.tipo === 'dispersion') {
    const casos = filas.filter((f) => f.valores[0] != null && f.valores[1] != null)
    if (!casos.length) return { p: ['<text x="320" y="20" text-anchor="middle" font-size="12">Escriba x e y de cada caso.</text>'], H: 30 }
    const xs = casos.map((f) => f.valores[0] as number); const ys = casos.map((f) => f.valores[1] as number)
    const mx = escala(Math.min(...xs), Math.max(...xs)); const my = escala(Math.min(...ys), Math.max(...ys))
    const x0 = 60; const x1 = 610; const alto2 = 240
    const x = (v: number) => x0 + (x1 - x0) * (v - mx[0]) / (mx[mx.length - 1] - mx[0])
    const y = (v: number) => 24 + alto2 - alto2 * (v - my[0]) / (my[my.length - 1] - my[0])
    p.push(...ejeY(my, y, x0, x1))
    p.push(...mx.map((t) => `<line x1="${x(t)}" y1="24" x2="${x(t)}" y2="${24 + alto2}" stroke="${REJILLA}"/><text x="${x(t)}" y="${24 + alto2 + 14}" text-anchor="middle" font-size="10" fill="${EJE}">${cifra(t)}</text>`))
    if (d.tendencia) {
      const aj = ajuste(casos.map((f) => [f.valores[0] as number, f.valores[1] as number]))
      if (aj) {
        const [xa, xb] = [mx[0], mx[mx.length - 1]]
        p.push(`<clipPath id="marco-dispersion"><rect x="${x0}" y="24" width="${x1 - x0}" height="${alto2}"/></clipPath><line clip-path="url(#marco-dispersion)" x1="${x(xa)}" y1="${y(aj.a + aj.b * xa)}" x2="${x(xb)}" y2="${y(aj.a + aj.b * xb)}" stroke="${REFERENCIA}" stroke-dasharray="3 2" stroke-width="1.4"/>`)
        p.push(`<text x="${x1}" y="36" text-anchor="end" font-size="11" fill="${EJE}">r = ${cifra(Math.round(aj.r * 100) / 100)}</text>`)
      }
    }
    const destacados = casos.some((f) => f.destacado)
    for (const f of casos) {
      const px = x(f.valores[0] as number); const py = y(f.valores[1] as number)
      p.push(`<circle cx="${px}" cy="${py}" r="4.5" fill="${f.destacado || !destacados ? ACENTO : APAGADO}" fill-opacity=".85"/>`)
      if (f.etiqueta && (f.destacado || (!destacados && casos.length <= 15))) p.push(`<text x="${px + 7}" y="${py + 4}" font-size="10" font-weight="${f.destacado ? 700 : 400}">${esc(f.etiqueta)}</text>`)
    }
    p.push(`<text x="${(x0 + x1) / 2}" y="${24 + alto2 + 32}" text-anchor="middle" font-size="11" fill="${EJE}">${esc(nombres[0] ?? 'X')}</text><text x="0" y="14" font-size="11" fill="${EJE}">${esc(nombres[1] ?? 'Y')}</text>`)
    return { p, H: 24 + alto2 + 40 }
  }

  if (a.tipo === 'pendiente') {
    const casos = filas.filter((f) => f.valores[0] != null && f.valores[1] != null)
    const vals = casos.flatMap((f) => [f.valores[0] as number, f.valores[1] as number])
    if (!vals.length) return { p: ['<text x="320" y="20" text-anchor="middle" font-size="12">Escriba las dos cifras de cada categoría.</text>'], H: 30 }
    const m = escala(Math.min(...vals), Math.max(...vals))
    const alto2 = 240; const xa = 250; const xb = 430
    const y = (v: number) => 30 + alto2 - alto2 * (v - m[0]) / (m[m.length - 1] - m[0])
    const separar = (alturas: number[]) => {
      const orden = alturas.map((_, i) => i).sort((i, j) => alturas[j] - alturas[i])
      const salida = [...alturas]
      for (let j = 1; j < orden.length; j++) salida[orden[j]] = Math.min(salida[orden[j]], salida[orden[j - 1]] - 13)
      return salida
    }
    const izq = separar(casos.map((f) => y(f.valores[0] as number))); const der = separar(casos.map((f) => y(f.valores[1] as number)))
    const destacados = casos.some((f) => f.destacado)
    p.push(`<text x="${xa}" y="14" text-anchor="middle" font-size="11" font-weight="700">${esc(nombres[0] ?? 'Antes')}</text><text x="${xb}" y="14" text-anchor="middle" font-size="11" font-weight="700">${esc(nombres[1] ?? 'Después')}</text>`)
    p.push(`<line x1="${xa}" y1="24" x2="${xa}" y2="${30 + alto2}" stroke="${REJILLA}"/><line x1="${xb}" y1="24" x2="${xb}" y2="${30 + alto2}" stroke="${REJILLA}"/>`)
    casos.forEach((f, i) => {
      const va = f.valores[0] as number; const vb = f.valores[1] as number
      const c = destacados ? (f.destacado ? ACENTO : APAGADO) : vb >= va ? ACENTO : APAGADO
      p.push(`<line x1="${xa}" y1="${y(va)}" x2="${xb}" y2="${y(vb)}" stroke="${c}" stroke-width="${f.destacado ? 2.6 : 1.8}"/><circle cx="${xa}" cy="${y(va)}" r="3" fill="${c}"/><circle cx="${xb}" cy="${y(vb)}" r="3" fill="${c}"/>`)
      p.push(`<text x="${xa - 6}" y="${izq[i] + 4}" text-anchor="end" font-size="10" fill="${c}">${esc(f.etiqueta)} ${cifra(va)}</text><text x="${xb + 6}" y="${der[i] + 4}" font-size="10" font-weight="700" fill="${c}">${cifra(vb, a.unidad)}</text>`)
    })
    return { p, H: 30 + alto2 + 16 }
  }

  if (a.tipo === 'calor') {
    const vals = filas.flatMap((f) => f.valores).filter((v): v is number => v !== null)
    const lo = vals.length ? Math.min(...vals) : 0; const hi = vals.length ? Math.max(...vals) : 1
    const tono = (v: number) => 8 + 82 * (hi > lo ? (v - lo) / (hi - lo) : 0.5)
    const x0 = 180; const ancho = (630 - x0) / k; const alto3 = 26
    nombres.forEach((s, j) => p.push(`<text x="${x0 + ancho * (j + 0.5)}" y="14" text-anchor="middle" font-size="10" font-weight="700">${esc(s.slice(0, 14))}</text>`))
    filas.forEach((f, i) => {
      const y = 20 + alto3 * i
      p.push(`<text x="${x0 - 6}" y="${y + alto3 / 2 + 4}" text-anchor="end" font-size="11" font-weight="${f.destacado ? 700 : 400}">${esc(f.etiqueta.slice(0, 28))}</text>`)
      for (let j = 0; j < k; j++) {
        const v = f.valores[j] ?? null
        const t = v === null ? 0 : tono(v)
        p.push(`<rect x="${x0 + ancho * j}" y="${y}" width="${ancho}" height="${alto3}" fill="${v === null ? '#F2F2F4' : tonoAcento(t)}" stroke="#fff" stroke-width="2"/>`)
        p.push(`<text x="${x0 + ancho * (j + 0.5)}" y="${y + alto3 / 2 + 4}" text-anchor="middle" font-size="10" fill="${v !== null && t > 52 ? '#fff' : CIFRA}">${v === null ? 's. d.' : cifra(v)}</text>`)
      }
    })
    const yp = 20 + alto3 * n + 10
    p.push(`<text x="${x0 + 46}" y="${yp + 9}" text-anchor="end" font-size="10" fill="${EJE}">${cifra(lo, a.unidad)}</text>`)
    for (let j = 0; j < 10; j++) p.push(`<rect x="${x0 + 50 + 12 * j}" y="${yp}" width="12" height="12" fill="${tonoAcento(8 + 82 * j / 9)}"/>`)
    p.push(`<text x="${x0 + 174}" y="${yp + 9}" font-size="10" fill="${EJE}">${cifra(hi, a.unidad)}</text>`)
    if (a.eje) p.push(`<text x="${x0 + 240}" y="${yp + 9}" font-size="10" fill="${EJE}">${esc(a.eje)}</text>`)
    return { p, H: yp + 20 }
  }
  return null
}

const W_SVG = 640
