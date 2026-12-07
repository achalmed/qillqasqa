/**
 * Lo único de la web de Qillqasqa que otros pueden importar, además de su manifiesto (Q6b-3, 2026-10-21): cómo se lee
 * el estado de un proyecto de ley (el Mapa de relaciones lo muestra en la ficha de un nodo y en su filtro) y el de un
 * documento (la ficha de un contacto del Directorio lista los que se le enviaron; 2026-11-13).
 */

export { ETIQUETA_ESTADO } from '../../estados'

export const ETIQUETA_ESTADO_PROYECTO: Record<string, string> = {
  idea: 'Idea', en_elaboracion: 'En elaboración', en_revision: 'En revisión',
  listo_para_presentar: 'Listo para presentar', presentado: 'Presentado', en_comision: 'En comisión',
  dictaminado: 'Dictaminado', en_pleno: 'En el Pleno', aprobado: 'Aprobado', ley_publicada: 'Ley publicada',
  archivado: 'Archivado', retirado: 'Retirado',
}
