/**
 * EL EDITOR de una sección del Formato Word (2026-10-19), local o en edición simultánea: el mismo
 * arreglo que el formulario (`EditorDocumento`) y que la parte de un proyecto (`EditorParteCompartida`):
 * con un `nombreCompartido` (`doc:<id>:<generación>` o `pl:<pid>:<parte>:<generación>`) se conecta al
 * servidor de texto compartido (Yjs/Hocuspocus) y carga Collaboration + los cursores; sin él, el editor
 * local con su historial de deshacer. Un solo lugar para esa decisión en todos los módulos.
 */
import { useEffect, useMemo, useRef } from 'react'
import { useEditor, type Editor } from '@tiptap/react'
import type { AnyExtension } from '@tiptap/core'
import Collaboration from '@tiptap/extension-collaboration'
import CollaborationCaret from '@tiptap/extension-collaboration-caret'
import type { HocuspocusProvider } from '@hocuspocus/provider'
import { colorDe, useProveedorCompartido, type EstadoConexion } from '../textoCompartido'
import { AutocompletarReferencias, type ControlReferencias } from '../../extensiones/AutocompletarReferencias'
import { Ortografia } from '@qillqa/tiqsi/editor/Ortografia.ts'
import * as diccionario from '@qillqa/tiqsi/editor/diccionario.ts'
import { aplicarIdioma, leerIdioma, leerOrtografia } from './menus'

export function useEditorWord({ extensiones, nombreCompartido, control, alRecargar, alFallar }: {
  /** `extensionesDocumento` o `extensionesParte`: se llaman con `{historial:false}` en compartido. */
  extensiones: (o?: { historial?: boolean }) => AnyExtension[]
  nombreCompartido: string | null
  /** El control del autocompletado de referencias («Ley…», «@…»), uno por sección; lo escucha `PopupReferencias`. */
  control?: ControlReferencias
  alRecargar: () => void
  alFallar: (motivo: string) => void
}): { editor: Editor | null; proveedor: HocuspocusProvider | null; estado: EstadoConexion; enVivo: boolean } {
  // Las llamadas de vuelta por ref: el proveedor no debe reconectarse porque cambie una closure.
  const recargarRef = useRef(alRecargar)
  recargarRef.current = alRecargar
  const fallarRef = useRef(alFallar)
  fallarRef.current = alFallar
  const { proveedor, estado } = useProveedorCompartido(nombreCompartido, {
    alRecargar: () => recargarRef.current(),
    alFallar: (m) => fallarRef.current(m),
  })
  const yo = localStorage.getItem('qillqa_nombre') ?? 'Yo'
  const lista = useMemo(
    () => {
      const base = proveedor
        ? [...extensiones({ historial: false }), Collaboration.configure({ document: proveedor.document }), CollaborationCaret.configure({ provider: proveedor, user: { name: yo, color: colorDe(yo) } })]
        : extensiones()
      const conControl = control ? [...base, AutocompletarReferencias.configure({ control })] : base
      // El corrector de la casa (2026-11-28): Hunspell del servidor más el diccionario de la entidad. Va aquí y no en
      // `esquema.ts` porque solo pinta decoraciones: no cambia el esquema, así que no toca a Yjs ni al servidor de
      // edición simultánea (y montarlo no obliga a reiniciar nada).
      return [...conControl, Ortografia.configure({ activa: leerOrtografia(), lengua: leerIdioma() })]
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [proveedor, yo, control],
  )
  // La ortografía es la de Qillqa, no la del navegador (2026-11-28): el del navegador no deja preguntarle qué marcó
  // ni enseñarle una palabra, y su «Agregar al diccionario» se quedaba en el perfil de Chrome de cada persona. La
  // barra lo apaga y lo prende igual que antes (Herramientas › Ortografía).
  // El idioma elegido (español por defecto; Herramientas › Idioma del texto) en la página y en el editor.
  aplicarIdioma()
  const editor = useEditor({ extensions: lista, shouldRerenderOnTransaction: false, editorProps: { attributes: { spellcheck: 'false', lang: leerIdioma() } } }, [lista])
  // Si el servidor no tiene el corrector instalado, vuelve el del navegador: antes quedarse con el de siempre que
  // dejar a alguien escribiendo sin ninguno.
  useEffect(() => {
    if (!editor || !leerOrtografia()) return
    let vivo = true
    void diccionario.cargar(leerIdioma()).then(() => {
      if (vivo && !diccionario.disponible() && !editor.isDestroyed) editor.view.dom.setAttribute('spellcheck', 'true')
    })
    return () => { vivo = false }
  }, [editor])
  return { editor, proveedor, estado, enVivo: proveedor !== null }
}
