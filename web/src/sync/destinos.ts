// Los DOS destinos de la sincronización (2026-10-26, Edison: «la secretaria sincronizaba solo en su laptop sin revisar
// dónde; que haya dos botones, uno en su laptop, en la ruta que ya eligió, y otro en un dispositivo externo, el USB,
// así se da cuenta dónde y en qué carpeta»). Cada destino guarda su propia carpeta (clave en el almacén del anfitrión),
// su última vez y su aviso cuando la carpeta no responde. La laptop conserva la clave de siempre ('carpeta'): la que
// cada equipo ya había elegido pasa a ser la de la laptop, y solo ella deja el mapa para abrir sin servidor.

import { guardarHandle, leerHandle, olvidarHandle } from '@qillqa/tiqsi'
import { olvidarCarpetaSincronizada } from '../componentes/qillqasqa/apoyo'
import {
  carpetaDisponible,
  importarFirmados,
  obtenerManifiesto,
  sincronizar,
  type FirmadoImportado,
  type ResumenSync,
} from './sincronizador'
import { pedirPermiso, textoSinPermiso } from './permiso'

export type Destino = 'laptop' | 'usb'

export const DESTINOS: Record<Destino, {
  clave: string
  titulo: string
  ayuda: string
  boton: string
  elegir: string
  /** «en la laptop» / «en el USB», para los avisos. */
  en: string
  ultima: string
  noEsta: (carpeta: string) => string
}> = {
  laptop: {
    clave: 'carpeta',
    titulo: 'En esta laptop',
    ayuda: 'Una carpeta de este equipo. Sin conexión, el sistema abre los PDF desde aquí.',
    boton: 'Sincronizar en la laptop',
    elegir: 'Elegir la carpeta de la laptop',
    en: 'en la laptop',
    ultima: 'qillqa_sync_ultima',
    noEsta: (c) => `La carpeta «${c}» de esta laptop ya no está. Elíjala de nuevo.`,
  },
  usb: {
    clave: 'usb',
    titulo: 'En el USB',
    ayuda: 'Una carpeta del USB conectado. Va a firmar y vuelve con los firmados.',
    boton: 'Sincronizar en el USB',
    elegir: 'Elegir la carpeta del USB',
    en: 'en el USB',
    ultima: 'qillqa_sync_ultima_usb',
    noEsta: (c) => `No se encuentra la carpeta «${c}» del USB. Conecte el USB y vuelva a intentar; si sigue igual, elija la carpeta de nuevo.`,
  },
}

export const ORDEN_DESTINOS: Destino[] = ['laptop', 'usb']

export async function leerCarpeta(d: Destino): Promise<FileSystemDirectoryHandle | null> {
  try {
    return await leerHandle(DESTINOS[d].clave)
  } catch {
    return null
  }
}

export function ultimaVez(d: Destino): string {
  try {
    return localStorage.getItem(DESTINOS[d].ultima) || ''
  } catch {
    return ''
  }
}

/** Olvidar la carpeta de la laptop también olvida su mapa: sin servidor ya no se abre nada de ella. */
async function olvidar(d: Destino): Promise<void> {
  await olvidarHandle(DESTINOS[d].clave)
  if (d === 'laptop') olvidarCarpetaSincronizada()
}

/** La carpeta pedida no responde (USB desconectado, carpeta movida): el mensaje dice cuál y qué hacer. */
export class CarpetaNoDisponible extends Error {}

/** ¿Una carpeta es la otra o está dentro de ella? Así no se elige la de la laptop como si fuera el USB. */
async function seCruzan(a: FileSystemDirectoryHandle, b: FileSystemDirectoryHandle): Promise<boolean> {
  try {
    if (await a.isSameEntry(b)) return true
    return (await a.resolve(b)) !== null || (await b.resolve(a)) !== null
  } catch {
    return false
  }
}

/** ¿Chrome ya deja escribir en la carpeta? Solo pregunta, no pide nada (no abre ningún aviso). */
export async function permisoDado(dir: FileSystemDirectoryHandle): Promise<boolean> {
  try {
    return (await dir.queryPermission?.({ mode: 'readwrite' })) === 'granted'
  } catch {
    return false
  }
}

/**
 * Abre el selector para el destino y guarda la carpeta elegida. Devuelve null si se canceló. Rechaza la carpeta del
 * otro destino (o una que la contenga o esté dentro de ella): es justo la confusión que esto viene a evitar.
 * `inicio` (2026-11-23): la carpeta de siempre, para volver a darle permiso; el selector se abre ya en ella.
 */
export async function elegirCarpeta(
  d: Destino,
  otra: FileSystemDirectoryHandle | null,
  inicio: FileSystemDirectoryHandle | null = null,
): Promise<FileSystemDirectoryHandle | null> {
  let dir: FileSystemDirectoryHandle
  // id distinto por destino: el selector recuerda dónde se abrió la última vez para cada uno.
  const deSiempre = d === 'laptop'
    ? { id: 'qillqa', mode: 'readwrite' as const, startIn: 'documents' }
    : { id: 'qillqa-usb', mode: 'readwrite' as const }
  try {
    try {
      dir = await window.showDirectoryPicker!(inicio ? { mode: 'readwrite', startIn: inicio } : deSiempre)
    } catch (e) {
      // La carpeta de siempre ya no está (un USB sin conectar): el selector de siempre.
      if (!inicio || (e as DOMException)?.name === 'AbortError') throw e
      dir = await window.showDirectoryPicker!(deSiempre)
    }
  } catch (e) {
    if ((e as DOMException)?.name === 'AbortError') return null
    throw e
  }
  if (otra && (await seCruzan(dir, otra))) {
    throw new Error(d === 'usb'
      ? `«${dir.name}» es la carpeta de la laptop (o está junto a ella). Elija una carpeta del USB.`
      : `«${dir.name}» es la carpeta del USB (o está junto a ella). Elija una carpeta de la laptop.`)
  }
  if (d === 'laptop') await olvidar('laptop')
  await guardarHandle(dir, DESTINOS[d].clave)
  return dir
}

/**
 * Copia a la carpeta del destino: primero los firmados «…[R].pdf» que volvieron en ella, luego lo nuevo del servidor.
 * El permiso se pide ANTES de cualquier otro await (conserva el gesto de la persona). `alPaso` dice en palabras qué se
 * está haciendo mientras todavía no hay archivos que contar (2026-11-23: «0 / 0» sin más no le decía nada a nadie).
 */
export async function sincronizarEn(
  d: Destino,
  dir: FileSystemDirectoryHandle,
  alProgresar: (hecho: number, total: number, ruta: string) => void,
  alPaso?: (texto: string) => void,
): Promise<{ resumen: ResumenSync; firmados: FirmadoImportado[] }> {
  alPaso?.(`Esperando el permiso para escribir en «${dir.name}». Si Chrome muestra un aviso junto a la barra de direcciones, acéptelo.`)
  const permiso = await pedirPermiso(dir)
  if (permiso === 'sin_respuesta') throw new Error(textoSinPermiso(dir.name, true))
  if (permiso === 'negado') throw new Error(textoSinPermiso(dir.name, false))
  alPaso?.(`Revisando la carpeta «${dir.name}»…`)
  if (!(await carpetaDisponible(dir))) throw new CarpetaNoDisponible(DESTINOS[d].noEsta(dir.name))
  const firmados = await importarFirmados(
    dir,
    (hecho, total, ruta) => alProgresar(hecho, total, `Firmado: ${ruta}`),
    (carpetas) => alPaso?.(`Buscando firmados en «${dir.name}»: ${carpetas} carpeta${carpetas === 1 ? '' : 's'} revisada${carpetas === 1 ? '' : 's'}…`),
  )
  alPaso?.('Pidiendo al servidor la lista de documentos…')
  const items = await obtenerManifiesto()
  alPaso?.('')
  const resumen = await sincronizar(dir, items, alProgresar, 6, d === 'laptop')
  try {
    localStorage.setItem(DESTINOS[d].ultima, new Date().toISOString())
  } catch {
    /* sin almacenamiento no se recuerda la última vez */
  }
  return { resumen, firmados }
}

/** «3 nuevos, 1 actualizado», para el aviso al terminar. */
export function textoResumen(r: ResumenSync): string {
  const partes = [`${r.bajados} nuevo${r.bajados === 1 ? '' : 's'}`, `${r.actualizados} actualizado${r.actualizados === 1 ? '' : 's'}`]
  if (r.errores) partes.push(`${r.errores} con error`)
  return partes.join(', ')
}
