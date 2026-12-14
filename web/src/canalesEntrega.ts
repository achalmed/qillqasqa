/**
 * LOS CANALES DE UNA ENTREGA (2026-12-11). Edison: «puedo enviar un solo documento por sus diferentes medios, por correo,
 * luego por su WhatsApp, luego por su mesa de partes, para asegurarme de la respuesta; que me permita enviarlo por sus
 * diferentes canales y registrar la constancia de recepción de cada uno; no siempre por todos, solo a veces».
 *
 * El servidor ya guarda lo necesario: cada cargo de recepción dice su `medio` (servicios/adjuntos.py MEDIOS) y cada envío
 * declarado, su `via` (servicios/envios.py). Aquí solo se LEEN juntos, por destinatario: un canal es una vía por la que
 * el documento salió, con su envío declarado y sus constancias. Puro: lo usan «Archivos del trámite» (GestionEntrega),
 * la ventana «Enviar» y la bandeja, y lo prueba `web/pruebas/canalesEntrega.test.ts`.
 */

export type Medio = 'mesa_partes' | 'correo' | 'whatsapp' | 'presencial'

/** El orden en que se muestran y se proponen: primero el que da n.º de expediente. */
export const MEDIOS_EN_ORDEN: Medio[] = ['mesa_partes', 'correo', 'whatsapp', 'presencial']

export interface CargoDeCanal { id: number; nombre: string; etiqueta: string; medio?: string; fecha_recepcion?: string }
export interface EnvioDeCanal {
  id: number
  clave: string
  via: string
  estado: string
  via_texto?: string
  enviado_en?: string | null
  confirmado_en?: string | null
  confirmado_por?: string
}

export interface Canal<C extends CargoDeCanal = CargoDeCanal, E extends EnvioDeCanal = EnvioDeCanal> {
  /** '' = un cargo de antes del 2026-10-26, que no dijo por dónde se entregó. */
  medio: Medio | ''
  /** Sus constancias subidas (casi siempre una). */
  cargos: C[]
  /** El envío que una persona declaró por esa vía (enviado o confirmado), si lo hay. */
  envio: E | null
  /** constancia: tiene su cargo; confirmado: el destinatario lo confirmó, sin captura; enviado: salió, sin constancia. */
  estado: 'constancia' | 'confirmado' | 'enviado'
}

const esMedio = (m: string | undefined): m is Medio => MEDIOS_EN_ORDEN.includes(m as Medio)
const declarado = (e: EnvioDeCanal) => e.estado === 'enviado' || e.estado === 'confirmado'

/** Los canales por los que el documento salió hacia UN destinatario: `cargos` y `envios` ya son los suyos. Un envío solo
 *  preparado (pendiente) no es un canal: copiar el mensaje no prueba que salió. */
export function canalesDe<C extends CargoDeCanal, E extends EnvioDeCanal>(cargos: C[], envios: E[]): Canal<C, E>[] {
  const salida: Canal<C, E>[] = []
  for (const medio of [...MEDIOS_EN_ORDEN, ''] as (Medio | '')[]) {
    const suyos = cargos.filter((c) => (esMedio(c.medio) ? c.medio : '') === medio)
    // El último declarado por esa vía (la mesa de partes no se declara: la prueba su cargo).
    const envio = medio ? [...envios].reverse().find((e) => e.via === medio && declarado(e)) ?? null : null
    if (!suyos.length && !envio) continue
    salida.push({ medio, cargos: suyos, envio, estado: suyos.length ? 'constancia' : envio!.estado === 'confirmado' ? 'confirmado' : 'enviado' })
  }
  return salida
}

/** Por dónde proponer la constancia que se va a subir: primero el canal que ya salió y aún no tiene la suya; después el
 *  primero que no se usó; con todos usados, la mesa de partes. */
export function medioLibre(canales: Canal[]): Medio {
  const sinConstancia = canales.find((c) => c.medio && !c.cargos.length)
  if (sinConstancia?.medio) return sinConstancia.medio
  return MEDIOS_EN_ORDEN.find((m) => !canales.some((c) => c.medio === m)) ?? 'mesa_partes'
}

/** Cuántos DESTINATARIOS tienen su constancia (un cargo, o un envío que confirmó), como `adjuntos.constancias` del
 *  servidor: el mismo destinatario por tres canales es uno. `cargos`: los de categoría «recepcion»; `envios`: sin los de
 *  las copias. Con un solo destinatario (o ninguno escrito), cualquiera vale. */
export function destinatariosConConstancia(destinatarios: string[], cargos: CargoDeCanal[], envios: EnvioDeCanal[]): number {
  const confirmados = envios.filter((e) => e.estado === 'confirmado')
  if (destinatarios.length <= 1) return cargos.length || confirmados.length ? 1 : 0
  const conCargo = new Set(cargos.map((c) => (c.etiqueta || '').trim()).filter(Boolean))
  const sinNombre = cargos.filter((c) => !(c.etiqueta || '').trim()).length
  const soloConfirmados = new Set(confirmados.map((e) => e.clave).filter((c) => !conCargo.has(c)))
  return Math.min(destinatarios.length, conCargo.size + sinNombre + soloConfirmados.size)
}

const TEXTO: Record<Medio, { en: string; nombre: string }> = {
  mesa_partes: { en: 'en mesa de partes', nombre: 'Mesa de partes' },
  correo: { en: 'por correo', nombre: 'Correo' },
  whatsapp: { en: 'por WhatsApp', nombre: 'WhatsApp' },
  presencial: { en: 'en persona', nombre: 'En persona' },
}

/** «Correo», «Mesa de partes»…; '' si el cargo no dijo su medio. */
export const nombreDeMedio = (m: string | undefined): string => (esMedio(m) ? TEXTO[m].nombre : '')

const dia = (iso: string | null | undefined) => {
  if (!iso) return ''
  // Un cargo trae la fecha sola (AAAA-MM-DD); un envío, el instante (se lee en la hora de Lima).
  const f = iso.length <= 10 ? iso : new Date(iso).toLocaleDateString('en-CA', { timeZone: 'America/Lima' })
  return `${f.slice(8, 10)}/${f.slice(5, 7)}/${f.slice(0, 4)}`
}

/** Lo que se lee de un canal sin constancia: «Enviado por correo el 11/12/2026» o «Recibido por WhatsApp el 11/12/2026
 *  (lo confirmó el destinatario)». */
export function textoDeEnvio(e: EnvioDeCanal): string {
  const como = esMedio(e.via) ? TEXTO[e.via].en : e.via_texto || e.via
  const confirmado = e.estado === 'confirmado'
  const f = dia(confirmado ? e.confirmado_en : e.enviado_en)
  return [confirmado ? 'Recibido' : 'Enviado', como, f && `el ${f}`].filter(Boolean).join(' ') + (confirmado ? ' (lo confirmó el destinatario)' : '')
}

/** Un renglón para la ventana «Enviar»: en qué va ESE canal con ese destinatario, o '' si no se usó. */
export function estadoDeCanal(c: Canal | undefined): string {
  if (!c) return ''
  if (c.cargos.length) {
    const f = dia(c.cargos[c.cargos.length - 1].fecha_recepcion)
    return f ? `Con constancia del ${f}` : 'Con constancia'
  }
  const f = dia(c.estado === 'confirmado' ? c.envio?.confirmado_en : c.envio?.enviado_en)
  return c.estado === 'confirmado' ? `Recibido${f ? ` el ${f}` : ''}; falta la constancia` : `Enviado${f ? ` el ${f}` : ''}; falta la constancia`
}
