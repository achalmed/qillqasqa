// Motor de sincronización incremental a una carpeta local (File System Access
// API). Pide el manifiesto al backend, compara contra el índice guardado
// DENTRO de la carpeta y baja SOLO lo nuevo o modificado, creando las
// subcarpetas que falten y conservando los nombres originales.
//
// CUÁNTO TARDA (2026-12-07, Edison: «cuando genero un documento y lo firmo, la secretaria sincroniza y se
// demora leyendo todo lo que ya existe; a veces es decisivo»). Antes, cada sincronización costaba lo mismo
// con dos documentos nuevos que con ninguno: abría los 1 172 archivos del manifiesto uno por uno para
// confirmar que seguían en la carpeta, y antes de eso recorría el árbol entero buscando firmados. Son unas
// 2 800 llamadas seguidas al disco: en un USB, minutos. Ahora:
//   · el servidor manda un SELLO de todo el manifiesto; si es el mismo que guardó la carpeta, no se toca
//     un solo archivo (sincronizador.ts no llega ni a abrirse: lo resuelve destinos.ts en una petición);
//   · lo que ya está al día se da por bueno por el ÍNDICE, sin abrirlo;
//   · que nada falte de verdad lo comprueba la REVISIÓN A FONDO, una vez por semana o cuando se pide, y
//     lista cada carpeta una vez en lugar de abrir archivo por archivo.

import { api, descargarBlob, subirArchivo } from '@qillqa/tiqsi'
import { recordarCarpetaSincronizada } from '../componentes/qillqasqa/apoyo'
import { apartarCarpetasViejas } from './carpetasViejas'
import { DIAS_REVISION, motivoDeFallo, partirRuta, repartir, vencioLaRevision, type FalloDeCopia } from './pendientes'
import { ESPERA_CARPETA_MS, conTope } from './permiso'

export interface ItemManifiesto {
  ruta: string // relativa: documentos/<tipo>/<carpeta>/…
  tamano: number
  version: string // tamaño-mtime (para detectar cambios)
  url: string // endpoint autenticado de descarga
}

export interface ResumenSync {
  bajados: number
  actualizados: number
  alDia: number
  errores: number
  bytes: number
  /** Copias de versiones anteriores apartadas a `.qillqa-retirados/`. */
  retirados: number
  /** Carpetas de documento que el servidor renombró, apartadas enteras a `.qillqa-retirados/` (2026-10-28). */
  carpetas: number
  /** Esta vez se comprobó archivo por archivo en el disco, no solo por el índice (2026-12-07). */
  revisado: boolean
  /** Cada archivo que no se pudo copiar o apartar, con su porqué (2026-12-11): «1 con error» no decía cuál. */
  fallos: FalloDeCopia[]
}

// Índice ruta->version guardado en la carpeta: sobrevive a los cambios de URL
// del enlace (el almacenamiento del navegador es por origen; el archivo, no).
const ARCHIVO_INDICE = '.qillqa-sync.json'
// Con este nombre lo dejó la sincronización antes del 2026-10-22: se lee si falta el nuevo y se reescribe con el nuevo.
const ARCHIVO_INDICE_ANTES = '.sgdp-sync.json'


export { DIAS_REVISION, vencioLaRevision }

export interface Indice {
  /** ruta -> versión de lo que esta carpeta ya tiene. */
  archivos: Record<string, string>
  /** El sello del manifiesto con el que se guardó: si el servidor devuelve el mismo, no hay nada que copiar. */
  sello: string
  /** Cuándo se comprobó por última vez en el disco que lo del índice sigue ahí (ISO). */
  revisado: string
}


// Dónde van las copias que el sistema dejó de reconocer (típicamente porque el
// archivo se renombró en el servidor: el nuevo se baja y el viejo sobra).
// Edison 2026-09-08: «no queremos copias sueltas en ningún lado».
//
// NO se borran de una vez, a propósito: solo se apartan aquí, con la misma
// subruta, y se vacían cuando el usuario lo pide. Así, si algún día esta lógica
// se equivocara, lo apartado se puede recuperar.
export const CARPETA_RETIRADOS = '.qillqa-retirados'

/** Handle del archivo en `ruta` (relativa), o null si ya no está. */
async function buscarArchivo(
  dir: FileSystemDirectoryHandle,
  ruta: string,
): Promise<{ carpeta: FileSystemDirectoryHandle; nombre: string } | null> {
  const partes = ruta.split('/').filter(Boolean)
  const nombre = partes.pop()
  if (!nombre) return null
  let actual = dir
  for (const p of partes) {
    try {
      actual = await actual.getDirectoryHandle(p)
    } catch {
      return null
    }
  }
  try {
    await actual.getFileHandle(nombre)
    return { carpeta: actual, nombre }
  } catch {
    return null
  }
}

/**
 * Aparta una copia obsoleta: la mueve a `.qillqa-retirados/<misma subruta>`.
 *
 * Solo se llama con rutas que están en el ÍNDICE, es decir, archivos que
 * escribió este sincronizador. Lo que el usuario haya puesto en la carpeta no
 * figura en el índice y por eso no puede llegar aquí nunca.
 */
async function retirar(dir: FileSystemDirectoryHandle, ruta: string): Promise<boolean> {
  const encontrado = await buscarArchivo(dir, ruta)
  if (!encontrado) return false
  const partes = ruta.split('/').filter(Boolean)
  const nombre = partes.pop() as string
  let destino = await dir.getDirectoryHandle(CARPETA_RETIRADOS, { create: true })
  for (const p of partes) destino = await destino.getDirectoryHandle(p, { create: true })
  // Copiar y borrar: `move()` no existe en todos los navegadores.
  const original = await (await encontrado.carpeta.getFileHandle(nombre)).getFile()
  const fh = await destino.getFileHandle(nombre, { create: true })
  const w = await fh.createWritable()
  await w.write(await original.arrayBuffer())
  await w.close()
  await encontrado.carpeta.removeEntry(nombre)
  return true
}

/** Borra DEFINITIVAMENTE lo apartado. Lo pide el usuario, nunca la sync. */
export async function vaciarRetirados(dir: FileSystemDirectoryHandle): Promise<void> {
  try {
    await dir.removeEntry(CARPETA_RETIRADOS, { recursive: true })
  } catch {
    /* no había nada que vaciar */
  }
}

export interface Manifiesto {
  sello: string
  /** El servidor confirmó que nada cambió desde el sello que se le mandó: `archivos` viene vacío. */
  sinCambios: boolean
  archivos: ItemManifiesto[]
  /** Cuántos archivos tiene el manifiesto completo (también cuando no viene la lista). */
  total: number
}

/** El manifiesto del servidor. Con `sello`, el de la última vez: si nada cambió, responde sin la lista. */
export async function obtenerManifiesto(sello = ''): Promise<Manifiesto> {
  const r = await api<{ archivos: ItemManifiesto[]; sello?: string; sin_cambios?: boolean; total_archivos?: number }>(
    `/api/sync/manifest${sello ? `?sello=${encodeURIComponent(sello)}` : ''}`,
  )
  return {
    sello: r.sello ?? '',
    sinCambios: !!r.sin_cambios,
    archivos: r.archivos ?? [],
    total: r.total_archivos ?? (r.archivos ?? []).length,
  }
}

export async function leerIndice(dir: FileSystemDirectoryHandle): Promise<Indice> {
  for (const nombre of [ARCHIVO_INDICE, ARCHIVO_INDICE_ANTES]) {
    try {
      const fh = await dir.getFileHandle(nombre)
      const obj = JSON.parse(await (await fh.getFile()).text())
      if (!obj || typeof obj !== 'object') return { archivos: {}, sello: '', revisado: '' }
      // Formato con sello (2026-12-07). El de antes era el mapa ruta->versión a secas: se lee igual y la
      // primera sincronización lo reescribe con el nuevo, tras una revisión a fondo (no hay fecha).
      if (obj.archivos && typeof obj.archivos === 'object') {
        return {
          archivos: obj.archivos as Record<string, string>,
          sello: typeof obj.sello === 'string' ? obj.sello : '',
          revisado: typeof obj.revisado === 'string' ? obj.revisado : '',
        }
      }
      return { archivos: obj as Record<string, string>, sello: '', revisado: '' }
    } catch {
      /* el siguiente nombre */
    }
  }
  return { archivos: {}, sello: '', revisado: '' }
}

async function guardarIndice(dir: FileSystemDirectoryHandle, idx: Indice): Promise<void> {
  const fh = await dir.getFileHandle(ARCHIVO_INDICE, { create: true })
  const w = await fh.createWritable()
  await w.write(JSON.stringify({ v: 2, sello: idx.sello, revisado: idx.revisado, archivos: idx.archivos }))
  await w.close()
}

// Resuelve (creando lo que falte) la carpeta de una ruta, reutilizando un
// caché de prefijos ya resueltos. Se llama SECUENCIALMENTE en la 1.ª pasada
// para que la creación de carpetas no compita con las descargas paralelas.
async function resolverDir(
  raiz: FileSystemDirectoryHandle,
  cache: Map<string, FileSystemDirectoryHandle>,
  partes: string[],
): Promise<FileSystemDirectoryHandle> {
  let acc = ''
  let actual = raiz
  for (const p of partes) {
    if (!p) continue
    const clave = acc ? `${acc}/${p}` : p
    let h = cache.get(clave)
    if (!h) {
      h = await actual.getDirectoryHandle(p, { create: true })
      cache.set(clave, h)
    }
    actual = h
    acc = clave
  }
  return actual
}

// Cuántos archivos del manifiesto están pendientes (nuevos o modificados)
// según el índice de la carpeta. NO escribe ni pide permisos de escritura:
// sirve para el aviso «tienes N documentos para sincronizar» de la bandeja.
// Con el sello, lo normal (nada cambió) es una petición y la lectura del índice.
export async function contarPendientes(
  dir: FileSystemDirectoryHandle,
): Promise<number> {
  const idx = await leerIndice(dir)
  const m = await obtenerManifiesto(idx.sello)
  if (m.sinCambios) return 0
  let n = 0
  for (const it of m.archivos) if (idx.archivos[it.ruta] !== it.version) n += 1
  return n
}

interface Tarea {
  it: ItemManifiesto
  destino: FileSystemDirectoryHandle
  nombre: string
  nuevo: boolean
}

export interface OpcionesSync {
  /** El sello del manifiesto que se está copiando: se guarda en el índice si todo sale bien. */
  sello?: string
  /** Comprobar en el disco que lo del índice sigue ahí (semanal o a pedido). Cuesta un listado por carpeta. */
  aFondo?: boolean
  concurrencia?: number
  /** El mapa para abrir sin servidor solo es de la carpeta de este equipo: el USB se desconecta (2026-10-26). */
  recordar?: boolean
  /** Avance de la revisión a fondo, que es lo único que tarda cuando no hay nada que copiar. */
  alRevisar?: (carpetas: number, total: number) => void
}

/** Las carpetas del manifiesto, cada una con los nombres que de verdad tiene en el disco (`null`: no está). */
async function mirarCarpetas(
  dir: FileSystemDirectoryHandle,
  items: ItemManifiesto[],
  concurrencia: number,
  alRevisar?: (carpetas: number, total: number) => void,
): Promise<Map<string, Set<string> | null>> {
  const rutas = [...new Set(items.map((it) => partirRuta(it.ruta).carpeta))]
  const salida = new Map<string, Set<string> | null>()
  let siguiente = 0
  let hechas = 0
  // Cada carpeta se abre UNA vez, aunque la pidan sus 600 hermanas: se guarda la promesa, no el resultado,
  // para que dos trabajadores que piden «Oficios» a la vez esperen la misma.
  const abiertas = new Map<string, Promise<FileSystemDirectoryHandle | null>>()
  const abrir = (ruta: string): Promise<FileSystemDirectoryHandle | null> => {
    let p = abiertas.get(ruta)
    if (!p) {
      p = (async () => {
        if (!ruta) return dir
        const { carpeta, nombre } = partirRuta(ruta)
        const padre = await abrir(carpeta)
        if (!padre) return null
        try {
          return await padre.getDirectoryHandle(nombre)
        } catch {
          return null
        }
      })()
      abiertas.set(ruta, p)
    }
    return p
  }
  // UN LISTADO POR CARPETA, no una apertura por archivo: una carpeta de documento tiene su PDF, su firmado,
  // sus cargos y sus adjuntos, y antes cada uno costaba su propio viaje al disco. Y en paralelo, porque
  // listar carpetas distintas no choca.
  const trabajador = async () => {
    while (siguiente < rutas.length) {
      const ruta = rutas[siguiente++]
      const actual = await abrir(ruta)
      let nombres: Set<string> | null = null
      if (actual) {
        nombres = new Set<string>()
        try {
          for await (const nombre of (actual as unknown as { keys: () => AsyncIterable<string> }).keys()) nombres.add(nombre)
        } catch {
          nombres = null
        }
      }
      salida.set(ruta, nombres)
      hechas += 1
      if (hechas % 25 === 0 || hechas === rutas.length) alRevisar?.(hechas, rutas.length)
    }
  }
  alRevisar?.(0, rutas.length)
  await Promise.all(Array.from({ length: Math.min(concurrencia, rutas.length) }, trabajador))
  return salida
}

export async function sincronizar(
  dir: FileSystemDirectoryHandle,
  items: ItemManifiesto[],
  alProgresar: (hecho: number, total: number, ruta: string) => void,
  opciones: OpcionesSync = {},
): Promise<ResumenSync> {
  const { sello = '', aFondo = false, concurrencia = 6, recordar = true, alRevisar } = opciones
  const idx = await leerIndice(dir)
  const resumen: ResumenSync = {
    bajados: 0,
    actualizados: 0,
    alDia: 0,
    errores: 0,
    bytes: 0,
    retirados: 0,
    carpetas: 0,
    revisado: aFondo,
    fallos: [],
  }

  // Qué hay de verdad en la carpeta. Solo en la revisión a fondo: el resto de las veces manda el índice,
  // que esta misma función escribió, y así dos documentos nuevos cuestan dos escrituras y nada más.
  // (Con el índice vacío no hay nada que comprobar: todo está pendiente de todos modos.)
  const presentes = aFondo && Object.keys(idx.archivos).length
    ? await mirarCarpetas(dir, items, concurrencia, alRevisar)
    : null

  // 1.ª pasada (EN MEMORIA): separa lo que ya está al día de lo que hay que bajar (pendientes.ts).
  const { alDia, pendientes } = repartir(items, idx.archivos, presentes)
  resumen.alDia = alDia

  // Las carpetas de lo pendiente, creadas SECUENCIALMENTE para que no compitan con las descargas.
  const cacheDir = new Map<string, FileSystemDirectoryHandle>()
  const tareas: Tarea[] = []
  for (const { it, nuevo } of pendientes) {
    const partes = it.ruta.split('/')
    const nombre = partes.pop() as string
    try {
      tareas.push({ it, destino: await resolverDir(dir, cacheDir, partes), nombre, nuevo })
    } catch (e) {
      resumen.errores += 1
      resumen.fallos.push({ ruta: it.ruta, motivo: motivoDeFallo(e) })
    }
  }

  // 2.ª pasada (PARALELA, red): descarga con un pool de `concurrencia`. Cada
  // tarea escribe un archivo distinto en una carpeta ya creada → sin choques.
  // El total que ve la persona es LO QUE FALTA, no el archivo 126 de 1 172 (2026-12-07).
  const total = tareas.length
  let hecho = 0
  alProgresar(0, total, '')
  let siguiente = 0
  const trabajador = async () => {
    while (siguiente < tareas.length) {
      const t = tareas[siguiente++] // lectura+incremento atómicos (JS 1 hilo)
      try {
        const blob = await descargarBlob(t.it.url)
        const fh = await t.destino.getFileHandle(t.nombre, { create: true })
        const w = await fh.createWritable()
        await w.write(blob)
        await w.close()
        idx.archivos[t.it.ruta] = t.it.version
        resumen.bytes += t.it.tamano
        if (t.nuevo) resumen.bajados += 1
        else resumen.actualizados += 1
      } catch (e) {
        // El archivo de antes sigue en la carpeta: hay que decir cuál, o se firma creyendo que es el vigente.
        resumen.errores += 1
        resumen.fallos.push({ ruta: t.it.ruta, motivo: motivoDeFallo(e) })
      }
      hecho += 1
      alProgresar(hecho, total, t.it.ruta)
    }
  }
  await Promise.all(
    Array.from({ length: Math.min(concurrencia, tareas.length) }, trabajador),
  )

  // Copias que sobran: estaban en el índice (las bajó este sincronizador) y ya
  // no vienen en el manifiesto, casi siempre porque el archivo se renombró en
  // el servidor. Se APARTAN a `.qillqa-retirados/` —no se borran— y luego se
  // quitan del índice. Un archivo ajeno nunca está en el índice, así que esta
  // limpieza no puede alcanzarlo.
  const vigentes = new Set(items.map((i) => i.ruta))
  for (const k of Object.keys(idx.archivos)) {
    if (vigentes.has(k)) continue
    try {
      if (await retirar(dir, k)) resumen.retirados += 1
    } catch (e) {
      // No se pudo apartar (está abierto): se queda en el índice para que la próxima sincronización lo reintente.
      // Antes se olvidaba aquí mismo y la copia vieja quedaba para siempre junto a la nueva.
      resumen.errores += 1
      resumen.fallos.push({ ruta: k, motivo: motivoDeFallo(e) })
      continue
    }
    delete idx.archivos[k]
  }
  // Y las carpetas que quedaron de esos renombres (o de antes de esta limpieza): se apartan enteras.
  resumen.carpetas = await apartarCarpetasViejas(dir, items.map((i) => i.ruta), CARPETA_RETIRADOS)
  // El sello solo se guarda si TODO quedó al día: con un archivo en error, la próxima sincronización
  // tiene que volver a mirar, no creerse que no hay nada que hacer.
  idx.sello = resumen.errores ? '' : sello
  if (aFondo) idx.revisado = new Date().toISOString()
  await guardarIndice(dir, idx)
  if (recordar) await recordarLoSincronizado(dir, items, idx.archivos)
  return resumen
}

/**
 * ¿La carpeta sigue ahí? (2026-10-26). Con el USB desconectado, o tras volver a conectarlo con otra letra, el navegador
 * conserva el permiso pero la carpeta ya no responde: sin esta prueba, cada archivo contaba como «con error» y nada
 * decía que faltaba el USB. Solo lee la primera entrada.
 */
export async function carpetaDisponible(dir: FileSystemDirectoryHandle, esperaMs = ESPERA_CARPETA_MS): Promise<boolean> {
  const mirar = (async () => {
    try {
      await (dir as unknown as { keys: () => AsyncIterator<string> }).keys().next()
      return true
    } catch {
      return false
    }
  })()
  // Un disco que no contesta cuenta como «no está» (2026-11-23): mejor el aviso de conectarlo que esperar sin fin.
  return conTope(mirar, esperaMs, false)
}

/**
 * El mapa «ruta de la API → archivo de la carpeta» (2026-10-18): con él los módulos abren sin
 * servidor DESDE la carpeta (carpetaLocal.ts), y lo que ya está en ella deja de guardarse también
 * en el navegador: las copias de «lo último visto» de esos archivos se borran aquí.
 */
async function recordarLoSincronizado(
  dir: FileSystemDirectoryHandle,
  items: ItemManifiesto[],
  archivos: Record<string, string>,
): Promise<void> {
  const presentes = new Set(items.filter((it) => archivos[it.ruta] === it.version).map((it) => it.ruta))
  try {
    // El anfitrión arma el mapa, lo guarda por cuenta y borra las copias del navegador de lo que ya está en la carpeta.
    await recordarCarpetaSincronizada(dir.name, items, presentes)
  } catch {
    /* sin el mapa, sin conexión se abre lo guardado en el navegador, como antes */
  }
}

// --- Firmados que vuelven en el USB (2026-10-10) -----------------------------------------
// El USB va a la laptop del firmador, que deja «Oficio_123[R].pdf» junto al original. Tras
// bajar lo nuevo, se recorre la carpeta buscando esos «…[R].pdf» y cada uno se manda al
// servidor (POST /api/sync/firmado), que lo incorpora como firmado de su documento (con la
// misma validación que una subida a mano). Lo incorporado (o ya registrado) se aparta a
// `.qillqa-importados/<misma subruta>` para que no vuelva a mandarse ni quede duplicado junto
// al FIRM-… que baja la sincronización siguiente; lo que no se pudo identificar se queda
// donde estaba y se informa.
// Un firmado que se QUITÓ de Qillqa a propósito vuelve como `retirado` (2026-12-03): el servidor no lo acepta de
// nuevo y aquí se aparta igual, porque el problema era justamente que la carpeta lo reintroducía una y otra vez.
export const CARPETA_IMPORTADOS = '.qillqa-importados'

export interface FirmadoImportado {
  ruta: string
  /** `retirado`: el firmado se quitó de Qillqa a propósito y no vuelve solo (2026-12-03).
   *  `anterior`: se firmó una versión del documento que ya cambió; no entra y se aparta (2026-12-11). */
  estado: 'incorporado' | 'ya_estaba' | 'retirado' | 'anterior' | 'pendiente' | 'error'
  nombre?: string
  motivos?: string[]
  /** ¿Se pudo quitar de la carpeta? Si no, el archivo volverá a mandarse en cada sincronización. */
  apartado?: boolean
}

// Lo que ya tiene respuesta del servidor se aparta de la carpeta. Lo RETIRADO también: si se quedara, la carpeta
// lo mandaría en cada sincronización para que el servidor lo rechace otra vez, sin que nadie gane nada.
// Y el de una versión ANTERIOR (2026-12-11): junto al PDF vigente parece su firmado, y así volvió a subirse el 0019.
const SE_APARTAN = new Set(['incorporado', 'ya_estaba', 'retirado', 'anterior'])

const mensaje = (e: unknown) => (e instanceof Error ? e.message : 'No se pudo mandar.')

const ES_FIRMADO_R = /\[\s*R\s*\]\.pdf$/i

// `adjuntos/`: la llena el sistema con lo que ya está registrado, y el firmador deja su «…[R].pdf» junto al
// original, en la carpeta del documento. Saltarla es la mitad de las carpetas del árbol (2026-12-07).
const CARPETAS_DEL_SISTEMA = new Set(['adjuntos'])

/**
 * Las carpetas del árbol, por tandas y EN PARALELO (2026-12-07). Antes se entraba a una por una, de forma
 * recursiva: con 800 carpetas en un USB, eso solo ya eran minutos, y ocurría ANTES de copiar nada.
 */
async function recorrer(
  dir: FileSystemDirectoryHandle,
  salida: { ruta: string; carpeta: FileSystemDirectoryHandle; nombre: string }[],
  concurrencia = 8,
  alEntrar?: (revisadas: number) => void,
) {
  let cola: { h: FileSystemDirectoryHandle; base: string }[] = [{ h: dir, base: '' }]
  let revisadas = 0
  while (cola.length) {
    const tanda = cola
    cola = []
    let siguiente = 0
    const trabajador = async () => {
      while (siguiente < tanda.length) {
        const { h, base } = tanda[siguiente++]
        revisadas += 1
        alEntrar?.(revisadas)
        try {
          for await (const [nombre, hijo] of (h as unknown as { entries: () => AsyncIterable<[string, FileSystemHandle]> }).entries()) {
            // `.sgdp-…`: lo que esta carpeta guardó antes del 2026-10-22 (lo ya importado no vuelve a mandarse).
            if (nombre.startsWith('.qillqa-') || nombre.startsWith('.sgdp-')) continue
            if (hijo.kind === 'directory') {
              if (!CARPETAS_DEL_SISTEMA.has(nombre.toLowerCase())) cola.push({ h: hijo as FileSystemDirectoryHandle, base: `${base}${nombre}/` })
            } else if (ES_FIRMADO_R.test(nombre)) salida.push({ ruta: `${base}${nombre}`, carpeta: h, nombre })
          }
        } catch {
          /* una carpeta que no se deja leer no detiene a las demás */
        }
      }
    }
    await Promise.all(Array.from({ length: Math.min(concurrencia, tanda.length) }, trabajador))
  }
}

async function apartar(dir: FileSystemDirectoryHandle, ruta: string, carpeta: FileSystemDirectoryHandle, nombre: string, blob: Blob, a = CARPETA_IMPORTADOS) {
  const cache = new Map<string, FileSystemDirectoryHandle>()
  const partes = ruta.split('/').filter(Boolean)
  partes.pop()
  const destino = await resolverDir(dir, cache, [a, ...partes])
  const fh = await destino.getFileHandle(nombre, { create: true })
  const w = await fh.createWritable()
  await w.write(blob)
  await w.close()
  await carpeta.removeEntry(nombre)
}

export async function importarFirmados(
  dir: FileSystemDirectoryHandle,
  alProgresar?: (hecho: number, total: number, ruta: string) => void,
  alRevisar?: (carpetas: number) => void,
): Promise<FirmadoImportado[]> {
  const hallados: { ruta: string; carpeta: FileSystemDirectoryHandle; nombre: string }[] = []
  // Cada 25 carpetas, cuántas van: una carpeta grande (o en la nube) tarda, y la pantalla debe decir que avanza.
  await recorrer(dir, hallados, 8, (revisadas) => {
    if (revisadas % 25 === 1) alRevisar?.(revisadas)
  })
  const salida: FirmadoImportado[] = []
  let hecho = 0
  for (const f of hallados) {
    alProgresar?.(hecho, hallados.length, f.ruta)
    try {
      const archivo = await (await f.carpeta.getFileHandle(f.nombre)).getFile()
      const datos = new FormData()
      datos.append('archivo', archivo, f.nombre)
      datos.append('ruta', f.ruta)
      const r = await subirArchivo<FirmadoImportado>('/api/sync/firmado', datos)
      const fila: FirmadoImportado = { ...r, ruta: f.ruta }
      if (SE_APARTAN.has(r.estado)) {
        try {
          // El de una versión anterior no se incorporó: va con las versiones anteriores, no con lo importado.
          await apartar(dir, f.ruta, f.carpeta, f.nombre, archivo, r.estado === 'anterior' ? CARPETA_RETIRADOS : CARPETA_IMPORTADOS)
          fila.apartado = true
        } catch (e) {
          // El servidor ya respondió; lo que falló es quitarlo de la carpeta. Sin decirlo, el archivo seguiría
          // mandándose en cada sincronización (2026-12-03) y antes esto se veía como un segundo renglón «error».
          fila.apartado = false
          fila.motivos = [...(fila.motivos ?? []),
            `No se pudo quitar de la carpeta: ${motivoDeFallo(e)}.`]
        }
      }
      salida.push(fila)
    } catch (e) {
      salida.push({ ruta: f.ruta, estado: 'error', motivos: [mensaje(e)] })
    }
    hecho += 1
    alProgresar?.(hecho, hallados.length, f.ruta)
  }
  return salida
}
