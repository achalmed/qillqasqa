/**
 * UNIR lo que otra persona guardó con lo que esta pestaña tiene escrito (2026-11-11), para el informe de la Semana: el
 * servidor responde 409 si alguien guardó después de abrir la pestaña, y entonces se une a tres bandas, campo por campo:
 *
 *   - lo que solo cambió la otra persona entra a la pestaña;
 *   - lo que solo cambió esta pestaña se queda y se guarda;
 *   - lo que cambiaron las dos de distinta forma es un CHOQUE: se queda lo de la pestaña hasta que la persona elija.
 *
 * Las crónicas (`dias`) se unen por día y por campo, y los textos con partes (`cita_cierre`) por parte: dos personas que
 * escriben días distintos no chocan. Puro: lo prueban web/pruebas/unionInforme.test.ts.
 */
export type Datos = Record<string, unknown>
/** Dónde está un choque: ['resumen'], ['cita_cierre', 'autor'] o ['dias', '2026-10-12', 'relato']. */
export type Ruta = string[]

const igual = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null)
const esObjeto = (v: unknown): v is Datos => typeof v === 'object' && v !== null && !Array.isArray(v)
const claves = (...ds: Datos[]) => [...new Set(ds.flatMap((d) => Object.keys(d)))]

function unirObjetos(mio: Datos, base: Datos, suyo: Datos, ruta: Ruta, choques: Ruta[]): Datos {
  const unido: Datos = {}
  for (const k of claves(mio, base, suyo)) {
    const m = mio[k], b = base[k], s = suyo[k]
    if (k === 'dias' && ruta.length === 0 && (Array.isArray(m) || Array.isArray(s))) {
      unido[k] = unirDias(m, b, s, choques)
      continue
    }
    const cambioMio = !igual(m, b)
    const cambioSuyo = !igual(s, b)
    if (!cambioSuyo || igual(m, s)) unido[k] = m
    else if (!cambioMio) unido[k] = s
    else if (esObjeto(m) && esObjeto(s)) unido[k] = unirObjetos(m, esObjeto(b) ? b : {}, s, [...ruta, k], choques)
    else {
      choques.push([...ruta, k])
      unido[k] = m
    }
    if (unido[k] === undefined) delete unido[k]
  }
  return unido
}

type Cronica = Datos & { fecha?: unknown }
const porFecha = (v: unknown): Map<string, Cronica> =>
  new Map(((Array.isArray(v) ? v : []) as Cronica[]).filter(esObjeto).map((c) => [String(c.fecha ?? ''), c]))

function unirDias(mio: unknown, base: unknown, suyo: unknown, choques: Ruta[]): Cronica[] {
  const [m, b, s] = [porFecha(mio), porFecha(base), porFecha(suyo)]
  const fechas = [...new Set([...m.keys(), ...b.keys(), ...s.keys()])].sort()
  const salida: Cronica[] = []
  for (const f of fechas) {
    const cm = m.get(f), cb = b.get(f), cs = s.get(f)
    // Un día que una de las dos quitó y la otra no tocó, se va; si la otra lo cambió, se queda.
    if (!cm && !cs) continue
    if (!cm) { if (!igual(cs, cb)) salida.push(cs!); continue }
    if (!cs) { if (!igual(cm, cb)) salida.push(cm); continue }
    salida.push(unirObjetos(cm, cb ?? {}, cs, ['dias', f], choques) as Cronica)
  }
  return salida
}

/** La unión a tres bandas: `base` es lo que la pestaña leyó del servidor; `suyo`, lo que hay ahora. */
export function unir(mio: Datos, base: Datos, suyo: Datos): { unido: Datos; choques: Ruta[] } {
  const choques: Ruta[] = []
  return { unido: unirObjetos(mio, base, suyo, [], choques), choques }
}

/** El valor en una ruta (para «Traer lo suyo» en un choque). */
export function leer(d: Datos, ruta: Ruta): unknown {
  if (ruta[0] === 'dias' && ruta.length === 3) return porFecha(d.dias).get(ruta[1])?.[ruta[2]]
  return ruta.reduce<unknown>((v, k) => (esObjeto(v) ? v[k] : undefined), d)
}

/** Pone `valor` en la ruta, sin tocar lo demás. */
export function poner(d: Datos, ruta: Ruta, valor: unknown): Datos {
  if (ruta[0] === 'dias' && ruta.length === 3) {
    const dias = ((Array.isArray(d.dias) ? d.dias : []) as Cronica[]).map((c) => (String(c.fecha ?? '') === ruta[1] ? { ...c, [ruta[2]]: valor } : c))
    return { ...d, dias }
  }
  const [k, ...resto] = ruta
  if (!resto.length) return { ...d, [k]: valor }
  return { ...d, [k]: poner(esObjeto(d[k]) ? (d[k] as Datos) : {}, resto, valor) }
}
