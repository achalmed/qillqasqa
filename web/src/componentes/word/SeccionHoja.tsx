/**
 * UNA HOJA del módulo Hojas (2026-11-19) en el Formato Word: la misma hoja (`PaginaWord`) y el mismo editor que un
 * documento, pero sin formulario ni trámite: su nombre arriba (no se imprime, salvo que se pida) y el texto libre.
 * Se guarda sola a los pocos segundos de dejar de escribir (`PUT /api/hojas/{id}` con `version_base`; 409
 * `hoja_modificada`: se avisa y se carga lo vigente).
 *
 * Desde el 2026-12-07 la hoja es el lugar de las tablas y figuras de Consolidados y del Observatorio: una tabla se llena
 * desde un consolidado y queda VINCULADA (`hoja:N`, el mismo camino que un documento: TablaVinculada.tsx), y se pone al
 * día sola al abrirla y cada 30 s; el reemplazo pasa por el guardado de siempre.
 */
import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react'
import { EditorContent } from '@tiptap/react'
import { NodeSelection } from '@tiptap/pm/state'
import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import FormControlLabel from '@mui/material/FormControlLabel'
import InputBase from '@mui/material/InputBase'
import MenuItem from '@mui/material/MenuItem'
import Select from '@mui/material/Select'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { extensionesDocumento } from '../../extensiones/esquema'
import { EVENTO_ABRIR_NOTA } from '../../extensiones/NotaAlPie'
import PaginaWord, { estilosHoja } from './PaginaWord'
import { useEditorWord } from './useEditorWord'
import { crearControl, type ControlReferencias } from '../../extensiones/AutocompletarReferencias'
import { BarraTablaVinculada, useTablasVinculadas } from '../TablaVinculada'
import type { ManejadorSeccion } from './SeccionWord'
import type { NotaResumen } from './PanelEstructura'
import { api, ErrorApi, PALETA } from '@qillqa/tiqsi'

export interface HojaDatos {
  id: number
  titulo: string
  nombre: string
  imprimir_titulo: boolean
  /** El papel del PDF (2026-12-07): camara, congreso o blanco (servicios/hojas_formatos.py). */
  papel: string
  compartida: boolean
  mia: boolean
  dueno: string
  palabras: number
  version: number
  /** El PDF guardado es posterior al último guardado (servicios/hojas.py::pdf_al_dia); sin el dato, no se sabe. */
  pdf_al_dia?: boolean
  actualizada_en: string | null
  editable: boolean
  cuerpo?: object
}

/** Un papel que la hoja puede llevar (`GET /api/hojas/formatos`). */
export interface PapelHoja { clave: string; nombre: string; descripcion: string; orientacion?: string }

/** La hoja apaisada (2026-12-10; hoja.cls «apaisado»): A4 horizontal con márgenes de 1,5 cm. */
export const PAPEL_APAISADO = { anchoCm: 29.7, altoCm: 21, margenCm: 1.5 }
/** ¿Ese papel es horizontal? Lo dice el servidor (`orientacion`), no una clave escrita aquí. */
export const esApaisado = (papeles: PapelHoja[] | undefined, clave: string | undefined) =>
  (papeles ?? []).find((x) => x.clave === clave)?.orientacion === 'horizontal'

/** Lo que la página pide a la hoja: lo de toda sección y cambiar un dato suyo (compartir) con su versión al día. */
export interface ManejadorHoja extends ManejadorSeccion {
  cambiar: (datos: Record<string, unknown>) => Promise<boolean>
}

function notasDe(editor: ReturnType<typeof useEditorWord>['editor']): NotaResumen[] {
  const salida: NotaResumen[] = []
  editor?.state.doc.descendants((n, pos) => {
    if (n.type.name === 'footnote') salida.push({ pos, texto: String(n.attrs.texto ?? '') })
    return true
  })
  return salida
}

const SeccionHoja = forwardRef<ManejadorHoja, {
  hoja: HojaDatos
  anchoHoja: number
  alEditor: (editor: ReturnType<typeof useEditorWord>['editor'], control?: ControlReferencias) => void
  /** Lo que cambió en la lista (nombre, compartida, versión, sin guardar) y las notas al pie del panel. */
  alCambio: (h: HojaDatos, sucio: boolean, notas: NotaResumen[]) => void
  alRecargar: () => Promise<unknown>
  alAviso: (tipo: 'success' | 'info' | 'warning' | 'error', texto: string) => void
  /** Los papeles para elegir (vacío: el selector no se muestra). */
  papeles?: PapelHoja[]
}>(function SeccionHoja({ hoja, anchoHoja, alEditor, alCambio, alRecargar, alAviso, papeles = [] }, ref) {
  const [titulo, setTitulo] = useState(hoja.titulo)
  const [sucio, setSucio] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  const sucioRef = useRef(false)
  const baseRef = useRef(hoja.version)
  const tituloRef = useRef(hoja.titulo)
  const temporizador = useRef<number | null>(null)
  const contenedor = useRef<HTMLDivElement | null>(null)
  const editable = hoja.editable

  const controlReferencias = useMemo(crearControl, [])
  const { editor } = useEditorWord({
    extensiones: extensionesDocumento,
    nombreCompartido: null,
    control: controlReferencias,
    alRecargar: () => void alRecargar(),
    alFallar: () => {},
  })
  useEffect(() => { alEditor(editor, controlReferencias); return () => alEditor(null) }, [editor, alEditor, controlReferencias])
  // Sin edición simultánea (proveedor nulo): esta pestaña es la única que pone al día sus tablas vinculadas.
  useTablasVinculadas(editable ? editor : null, `hoja:${hoja.id}`)

  const guardarRef = useRef<() => Promise<boolean>>(async () => false)
  const marcarSucio = useCallback(() => {
    sucioRef.current = true
    setSucio(true)
    if (temporizador.current) window.clearTimeout(temporizador.current)
    temporizador.current = window.setTimeout(() => void guardarRef.current(), 2000)
  }, [])

  // Lo guardado, en el editor, una vez por hoja (y cuando el servidor trae otra versión).
  useEffect(() => { baseRef.current = hoja.version }, [hoja.version])
  useEffect(() => {
    if (!editor) return
    editor.chain().command(({ tr }) => { tr.setMeta('addToHistory', false); return true }).setContent((hoja.cuerpo as object) ?? { type: 'doc', content: [] }, { emitUpdate: false }).run()
    editor.setEditable(editable, false)
    setTitulo(hoja.titulo)
    tituloRef.current = hoja.titulo
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editor, hoja.id, hoja.cuerpo, editable])
  useEffect(() => {
    if (!editor) return
    const alCambiar = () => { marcarSucio(); alCambio(hoja, true, notasDe(editor)) }
    editor.on('update', alCambiar)
    return () => { editor.off('update', alCambiar) }
  }, [editor, hoja, alCambio, marcarSucio])
  useEffect(() => { alCambio(hoja, sucio, notasDe(editor)) }, [hoja, sucio, editor, alCambio])

  const guardar = useCallback(async (extra: Record<string, unknown> = {}): Promise<boolean> => {
    if (!editable) return true
    if (!sucioRef.current && !Object.keys(extra).length) return true
    if (temporizador.current) window.clearTimeout(temporizador.current)
    const datos = { ...(sucioRef.current ? { cuerpo: editor?.getJSON(), titulo: tituloRef.current } : {}), ...extra, version_base: baseRef.current }
    setGuardando(true)
    try {
      const r = await api<HojaDatos>(`/api/hojas/${hoja.id}`, { method: 'PUT', body: JSON.stringify(datos) })
      baseRef.current = r.version
      sucioRef.current = false
      setSucio(false)
      setError('')
      alCambio({ ...hoja, ...r }, false, notasDe(editor))
      return true
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 409) {
        sucioRef.current = false
        setSucio(false)
        await alRecargar()
        alAviso('warning', 'Otra persona guardó esta hoja antes: se cargó lo último.')
        return false
      }
      setError(e instanceof Error ? e.message : 'No se pudo guardar.')
      return false
    } finally {
      setGuardando(false)
    }
  }, [editor, editable, hoja, alCambio, alRecargar, alAviso])
  guardarRef.current = () => guardar()
  // Al salir de la hoja (otra hoja, otra pantalla), lo pendiente se guarda.
  useEffect(() => () => { if (sucioRef.current) void guardarRef.current() }, [])

  useImperativeHandle(ref, () => ({
    guardar: () => guardar(),
    cambiar: (datos: Record<string, unknown>) => guardar(datos),
    recargar: () => alRecargar(),
    editor,
    sucio,
    desplazar: () => contenedor.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }),
    irANota: (pos: number) => {
      if (!editor) return
      try {
        const sel = NodeSelection.create(editor.state.doc, pos)
        editor.view.dispatch(editor.state.tr.setSelection(sel).scrollIntoView())
        editor.view.focus()
        editor.view.dom.dispatchEvent(new CustomEvent(EVENTO_ABRIR_NOTA, { detail: { texto: sel.node.attrs.texto } }))
      } catch { /* la nota ya no está */ }
    },
  }), [guardar, alRecargar, editor, sucio])

  const letra = anchoHoja < 560 ? 15 : 14.5
  // En la hoja apaisada, como en su PDF: la letra de los datos y los cuadros en letra pequeña, para que quepan ocho columnas.
  const apaisada = esApaisado(papeles, hoja.papel)
  // Una lista dentro de una celda, como en el PDF: sin viñeta, cada elemento en su renglón y, si dobla, lo que sigue un
  // poco adentro; bajo un renglón que la anuncia (la hora, la ley), la lista entera sangrada.
  const listaEnCelda = {
    '& .ProseMirror td ul, & .ProseMirror th ul': { listStyle: 'none', m: 0, p: 0 },
    '& .ProseMirror td * + ul, & .ProseMirror th * + ul': { pl: '0.7em' },
    '& .ProseMirror td li p, & .ProseMirror th li p': { mb: 0, pl: '0.6em', textIndent: '-0.6em' },
  }
  const estilos = apaisada
    ? { ...estilosHoja(letra - 1), textAlign: 'left', fontFamily: 'Inter, system-ui, sans-serif',
        '& .ProseMirror table': { borderCollapse: 'collapse', width: '100%', my: 1, fontSize: '0.84em', lineHeight: 1.35 },
        // Las celdas, en bandera, como en el PDF (el párrafo trae «justify» escrito en su estilo: de ahí el !important).
        '& .ProseMirror td p, & .ProseMirror th p': { textAlign: 'left !important', mb: 0.5 },
        '& .ProseMirror td, & .ProseMirror th': { border: '1px solid', borderColor: 'divider', p: '3px 5px', verticalAlign: 'top' },
        ...listaEnCelda }
    : { ...estilosHoja(letra), ...listaEnCelda }
  const franja = (
    <>
      <InputBase
        value={titulo}
        placeholder={hoja.nombre && !hoja.titulo ? hoja.nombre : 'Nombre de la hoja'}
        readOnly={!editable}
        onChange={(e) => { setTitulo(e.target.value); tituloRef.current = e.target.value; marcarSucio() }}
        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); editor?.commands.focus('start') } }}
        inputProps={{ 'aria-label': 'Nombre de la hoja', maxLength: 200 }}
        sx={{ flex: 1, minWidth: 120, fontWeight: 700, fontSize: 15, color: 'primary.main' }}
      />
      <FormControlLabel
        control={<Checkbox size="small" checked={hoja.imprimir_titulo} disabled={!editable} onChange={(e) => void guardar({ imprimir_titulo: e.target.checked })} />}
        label={<Typography variant="caption">Imprimir como título</Typography>}
        sx={{ mr: 0 }}
      />
      {papeles.length > 0 && (
        <Tooltip title={papeles.find((x) => x.clave === hoja.papel)?.descripcion ?? ''} disableInteractive>
          <Select size="small" variant="standard" disableUnderline value={hoja.papel} disabled={!editable}
            onChange={(e) => void guardar({ papel: e.target.value })}
            inputProps={{ 'aria-label': 'Papel del PDF' }}
            renderValue={(v) => <Typography variant="caption">Papel: {papeles.find((x) => x.clave === v)?.nombre ?? v}</Typography>}
            sx={{ minWidth: 0, '& .MuiSelect-select': { py: 0.25 } }}>
            {papeles.map((x) => (
              <MenuItem key={x.clave} value={x.clave} sx={{ display: 'block', maxWidth: 360, whiteSpace: 'normal' }}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>{x.nombre}</Typography>
                <Typography variant="caption" color="text.secondary">{x.descripcion}</Typography>
              </MenuItem>
            ))}
          </Select>
        </Tooltip>
      )}
      {hoja.compartida && <Chip size="small" label={hoja.mia ? 'Compartida' : `De ${hoja.dueno || 'otra persona'}`} sx={{ height: 20, fontSize: 11, fontWeight: 600, color: PALETA.textoTenue }} />}
      {editable && <Typography variant="caption" sx={{ color: sucio ? 'warning.main' : 'text.secondary', minWidth: 72, textAlign: 'right' }}>{guardando ? 'Guardando…' : sucio ? 'Sin guardar' : 'Guardado'}</Typography>}
      {error && <Typography variant="caption" color="error">{error}</Typography>}
    </>
  )
  return (
    <Box ref={contenedor}>
      <PaginaWord id={`hoja-${hoja.id}`} anchoHoja={anchoHoja} campos={undefined} activo franja={franja} papel={apaisada ? PAPEL_APAISADO : undefined}
        aviso={!editable ? 'Esta hoja se puede leer, no cambiar.' : undefined} alActivar={() => {}}>
        {hoja.imprimir_titulo && (titulo || hoja.nombre) && (
          <Typography sx={{ fontSize: letra + 2, fontWeight: 700, textAlign: 'center', mb: 2, fontFamily: 'inherit' }}>{titulo || hoja.nombre}</Typography>
        )}
        <Box sx={estilos}><EditorContent editor={editor} /></Box>
      </PaginaWord>
      {editable && <BarraTablaVinculada editor={editor} documento={`hoja:${hoja.id}`} alAviso={(texto, error) => alAviso(error ? 'error' : 'success', texto)} />}
    </Box>
  )
})

export default SeccionHoja
