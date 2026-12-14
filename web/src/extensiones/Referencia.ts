// Referencia — nodo TipTap de una cita elegida en el autocompletado (2026-10-06).
//
// Inline y ATÓMICO, como la nota al pie: se ve y se imprime como su texto normal
// («Ley N° 27795, Ley de Demarcación y Organización Territorial»), con un subrayado
// tenue en el editor. Guarda a QUÉ apunta ({tipo, id}): al guardar, el servidor lo
// vuelve relación (backend/app/servicios/relaciones.py) y el serializador escribe solo
// el texto (más la referencia en nota al pie si es una obra: atributo `nota`). Desde el
// 2026-10-06 las obras vienen de ZOTERO (tipo `zotero`): su cita en el texto «(Cotler, 1978)»
// y su referencia las formatea Zotero; los nodos `libro` (calibre:N) de antes siguen valiendo.
//
// Está en esquema.ts: el servidor de edición simultánea debe conocer el nodo o lo
// descartaría al pasar de Yjs a JSON.
//
// `enviado` (2026-12-13, la matriz de Hojas: «los oficios enviados, que se marquen con verde o un check»): lo pone el
// SERVIDOR al abrir la hoja en la cita de un documento que ya salió (servicios/hojas_citas.py) y aquí solo se pinta, en
// verde y con su visto. Nadie lo escribe: si viaja de vuelta al guardar, el servidor lo recalcula al abrir.
import { Node, mergeAttributes } from '@tiptap/core'

const NOMBRE_TIPO: Record<string, string> = {
  norma: 'Norma',
  documento: 'Documento',
  proyecto: 'Proyecto de ley',
  semana: 'Semana de representación',
  pedido: 'Pedido',
  persona: 'Persona',
  institucion: 'Institución',
  libro: 'Libro',
  zotero: 'Obra de Zotero',
  entrada: 'Documento recibido',
}

export const Referencia = Node.create({
  name: 'referencia',
  inline: true,
  group: 'inline',
  atom: true,
  selectable: true,

  addAttributes() {
    const attr = (nombre: string) => ({
      default: '',
      parseHTML: (el: HTMLElement) => el.getAttribute(`data-${nombre}`) ?? '',
      renderHTML: (attrs: Record<string, unknown>) => ({ [`data-${nombre}`]: String(attrs[nombre] ?? '') }),
    })
    return { tipo: attr('tipo'), id: attr('id'), texto: attr('texto'), nota: attr('nota'), enviado: attr('enviado') }
  },

  parseHTML() {
    return [{ tag: 'span[data-referencia]' }]
  },

  renderHTML({ node, HTMLAttributes }) {
    const tipo = String(node.attrs.tipo ?? '')
    const enviado = tipo === 'documento' && String(node.attrs.enviado ?? '').trim() !== ''
    // La cita de una sola palabra («OF-0284», «#586») no se parte: el navegador corta en el guion y en una celda
    // angosta dejaba «OF-» arriba y el número abajo. La larga sí tiene espacios y se acomoda a su renglón.
    const corta = !/\s/.test(String(node.attrs.texto ?? '').trim())
    return [
      'span',
      mergeAttributes(HTMLAttributes, {
        'data-referencia': '',
        class: `referencia referencia-${tipo}${corta ? ' referencia-corta' : ''}${enviado ? ' referencia-enviada' : ''}`,
        title: enviado
          ? 'Documento enviado'
          : `Cita enlazada (${(NOMBRE_TIPO[tipo] ?? 'referencia').toLowerCase()}): queda relacionada al guardar`,
      }),
      String(node.attrs.texto ?? ''),
    ]
  },

  // Copiar, contar palabras y comparar versiones ven el texto, no un hueco.
  renderText({ node }) {
    return String(node.attrs.texto ?? '')
  },
})
