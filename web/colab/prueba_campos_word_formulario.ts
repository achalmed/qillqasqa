/**
 * colab/prueba_campos_word_formulario.ts — el ida y vuelta de los datos entre el Formato Word y el formulario
 * (2026-10-29), de punta a punta contra la API, sin navegador.
 *
 * Edison: «cambio el cargo en Word, paso a Formulario y está; vuelvo a Word y volvió al valor anterior». Simula las dos
 * pantallas como lo hace la web (cada una con lo que leyó al abrir, su `campos_base`, y en vivo la generación) y
 * comprueba, con «En vivo» encendido y apagado, que ninguna devuelve un dato que la otra cambió: cada campo
 * (destinatario, cargo, institución, asunto, referencia, copias, fecha, anexo, iniciales), vaciar un campo, los dos a
 * la vez en campos distintos, el cuerpo en vivo, y el 409 de siempre por turnos. Lo que ven las pantallas después de
 * traer lo guardado es `traerGuardados` (src/datosFormulario.ts), el mismo código de la web.
 *
 * Contra la INSTANCIA DE PRUEBA (scripts/instancia_prueba.sh), nunca producción:
 *   QILLQA_USUARIO=prueba QILLQA_CLAVE="$(cat ~/.local/state/qillqa-prueba/clave_admin)" \
 *     node web/colab/prueba_campos_word_formulario.ts
 * QILLQA_BASE (http://127.0.0.1:8010) la cambia. Crea borradores de prueba y los manda a la papelera al terminar.
 */
import { traerGuardados, type Campos } from '../src/datosFormulario.ts'

const BASE = process.env.QILLQA_BASE ?? 'http://127.0.0.1:8010'
if (/:8000\b/.test(BASE)) {
  console.error('Esta prueba crea documentos y escribe: no se corre contra producción (8000).')
  process.exit(2)
}
let token = ''
let fallas = 0
const ok = (cond: boolean, que: string) => {
  console.log(`${cond ? '  ✓' : '  ✗'} ${que}`)
  if (!cond) fallas++
}

async function api<T>(ruta: string, init: RequestInit = {}): Promise<{ estado: number; datos: T }> {
  const r = await fetch(`${BASE}${ruta}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(init.headers ?? {}) },
  })
  return { estado: r.status, datos: (await r.json().catch(() => null)) as T }
}

interface Doc { id: number; version: number; generacion: number; colaboracion: boolean; campos: Campos; cuerpo: object }
const leer = async (id: number) => (await api<Doc>(`/api/documentos/${id}`)).datos
const parrafo = (t: string) => ({ type: 'doc', content: [{ type: 'paragraph', content: [{ type: 'text', text: t }] }] })

const INICIALES: Campos = {
  fecha: '2026-10-29', lugar: 'Lima', destinatario_tratamiento: 'Señor', destinatario_nombre: 'Juan Pérez Rojas',
  destinatario_cargo: 'Director Regional', destinatario_institucion: 'Dirección Regional de Trabajo',
  asunto: 'Visita de trabajo', referencia: 'Oficio 12-2026', con_copia: 'Oficialía Mayor', anexo: '', iniciales: 'AQ/ap',
}

/** Una pantalla abierta (el formulario o una sección de Word): lo que leyó y lo que tiene escrito. */
class Pantalla {
  campos: Campos = {}
  base: Campos = {}
  version = 0
  generacion = 0
  cuerpo: object = {}
  readonly id: number
  constructor(id: number) {
    this.id = id
  }
  async abrir() {
    const d = await leer(this.id)
    this.campos = { ...d.campos }
    this.base = { ...d.campos }
    this.version = d.version
    this.generacion = d.generacion
    this.cuerpo = d.cuerpo
    return this
  }
  poner(clave: string, valor: string) {
    this.campos = { ...this.campos, [clave]: valor }
  }
  async guardar(enVivo: boolean) {
    const enviados = { ...this.campos }
    const r = await api<{ version: number; campos: Campos }>(`/api/documentos/${this.id}`, {
      method: 'PUT',
      body: JSON.stringify({ campos: enviados, campos_base: this.base, cuerpo: this.cuerpo, version_base: this.version, generacion: enVivo ? this.generacion : undefined, confirmar_anulacion: false, auto: true }),
    })
    if (r.estado === 200) {
      this.version = r.datos.version
      // Una API anterior a este cambio no devuelve los datos: se toman los enviados, como hace la web.
      const guardados = r.datos.campos ?? enviados
      this.campos = traerGuardados(this.campos, enviados, guardados)
      this.base = { ...guardados }
    }
    return r.estado
  }
  /** Volver a la pestaña o a la sección: lo guardado por otros entra en lo no tocado. */
  async traer() {
    const d = await leer(this.id)
    this.campos = traerGuardados(this.campos, this.base, d.campos)
    this.base = { ...d.campos }
    this.version = d.version
  }
}

async function nuevoDocumento(enVivo: boolean): Promise<number> {
  const { datos } = await api<{ id: number }>('/api/documentos', { method: 'POST', body: JSON.stringify({ tipo: 'oficio' }) })
  const r = await api(`/api/documentos/${datos.id}`, { method: 'PUT', body: JSON.stringify({ campos: INICIALES, cuerpo: parrafo('Texto inicial.'), version_base: 0 }) })
  if (r.estado !== 200) throw new Error(`no se pudo preparar el documento: ${r.estado}`)
  await api(`/api/documentos/${datos.id}/colaboracion`, { method: 'PATCH', body: JSON.stringify({ activa: enVivo }) })
  return datos.id
}

const CAMBIOS: [string, string][] = [
  ['destinatario_nombre', 'María López Huamán'], ['destinatario_cargo', 'Directora General'],
  ['destinatario_institucion', 'Superintendencia Nacional de Fiscalización Laboral'], ['asunto', 'Pedido de información'],
  ['referencia', 'Oficio 99-2026'], ['con_copia', 'Mesa Directiva'], ['fecha', '2026-10-30'], ['anexo', 'Cuadro de visitas'],
  ['iniciales', 'EA/ap'],
]

async function principal() {
  const usuario = process.env.QILLQA_USUARIO
  const clave = process.env.QILLQA_CLAVE
  if (!usuario || !clave) throw new Error('Faltan QILLQA_USUARIO y QILLQA_CLAVE (la cuenta de la instancia de prueba).')
  token = (await api<{ token: string }>('/api/auth/login', { method: 'POST', body: JSON.stringify({ usuario, clave }) })).datos.token
  const creados: number[] = []

  for (const enVivo of [true, false]) {
    console.log(`\n«En vivo» ${enVivo ? 'encendido' : 'apagado'}`)
    for (const [clave, valor] of CAMBIOS) {
      const id = await nuevoDocumento(enVivo)
      creados.push(id)
      const formulario = await new Pantalla(id).abrir()
      const word = await new Pantalla(id).abrir()
      // Word cambia el dato y guarda; el formulario, abierto antes y sin haber traído nada (la pestaña de fondo,
      // la cola sin conexión), escribe en el cuerpo y guarda con sus datos de cuando abrió.
      word.poner(clave, valor)
      ok((await word.guardar(enVivo)) === 200, `${clave}: Word guarda`)
      const deWord = (await leer(id)).campos[clave]
      formulario.cuerpo = parrafo('Texto inicial. Desde el formulario.')
      if (enVivo) {
        ok((await formulario.guardar(true)) === 200, `${clave}: en vivo, el formulario con datos viejos guarda el cuerpo`)
      } else {
        // Por turnos, el formulario con la versión vieja recibe el 409 de siempre; al traer lo vigente, sigue.
        ok((await formulario.guardar(false)) === 409, `${clave}: por turnos, el formulario viejo recibe 409 y no pisa`)
        await formulario.traer()
        ok((await formulario.guardar(false)) === 200, `${clave}: por turnos, guarda tras traer lo vigente`)
      }
      const guardado = await leer(id)
      ok(guardado.campos[clave] === deWord, `${clave}: sigue el valor de Word tras el guardado del formulario («${guardado.campos[clave]}»)`)
      ok(JSON.stringify(guardado.cuerpo).includes('Desde el formulario'), `${clave}: y el cuerpo del formulario`)
      ok(formulario.campos[clave] === deWord, `${clave}: el formulario muestra lo que guardó Word`)
      // Vuelta a Word: el dato sigue.
      await word.traer()
      ok(word.campos[clave] === deWord, `${clave}: Word, al volver, muestra el mismo valor`)
    }

    // Los dos a la vez, cada uno en un campo distinto (y uno vacía un campo).
    const id = await nuevoDocumento(enVivo)
    creados.push(id)
    const formulario = await new Pantalla(id).abrir()
    const word = await new Pantalla(id).abrir()
    word.poner('destinatario_cargo', 'Jefa de Gabinete')
    word.poner('referencia', '')
    formulario.poner('asunto', 'Asunto desde el formulario')
    ok((await word.guardar(enVivo)) === 200, 'a la vez: Word guarda cargo y vacía la referencia')
    if (enVivo) {
      ok((await formulario.guardar(true)) === 200, 'a la vez: el formulario guarda el asunto (en vivo, sin 409)')
    } else {
      ok((await formulario.guardar(false)) === 409, 'a la vez: por turnos, el formulario recibe 409')
      await formulario.traer()
      ok(formulario.campos.asunto === 'Asunto desde el formulario', 'a la vez: al traer lo vigente, lo escrito en el formulario se queda')
      ok((await formulario.guardar(false)) === 200, 'a la vez: el formulario guarda sobre lo vigente')
    }
    const final = (await leer(id)).campos
    ok(final.destinatario_cargo === 'Jefa de Gabinete', 'a la vez: queda el cargo de Word')
    ok((final.referencia ?? '') === '', 'a la vez: la referencia que Word vació no revive')
    ok(final.asunto === 'Asunto desde el formulario', 'a la vez: queda el asunto del formulario')
    await word.traer()
    await formulario.traer()
    ok(JSON.stringify(word.campos) === JSON.stringify(formulario.campos), 'a la vez: las dos pantallas terminan iguales')
  }

  // Un cliente sin `campos_base` (un script, una pestaña de antes del cambio): lo que manda reemplaza todo, como antes.
  const id = await nuevoDocumento(false)
  creados.push(id)
  const d = await leer(id)
  const r = await api(`/api/documentos/${id}`, { method: 'PUT', body: JSON.stringify({ campos: { ...d.campos, asunto: 'Sin base' }, cuerpo: d.cuerpo, version_base: d.version }) })
  ok(r.estado === 200 && (await leer(id)).campos.asunto === 'Sin base', 'sin campos_base: reemplaza como siempre')

  for (const c of creados) await api(`/api/documentos/${c}`, { method: 'DELETE' })
  console.log(fallas ? `\n${fallas} comprobación(es) fallaron.` : '\nTodo en orden.')
  process.exit(fallas ? 1 : 0)
}

principal().catch((e) => {
  console.error(e)
  process.exit(1)
})
