// El puente con la extensión de Qillqa (extension/) desde Gestión documental (2026-10-22). Abre una página de otro
// sitio y le pasa a la extensión el documento: la extensión muestra su panel dentro de esa página. Tres usos:
// «mesa» (presentar en la mesa de partes de la entidad), «std» (registrar en el STD del Congreso) y «seguimiento»
// (consultar el trámite en la entidad, con el código que dio a la vista). Es el mismo mensaje que manda
// `abrirMesaDePartes` del anfitrión (frontend/src/mesaExtension.ts de Qillqa).
import { api } from '@qillqa/tiqsi'

export type ModoExtension = 'mesa' | 'std' | 'seguimiento'

/** La extensión marca la página de Qillqa al cargar (data-qillqa-extension, con su versión). */
export const extensionInstalada = (): boolean => Boolean(document.documentElement.dataset.qillqaExtension)

type Paquete = { destinos?: { seguimiento?: string; mesa_partes?: string }[] } & Record<string, unknown>

/**
 * Abre la página (desde un clic: la pestaña se abre antes de esperar a la red, o el navegador la bloquea) y le pasa
 * el paquete del documento a la extensión. `url` puede salir del paquete (la página de seguimiento de la entidad).
 * Devuelve la dirección abierta, o '' si no hubo a dónde ir.
 */
export async function abrirConExtension(
  documentoId: number | string,
  modo: ModoExtension,
  url: string | ((p: Paquete) => string),
): Promise<{ abierta: string; extension: boolean }> {
  const pestana = window.open(typeof url === 'string' ? url : 'about:blank', '_blank')
  const paquete = await api<Paquete>(`/api/mesa/documentos/${documentoId}?modo=${modo}`)
  const destino = typeof url === 'string' ? url : url(paquete)
  if (!destino) { pestana?.close(); return { abierta: '', extension: extensionInstalada() } }
  if (pestana && typeof url !== 'string') pestana.location.href = destino
  if (pestana) pestana.opener = null
  if (!extensionInstalada()) return { abierta: destino, extension: false }
  window.postMessage(
    { qillqa: 'mesa', url: destino, paquete, token: localStorage.getItem('qillqa_token') ?? '', api: location.origin },
    location.origin,
  )
  return { abierta: destino, extension: true }
}
