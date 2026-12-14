/**
 * EL ESPACIO del Formato Word (2026-10-19): el armazón que comparten los módulos — el Marco de Qillqa
 * arriba, la BarraWord (título del documento activo, menús «Archivo · Editar · Ver · Insertar · Formato
 * · Herramientas · Ayuda» y la píldora de herramientas, con la forma de Google Docs) pegada arriba de la
 * columna de hojas, el panel de estructura a la izquierda (o en una hoja inferior en el celular) y las
 * hojas. Cada módulo pone sus secciones (`PaginaWord`), su menú «Archivo» y lo que va en el panel bajo
 * la lista (comentarios, historial…). Así Gestión documental y Proyectos de ley se ven y se usan igual.
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { Editor } from '@tiptap/react'
import Box from '@mui/material/Box'
import Fab from '@mui/material/Fab'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import ListAltIcon from '@mui/icons-material/ListAlt'
import PanelEstructura, { type NotaResumen, type SeccionResumen } from './PanelEstructura'
import PopupReferencias from '../PopupReferencias'
import BarraWord, { type DocumentoActivo, type FormatoHoja } from './BarraWord'
import type { ControlReferencias } from '../../extensiones/AutocompletarReferencias'
import { ID_COMENTARIO_NUEVO, type ItemMenu } from './menus'
import { tituloSeccion } from './modelo'
import { PALETA, Marco, PestanaPanel } from '@qillqa/tiqsi'
import { HojaInferior } from '@qillqa/tiqsi/estilo'

/** Ancho del panel de documentos dentro del lienzo (escritorio). */
const ANCHO_PANEL = 260

export default function EspacioWord({ modulo, titulo, volver, acciones, editorActivo, controlActivo, contextoReferencias = 'documento', secciones, activo, notas, alIr, alNota, alNuevo, rotuloLista, textoNuevo, menuSeccion, alMoverSeccion, panelExtra, filtrosLista, tituloBarra, vacio, alAncho, anchoPagina = 794, archivo, herramientas, insertar, grafico, formato, alImprimir, alHistorial, imagen, enlaceCompartir, alAviso, icono, panelDerecho, anchoDerecho = 460, soloDerecho = false, divisorDerecho, alMostrarDerecho, rotuloDerecho = 'Mostrar el panel de la derecha', children }: {
  modulo: string
  titulo: ReactNode
  volver: string
  acciones?: ReactNode
  editorActivo: Editor | null
  /** El control de referencias de la sección activa (autocompletado «Ley…», «@…»). */
  controlActivo?: ControlReferencias | null
  contextoReferencias?: string
  secciones: SeccionResumen[]
  activo: number | null
  notas: NotaResumen[]
  alIr: (id: number) => void
  alNota: (pos: number) => void
  alNuevo?: (ancla: HTMLElement) => void
  /** Rótulo y texto del botón de la lista («Partes», «Añadir parte»); los de los documentos si faltan. */
  rotuloLista?: string
  textoNuevo?: string
  /** Partes editables (2026-10-19): el ⋮ de cada sección y el arrastre para reordenar. */
  menuSeccion?: (s: SeccionResumen) => ItemMenu[]
  alMoverSeccion?: (id: number, destino: number) => void
  /** Lo que el módulo pone bajo la estructura (comentarios, historial…). */
  panelExtra?: ReactNode
  /** Los filtros de la lista de documentos (Míos o todos, tipo, etapa; 2026-10-27). */
  filtrosLista?: ReactNode
  /** Rótulo del estilo «Título» del módulo («Artículo o apartado»); sin él, «Título». */
  tituloBarra?: string
  /** Lo que se muestra cuando no hay secciones. */
  vacio?: ReactNode
  /** El ancho de hoja que cabe (la columna lo mide y lo avisa). */
  alAncho: (px: number) => void
  /** El ancho de la página a tamaño real, en px (794 = A4 vertical; la hoja apaisada del módulo Hojas, 1123). */
  anchoPagina?: number
  /** El menú «Archivo» del módulo (nuevo, desde un Word, descargar, quitar…). */
  archivo: ItemMenu[]
  /** Lo que el módulo suma a «Herramientas». */
  herramientas?: ItemMenu[]
  /** Lo que el módulo suma a «Insertar» y si ofrece el gráfico (BarraWord; 2026-12-07, las Hojas). */
  insertar?: ItemMenu[]
  grafico?: boolean
  /** Tamaño de letra e interlineado de la sección activa (campos del PDF); sin esto, la plantilla manda. */
  formato?: FormatoHoja | null
  alImprimir?: () => void
  /** Lo que va a la derecha de la hoja en escritorio (la vista PDF de Hojas, 2026-12-11), fijo mientras la hoja se desplaza. */
  panelDerecho?: ReactNode
  /** Lo que va sobre el borde entre la hoja y el panel de la derecha: las flechas que ocultan uno u otro lado. */
  divisorDerecho?: ReactNode
  anchoDerecho?: number
  /** Solo el panel derecho a la vista (2026-12-13): la hoja sigue montada, sin pintarse, y el panel toma su sitio. */
  soloDerecho?: boolean
  /** Sin panel derecho a la vista: la pestaña del borde que lo devuelve, con su rótulo. */
  alMostrarDerecho?: () => void
  rotuloDerecho?: string
  alHistorial?: () => void
  /** El botón de imagen del módulo (fotografía de un proyecto). */
  imagen?: ReactNode
  enlaceCompartir?: string
  alAviso?: (tipo: 'success' | 'error' | 'info', texto: string) => void
  icono?: ReactNode
  children: ReactNode
}) {
  const tema = useTheme()
  const angosta = useMediaQuery(tema.breakpoints.down('md'))
  const [hoja, setHoja] = useState(false)
  // Ver › panel de estructura (escritorio): se recuerda.
  const [estructura, setEstructura] = useState(() => { try { return localStorage.getItem('qillqa_word_estructura') !== 'no' } catch { return true } })
  // Zoom (2026-10-19, como Google Docs): la hoja al 50–200 % de su ancho real; se recuerda.
  const [zoom, setZoom] = useState(() => { try { return Number(localStorage.getItem('qillqa_word_zoom')) || 100 } catch { return 100 } })
  const principal = useRef<HTMLDivElement | null>(null)
  const [altoVisible, setAltoVisible] = useState(0)
  useEffect(() => {
    const el = principal.current
    if (!el) return
    // El panel de documentos va dentro del lienzo, a la izquierda de la hoja (como Google Docs): resta su ancho.
    const lateral = (!angosta && estructura ? ANCHO_PANEL : 0) + (!angosta && panelDerecho ? anchoDerecho : 0)
    const medir = () => alAncho(Math.max(300, Math.min(angosta ? anchoPagina : Math.round(anchoPagina * zoom / 100), el.clientWidth - lateral - (angosta ? 16 : 48))))
    medir()
    setAltoVisible(el.clientHeight)
    const ro = new ResizeObserver(() => { medir(); setAltoVisible(el.clientHeight) })
    ro.observe(el)
    return () => ro.disconnect()
  }, [angosta, alAncho, zoom, estructura, anchoPagina, Boolean(panelDerecho), anchoDerecho])
  // Alto de la barra (fija arriba): el panel se queda pegado justo debajo al desplazar la hoja.
  const barra = useRef<HTMLDivElement | null>(null)
  const [altoBarra, setAltoBarra] = useState(0)
  useEffect(() => {
    const el = barra.current
    if (!el) return
    const ro = new ResizeObserver(() => setAltoBarra(el.offsetHeight))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  const alZoom = (z: number) => { setZoom(z); try { localStorage.setItem('qillqa_word_zoom', String(z)) } catch { /* sin almacenamiento */ } }
  const alEstructura = () => {
    if (angosta) { setHoja(true); return }
    setEstructura((v) => { try { localStorage.setItem('qillqa_word_estructura', v ? 'no' : 'si') } catch { /* sin almacenamiento */ } return !v })
  }
  // «Comentario» de la barra: abre el panel (la hoja, en el celular) y pone el cursor en el campo nuevo.
  const alComentar = panelExtra ? () => {
    if (angosta) setHoja(true)
    else if (!estructura) setEstructura(true)
    window.setTimeout(() => document.getElementById(ID_COMENTARIO_NUEVO)?.focus(), angosta ? 350 : 50)
  } : undefined
  const soloPanel = soloDerecho && !angosta && Boolean(panelDerecho)
  const seccion = activo != null ? secciones.find((s) => s.id === activo) : undefined
  const documento: DocumentoActivo | null = seccion
    ? { titulo: seccion.cargando ? 'Cargando…' : tituloSeccion(seccion.campos), rotulo: seccion.rotulo ?? seccion.tipoNombre, estado: seccion.estado, sucio: seccion.sucio, cargando: seccion.cargando }
    : null
  const panel = (
    <>
      <PanelEstructura alOcultar={angosta ? undefined : alEstructura} secciones={secciones} activo={activo} notas={notas} alIr={(id) => { alIr(id); setHoja(false) }} alNota={(p) => { alNota(p); setHoja(false) }} alNuevo={alNuevo ?? (() => {})} sinNuevo={!alNuevo} rotulo={rotuloLista} textoNuevo={textoNuevo} menuDe={menuSeccion} alMover={alMoverSeccion} compacto={angosta} filtros={filtrosLista} />
      {panelExtra}
    </>
  )
  return (
    <Marco modulo={modulo} titulo={titulo} volver={volver} sinBarraInferior acciones={acciones}>
      <Box sx={{ flex: '1 1 0', minHeight: 0, display: 'flex', overflow: 'hidden' }}>
        {/* La barra (título, menús, herramientas) ocupa todo el ancho y debajo, sobre el fondo gris, el panel de
            documentos a la izquierda de la hoja, sin caja propia: como Google Docs (Edison 2026-10-26). Antes era una
            columna blanca de alto completo, al lado de la barra. */}
        <Box ref={principal} sx={{ flex: 1, minWidth: 0, overflowY: 'auto', bgcolor: PALETA.fondo, position: 'relative' }}>
          <Box ref={barra} sx={{ position: 'sticky', top: 0, zIndex: 3 }}>
          <BarraWord
            editor={editorActivo}
            documento={documento}
            icono={icono}
            archivo={archivo}
            herramientas={herramientas}
            insertar={insertar}
            grafico={grafico}
            formato={formato}
            zoom={zoom}
            alZoom={alZoom}
            angosta={angosta}
            estructuraVisible={estructura}
            alEstructura={alEstructura}
            alImprimir={alImprimir}
            alComentar={alComentar}
            alHistorial={alHistorial}
            imagen={imagen}
            tituloEstilo={tituloBarra}
            enlaceCompartir={enlaceCompartir}
            alAviso={alAviso}
          />
          </Box>
          <Box sx={{ display: 'flex', alignItems: 'flex-start' }}>
            {!angosta && estructura && (
              <Box sx={{ width: ANCHO_PANEL, flexShrink: 0, position: 'sticky', top: altoBarra, maxHeight: `calc(100dvh - ${altoBarra + 120}px)`, overflowY: 'auto', pt: 2, pl: 1 }}>
                {panel}
              </Box>
            )}
            {/* Recogido (2026-12-11, Edison: «opción para ocultar esto»): queda una pestaña en el borde que lo devuelve. */}
            {!angosta && !estructura && <PestanaPanel lado="izquierda" rotulo="Mostrar el panel de la izquierda" alPulsar={alEstructura} arriba={altoBarra + 12} />}
            <Box sx={{ flex: 1, minWidth: 0, px: { xs: 1, md: 3 }, py: 2, display: soloPanel ? 'none' : 'block' }}>
              {/* Los hijos se pintan SIEMPRE (traen los menús y diálogos del módulo: «Añadir» vive ahí); el
                  estado vacío se suma cuando no hay secciones (2026-10-19: sin esto, «Añadir» no abría nada). */}
              {secciones.length === 0 && vacio}
              {children}
            </Box>
            {!angosta && panelDerecho && (
              <Box sx={{ ...(soloPanel ? { flex: '0 1 1000px', mx: 'auto', minWidth: 0, pl: estructura && !divisorDerecho ? 2 : 6 } : { width: anchoDerecho, flexShrink: 0 }), position: 'sticky', top: altoBarra, height: Math.max(320, altoVisible - altoBarra), pt: 2, pb: 1.5, pr: 2 }}>
                {/* Sobre el borde, arriba, como en la ficha del documento: no depende del ancho de la barra del panel. */}
                {divisorDerecho && (
                  <Box sx={{ position: 'absolute', top: soloPanel && !estructura ? 56 : 16, left: soloPanel ? 4 : -24, zIndex: 2, display: 'flex', flexDirection: 'column', gap: 0.25,
                    '& .MuiIconButton-root': { p: 0, width: 22, height: 22, bgcolor: 'background.default', '&:hover': { bgcolor: 'action.hover' } } }}>
                    {divisorDerecho}
                  </Box>
                )}
                {panelDerecho}
              </Box>
            )}
            {!angosta && !panelDerecho && alMostrarDerecho && <PestanaPanel lado="derecha" rotulo={rotuloDerecho} alPulsar={alMostrarDerecho} arriba={altoBarra + 12} />}
          </Box>
          {controlActivo && <PopupReferencias editor={editorActivo} control={controlActivo} contexto={contextoReferencias} />}
          {angosta && (
            <Fab size="medium" aria-label="Secciones y notas" onClick={() => setHoja(true)} sx={{ position: 'fixed', right: 16, bottom: 'max(16px, env(safe-area-inset-bottom))', zIndex: 4 }}>
              <ListAltIcon />
            </Fab>
          )}
        </Box>
      </Box>
      {angosta && (
        <HojaInferior abierta={hoja} alCerrar={() => setHoja(false)} titulo="Secciones y notas">
          <Box sx={{ maxHeight: '70dvh', overflowY: 'auto' }}>{panel}</Box>
        </HojaInferior>
      )}
    </Marco>
  )
}
