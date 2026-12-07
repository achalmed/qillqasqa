/**
 * Un TEXTO del informe de la Semana en un editor rico, como el cuerpo de un documento (2026-11-11; Edison: «el editor
 * del informe debe llegar al nivel visual y funcional del editor de gestión documental»). Se ve como saldrá en el PDF
 * (negrita en negrita, la lista con viñetas) y guarda el Markdown mínimo que el generador imprime
 * (src/markdownInforme.ts): ni más ni menos de lo que llega al PDF, por eso la barra solo trae lo que el informe sabe
 * imprimir.
 *
 *   - La barra es la de los editores de Qillqa (`Boton` y `barraFija` de BarraFormato): tenue en reposo, viva al
 *     escribir, y se queda arriba al desplazar un texto largo.
 *   - Al seleccionar, la barrita de negrita, cursiva y tachado (como MenuFlotante).
 *   - Citas: «Ley …», «Oficio …» o «@» abren la lista de referencias (AutocompletarReferencias + PopupReferencias, las
 *     del editor de documentos); elegir registra la relación con la semana, como hacía AreaMarkdown.
 *
 * Reemplaza a AreaMarkdown en la pestaña «Informe»; los diálogos de actividades siguen con aquel.
 */
import { useContext, useEffect, useMemo, useRef, useState } from 'react'
import { EditorContent, useEditor, useEditorState } from '@tiptap/react'
import { BubbleMenu } from '@tiptap/react/menus'
import StarterKit from '@tiptap/starter-kit'
import Box from '@mui/material/Box'
import Divider from '@mui/material/Divider'
import Paper from '@mui/material/Paper'
import Typography from '@mui/material/Typography'
import UndoIcon from '@mui/icons-material/Undo'
import RedoIcon from '@mui/icons-material/Redo'
import FormatBoldIcon from '@mui/icons-material/FormatBold'
import FormatItalicIcon from '@mui/icons-material/FormatItalic'
import StrikethroughSIcon from '@mui/icons-material/StrikethroughS'
import FormatListBulletedIcon from '@mui/icons-material/FormatListBulleted'
import { api } from '@qillqa/tiqsi'
import { Boton, barraFija, estiloContenido } from '../BarraFormato'
import PopupReferencias from '../PopupReferencias'
import { AutocompletarReferencias, crearControl } from '../../extensiones/AutocompletarReferencias'
import { Referencia } from '../../extensiones/Referencia'
import type { ResultadoReferencia } from '../qillqasqa/referencias'
import { OrigenCitas } from './AreaMarkdown'
import { docAMd, mdAHtml, palabrasMd } from '../../markdownInforme'
import TableChartIcon from '@mui/icons-material/TableChart'
import { CabeceraAlineada, CeldaAlineada, FilaHoja, HojaAutomatica, TablaRotulada, VistaHoja } from '@qillqa/tiqsi/hoja'
import { BarraTabla, ManijasTabla, MenuTabla, useMenuTabla } from '@qillqa/tiqsi/hoja/editor'

// Solo lo que el informe imprime: párrafos, listas con viñetas, negrita, cursiva y tachado. El nodo final se apaga: con
// varios editores en la página cada uno añadiría su párrafo vacío (como en esquema.ts).
const Kit = StarterKit.configure({
  heading: false, blockquote: false, codeBlock: false, code: false, horizontalRule: false, orderedList: false,
  underline: false, link: false, hardBreak: false, trailingNode: false,
})
// Las tablas (2026-11-12): la misma tabla de Gestión documental, con su barra, sus manijas y su menú. El informe guarda
// sus VALORES como tabla Markdown (markdownInforme.ts); una fórmula queda como su resultado.
const TablaInforme = TablaRotulada.configure({ resizable: false })
const cajaFlotante = { display: 'flex', alignItems: 'center', gap: 0.25, px: 0.5, py: 0.25, borderRadius: 2.5, border: '1px solid', borderColor: 'divider' } as const

export default function EditorTextoInforme({ clave, etiqueta, ayuda, valor, alCambiar, minimo = 120 }: {
  clave: string
  etiqueta: string
  ayuda?: string
  valor: string
  alCambiar: (v: string) => void
  /** Alto mínimo del texto, en px (la crónica pide más). */
  minimo?: number
}) {
  const origen = useContext(OrigenCitas)
  const control = useMemo(crearControl, [])
  // Lo último que este editor entregó: un `valor` distinto viene de fuera (recargar, lo guardado por otro).
  const emitido = useRef(valor)
  const alCambiarRef = useRef(alCambiar)
  alCambiarRef.current = alCambiar
  const [foco, setFoco] = useState(false)
  const editor = useEditor({
    extensions: [Kit, Referencia, AutocompletarReferencias.configure({ control }), TablaInforme, FilaHoja, CabeceraAlineada, CeldaAlineada, HojaAutomatica, VistaHoja],
    content: mdAHtml(valor),
    // El editor vive mientras la pestaña: sin repintar en cada transacción (la barra lee su estado con useEditorState).
    shouldRerenderOnTransaction: false,
    onUpdate: ({ editor: e }) => {
      const md = docAMd(e.getJSON())
      if (md === emitido.current) return
      emitido.current = md
      alCambiarRef.current(md)
    },
    onFocus: () => setFoco(true),
    onBlur: () => setFoco(false),
  })
  useEffect(() => {
    if (!editor || valor === emitido.current) return
    // Llegó otro texto (no lo escribió este editor): se pone sin marcarlo como cambio ni tocar el historial.
    emitido.current = valor
    editor.commands.setContent(mdAHtml(valor), { emitUpdate: false })
  }, [editor, valor])

  const est = useEditorState({
    editor,
    selector: ({ editor: e }) => (e ? {
      negrita: e.isActive('bold'), cursiva: e.isActive('italic'), tachado: e.isActive('strike'), vinetas: e.isActive('bulletList'), tabla: e.isActive('table'),
      deshacer: e.can().undo(), rehacer: e.can().redo(), vacio: e.isEmpty,
    } : null),
  })
  const elegirCita = (r: ResultadoReferencia) => {
    if (!origen) return
    void api('/api/referencias/texto', {
      method: 'POST',
      body: JSON.stringify({ origen, contexto: clave ? `informe:${clave}` : 'informe', tipo: r.tipo, id: r.id, texto: r.texto, nota: r.nota ?? '' }),
    }).catch(() => {})
  }
  const menuTabla = useMenuTabla()
  const n = palabrasMd(valor)
  const cadena = () => editor!.chain().focus()

  return (
    <Box>
      {etiqueta && (
        <Typography component="label" sx={{ display: 'block', fontSize: 13, fontWeight: 600, color: foco ? 'primary.main' : 'text.secondary', mb: 0.5 }}
          onClick={() => editor?.commands.focus('end')}>
          {etiqueta}
        </Typography>
      )}
      <Paper variant="outlined" sx={{ p: 2, overflow: 'visible', borderColor: foco ? 'primary.main' : 'divider', transition: 'border-color .15s' }}>
        <Box sx={barraFija(foco)}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.25, flexWrap: 'wrap', '& .MuiIconButton-root': { opacity: foco ? 1 : 0.6 } }}
          onMouseDown={(e: React.MouseEvent) => e.preventDefault()}>
          {editor && est && (
            <>
              <Boton icono={<UndoIcon fontSize="small" />} etiqueta="Deshacer (Ctrl+Z)" accion={() => cadena().undo().run()} deshabilitado={!est.deshacer} />
              <Boton icono={<RedoIcon fontSize="small" />} etiqueta="Rehacer (Ctrl+Y)" accion={() => cadena().redo().run()} deshabilitado={!est.rehacer} />
              <Divider orientation="vertical" flexItem sx={{ mx: 0.5 }} />
              <Boton icono={<FormatBoldIcon fontSize="small" />} activo={est.negrita} etiqueta="Negrita (Ctrl+B)" accion={() => cadena().toggleBold().run()} />
              <Boton icono={<FormatItalicIcon fontSize="small" />} activo={est.cursiva} etiqueta="Cursiva (Ctrl+I)" accion={() => cadena().toggleItalic().run()} />
              <Boton icono={<StrikethroughSIcon fontSize="small" />} activo={est.tachado} etiqueta="Tachado: lo que se quita al revisar (sale tachado en el borrador)" accion={() => cadena().toggleStrike().run()} />
              <Boton icono={<FormatListBulletedIcon fontSize="small" />} activo={est.vinetas} etiqueta="Viñetas (o «- » al empezar la línea)" accion={() => cadena().toggleBulletList().run()} />
              <Boton icono={<TableChartIcon fontSize="small" />} activo={est.tabla} etiqueta={est.tabla ? 'Tabla: use su barra (abajo) o el clic derecho' : 'Insertar tabla'} deshabilitado={est.tabla}
                accion={() => cadena().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run()} />
            </>
          )}
          <Box sx={{ flex: 1 }} />
          <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>
            {n.toLocaleString('es-PE')} palabra{n === 1 ? '' : 's'}
          </Typography>
        </Box>
        <Box sx={{ display: 'flex', flexWrap: 'wrap' }} onMouseDown={(e: React.MouseEvent) => { if ((e.target as HTMLElement).closest('button')) e.preventDefault() }}>
          <BarraTabla editor={editor} />
        </Box>
        </Box>
        <Box
          onClick={() => { if (!foco) editor?.commands.focus() }}
          sx={{
            ...estiloContenido,
            position: 'relative', cursor: 'text', fontSize: 16, lineHeight: 1.6,
            '& .ProseMirror': { outline: 'none', minHeight: minimo },
            '& .ProseMirror p': { my: 0.75 },
            '& .ProseMirror > :first-child': { mt: 0 },
            '& .ProseMirror s': { color: 'text.secondary' },
          }}
        >
          {est?.vacio && (
            <Typography aria-hidden sx={{ position: 'absolute', top: 0, left: 0, color: 'text.disabled', pointerEvents: 'none', fontSize: 16 }}>
              Por escribir. «@» para citar.
            </Typography>
          )}
          <EditorContent editor={editor} onContextMenu={menuTabla.abrir(editor)} />
          <ManijasTabla editor={editor} />
          <PopupReferencias editor={editor} control={control} contexto="informe" alElegir={elegirCita} />
        </Box>
      </Paper>
      <MenuTabla estado={menuTabla.estado} alCerrar={menuTabla.cerrar} />
      {ayuda && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5, mx: 1.75 }}>{ayuda}</Typography>}
      {editor && (
        <BubbleMenu editor={editor} shouldShow={({ editor: e, from, to }) => e.isEditable && from !== to} options={{ placement: 'top', offset: 8 }}>
          <Paper elevation={4} sx={cajaFlotante} onMouseDown={(e) => e.preventDefault()}>
            <Boton icono={<FormatBoldIcon fontSize="small" />} etiqueta="Negrita" activo={est?.negrita} accion={() => cadena().toggleBold().run()} />
            <Boton icono={<FormatItalicIcon fontSize="small" />} etiqueta="Cursiva" activo={est?.cursiva} accion={() => cadena().toggleItalic().run()} />
            <Boton icono={<StrikethroughSIcon fontSize="small" />} etiqueta="Tachado" activo={est?.tachado} accion={() => cadena().toggleStrike().run()} />
          </Paper>
        </BubbleMenu>
      )}
    </Box>
  )
}
