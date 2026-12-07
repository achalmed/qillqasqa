// Grafico — nodo TipTap de un gráfico estadístico dentro del texto (2026-11-18).
//
// Bloque ATÓMICO que guarda los DATOS, no una imagen: tipo (barras, columnas, líneas, cronología), título, fuente, nota,
// título del eje, unidad, orden y las filas (`datos`, JSON en texto: Yjs y el servidor de colaboración lo guardan tal
// cual). El serializador (qillqasqa/latex/grafico.py) lo dibuja en vectores con TikZ, con «FIGURA — N° n» encima y la
// fuente debajo; aquí se ve una vista previa en SVG (grafico.ts). Se edita seleccionándolo y pulsando «Gráfico».
import { Node, mergeAttributes } from '@tiptap/core'
import { avisosGrafico, svgGrafico, type AtributosGrafico } from '../grafico.ts'

declare module '@tiptap/core' {
  interface Commands<ReturnType> {
    grafico: {
      insertarGrafico: (attrs: Partial<AtributosGrafico>) => ReturnType
    }
  }
}

const atributo = (nombre: string, defecto: string) => ({
  default: defecto,
  parseHTML: (el: HTMLElement) => el.getAttribute(`data-${nombre}`) ?? defecto,
  renderHTML: (attrs: Record<string, unknown>) => ({ [`data-${nombre}`]: attrs[nombre] }),
})

export const Grafico = Node.create({
  name: 'grafico',
  group: 'block',
  atom: true,
  selectable: true,
  draggable: true,

  addAttributes() {
    return {
      tipo: atributo('tipo', 'barras'),
      titulo: atributo('titulo', ''),
      fuente: atributo('fuente', ''),
      nota: atributo('nota', ''),
      eje: atributo('eje', ''),
      unidad: atributo('unidad', ''),
      ordenar: atributo('ordenar', ''),
      datos: atributo('datos', '{"series":[],"filas":[]}'),
    }
  },

  parseHTML() {
    return [{ tag: 'figure[data-grafico]' }]
  },

  renderHTML({ HTMLAttributes }) {
    return ['figure', mergeAttributes(HTMLAttributes, { 'data-grafico': '' })]
  },

  addCommands() {
    return {
      insertarGrafico: (attrs) => ({ commands }) => commands.insertContent({ type: this.name, attrs }),
    }
  },

  addNodeView() {
    return ({ node }) => {
      const a = node.attrs as AtributosGrafico
      const figura = document.createElement('figure')
      figura.setAttribute('data-grafico', '')
      figura.contentEditable = 'false'
      figura.style.cssText = 'margin:12px auto;max-width:640px;cursor:grab'
      const rotulo = document.createElement('figcaption')
      rotulo.style.cssText = 'text-align:center;font-size:13px;margin-bottom:4px'
      const b = document.createElement('b')
      b.textContent = 'FIGURA — N° (se numera en el PDF)'
      const i = document.createElement('i')
      i.style.display = 'block'
      i.textContent = a.titulo || '(sin título)'
      rotulo.append(b, i)
      const dibujo = document.createElement('div')
      // El SVG lo arma grafico.ts escapando todo texto (no hay HTML del usuario).
      dibujo.innerHTML = svgGrafico(a) || '<p style="text-align:center;color:#888">Sin datos: seleccione el gráfico y pulse «Gráfico».</p>'
      const pie = document.createElement('div')
      pie.style.cssText = 'font-size:12px;margin-top:4px'
      if (a.fuente) pie.textContent = `Fuente: ${a.fuente}`
      const faltan = avisosGrafico(a)
      if (faltan.length) {
        const aviso = document.createElement('span')
        aviso.style.cssText = 'display:block;color:#8a6d1a;font-size:12px'
        aviso.textContent = faltan.join(' ')
        pie.appendChild(aviso)
      }
      figura.append(rotulo, dibujo, pie)
      return { dom: figura }
    }
  },
})
