/**
 * GRÁFICO ESTADÍSTICO del texto: la lógica pura que comparten el nodo del editor (extensiones/Grafico.ts), el diálogo
 * (componentes/BotonGrafico.tsx) y sus pruebas (2026-11-18). Es la MISMA regla que el PDF (qillqasqa/latex/grafico.py):
 * barras desde cero y de mayor a menor, cifras en español, rango claro-oscuro, lo estimado rayado y el acento solo en lo
 * destacado. La vista previa es un SVG sencillo: el dibujo que se firma es el del PDF.
 */

export type TipoGrafico = 'barras' | 'columnas' | 'lineas' | 'cronologia'
export const TIPOS_GRAFICO: { valor: TipoGrafico; texto: string; ayuda: string }[] = [
  { valor: 'barras', texto: 'Barras horizontales', ayuda: 'Comparar categorías con nombres largos (departamentos, fuentes).' },
  { valor: 'columnas', texto: 'Columnas', ayuda: 'Comparar pocos grupos, o varias series por grupo.' },
  { valor: 'lineas', texto: 'Líneas', ayuda: 'Una o varias series en el tiempo (años, meses).' },
  { valor: 'cronologia', texto: 'Cronología', ayuda: 'Hitos con su fecha, en una línea de tiempo.' },
]

export interface FilaGrafico {
  etiqueta: string
  valores: (number | null)[]
  hasta?: number | null
  rotulo?: string
  texto?: string
  destacado?: boolean
  estimado?: boolean
}

export interface DatosGrafico {
  series: string[]
  filas: FilaGrafico[]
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
  const o = (crudo && typeof crudo === 'object' ? crudo : {}) as { series?: unknown; filas?: unknown }
  const series = Array.isArray(o.series) ? o.series.map(String).filter((s) => s.trim()).slice(0, 4) : []
  const filas: FilaGrafico[] = (Array.isArray(o.filas) ? o.filas : []).slice(0, 60).filter((f) => f && typeof f === 'object').map((f: Record<string, unknown>) => ({
    etiqueta: String(f.etiqueta ?? ''),
    valores: (Array.isArray(f.valores) ? f.valores : [f.valor]).slice(0, 4).map(numero),
    hasta: numero(f.hasta),
    rotulo: String(f.rotulo ?? ''),
    texto: String(f.texto ?? ''),
    destacado: Boolean(f.destacado),
    estimado: Boolean(f.estimado),
  }))
  return { series, filas }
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

const VINO = '#8A0F27'
const VINO_CLARO = '#EFB0B9'
const GRIS = '#A99E92'
const TINTA = '#6E655D'
const SERIES = [VINO, '#A67B10', TINTA, VINO_CLARO]
const esc = (t: string) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** El SVG de la vista previa (texto). Ancho fijo de 640: se escala al recuadro. */
export function svgGrafico(a: AtributosGrafico): string {
  const d = leerDatos(a.datos)
  const filas = filasOrdenadas(a.tipo, a.ordenar, d.filas)
  if (!filas.length) return ''
  const W = 640
  const p: string[] = []
  let H = 0
  const destacados = filas.some((f) => f.destacado)
  const color = (f: FilaGrafico) => (f.destacado || !destacados ? VINO : GRIS)
  if (a.tipo === 'barras') {
    const vals = filas.flatMap((f) => [f.valores[0], f.hasta]).filter((v): v is number => v !== null && v !== undefined)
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
        p.push(`<rect x="${u(0)}" y="${yc - 9}" width="${u(lo) - u(0)}" height="18" fill="${VINO_CLARO}"/>`, `<rect x="${u(lo)}" y="${yc - 9}" width="${u(hi) - u(lo)}" height="18" fill="${color(f)}"/>`)
        fin = u(hi); rot = f.rotulo || rango(lo, hi, a.unidad)
      } else if (v !== null) {
        const relleno = f.estimado ? 'url(#rayado)' : color(f)
        p.push(`<rect x="${Math.min(u(0), u(v))}" y="${yc - 9}" width="${Math.abs(u(v) - u(0))}" height="18" fill="${relleno}"${f.estimado ? ` stroke="${VINO}" stroke-opacity=".6"` : ''}/>`)
        fin = u(v); rot = f.rotulo || cifra(v, a.unidad)
      }
      p.push(`<text x="${fin + 5}" y="${yc + 4}" font-size="12" font-weight="700">${esc(rot)}</text>`)
      y += alto
    }
    p.push(`<line x1="${u(0)}" y1="0" x2="${u(0)}" y2="${y}" stroke="${TINTA}"/>`, `<line x1="${x0}" y1="${y}" x2="${x0 + ancho}" y2="${y}" stroke="${TINTA}"/>`)
    for (const t of m) p.push(`<text x="${u(t)}" y="${y + 15}" text-anchor="middle" font-size="10" fill="${TINTA}">${cifra(t)}</text>`)
    if (a.eje) p.push(`<text x="${x0 + ancho / 2}" y="${y + 32}" text-anchor="middle" font-size="10" fill="${TINTA}">${esc(a.eje)}</text>`)
    H = y + 40
  } else if (a.tipo === 'columnas' || a.tipo === 'lineas') {
    const k = Math.max(1, d.series.length, ...filas.map((f) => f.valores.length))
    const vals = filas.flatMap((f) => f.valores).filter((v): v is number => v !== null)
    const m = a.tipo === 'columnas' ? escala(Math.min(0, ...vals, 0), Math.max(0, ...vals, 0)) : escala(Math.min(...vals), Math.max(...vals))
    const arriba = k > 1 ? 40 : 24; const alto = 200; const x0 = 50; const ancho = 560
    const y = (v: number) => arriba + alto - alto * (v - m[0]) / (m[m.length - 1] - m[0])
    const n = filas.length
    if (k > 1) (d.series.length ? d.series : Array.from({ length: k }, (_, i) => `Serie ${i + 1}`)).forEach((s, i) => p.push(`<rect x="${x0 + i * 130}" y="6" width="10" height="10" fill="${SERIES[i]}"/><text x="${x0 + i * 130 + 14}" y="15" font-size="11">${esc(s)}</text>`))
    if (a.eje) p.push(`<text x="0" y="${arriba - 8}" font-size="10" fill="${TINTA}">${esc(a.eje)}</text>`)
    if (a.tipo === 'lineas') for (const t of m) p.push(`<line x1="${x0}" y1="${y(t)}" x2="${x0 + ancho}" y2="${y(t)}" stroke="#0001"/><text x="${x0 - 4}" y="${y(t) + 3}" text-anchor="end" font-size="10" fill="${TINTA}">${cifra(t)}</text>`)
    const xc = (i: number) => (a.tipo === 'lineas' ? x0 + 20 + (ancho - 80) * (n > 1 ? i / (n - 1) : 0.5) : x0 + ancho * (i + 0.5) / n)
    filas.forEach((f, i) => {
      p.push(`<text x="${xc(i)}" y="${arriba + alto + 15}" text-anchor="middle" font-size="10">${esc(f.etiqueta.slice(0, 18))}</text>`)
      if (a.tipo === 'columnas') {
        const w = (ancho / n) * 0.8 / k
        f.valores.forEach((v, s) => {
          if (v === null) return
          const x = x0 + ancho * i / n + (ancho / n) * 0.1 + s * w
          p.push(`<rect x="${x}" y="${Math.min(y(v), y(0))}" width="${w * 0.92}" height="${Math.abs(y(0) - y(v))}" fill="${k > 1 ? SERIES[s] : f.estimado ? 'url(#rayado)' : color(f)}"/>`)
          p.push(`<text x="${x + w * 0.46}" y="${y(v) - 3}" text-anchor="middle" font-size="10" font-weight="${k > 1 ? 400 : 700}">${esc(k === 1 && f.rotulo ? f.rotulo : cifra(v, k === 1 ? a.unidad : ''))}</text>`)
        })
      }
    })
    if (a.tipo === 'columnas') p.push(`<line x1="${x0}" y1="${y(0)}" x2="${x0 + ancho}" y2="${y(0)}" stroke="${TINTA}"/>`)
    else for (let s = 0; s < k; s++) {
      const pts = filas.map((f, i) => (f.valores[s] ?? null) === null ? null : `${xc(i)},${y(f.valores[s] as number)}`)
      let tramo: string[] = []
      for (const q of [...pts, null]) {
        if (q) tramo.push(q)
        else { if (tramo.length > 1) p.push(`<polyline points="${tramo.join(' ')}" fill="none" stroke="${SERIES[s]}" stroke-width="2"/>`); tramo = [] }
      }
      pts.forEach((q) => { if (q) { const [cx, cy] = q.split(','); p.push(`<circle cx="${cx}" cy="${cy}" r="2.5" fill="${SERIES[s]}"/>`) } })
    }
    H = arriba + alto + 26
  } else {
    let y = 12
    let ultimoPunto = y + 4
    filas.forEach((f) => {
      const c = f.destacado ? VINO : TINTA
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
    p.unshift(`<line x1="110" y1="16" x2="110" y2="${ultimoPunto}" stroke="${TINTA}" stroke-width="2"/>`)
    H = y
  }
  const defs = `<defs><pattern id="rayado" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#F6D8DC"/><line x1="0" y1="0" x2="0" y2="6" stroke="${VINO}" stroke-opacity=".6" stroke-width="1.5"/></pattern></defs>`
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="100%" font-family="serif" fill="#241F1C">${defs}${p.join('')}</svg>`
}
