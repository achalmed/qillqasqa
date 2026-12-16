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
  leerIndice,
  obtenerManifiesto,
  sincronizar,
  vencioLaRevision,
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

const VACIO: ResumenSync = {
  bajados: 0, actualizados: 0, alDia: 0, errores: 0, bytes: 0, retirados: 0, carpetas: 0, revisado: false, fallos: [],
}

/** Las dos vueltas de una misma sincronización, en un solo resumen. Pura. */
function unir(a: ResumenSync, b: ResumenSync): ResumenSync {
  return {
    bajados: a.bajados + b.bajados,
    actualizados: a.actualizados + b.actualizados,
    alDia: b.alDia,   // el estado final de la carpeta, no la suma de las dos vueltas
    errores: b.errores,   // la segunda vuelta reintenta lo que falló en la primera: lo que cuenta es cómo quedó
    bytes: a.bytes + b.bytes,
    retirados: a.retirados + b.retirados,
    carpetas: a.carpetas + b.carpetas,
    revisado: a.revisado || b.revisado,
    fallos: b.fallos,
  }
}

/**
 * Copia a la carpeta del destino. El permiso se pide ANTES de cualquier otro await (conserva el gesto de la
 * persona). `alPaso` dice en palabras qué se está haciendo mientras todavía no hay archivos que contar
 * (2026-11-23: «0 / 0» sin más no le decía nada a nadie).
 *
 * EL ORDEN (2026-12-07). Primero se copia lo nuevo, que es lo urgente cuando alguien espera un documento
 * recién firmado, y después se buscan los «…[R].pdf» que volvieron en la carpeta. Antes era al revés y el
 * documento nuevo esperaba a que se recorriera el árbol entero. Lo que se perdería con el cambio —que el
 * FIRM-… oficial de un firmado recién incorporado baje en la misma sincronización— se recupera con una
 * segunda vuelta, que ahora cuesta una petición y las escrituras de lo nuevo.
 */
export async function sincronizarEn(
  d: Destino,
  dir: FileSystemDirectoryHandle,
  alProgresar: (hecho: number, total: number, ruta: string) => void,
  alPaso?: (texto: string) => void,
  opciones: { aFondo?: boolean } = {},
): Promise<{ resumen: ResumenSync; firmados: FirmadoImportado[] }> {
  alPaso?.(`Esperando el permiso para escribir en «${dir.name}». Si Chrome muestra un aviso junto a la barra de direcciones, acéptelo.`)
  const permiso = await pedirPermiso(dir)
  if (permiso === 'sin_respuesta') throw new Error(textoSinPermiso(dir.name, true))
  if (permiso === 'negado') throw new Error(textoSinPermiso(dir.name, false))
  alPaso?.(`Revisando la carpeta «${dir.name}»…`)
  if (!(await carpetaDisponible(dir))) throw new CarpetaNoDisponible(DESTINOS[d].noEsta(dir.name))

  const indice = await leerIndice(dir)
  // `aFondo` sin decir nada: la revisión de cada semana, cuando toca. En `false`, nunca (quien llama no
  // tiene dónde explicar la espera); en `true`, ahora mismo (el botón «Revisar todo»).
  const aFondo = opciones.aFondo ?? vencioLaRevision(indice.revisado)
  const recordar = d === 'laptop'

  // 1) Lo nuevo del servidor. Con el sello de la última vez, «no hay nada que copiar» se resuelve aquí mismo.
  alPaso?.('Preguntando al servidor qué hay de nuevo…')
  const m = await obtenerManifiesto(aFondo ? '' : indice.sello)
  let resumen: ResumenSync
  if (m.sinCambios) {
    resumen = { ...VACIO, alDia: m.total }
  } else {
    if (aFondo) alPaso?.(`Revisión de cada semana: comprobando en «${dir.name}» que no falte nada…`)
    resumen = await sincronizar(dir, m.archivos, alProgresar, {
      sello: m.sello,
      aFondo,
      recordar,
      alRevisar: (hechas, total) => alPaso?.(`Revisión de cada semana: ${hechas} de ${total} carpetas comprobadas…`),
    })
  }

  // 2) Los firmados «…[R].pdf» que volvieron en la carpeta.
  alPaso?.(`Buscando firmados en «${dir.name}»…`)
  const firmados = await importarFirmados(
    dir,
    (hecho, total, ruta) => alProgresar(hecho, total, `Firmado: ${ruta}`),
    (carpetas) => alPaso?.(`Buscando firmados en «${dir.name}»: ${carpetas} carpeta${carpetas === 1 ? '' : 's'} revisada${carpetas === 1 ? '' : 's'}…`),
    // Solo en las carpetas de lo que espera firma (2026-12-14); todo el árbol, en la revisión de cada semana.
    { donde: m.esperanFirma, sello: m.sello, aFondo },
  )

  // 3) Si entró algún firmado, su FIRM-… oficial ya existe en el servidor: una segunda vuelta lo trae en
  //    esta misma sincronización, sin esperar a la siguiente.
  //    También si solo se APARTÓ alguno (2026-12-11, el oficio 0279): una carpeta con el nombre anterior no se
  //    aparta mientras guarde un «…[R].pdf», y esa limpieza corre en el paso 1, antes de mirar los firmados. Sin
  //    esta vuelta, la carpeta vieja se quedaba junto a la nueva hasta que otro documento cambiara.
  if (firmados.some((f) => (f.estado === 'incorporado' && !f.recordado) || f.apartado)) {
    alPaso?.(firmados.some((f) => f.estado === 'incorporado') ? 'Trayendo los firmados que se acaban de incorporar…' : 'Ordenando la carpeta…')
    const m2 = await obtenerManifiesto()
    resumen = unir(resumen, await sincronizar(dir, m2.archivos, alProgresar, { sello: m2.sello, recordar }))
  }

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
  if (r.errores) partes.push(`${r.errores} sin copiar`)
  return partes.join(', ')
}
