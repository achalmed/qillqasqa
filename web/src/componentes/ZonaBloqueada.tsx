// Zona del editor en SOLO LECTURA (documento firmado, 2026-10-06).
//
// Se puede LEER, SELECCIONAR y COPIAR (Edison 2026-10-06: «algunos usuarios
// copian de un documento hecho para hacer uno nuevo»), pero nada la cambia.
// La primera versión usaba `inert`, que también impedía seleccionar.
//
// Cómo: escuchas en fase de CAPTURA sobre la zona, antes que el destino.
//   · beforeinput, paste, cut, drop: se cancelan (escribir, pegar, cortar o
//     soltar no llegan ni al DOM ni a React).
//   · clics, teclas, foco, input y change: no se propagan. React escucha en la
//     raíz, así que ningún manejador de la zona (onClick, onChange, onKeyDown,
//     los de ProseMirror) se entera; lo nativo sigue: seleccionar, Ctrl+C, el
//     menú contextual del navegador.
//   · sobre un CONTROL (botón, menú, casilla, fecha…) además se cancela la
//     acción nativa, para que no se active ni se abra.
//   · los campos de texto que se tocan quedan `readOnly` mientras dure el
//     bloqueo (se pueden seleccionar, no escribir; en el celular, sin teclado).
// Lo marcado `data-zona-libre` queda fuera del bloqueo: consulta que no cambia el documento (los accesos al directorio
// del destinatario, 2026-10-28).
// Si algo escapara (p. ej. la composición del teclado del celular en un
// cuadro de anexos), Guardar y Vista previa siguen bloqueados en el editor.
import { createContext, useEffect, useRef, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Snackbar from '@mui/material/Snackbar'

const CONTROLES = [
  'button', 'a[href]', 'label', 'summary', 'select',
  '[role="button"]', '[role="combobox"]:not(input)', '[role="checkbox"]', '[role="switch"]',
  '[role="radio"]', '[role="slider"]', '[role="tab"]', '[role="menuitem"]', '[role="option"]',
  'input[type="checkbox"]', 'input[type="radio"]', 'input[type="file"]', 'input[type="date"]',
  'input[type="range"]', 'input[type="color"]',
].join(', ')

const CANCELAR = ['beforeinput', 'paste', 'cut', 'drop']
const AISLAR = [
  'pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click', 'dblclick', 'auxclick',
  'contextmenu', 'touchstart', 'touchend', 'keydown', 'keyup', 'keypress', 'focusin', 'input', 'change',
]
const PUNTERO = new Set(['pointerdown', 'mousedown', 'click', 'dblclick', 'auxclick', 'touchend'])
const TECLAS_QUE_ACTIVAN = new Set([' ', 'Enter', 'ArrowUp', 'ArrowDown'])

const libre = (e: Event) => e.target instanceof Element && e.target.closest('[data-zona-libre]') !== null
const esTexto = (t: EventTarget | null): t is HTMLInputElement | HTMLTextAreaElement =>
  t instanceof HTMLTextAreaElement || (t instanceof HTMLInputElement && !t.matches(CONTROLES))

/** ¿La zona está en solo lectura? Lo leen las acciones que cambian el documento desde una ventana encima (que se abre
 *  en un portal, fuera de la zona y de sus escuchas): poner a un contacto como destinatario o como copia (2026-10-31). */
export const ZonaBloqueadaActiva = createContext(false)

export default function ZonaBloqueada({ activo, children }: { activo: boolean; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  // Un toque sobre un control bloqueado se explica (2026-11-13): en el celular, que no pasara nada se leía como
  // «los toques no funcionan».
  const [aviso, setAviso] = useState(false)
  useEffect(() => {
    const zona = ref.current
    if (!zona || !activo) return
    const puestos = new Set<HTMLInputElement | HTMLTextAreaElement>()
    const soloLectura = (t: EventTarget | null) => {
      if (esTexto(t) && !t.readOnly) {
        t.readOnly = true
        puestos.add(t)
      }
    }
    const cancelar = (e: Event) => {
      if (libre(e)) return
      e.preventDefault()
      e.stopPropagation()
    }
    const aislar = (e: Event) => {
      if (libre(e)) return
      e.stopPropagation()
      const t = e.target
      if (e.type === 'focusin' || e.type === 'pointerdown' || e.type === 'touchstart') soloLectura(t)
      const control = t instanceof Element && t.closest(CONTROLES)
      if (!control) return
      if (PUNTERO.has(e.type)) e.preventDefault()
      if (e.type === 'click') setAviso(true)
      else if (e.type === 'keydown' && TECLAS_QUE_ACTIVAN.has((e as KeyboardEvent).key)) e.preventDefault()
    }
    CANCELAR.forEach((tipo) => zona.addEventListener(tipo, cancelar, true))
    AISLAR.forEach((tipo) => zona.addEventListener(tipo, aislar, true))
    return () => {
      CANCELAR.forEach((tipo) => zona.removeEventListener(tipo, cancelar, true))
      AISLAR.forEach((tipo) => zona.removeEventListener(tipo, aislar, true))
      puestos.forEach((campo) => {
        campo.readOnly = false
      })
    }
  }, [activo])
  return (
    <Box
      ref={ref}
      aria-readonly={activo || undefined}
      // Los botones de la zona se ven apagados: parecían activos y no respondían
      // (Edison 2026-10-06, Anexos de un firmado). El texto sigue legible.
      sx={activo ? { '& :is(button, [role="button"], .MuiChip-clickable):not([data-zona-libre] *)': { opacity: 0.4, cursor: 'not-allowed' } } : undefined}
    >
      <ZonaBloqueadaActiva.Provider value={activo}>{children}</ZonaBloqueadaActiva.Provider>
      <Snackbar open={aviso} autoHideDuration={2500} onClose={() => setAviso(false)} message="Documento firmado: solo se puede leer y copiar" anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }} sx={{ bottom: { xs: 'calc(80px + env(safe-area-inset-bottom, 0px))', sm: 24 } }} />
    </Box>
  )
}
