/**
 * LAS TABLAS VINCULADAS A UN CONSOLIDADO en el editor (2026-11-12; servidor: servicios/tablas_vinculadas.py; anfitrión:
 * `/api/consolidados/documentos/*` de Qillqa).
 *
 * Edison: «los documentos que usan consolidados quedan vinculados al consolidado que los generó: si en el consolidado
 * cambian columnas, filtros o CUI, la tabla del documento se actualiza sola; y desde el documento también se puede agregar
 * filas por CUI, reordenar, quitar y agregar columnas». Una tabla con el atributo `consolidado` es la SALIDA de ese
 * consolidado (uno propio de este documento, en Qillqa); aquí:
 *   - `useTablasVinculadas`: al abrir, al volver a la pestaña y cada 30 s compara la versión de cada tabla con la de su
 *     consolidado y, si quedó atrás, la reemplaza en una transacción (pasa por Yjs a los demás). En compartido lo hace una
 *     sola pestaña, la de menor clientID: dos reemplazos a la vez duplicarían las filas. Un consolidado que ya no existe
 *     (desvinculado) deja la tabla como foto, sin el vínculo;
 *   - `BarraTablaVinculada`: con el cursor en una tabla, una barra abajo: si está vinculada, «Editar» abre el panel del
 *     anfitrión (`consolidados.PanelTabla`: filas, CUI, orden, columnas); si no, «Llenar desde un consolidado» la cambia por
 *     la de uno de los consolidados (los de siempre o un guardado), ya vinculada.
 * Nada de esto existe sin el anfitrión (los servicios `consolidados.*`): entonces la tabla es una tabla más.
 */
import { useCallback, useEffect, useState } from 'react'
import type { Editor } from '@tiptap/react'
import type { Node as PMNode } from '@tiptap/pm/model'
import type { HocuspocusProvider } from '@hocuspocus/provider'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import LinearProgress from '@mui/material/LinearProgress'
import Paper from '@mui/material/Paper'
import Typography from '@mui/material/Typography'
import { ListaCatalogo, Pieza, hayPieza, servicio } from '@qillqa/tiqsi'

type NodoJson = { type: string; attrs?: Record<string, unknown>; content?: unknown[] }
interface Vinculado { id: number; version: number; nombre: string }
interface Plantilla { origen: string; nombre: string; configuracion: unknown; tema: string }

const INTERVALO_MS = 30_000

/** Las tablas vinculadas del editor: [{id, version, pos}] (puro sobre el documento de ProseMirror). */
export function tablasVinculadas(editor: Editor): { id: string; version: number; pos: number }[] {
  const salida: { id: string; version: number; pos: number }[] = []
  editor.state.doc.descendants((nodo, pos) => {
    if (nodo.type.name !== 'table') return true
    const id = String(nodo.attrs.consolidado ?? '')
    if (id) salida.push({ id, version: Number(nodo.attrs.consolidado_version || 0), pos })
    return false
  })
  return salida
}

const SIN_DATO = new Set(['', '—', '–', '-', 's/d', 'sin dato'])
/** La celda que el consolidado deja sin dato («—» o vacía): como sin_dato del servidor. */
const sinDato = (t: string) => SIN_DATO.has(t.trim().toLowerCase())

/** Quién es la fila: su registro y su CUI (columna «código…», «clave…» o «CUI…»), como _ids_fila del servidor. */
function idsFila(fila: PMNode, rotulos: string[]): string[] {
  const salida: string[] = []
  if (fila.attrs.registro) salida.push(`r:${fila.attrs.registro}`)
  const k = rotulos.findIndex((r) => /^(código|codigo|clave|cui)/.test(r))
  if (k >= 0 && k < fila.childCount) {
    const t = fila.child(k).textContent.trim()
    if (t && !sinDato(t)) salida.push(`c:${t}`)
  }
  return salida
}

/** Cambia cada tabla de ese consolidado por `nodo` (sin entrar al deshacer: deshacer no cambia el consolidado y la tabla
 *  volvería sola). `pos`: además, esta tabla sin vínculo (al llenarla desde un consolidado). → cuántas cambió. */
export function reemplazarTabla(editor: Editor, nodo: NodoJson, pos?: number): number {
  const id = String(nodo.attrs?.consolidado ?? '')
  const posiciones = tablasVinculadas(editor).filter((t) => t.id === id).map((t) => t.pos)
  if (pos !== undefined && !posiciones.includes(pos)) posiciones.push(pos)
  if (!posiciones.length) return 0
  const { state } = editor
  const nuevo = state.schema.nodeFromJSON(nodo)
  let tr = state.tr
  // De atrás para adelante: reemplazar una no corre la posición de las anteriores.
  for (const p of [...posiciones].sort((a, b) => b - a)) {
    const viejo = tr.doc.nodeAt(p)
    if (!viejo || viejo.type.name !== 'table') continue
    // El título y la fuente escritos en el documento se conservan si el consolidado no trae los suyos; también lo que se eligió
    // sobre la tabla (líneas, estilo, página; y por columna, emparejada por su rótulo, ancho, formato y suma): como
    // conservar_presentacion de qillqasqa/servicios/tablas_vinculadas.py (2026-11-12).
    const attrs: Record<string, unknown> = { ...nuevo.attrs, titulo: nuevo.attrs.titulo || viejo.attrs.titulo, fuente: nuevo.attrs.fuente || viejo.attrs.fuente }
    for (const k of ['lineas', 'estilo', 'vertical', 'horizontal']) if (viejo.attrs[k] && !attrs[k]) attrs[k] = viejo.attrs[k]
    const previas = new Map<string, Record<string, unknown>>()
    viejo.firstChild?.forEach((c) => { const r = c.textContent.trim().toLowerCase(); if (!previas.has(r)) previas.set(r, c.attrs) })
    // Las correcciones hechas a mano que el consolidado no trae (mayúsculas, tildes, espacios), por columna: como
    // conservar_correcciones del servidor (2026-11-12, los nombres de lugares del oficio de los 33 CUI volvían en minúscula).
    const clave = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, '')
    const rotulosViejos: string[] = []
    viejo.firstChild?.forEach((c) => { rotulosViejos.push(c.textContent.trim().toLowerCase()) })
    const corregidas = new Map<string, Map<string, PMNode>>()
    viejo.forEach((fila, _o, i) => {
      if (i === 0) return
      fila.forEach((c, _p, k) => {
        const r = rotulosViejos[k]
        if (!r || !c.textContent.trim()) return
        if (!corregidas.has(r)) corregidas.set(r, new Map())
        const m = corregidas.get(r)!
        if (!m.has(clave(c.textContent))) m.set(clave(c.textContent), c)
      })
    })
    const rotulosNuevos: string[] = []
    nuevo.firstChild?.forEach((c) => { rotulosNuevos.push(c.textContent.trim().toLowerCase()) })
    // Lo escrito donde el consolidado no tiene dato («—»), por fila (su registro o su CUI) y columna (su rótulo): como
    // _ids_fila y sin_dato del servidor (2026-11-12, los distritos de tres CUI que la ficha no trae volvían a «—»).
    const filasViejas = new Map<string, PMNode>()
    viejo.forEach((fila, _o, i) => { if (i > 0) for (const k of idsFila(fila, rotulosViejos)) if (!filasViejas.has(k)) filasViejas.set(k, fila) })
    const anchos: (unknown[] | null)[] = []
    const filas: PMNode[] = []
    nuevo.forEach((fila, _o, i) => {
      const celdas: PMNode[] = []
      const vieja = i > 0 ? idsFila(fila, rotulosNuevos).map((k) => filasViejas.get(k)).find(Boolean) : undefined
      fila.forEach((c, _p, k) => {
        let a = c.attrs
        if (i === 0) {
          const previa = previas.get(c.textContent.trim().toLowerCase()) ?? {}
          const copiar = Object.fromEntries(['formato', 'sumar', 'colwidth'].filter((x) => previa[x]).map((x) => [x, previa[x]]))
          a = { ...a, ...copiar }
          anchos.push((a.colwidth as unknown[] | null) ?? null)
        } else if (anchos[k] && Number(a.colspan) === 1) a = { ...a, colwidth: anchos[k] }
        const previa = i > 0 && c.textContent.trim() ? corregidas.get(rotulosNuevos[k])?.get(clave(c.textContent)) : undefined
        let contenido = previa && previa.textContent !== c.textContent ? previa.content : c.content
        const j = vieja && sinDato(c.textContent) ? rotulosViejos.indexOf(rotulosNuevos[k]) : -1
        const escrita = j >= 0 && j < vieja!.childCount ? vieja!.child(j) : null
        if (escrita && !sinDato(escrita.textContent)) contenido = escrita.content
        celdas.push(a === c.attrs && contenido === c.content ? c : c.type.create(a, contenido, c.marks))
      })
      filas.push(fila.type.create(fila.attrs, celdas))
    })
    tr = tr.replaceWith(p, p + viejo.nodeSize, nuevo.type.create(attrs, filas, nuevo.marks))
  }
  tr.setMeta('addToHistory', false)
  editor.view.dispatch(tr)
  return posiciones.length
}

/** Quita el vínculo de las tablas de ese consolidado: quedan como foto. */
export function quitarVinculo(editor: Editor, id: string): void {
  let tr = editor.state.tr
  for (const t of tablasVinculadas(editor).filter((x) => x.id === id)) {
    const n = tr.doc.nodeAt(t.pos)
    if (n) tr = tr.setNodeMarkup(t.pos, undefined, { ...n.attrs, consolidado: '', consolidado_version: '' })
  }
  tr.setMeta('addToHistory', false)
  editor.view.dispatch(tr)
}

/** ¿Esta pestaña pone al día las tablas? Sin compartido, sí; en compartido, solo la de menor clientID. */
function soyLider(proveedor: HocuspocusProvider | null | undefined): boolean {
  const aw = proveedor?.awareness
  if (!aw) return true
  const ids = [...aw.getStates().keys()]
  return !ids.length || Math.min(...ids) === aw.clientID
}

export function useTablasVinculadas(editor: Editor | null, documento: string | null, proveedor?: HocuspocusProvider | null): void {
  const listar = servicio<(d: string) => Promise<{ consolidados: Vinculado[] }>>('consolidados.vinculados')
  const traer = servicio<(id: string | number) => Promise<{ nodo: NodoJson; consolidado: Vinculado }>>('consolidados.tabla')
  const revisar = useCallback(async () => {
    if (!editor || editor.isDestroyed || !editor.isEditable || !documento || !listar || !traer) return
    const tablas = tablasVinculadas(editor)
    if (!tablas.length || !soyLider(proveedor)) return
    let vigentes: Map<string, number>
    try {
      vigentes = new Map((await listar(documento)).consolidados.map((c) => [String(c.id), c.version]))
    } catch {
      return // sin red o sin servidor: la próxima vez
    }
    for (const t of new Map(tablas.map((x) => [x.id, x])).values()) {
      if (editor.isDestroyed) return
      const v = vigentes.get(t.id)
      if (v === undefined) { quitarVinculo(editor, t.id); continue }
      if (t.version >= v) continue
      try {
        const r = await traer(t.id)
        if (!editor.isDestroyed) reemplazarTabla(editor, r.nodo)
      } catch { /* la próxima vez */ }
    }
  }, [editor, documento, proveedor, listar, traer])
  // Lo que se hace en la TABLA del documento llega a su consolidado (2026-11-12, Edison: «eliminé una columna en el
  // documento pero sigue en el consolidado: ¿al actualizarse volverá?»). El consolidado es la única verdad del vínculo: si
  // solo cambiara la tabla, la siguiente puesta al día la pisaría. Quitar columnas (por el menú, las letras o el clic
  // derecho), numerar las filas o la fila de total se mandan como su operación (`consolidados.operar`) y la tabla nueva
  // vuelve por el camino de siempre. Solo lo propio: lo que llega por Yjs ya lo mandó quien lo hizo.
  const operar = servicio<(id: string, op: Record<string, unknown>) => Promise<{ nodo: NodoJson }>>('consolidados.operar')
  useEffect(() => {
    if (!editor || !documento || !operar) return
    type Foto = { campos: string[]; registros: string[]; numerar: boolean; total: boolean }
    const foto = (): Map<string, Foto> => {
      const m = new Map<string, Foto>()
      editor.state.doc.descendants((n) => {
        if (n.type.name !== 'table') return true
        const id = String(n.attrs.consolidado ?? '')
        if (id && !m.has(id)) {
          const campos: string[] = []
          n.firstChild?.forEach((c) => { if (c.attrs.campo) campos.push(String(c.attrs.campo)) })
          // Las filas de datos con su registro (las que generó el consolidado), en el orden en que están.
          const registros: string[] = []
          n.forEach((f) => { if (f.attrs.registro && !f.attrs.tipo) registros.push(String(f.attrs.registro)) })
          m.set(id, { campos, registros, numerar: Boolean(n.attrs.numerar), total: n.lastChild?.attrs.tipo === 'total' })
        }
        return false
      })
      return m
    }
    let antes = foto()
    let espera: number | undefined
    const pendientes = new Map<string, Record<string, unknown>[]>()
    const enviar = async () => {
      for (const [id, ops] of pendientes) {
        pendientes.delete(id)
        let nodo: NodoJson | null = null
        for (const op of ops) {
          try { nodo = (await operar(id, op)).nodo } catch { /* sin servidor: la tabla queda como está */ }
        }
        if (nodo && !editor.isDestroyed) { reemplazarTabla(editor, nodo); antes = foto() }
      }
    }
    const alCambiar = ({ transaction }: { transaction: import('@tiptap/pm/state').Transaction }) => {
      if (!transaction.docChanged || transaction.getMeta('y-sync$') || transaction.getMeta('addToHistory') === false) { antes = foto(); return }
      const ahora = foto()
      for (const [id, a] of antes) {
        const b = ahora.get(id)
        if (!b) continue
        const ops: Record<string, unknown>[] = []
        // Solo si cada columna sabe su campo (las tablas generadas desde el 2026-11-12): se QUITÓ alguna, o se MOVIÓ.
        const mismas = (x: string[], y: string[]) => x.length === y.length && x.every((v, k) => v === y[k])
        const unicos = (x: string[]) => new Set(x).size === x.length
        if (a.campos.length && b.campos.length && unicos(b.campos) && b.campos.every((c) => a.campos.includes(c)) && !mismas(a.campos, b.campos))
          ops.push({ op: 'columnas', columnas: b.campos })
        // Las filas, por su registro: las que faltan se quitan; si las que quedan cambiaron de orden (mover, ordenar), ese
        // es el orden a mano del consolidado. Una fila sin registro (insertada a mano) no cuenta.
        if (a.registros.length && unicos(b.registros) && b.registros.every((r) => a.registros.includes(r))) {
          for (const r of a.registros.filter((x) => !b.registros.includes(x))) ops.push({ op: 'quitar', id: r })
          const quedan = a.registros.filter((x) => b.registros.includes(x))
          if (b.registros.length && !mismas(quedan, b.registros)) ops.push({ op: 'orden', ids: b.registros })
        }
        if (a.numerar !== b.numerar) ops.push({ op: 'numerar', valor: b.numerar })
        if (a.total !== b.total) ops.push({ op: 'total', valor: b.total })
        if (ops.length) pendientes.set(id, [...(pendientes.get(id) ?? []), ...ops])
      }
      antes = ahora
      if (pendientes.size) { window.clearTimeout(espera); espera = window.setTimeout(() => void enviar(), 700) }
    }
    editor.on('transaction', alCambiar)
    return () => { editor.off('transaction', alCambiar); window.clearTimeout(espera) }
  }, [editor, documento, operar])
  useEffect(() => {
    if (!editor || !documento) return
    const inicio = window.setTimeout(() => void revisar(), 1500)
    const t = window.setInterval(() => { if (document.visibilityState === 'visible') void revisar() }, INTERVALO_MS)
    const alVolver = () => { if (document.visibilityState === 'visible') void revisar() }
    document.addEventListener('visibilitychange', alVolver)
    return () => { window.clearTimeout(inicio); window.clearInterval(t); document.removeEventListener('visibilitychange', alVolver) }
  }, [editor, documento, revisar])
}

/** La tabla donde está el cursor: su posición y su vínculo (o null fuera de una tabla). */
function tablaDelCursor(editor: Editor): { pos: number; id: string } | null {
  const { $from } = editor.state.selection
  for (let d = $from.depth; d > 0; d--) {
    const n = $from.node(d)
    if (n.type.name === 'table') return { pos: $from.before(d), id: String(n.attrs.consolidado ?? '') }
  }
  return null
}

export function BarraTablaVinculada({ editor, documento, alAviso }: {
  editor: Editor | null
  documento: string | null
  alAviso?: (texto: string, error?: boolean) => void
}) {
  const [tabla, setTabla] = useState<{ pos: number; id: string } | null>(null)
  const [panel, setPanel] = useState<string | null>(null)
  const [elegir, setElegir] = useState<number | null>(null)
  const disponible = Boolean(servicio('consolidados.vincular')) && hayPieza('consolidados.PanelTabla')
  useEffect(() => {
    if (!editor || !disponible) return
    const leer = () => setTabla(editor.isDestroyed ? null : tablaDelCursor(editor))
    leer()
    editor.on('selectionUpdate', leer)
    editor.on('update', leer)
    return () => { editor.off('selectionUpdate', leer); editor.off('update', leer) }
  }, [editor, disponible])
  if (!editor || !disponible || !documento) return null
  const editable = editor.isEditable
  return (
    <>
      {tabla && (tabla.id || editable) && (
        <Paper elevation={3} sx={{ position: 'fixed', zIndex: 20, left: '50%', transform: 'translateX(-50%)', bottom: { xs: 72, sm: 'calc(var(--qillqa-barra-inferior, 0px) + 24px)' },
          px: 1.5, py: 0.75, display: 'flex', alignItems: 'center', gap: 1, borderRadius: 3, maxWidth: 'calc(100vw - 32px)' }}>
          <Typography variant="body2" color="text.secondary" noWrap>{tabla.id ? 'Tabla vinculada a un consolidado' : 'Tabla'}</Typography>
          {tabla.id
            ? <Button size="small" onClick={() => setPanel(tabla.id)}>{editable ? 'Editar' : 'Ver'}</Button>
            : <Button size="small" onClick={() => setElegir(tabla.pos)}>Llenar desde un consolidado</Button>}
        </Paper>
      )}
      {panel && (
        <Pieza pieza="consolidados.PanelTabla" consolidado={panel} abierto alCerrar={() => setPanel(null)} alAvisar={alAviso}
          alCambiar={(nodo: NodoJson) => { if (!editor.isDestroyed) reemplazarTabla(editor, nodo) }}
          alDesvincular={() => { if (!editor.isDestroyed) quitarVinculo(editor, panel) }} />
      )}
      <ElegirPlantilla abierto={elegir !== null} documento={documento} alCerrar={() => setElegir(null)} alAviso={alAviso}
        alElegir={(nodo) => { if (elegir !== null && !editor.isDestroyed) reemplazarTabla(editor, nodo, elegir); setElegir(null) }} />
    </>
  )
}

/** Elegir la plantilla con que se llena una tabla: los guardados y los predefinidos del anfitrión, en una lista ordenada. */
function ElegirPlantilla({ abierto, documento, alCerrar, alElegir, alAviso }: {
  abierto: boolean; documento: string; alCerrar: () => void; alElegir: (nodo: NodoJson) => void; alAviso?: (t: string, e?: boolean) => void
}) {
  const [plantillas, setPlantillas] = useState<Plantilla[] | null>(null)
  const [ocupado, setOcupado] = useState(false)
  useEffect(() => {
    if (!abierto || plantillas) return
    servicio<() => Promise<Plantilla[]>>('consolidados.plantillas')?.().then(setPlantillas).catch(() => setPlantillas([]))
  }, [abierto, plantillas])
  const elegir = async (p: Plantilla) => {
    const vincular = servicio<(d: object) => Promise<{ nodo: NodoJson }>>('consolidados.vincular')
    if (!vincular) return
    setOcupado(true)
    try {
      const r = await vincular({ documento, nombre: p.nombre, configuracion: p.configuracion, origen: p.origen, tema: p.tema })
      alElegir(r.nodo)
    } catch (e) {
      alAviso?.(e instanceof Error ? e.message : 'No se pudo armar la tabla.', true)
    } finally {
      setOcupado(false)
    }
  }
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="sm">
      <DialogTitle>Llenar la tabla desde un consolidado</DialogTitle>
      {(ocupado || (abierto && !plantillas)) && <LinearProgress />}
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <Typography variant="body2" color="text.secondary">
          La tabla pasa a ser la de un consolidado propio de este documento: lo que cambie en él (o aquí, desde la tabla) llega solo.
        </Typography>
        <Box sx={{ opacity: ocupado ? 0.5 : 1, pointerEvents: ocupado ? 'none' : undefined }}>
          <ListaCatalogo buscar placeholder="Buscar un consolidado" vacio="Ningún consolidado."
            items={(plantillas ?? []).map((p) => ({ clave: p.origen, titulo: p.nombre, grupo: p.origen.startsWith('guardado:') ? 'Guardados' : 'Predefinidos' }))}
            alElegir={(item) => { const p = plantillas?.find((x) => x.origen === item.clave); if (p) void elegir(p) }} />
        </Box>
      </DialogContent>
    </Dialog>
  )
}
