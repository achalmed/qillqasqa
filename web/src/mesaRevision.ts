/**
 * La Mesa de revisión (2026-12-15): lo puro. Qué piezas tiene cada documento para mirarlas (el PDF, el firmado, lo que
 * cambió, sus cargos, los recibidos a que responde y los eventos de la agenda), cómo se lee el cotejo y cómo se
 * reparten las columnas. La pantalla está en componentes/MesaRevision.tsx; los datos, en GET /api/documentos/{id}/revision
 * (servicios/cotejo.py).
 */

export type EstadoPunto = 'bien' | 'revisar' | 'falta' | 'no_aplica'

export interface PuntoCotejo {
  clave: string
  titulo: string
  estado: EstadoPunto
  detalle: string
}

export interface EventoRevision {
  id: number
  titulo: string
  estado: string
  inicio: string
  fin: string
  todo_el_dia: boolean
  lugar: string
  modalidad: string
  documentos: number[]
}

export interface RecibidoRevision {
  id: number
  registro: string
  documento: string
  asunto: string
  remitente: string
  remitente_cargo: string
  fecha: string
  vinculo: string
  pdf: string
  enlace: string
}

export interface Revision {
  documento: { id: number; numero_completo: string; tipo_nombre: string; asunto: string; estado: string; destinatario: string; tiene_pdf: boolean }
  firmado_id: number | null
  firmas: { firmante: string; hora: string; valida: boolean; total: boolean; validacion: string }[]
  cotejo_firmado: { estado: 'igual' | 'distinto' | 'sin_cotejo'; motivo: string; faltan: string[]; sobran: string[] } | null
  recepciones: { id: number; etiqueta: string; fecha: string }[]
  recibidos: RecibidoRevision[]
  eventos: EventoRevision[]
  versiones: number
  puntos: PuntoCotejo[]
  resumen: EstadoPunto
}

/** Una pieza que se puede mirar en una columna. `pdf`: la ruta de la API; sin ella, la vista es de la pantalla. */
export interface Pieza {
  clave: string
  texto: string
  grupo: 'documento' | 'relacionado'
  pdf?: string
}

const VINCULO: Record<string, string> = { responde: 'Responde a', respondido: 'Respuesta', propuesto: 'Posible respuesta', relacionado: 'Relacionado' }

export function piezasDe(r: Revision): Pieza[] {
  const base = `/api/documentos/${r.documento.id}`
  const p: Pieza[] = [
    { clave: 'cotejo', texto: 'Cotejo', grupo: 'documento' },
    { clave: 'pdf', texto: 'Documento', grupo: 'documento', pdf: `${base}/pdf` },
  ]
  if (r.firmado_id) p.push({ clave: 'firmado', texto: 'Firmado', grupo: 'documento', pdf: `${base}/adjuntos/${r.firmado_id}` })
  p.push({ clave: 'cambios', texto: 'Cambios', grupo: 'documento' })
  for (const c of r.recepciones) p.push({ clave: `cargo:${c.id}`, texto: `Cargo${c.etiqueta ? ` · ${c.etiqueta}` : ''}`, grupo: 'documento', pdf: `${base}/adjuntos/${c.id}` })
  for (const f of r.recibidos) {
    p.push({ clave: `recibido:${f.id}`, texto: `${VINCULO[f.vinculo] ?? 'Recibido'} · ${f.registro || f.documento || `n.º ${f.id}`}`, grupo: 'relacionado', pdf: f.pdf || undefined })
  }
  for (const e of r.eventos) p.push({ clave: `evento:${e.id}`, texto: `Evento · ${e.titulo || 'sin título'}`, grupo: 'relacionado' })
  return p
}

export const ROTULO_ESTADO: Record<EstadoPunto, string> = { bien: 'Bien', revisar: 'Revisar', falta: 'Falta', no_aplica: 'No aplica' }

/** «Todo en orden», «2 por revisar · 1 falta»: lo que la cabecera de la columna dice del cotejo. */
export function resumenCotejo(puntos: PuntoCotejo[]): string {
  const revisar = puntos.filter((p) => p.estado === 'revisar').length
  const falta = puntos.filter((p) => p.estado === 'falta').length
  if (!revisar && !falta) return 'Todo en orden'
  return [revisar ? `${revisar} por revisar` : '', falta ? `${falta} ${falta === 1 ? 'falta' : 'faltan'}` : ''].filter(Boolean).join(' · ')
}

/** Una columna de la mesa: qué documento y qué pieza. Un mismo documento puede estar dos veces (el oficio y, al lado, su recibido). */
export interface Columna {
  clave: string
  doc: number
  vista: string
}

let siguiente = 0
export const columna = (doc: number, vista = 'pdf'): Columna => ({ clave: `c${++siguiente}`, doc, vista })

/** Pone `nueva` a la derecha de la columna `i` sin pasar de `maximo`: si sobra, sale la última que no es la de `i`. Pura. */
export function alLado(columnas: Columna[], i: number, nueva: Columna, maximo: number): Columna[] {
  const fuera = [...columnas.slice(0, i + 1), nueva, ...columnas.slice(i + 1)]
  while (fuera.length > Math.max(maximo, 2)) {
    // Sale la última que no sea ni la de `i` ni la nueva; si son las únicas a la derecha, la primera de la izquierda.
    const k = fuera.length - 1 > i + 1 ? fuera.length - 1 : 0
    fuera.splice(k, 1)
    if (k < i) i -= 1
  }
  return fuera
}

/** Trae el documento `doc` a la vista: si ya está, nada; si cabe, se agrega; si no, reemplaza a la última columna. Pura. */
export function traer(columnas: Columna[], doc: number, maximo: number): Columna[] {
  if (columnas.some((c) => c.doc === doc)) return columnas
  if (columnas.length < maximo) return [...columnas, columna(doc)]
  return [...columnas.slice(0, maximo - 1), columna(doc)]
}

/** «miércoles 17 de diciembre, 10:00 a 12:00»: el día y la hora de un evento, en la hora de Lima. */
export function cuandoEvento(e: Pick<EventoRevision, 'inicio' | 'fin' | 'todo_el_dia'>): string {
  if (!e.inicio) return 'Sin fecha'
  const opciones: Intl.DateTimeFormatOptions = { timeZone: 'America/Lima' }
  const ini = new Date(e.inicio)
  const dia = ini.toLocaleDateString('es-PE', { ...opciones, weekday: 'long', day: 'numeric', month: 'long' })
  if (e.todo_el_dia) return `${dia}, todo el día`
  const hora = (d: Date) => d.toLocaleTimeString('es-PE', { ...opciones, hour: '2-digit', minute: '2-digit', hour12: false })
  return `${dia}, ${hora(ini)}${e.fin ? ` a ${hora(new Date(e.fin))}` : ''}`
}

/** Los ids de `?ids=12,13,14` (sin repetidos ni basura). */
export function idsDeConsulta(valor: string | null): number[] {
  return [...new Set((valor ?? '').split(',').map((x) => Number(x.trim())).filter((n) => Number.isInteger(n) && n > 0))]
}
