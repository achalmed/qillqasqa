/**
 * El ESPACIO DE SEGUIMIENTO de «Mi área» (2026-10-30), la parte pura: lo que llega de `GET /api/matriz` (una fila por
 * destinatario de cada documento y los contactos del Directorio) armado como lo usa la pantalla: documentos con sus
 * destinatarios, el envío resumido de cada uno, y los contactos por organización con lo que recibió cada quien.
 * Pruebas: pruebas/espacio.test.ts.
 */

export type Envio = 'redaccion' | 'por_enviar' | 'enviado' | 'recibido' | 'respondido'
export const ORDEN_ENVIO: Envio[] = ['redaccion', 'por_enviar', 'enviado', 'recibido', 'respondido']
export const TEXTO_ENVIO: Record<Envio, string> = {
  redaccion: 'En redacción', por_enviar: 'Por enviar', enviado: 'Enviado', recibido: 'Con cargo', respondido: 'Respondido',
}
export const AYUDA_ENVIO: Record<Envio, string> = {
  redaccion: 'Aún se redacta o se revisa.',
  por_enviar: 'Tiene número y falta que salga.',
  enviado: 'Salió; falta el cargo de recepción.',
  recibido: 'Ya firmaron el cargo.',
  respondido: 'Ya hay un documento de respuesta.',
}
/** La clave del destinatario «sin nombre» (lo enviado a una organización): `servicios/matriz.py::SIN_NOMBRE`. */
export const SIN_NOMBRE = '*'

export interface FilaMatriz {
  id: string
  documento_id: number
  clave: string
  numero_completo: string
  numero: number | null
  numerado: boolean
  tipo: string
  tipo_nombre: string
  asunto: string
  fecha: string
  estado: string
  transiciones: string[]
  envio: Envio
  destinatario: string
  cargo: string
  personas: number[]
  candidatos: number[]
  vinculado_a_mano: boolean
  organizacion: string
  siglas: string
  tipo_organizacion: string
  provincia: string
  distrito: string
  etiquetas: number[]
  mio: boolean
  cargo_recepcion: { id: number; etiqueta: string; fecha: string } | null
}

export interface ContactoMatriz {
  id: number
  nombre: string
  cargo: string
  organizacion: string
  siglas: string
  tipo_organizacion: string
  departamento: string
  provincia: string
  distrito: string
  etiquetas: string[]
  destacado: boolean
  favorito: boolean
}

export interface Relacion { id: number; origen_id: number; destino_id: number; tipo: 'relacionado' | 'responde' }

export interface DatosMatriz { filas: FilaMatriz[]; contactos: ContactoMatriz[]; relaciones: Relacion[] }

/** Un documento con sus destinatarios. */
export interface DocEspacio {
  id: number
  numero: number | null
  numero_completo: string
  tipo_nombre: string
  asunto: string
  fecha: string
  estado: string
  transiciones: string[]
  etiquetas: number[]
  mio: boolean
  destinos: FilaMatriz[]
}

/** Sin tildes ni mayúsculas, para buscar y agrupar. */
export const plano = (t: string): string =>
  (t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim()

/** La clave con que se agrupa una organización: sus siglas o, sin ellas, su nombre. */
export const claveOrganizacion = (nombre: string, siglas: string): string => plano(siglas) || plano(nombre)

export const nombreOrganizacion = (nombre: string, siglas: string): string =>
  siglas && nombre && plano(siglas) !== plano(nombre) ? `${siglas} · ${nombre}` : nombre || siglas || 'Sin organización'

/** El número como la bandeja lo muestra: «0001», o «S/N #139» en un borrador. */
export const numeroCorto = (d: { numero: number | null; id?: number | string; documento_id?: number }): string =>
  d.numero != null ? String(d.numero).padStart(4, '0') : `S/N #${d.documento_id ?? d.id}`

/** Las filas por documento, en el orden en que llegan (el más reciente primero). Pura. */
export function documentosDe(filas: readonly FilaMatriz[]): DocEspacio[] {
  const por = new Map<number, DocEspacio>()
  for (const f of filas) {
    let d = por.get(f.documento_id)
    if (!d) {
      d = { id: f.documento_id, numero: f.numero, numero_completo: f.numero_completo, tipo_nombre: f.tipo_nombre, asunto: f.asunto,
        fecha: f.fecha, estado: f.estado, transiciones: f.transiciones, etiquetas: f.etiquetas, mio: f.mio, destinos: [] }
      por.set(f.documento_id, d)
    }
    d.destinos.push(f)
  }
  return [...por.values()]
}

/** El envío de un documento: el paso más atrasado de sus destinatarios y cuántos ya salieron con cargo. Pura. */
export function envioDe(d: DocEspacio): { envio: Envio; texto: string } {
  const pasos = d.destinos.map((f) => ORDEN_ENVIO.indexOf(f.envio))
  const envio = ORDEN_ENVIO[Math.min(...pasos)] ?? 'redaccion'
  const conCargo = d.destinos.filter((f) => f.envio === 'recibido' || f.envio === 'respondido').length
  const texto = d.destinos.length > 1 && conCargo > 0 && conCargo < d.destinos.length
    ? `${conCargo} de ${d.destinos.length} con cargo` : TEXTO_ENVIO[envio]
  return { envio, texto }
}

/** ¿Le falta a algún destinatario su contacto? */
export const faltaContacto = (d: DocEspacio): boolean => d.destinos.some((f) => !f.personas.length)

/** Lo que recibió cada contacto: {id de persona: filas}. Pura. */
export function recibidoPor(filas: readonly FilaMatriz[]): Map<number, FilaMatriz[]> {
  const m = new Map<number, FilaMatriz[]>()
  for (const f of filas) for (const id of f.personas) m.set(id, [...(m.get(id) ?? []), f])
  return m
}

/** Cómo queda el vínculo de un destinatario al soltarle contactos: lo enviado a la organización (o sin nombre) suma
 *  a quienes ya lo recibieron; un destinatario con nombre es una persona: se reemplaza. Pura. */
export function vinculoNuevo(f: Pick<FilaMatriz, 'clave' | 'destinatario' | 'personas' | 'vinculado_a_mano'>, ids: readonly number[]): number[] {
  const aOrganizacion = f.clave === SIN_NOMBRE || !f.destinatario || (f.vinculado_a_mano && f.personas.length > 1)
  const base = aOrganizacion ? f.personas : []
  return [...new Set([...base, ...ids])]
}

/** A qué destinatario de un documento va un contacto soltado sobre el documento entero, sin preguntar: el de su
 *  nombre; si no, el único destinatario o el único de su organización, siempre que no tenga ya a otra persona (eso no se
 *  reemplaza en silencio). Si no se sabe, null: se pregunta. Pura. */
export function destinoPara(d: DocEspacio, c: Pick<ContactoMatriz, 'id' | 'organizacion' | 'siglas' | 'nombre'> | null): FilaMatriz | null {
  const libre = (f: FilaMatriz) => !f.personas.length || f.clave === SIN_NOMBRE || !f.destinatario
  if (c) {
    const porNombre = d.destinos.find((f) => f.destinatario && plano(f.destinatario) === plano(c.nombre))
    if (porNombre) return porNombre
  }
  if (d.destinos.length === 1) return libre(d.destinos[0]) ? d.destinos[0] : null
  if (!c) return null
  const org = claveOrganizacion(c.organizacion, c.siglas)
  const deOrg = d.destinos.filter((f) => org && claveOrganizacion(f.organizacion, f.siglas) === org && libre(f))
  return deOrg.length === 1 ? deOrg[0] : null
}

export interface GrupoContactos {
  clave: string
  nombre: string
  siglas: string
  tipo: string
  lugar: string
  contactos: ContactoMatriz[]
  /** Lo enviado a esta organización que aún no tiene un contacto vinculado. */
  sueltos: FilaMatriz[]
}

/** Los contactos por organización (los destacados primero, luego A–Z) y, en cada una, lo que se le envió sin contacto.
 *  `incluir` decide qué contacto entra; las organizaciones sin nadie que entre solo salen si tienen algo suelto. Pura. */
export function gruposDe(contactos: readonly ContactoMatriz[], filas: readonly FilaMatriz[],
  incluir: (c: ContactoMatriz) => boolean, incluirSuelto: (f: FilaMatriz) => boolean): GrupoContactos[] {
  const grupos = new Map<string, GrupoContactos>()
  const grupo = (nombre: string, siglas: string, tipo: string, lugar: string): GrupoContactos => {
    const k = claveOrganizacion(nombre, siglas) || '~'
    let g = grupos.get(k)
    if (!g) {
      g = { clave: k, nombre, siglas, tipo, lugar, contactos: [], sueltos: [] }
      grupos.set(k, g)
    }
    return g
  }
  for (const c of contactos) {
    if (incluir(c)) grupo(c.organizacion, c.siglas, c.tipo_organizacion, [c.distrito, c.provincia].filter(Boolean).join(', ')).contactos.push(c)
  }
  for (const f of filas) {
    if (!f.personas.length && (f.organizacion || f.siglas) && incluirSuelto(f)) {
      grupo(f.organizacion, f.siglas, f.tipo_organizacion, [f.distrito, f.provincia].filter(Boolean).join(', ')).sueltos.push(f)
    }
  }
  return [...grupos.values()]
    .map((g) => ({ ...g, contactos: [...g.contactos].sort((a, b) => Number(b.destacado || b.favorito) - Number(a.destacado || a.favorito)
      || a.nombre.localeCompare(b.nombre, 'es')) }))
    .sort((a, b) => Number(a.clave === '~') - Number(b.clave === '~') || (a.siglas || a.nombre).localeCompare(b.siglas || b.nombre, 'es'))
}
