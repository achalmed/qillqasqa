/**
 * Lo pequeño que Qillqasqa (Gestión documental, Proyectos de ley, Semana de representación) usa y antes tomaba de
 * Qillqa (fase 10.2b Q6b-2c, 2026-10-21), como hicieron el chat y la Mesa de Partes: lo puro es suyo (copiado, para no
 * importar nada de la plataforma) y lo que solo tiene el anfitrión lo pide por nombre con `servicio()` de Tiqsi web.
 * Sola (la cáscara mínima), esos servicios no están y lo que ayudan no aparece. El lenguaje visual común (títulos,
 * bloques, la hoja inferior, «Actualizar») lo da `@qillqa/tiqsi/estilo`.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { descargarArchivo, descargarBlob, rol, servicio } from '@qillqa/tiqsi'

// --- fechas (como las escribe el PDF: latex/generador.py::fecha_en_espanol) -----------------------------------------

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

/** Hoy en AAAA-MM-DD con la hora de aquí (toISOString es la de Greenwich: de noche ya sería mañana). */
export const hoyIso = (): string => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** «01 de octubre del 2026», la misma fecha que va a salir impresa. Sin fecha válida: la de hoy. */
export const fechaLarga = (iso?: string | null): string => {
  const v = /^\d{4}-\d{2}-\d{2}/.test(iso ?? '') ? (iso as string) : hoyIso()
  return `${v.slice(8, 10)} de ${MESES[Number(v.slice(5, 7)) - 1]} del ${v.slice(0, 4)}`
}

/** «01 oct 2026»: la misma fecha, para una barra estrecha (la larga va en el texto al pasar el puntero). */
export const fechaCorta = (iso?: string | null): string => {
  const v = /^\d{4}-\d{2}-\d{2}/.test(iso ?? '') ? (iso as string) : hoyIso()
  return `${v.slice(8, 10)} ${MESES[Number(v.slice(5, 7)) - 1].slice(0, 3)} ${v.slice(0, 4)}`
}

/** ¿Es una fecha ISO anterior a hoy? (una fecha que se quedó vieja) */
export const esAnterior = (iso?: string | null): boolean => /^\d{4}-\d{2}-\d{2}$/.test(iso ?? '') && (iso as string) < hoyIso()

// --- personas ------------------------------------------------------------------------------------------------------

/** Nombre + primer apellido («María Quispe Rojas» → MQ), no dos nombres. */
export function iniciales(nombre: string): string {
  const partes = nombre.trim().split(/\s+/).filter(Boolean)
  if (partes.length === 0) return '?'
  const a = partes[0][0] ?? ''
  const b = partes.length >= 3 ? partes[partes.length - 2][0] : partes[1]?.[0] ?? ''
  return (a + b).toUpperCase()
}

/** «hace 3 min», «hace 2 h», «ayer», «el 28/09». */
export function haceCuanto(iso: string | null, ahora = Date.now()): string {
  if (!iso) return 'sin actividad registrada'
  const s = Math.max(0, (ahora - new Date(iso).getTime()) / 1000)
  if (s < 60) return 'hace un momento'
  if (s < 3600) return `hace ${Math.round(s / 60)} min`
  if (s < 86400) return `hace ${Math.round(s / 3600)} h`
  if (s < 2 * 86400) return 'ayer'
  return `el ${new Date(iso).toLocaleDateString('es-PE', { day: '2-digit', month: '2-digit' })}`
}

/** ¿La cuenta es de administración? (lo dice el anfitrión: Tiqsi web `rol()`) */
export const esAdmin = (): boolean => rol() === 'administrador'

// --- la correspondencia (Estadísticas; las cifras las calcula el anfitrión sobre su mapa) ------------------------

export interface Correspondencia {
  enviados: number
  respondidos: number
  sin_respuesta: number
  dias_promedio: number | null
  por_institucion: { foco: string; nombre: string; enviados: number; respondidos: number; sin_respuesta: number; dias_promedio: number | null }[]
  pendientes: { foco: string; numero: string; asunto: string; fecha: string; espera: number | null; destino: string }[]
}

/** El nodo en el mapa del anfitrión (`inst:7`, `persona:3`, `doc:278`), o null si no hay a dónde ir. */
export function rutaMapa(foco: string | null | undefined): string | null {
  return foco ? `/mapa?foco=${encodeURIComponent(foco)}` : null
}

/** La bandeja en la pestaña de ese estado (`?estado=` la abre así). */
export function rutaEstado(estado: string): string {
  return `/documentos?estado=${encodeURIComponent(estado)}`
}

/** En la lista «Sin respuesta», el título ya lo dice: solo «hace 39 días». */
export function textoEspera(espera: number | null): string {
  return espera !== null ? `hace ${espera === 1 ? '1 día' : `${espera} días`}` : ''
}

// --- del anfitrión, por nombre -------------------------------------------------------------------------------------

/** El aviso de una escritura que espera la red. */
export const SE_GUARDARA = 'Se guardará cuando vuelva la conexión.'

/** ¿El anfitrión tiene servidor de edición simultánea? (Qillqa sí; sola, no: todo se escribe por turnos y no se ofrece
 *  encenderla). */
export const hayColaboracion = (): boolean => Boolean(servicio<() => boolean>('colab.disponible')?.())

/** Un aviso breve abajo, unos segundos (el del anfitrión; sola, nada). */
export const avisoBreve = (texto: string): void => servicio<(t: string) => void>('avisos.breve')?.(texto)

/** Lo de la API web que vuelve como una ruta de la web (para retomar una acción al volver la conexión). */
export function rutaWebDe(rutaApi: string): string {
  const doc = /^\/api\/documentos\/(\d+)/.exec(rutaApi)
  if (doc) return `/documentos/${doc[1]}`
  const pl = /^\/api\/proyectos\/(\d+)/.exec(rutaApi)
  if (pl) return `/proyectos/${pl[1]}`
  const sr = /^\/api\/semanas\/(\d+)/.exec(rutaApi)
  if (sr) return `/informes/${sr[1]}`
  return ''
}

/** «Hacerlo al volver»: lo que necesita al servidor se recuerda para cuando vuelva (el aviso del anfitrión; sola, no). */
export const ofrecerAlVolver = async (tipo: 'numerar' | 'estado' | 'compilar' | 'firmado' | 'archivo' | 'crear', rotulo: string, rutaWeb: string): Promise<boolean> =>
  (await servicio<(t: string, r: string, w: string) => Promise<boolean>>('alvolver.ofrecer')?.(tipo, rotulo, rutaWeb)) ?? false

// --- archivos (con el anfitrión: su copia sin red y su carpeta recordada; sola, directo de la API) -------------------

/** Un PDF como URL de blob para el visor (el anfitrión lo sirve también sin red, desde lo guardado). */
export async function apiPdf(ruta: string): Promise<string> {
  const delAnfitrion = servicio<(r: string) => Promise<string>>('archivos.pdf')
  return delAnfitrion ? delAnfitrion(ruta) : URL.createObjectURL(await descargarBlob(ruta))
}

/** Un archivo de la API con su nombre. */
export async function traerArchivo(ruta: string, nombre = ''): Promise<{ blob: Blob; nombre: string }> {
  const delAnfitrion = servicio<(r: string, n: string) => Promise<{ blob: Blob; nombre: string }>>('archivos.traer')
  if (delAnfitrion) return delAnfitrion(ruta, nombre)
  return { blob: await descargarBlob(ruta), nombre: nombre || decodeURIComponent(ruta.split('?')[0].split('/').pop() ?? 'archivo') }
}

/** Baja un archivo que no es de la entidad (un .md, un .docx exportado) a Descargas, sin la carpeta recordada. */
export async function descargarDirecto(ruta: string, nombreSugerido = ''): Promise<string> {
  const { blob, nombre } = await traerArchivo(ruta, nombreSugerido)
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = nombre
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 2000)
  return nombre
}
export const descargarTexto = descargarDirecto

/** Un PDF a la carpeta recordada del anfitrión (o a Descargas). */
export const descargarPdf = (ruta: string, nombre: string): Promise<unknown> =>
  descargarArchivo(ruta, nombre.endsWith('.pdf') ? nombre : `${nombre}.pdf`)

/** El aviso de dónde quedó una descarga, si hace falta decirlo (el del anfitrión; sola, nada). */
export const avisoSiCorresponde = (destino: unknown, nombre: string): string | null =>
  servicio<(d: unknown, n: string) => string | null>('descargas.aviso')?.(destino, nombre) ?? null

/** La carpeta recordada del anfitrión (exportar en lote): sola, no hay; se baja a Descargas. */
export const puedeElegirCarpeta = (): boolean => servicio<() => boolean>('descargas.puede_elegir_carpeta')?.() ?? false
export const carpetaGuardada = async (): Promise<FileSystemDirectoryHandle | null> =>
  (await servicio<() => Promise<FileSystemDirectoryHandle | null>>('descargas.carpeta_guardada')?.()) ?? null
export const elegirCarpeta = async (): Promise<FileSystemDirectoryHandle | null> =>
  (await servicio<() => Promise<FileSystemDirectoryHandle | null>>('descargas.elegir_carpeta')?.()) ?? null
/** Permiso de escritura en la carpeta recordada, pedido mientras dura el clic (2026-11-23); sin anfitrión, no hay. */
export const permisoCarpeta = async (dir: FileSystemDirectoryHandle): Promise<boolean> =>
  (await servicio<(d: FileSystemDirectoryHandle) => Promise<boolean>>('descargas.permiso')?.(dir)) ?? false
export async function escribirEn(dir: FileSystemDirectoryHandle, nombre: string, blob: Blob): Promise<void> {
  await servicio<(d: FileSystemDirectoryHandle, n: string, b: Blob) => Promise<void>>('descargas.escribir_en')?.(dir, nombre, blob)
}
export async function guardarEn(blob: Blob, nombre: string): Promise<unknown> {
  const delAnfitrion = servicio<(b: Blob, n: string) => Promise<unknown>>('descargas.guardar_en')
  if (delAnfitrion) return delAnfitrion(blob, nombre)
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = nombre
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 2000)
  return 'descargas'
}

/** La carpeta sincronizada (Sincronizar): el anfitrión abre sin red desde ella lo que se copió. */
export async function recordarCarpetaSincronizada(carpeta: string, items: { ruta: string; version: string; url: string }[], presentes: Set<string>): Promise<void> {
  await servicio<(c: string, i: typeof items, p: Set<string>) => Promise<void>>('carpeta_local.recordar')?.(carpeta, items, presentes)
}
export const olvidarCarpetaSincronizada = (): void => servicio<() => void>('carpeta_local.olvidar')?.()

// --- sin conexión (la cola del anfitrión; sola, no hay cola: sin red, guardar falla y lo dice) ----------------------

export type TipoCambio = 'documento' | 'mensaje' | 'comentario' | 'observacion' | 'tarea' | 'actuacion'

/** Una escritura que espera la red en la cola del anfitrión. */
export interface CambioPendiente {
  id: string
  tipo?: TipoCambio
  ruta: string
  metodo?: 'PUT' | 'POST'
  cuenta?: string
  cuerpo: string
  rotulo: string
  creado_en: number
}

const SIN_COLA = 'Sin conexión: no se pudo guardar (sin la cola del anfitrión).'

/** ¿Lo que se ve viene de lo guardado (sin servidor)? */
export const leyendoDeCache = (): boolean => servicio<() => boolean>('sinconexion.leyendo_de_cache')?.() ?? false
export const hayServidor = (): boolean => navigator.onLine && !leyendoDeCache()
/** Avisa cuando se pasa de lo guardado al servidor o al revés; devuelve cómo dejar de escuchar. */
export const alCambiarCache = (fn: () => void): (() => void) =>
  servicio<(f: () => void) => () => void>('sinconexion.al_cambiar_cache')?.(fn) ?? (() => {})

/** Guarda un documento en la cola (el último reemplaza al anterior). */
export function encolar(ruta: string, cuerpo: string, rotulo: string): void {
  const delAnfitrion = servicio<(r: string, c: string, t: string) => void>('sinconexion.encolar_documento')
  if (!delAnfitrion) throw new Error(SIN_COLA)
  delAnfitrion(ruta, cuerpo, rotulo)
}
/** Encola una escritura (una observación, una actuación…), cada una la suya y en orden. */
export function encolarEscritura(ruta: string, cuerpo: string, rotulo: string, tipo: TipoCambio): void {
  const delAnfitrion = servicio<(r: string, c: string, t: string, k: TipoCambio) => void>('sinconexion.encolar')
  if (!delAnfitrion) throw new Error(SIN_COLA)
  delAnfitrion(ruta, cuerpo, rotulo, tipo)
}
/** El cuerpo de un cambio como objeto (vacío si no se puede leer). */
export function cuerpoDe(c: Pick<CambioPendiente, 'cuerpo'>): Record<string, unknown> {
  try {
    const o = JSON.parse(c.cuerpo) as unknown
    return o && typeof o === 'object' ? (o as Record<string, unknown>) : {}
  } catch {
    return {}
  }
}
export const pendientes = (): CambioPendiente[] => servicio<() => CambioPendiente[]>('sinconexion.pendientes')?.() ?? []
export const enEspera = (ruta: string, filtro?: (cuerpo: Record<string, unknown>) => boolean): CambioPendiente[] =>
  servicio<(r: string, f?: typeof filtro) => CambioPendiente[]>('sinconexion.en_espera')?.(ruta, filtro) ?? []
export const alCambiarCola = (fn: () => void): (() => void) =>
  servicio<(f: () => void) => () => void>('sinconexion.al_cambiar')?.(fn) ?? (() => {})
export const sincronizar = async (): Promise<{ subidos: number; rechazados: string[]; conflictos: string[] }> =>
  (await servicio<() => Promise<{ subidos: number; rechazados: string[]; conflictos: string[] }>>('sinconexion.sincronizar')?.())
  ?? { subidos: 0, rechazados: [], conflictos: [] }

/** Lo que de una ruta espera la red, al día (y `alEnviarse` cuando algo sale de la cola). */
export function useEnEspera(ruta: string, filtro?: (cuerpo: Record<string, unknown>) => boolean, alEnviarse?: () => void): CambioPendiente[] {
  const filtroRef = useRef(filtro)
  filtroRef.current = filtro
  const alEnviarseRef = useRef(alEnviarse)
  alEnviarseRef.current = alEnviarse
  const [lista, setLista] = useState(() => enEspera(ruta, filtro))
  useEffect(() => {
    let previos = enEspera(ruta, filtroRef.current).length
    setLista(enEspera(ruta, filtroRef.current))
    return alCambiarCola(() => {
      const ahora = enEspera(ruta, filtroRef.current)
      if (ahora.length < previos) alEnviarseRef.current?.()
      previos = ahora.length
      setLista(ahora)
    })
  }, [ruta])
  return lista
}

// --- preferencias de la cuenta (las del anfitrión; sola, en este navegador) ------------------------------------------

export type Modalidad = '' | 'formulario' | 'word'
export interface Preferencias { modalidad_proyectos: Modalidad; modalidad_documentos: Modalidad }
const VACIAS: Preferencias = { modalidad_proyectos: '', modalidad_documentos: '' }
const CLAVE_LOCAL = 'qillqasqa_preferencias'
const locales = (): Preferencias => {
  try { return { ...VACIAS, ...JSON.parse(localStorage.getItem(CLAVE_LOCAL) || '{}') } } catch { return VACIAS }
}

/** Qué modalidad abrir: `?modalidad=` manda, un `?ir=` apunta al formulario y, si no, la preferencia ('' = preguntar). */
export function modalidadAlAbrir(preferencia: Modalidad, consulta: URLSearchParams): Modalidad {
  const explicita = consulta.get('modalidad')
  if (explicita === 'formulario' || explicita === 'word') return explicita
  if (consulta.has('ir')) return 'formulario'
  return preferencia
}
export const leerPreferencias = async (): Promise<Preferencias> =>
  (await servicio<() => Promise<Preferencias>>('preferencias.leer')?.()) ?? locales()
export const preferenciasInmediatas = (): Preferencias | null => {
  const delAnfitrion = servicio<() => Preferencias | null>('preferencias.inmediatas')
  return delAnfitrion ? delAnfitrion() : locales()
}
export async function guardarPreferencia<K extends keyof Preferencias>(clave: K, valor: Preferencias[K]): Promise<Preferencias> {
  const delAnfitrion = servicio<(c: K, v: Preferencias[K]) => Promise<Preferencias>>('preferencias.guardar')
  if (delAnfitrion) return delAnfitrion(clave, valor)
  const nuevas = { ...locales(), [clave]: valor }
  try { localStorage.setItem(CLAVE_LOCAL, JSON.stringify(nuevas)) } catch { /* sin almacenamiento */ }
  return nuevas
}

// --- copiar (con el visor del anfitrión: una hoja del PDF como imagen; sola, solo el texto) --------------------------

export const puedeCopiarImagenes = (): boolean =>
  Boolean(servicio('copiar.pagina_imagen')) && typeof navigator.clipboard?.write === 'function' &&
  typeof ClipboardItem === 'function' && window.isSecureContext
const delVisor = <A extends unknown[], R>(nombre: string) => (...a: A): Promise<R> => {
  const f = servicio<(...x: A) => Promise<R>>(nombre)
  return f ? f(...a) : Promise.reject(new Error('Copiar como imagen no está disponible aquí.'))
}
export const copiarPaginaComoImagen = delVisor<[string], number>('copiar.pagina_imagen')
export const copiarArchivoImagen = delVisor<[string], number>('copiar.archivo_imagen')
export const traerPaginaComoImagen = delVisor<[string], { blob: Blob; total: number }>('copiar.traer_pagina_imagen')
/** Copia con formato (HTML + texto); sin el anfitrión, solo el texto. */
export async function copiarTextoConFormato(html: string, texto: string): Promise<void> {
  const f = servicio<(h: string, t: string) => Promise<void>>('copiar.texto_con_formato')
  if (f) return f(html, texto)
  await navigator.clipboard.writeText(texto)
}


// --- el directorio (del anfitrión; sola, no hay: el destinatario es texto libre) ------------------------------------

export interface PersonaDir {
  id: number
  nombre: string
  cargo: string
  tratamiento: string
  institucion_id: number | null
  email: string
  telefono: string
  activo: boolean
  notas: string
  institucion_nombre?: string
  institucion_siglas?: string
  /** La organización (sindicato, federación, gremio) y el cargo en ella, aparte de los de la institución. */
  organizacion?: string
  organizacion_siglas?: string
  organizacion_cargo?: string
}

export interface InstitucionDir {
  id: number
  nombre: string
  siglas: string
  tipo: string
  sector: string
  nivel_gobierno: string
  parent_id: number | null
  region: string
  url_oficial: string
  url_mesa_partes: string
  email: string
  telefono: string
  direccion: string
  activo: boolean
  notas: string
}

/** El registro del directorio del que se rellenó una fila (para ofrecer «Actualizar información»). */
export type RefDir = { tipo: 'persona'; datos: PersonaDir } | { tipo: 'institucion'; datos: InstitucionDir }

export interface Eleccion {
  nombre: string
  cargo: string
  tratamiento: string
  ref: RefDir
}

/** Nombre sin tildes, espacios repetidos ni mayúsculas, para comparar. */
export function nombreClave(nombre: string): string {
  return nombre.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim().toLowerCase()
}

/** ¿Hay en el directorio alguien con exactamente este nombre? (null si no, o sin directorio) */
export const buscarExacto = async (nombre: string): Promise<Eleccion | null> =>
  (await servicio<(n: string) => Promise<Eleccion | null>>('directorio.buscar_exacto')?.(nombre)) ?? null

/** Corrige en el directorio el registro de una fila (conserva sus demás datos). */
export async function actualizarEnDirectorio(ref: RefDir, nombre: string, cargo: string): Promise<RefDir> {
  const f = servicio<(r: RefDir, n: string, c: string) => Promise<RefDir>>('directorio.actualizar')
  if (!f) throw new Error('Sin el directorio no se puede actualizar.')
  return f(ref, nombre, cargo)
}

// --- quién más está (la presencia del anfitrión; sola, nadie) ------------------------------------------------------

export interface Persona {
  id: number
  nombre: string
  cargo: string
  rol: string
  yo: boolean
  estado: 'en_linea' | 'ausente' | 'desconectado'
  oculto?: boolean
  ultima_actividad: string | null
  documento_id: number | null
  documento: string
  proyecto_id?: number | null
  proyecto?: string
  seccion?: string
  seccion_titulo?: string
}

/** Dónde trabaja esta pestaña dentro de un proyecto. */
export interface LugarProyecto {
  proyecto_id: number
  seccion?: string
}

const LATIDO_MS = 30_000

/** Latido de esta pestaña + lista del equipo (el proyecto la usa para mostrar quién está en cada parte). */
export function usePresencia(documentoId?: number, lugar?: LugarProyecto, activo = true): Persona[] {
  const [equipo, setEquipo] = useState<Persona[]>([])
  const latir = useCallback(() => {
    const f = servicio<(d: Record<string, unknown>) => Promise<Persona[]>>('presencia.latir')
    if (!activo || !f) return
    f({ documento_id: documentoId ?? null, visible: !document.hidden, proyecto_id: lugar?.proyecto_id ?? null, seccion: lugar?.seccion ?? '' })
      .then(setEquipo)
      .catch(() => {})
  }, [documentoId, lugar?.proyecto_id, lugar?.seccion, activo])
  useEffect(() => {
    latir()
    const t = window.setInterval(latir, LATIDO_MS)
    document.addEventListener('visibilitychange', latir)
    return () => {
      window.clearInterval(t)
      document.removeEventListener('visibilitychange', latir)
    }
  }, [latir])
  return equipo
}

/** El enlace a OpenProject de `qillqa:pl:3`…; vacío si está apagada, aún no se refleja o no hay anfitrión. */
export function useEnlaceOpenProject(clave: string): string {
  const [url, setUrl] = useState('')
  useEffect(() => {
    let vivo = true
    servicio<(c: string) => Promise<string>>('openproject.enlace')?.(clave).then((u) => vivo && setUrl(u)).catch(() => {})
    return () => { vivo = false }
  }, [clave])
  return url
}

// --- la Mediateca (sus fotos; sola, no hay banco de fotos) ---------------------------------------------------------

/** Lo que la Semana y el proyecto leen de una foto elegida en la Mediateca. */
export interface FotoElegida {
  id: number
  titulo: string
  descripcion: string
}

/** Una imagen protegida (con token) como URL de blob (la caché del anfitrión; sola, directo de la API). */
export async function traerImagen(ruta: string): Promise<string> {
  const f = servicio<(r: string) => Promise<string>>('mediateca.traer_imagen')
  return f ? f(ruta) : URL.createObjectURL(await descargarBlob(ruta))
}

export interface FilaJustificada<T> {
  fotos: { foto: T; indice: number; ancho: number }[]
  alto: number
}

/** Reparte las fotos en filas que llenan `ancho`; la última fila no se estira (la cuadrícula de la Mediateca). */
export function filasJustificadas<T extends { proporcion: number }>(
  fotos: { foto: T; indice: number }[], ancho: number, altoObjetivo: number, espacio = 4,
): FilaJustificada<T>[] {
  const salida: FilaJustificada<T>[] = []
  let actual: { foto: T; indice: number }[] = []
  let suma = 0
  const cerrar = (estirar: boolean) => {
    const libre = ancho - espacio * (actual.length - 1)
    const alto = estirar ? libre / suma : Math.min(altoObjetivo, libre / suma)
    salida.push({ alto, fotos: actual.map((x) => ({ ...x, ancho: Math.max(40, Math.min(4, Math.max(0.25, x.foto.proporcion || 1.5)) * alto) })) })
    actual = []
    suma = 0
  }
  for (const x of fotos) {
    actual.push(x)
    suma += Math.min(4, Math.max(0.25, x.foto.proporcion || 1.5))
    if (suma * altoObjetivo + espacio * (actual.length - 1) >= ancho) cerrar(true)
  }
  if (actual.length) cerrar(false)
  return salida
}
