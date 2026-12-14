/**
 * GUÍA DEL DOCUMENTO en la redacción (Edison 2026-10-01: «hacer intuitiva la
 * gestión documental, la redacción y la bandeja»):
 *
 *   - `SiguientePaso`: arriba del formulario, lo que toca ahora, para qué y
 *     su botón. Sale de `tramite.etapas` (el mismo catálogo numerado de la
 *     barra, servicios/tramite.py), así que no inventa nada: si el documento
 *     volvió observado, lo dice; si el trámite terminó, también.
 *   - `IndiceSecciones`: el formulario es largo; un índice fijo (Seguimiento ·
 *     Datos · Cuerpo · Anexos · Archivos) salta a cada parte y marca en cuál
 *     se está.
 */
import { useEffect, useRef, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import ArrowForwardIcon from '@mui/icons-material/ArrowForward'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import ReportProblemOutlinedIcon from '@mui/icons-material/ReportProblemOutlined'
import { etapaActual, type Etapa } from '../flujo'
import { PALETA, BotonRecoger, PestanaPanel } from '@qillqa/tiqsi'

/** Lo que hace el botón de cada paso (los mismos de la barra superior). */
export interface AccionesPaso {
  // Sin guardar, vista previa ni generar en un documento FIRMADO en solo
  // lectura (bloqueoFirma.ts, 2026-10-06): el paso se explica sin botón.
  guardar?: () => void
  vistaPrevia?: () => void
  revision?: () => void
  generar?: () => void
  enviar?: () => void
  /** Ir a una sección del formulario (archivos: firmado y cargo; seguimiento: STD). */
  irA: (seccion: string) => void
  /** Abre el registro en el STD directamente (si no, lleva al seguimiento). */
  registrarStd?: () => void
}

/** Botón de cada `accion` del catálogo de etapas. */
function botonDe(accion: string, a: AccionesPaso): { texto: string; alPulsar?: () => void } {
  switch (accion) {
    case 'redactar': return { texto: 'Guardar', alPulsar: a.guardar }
    case 'previsualizar': return { texto: 'Ver la vista previa', alPulsar: a.vistaPrevia }
    case 'revision': return { texto: 'Enviar a revisión', alPulsar: a.revision }
    case 'generar': return { texto: 'Generar oficial', alPulsar: a.generar }
    case 'firmado': return { texto: 'Subir el firmado', alPulsar: () => a.irA('archivos') }
    case 'enviar': return { texto: 'Elegir cómo enviarlo', alPulsar: a.enviar }
    case 'recepcion': return { texto: 'Subir el cargo', alPulsar: () => a.irA('archivos') }
    case 'std': return { texto: 'Registrar en el STD', alPulsar: a.registrarStd ?? (() => a.irA('seguimiento')) }
    default: return { texto: '' }
  }
}

// `sinBoton`: la pantalla ya tiene la acción del paso en su barra (el editor de
// documentos): la tarjeta solo explica, sin repetir el botón (2026-10-06).
export function SiguientePaso({ etapas, acciones, ocupado, sinBoton = false }: { etapas?: Etapa[]; acciones: AccionesPaso; ocupado: boolean; sinBoton?: boolean }) {
  if (!etapas?.length) return null
  const actual = etapaActual(etapas)
  const observada = etapas.find((e) => e.estado === 'observado')
  const completo = etapas.every((e) => e.hecho || e.opcional)
  const hechos = etapas.filter((e) => e.hecho && !e.opcional).length
  const total = etapas.filter((e) => !e.opcional).length

  if (completo || !actual) {
    return (
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25, p: 1.5, mb: 1.5, borderRadius: 2, bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider' }}>
        <CheckCircleIcon sx={{ color: 'success.main' }} />
        <Typography sx={{ fontSize: 14, fontWeight: 600 }}>Trámite completo: el documento recorrió todos sus pasos.</Typography>
      </Box>
    )
  }
  const enObservacion = Boolean(observada)
  // Observado: primero leer qué corregir (en el seguimiento, arriba).
  const boton = enObservacion ? { texto: 'Ver observaciones', alPulsar: () => acciones.irA('seguimiento') } : botonDe(actual.accion, acciones)
  return (
    <Box
      sx={{
        display: 'flex', alignItems: { xs: 'stretch', sm: 'center' }, flexDirection: { xs: 'column', sm: 'row' }, gap: 1.5, p: 1.5, mb: 1.5, borderRadius: 2,
        // Mismo estilo que los avisos del tema: tarjeta clara con borde fino, sin franja lateral
        // (2026-10-19); el color va solo en el punto del paso.
        bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider',
      }}
    >
      <Box sx={{ display: 'flex', gap: 1.25, alignItems: 'flex-start', flex: 1, minWidth: 0 }}>
        <Box sx={{ width: 34, height: 34, borderRadius: '50%', flexShrink: 0, display: 'grid', placeItems: 'center', fontWeight: 700, fontSize: 16, color: enObservacion ? PALETA.aviso : PALETA.primario, bgcolor: `${enObservacion ? PALETA.aviso : PALETA.primario}1A` }}>
          {enObservacion ? <ReportProblemOutlinedIcon sx={{ fontSize: 19 }} /> : actual.orden}
        </Box>
        <Box sx={{ minWidth: 0 }}>
          <Typography sx={{ fontSize: 12, fontWeight: 700, letterSpacing: 0.5, textTransform: 'uppercase', color: enObservacion ? PALETA.aviso : 'text.secondary' }}>
            {enObservacion ? `Observado en «${observada!.titulo}»` : `Siguiente paso · ${hechos} de ${total} hechos`}
          </Typography>
          <Typography sx={{ fontSize: 16, fontWeight: 600, lineHeight: 1.3 }}>
            {enObservacion ? 'Corrija lo observado y vuelva a enviarlo' : actual.titulo}
          </Typography>
          <Typography sx={{ fontSize: 13, color: 'text.secondary', lineHeight: 1.4 }}>
            {enObservacion ? 'Están en el seguimiento, junto a cada campo.' : actual.ayuda}
          </Typography>
        </Box>
      </Box>
      {boton.alPulsar && !(sinBoton && !enObservacion) && (
        <Button variant="contained" endIcon={<ArrowForwardIcon />} onClick={boton.alPulsar} disabled={ocupado} sx={{ flexShrink: 0, whiteSpace: 'nowrap', alignSelf: { xs: 'flex-end', sm: 'center' } }}>
          {boton.texto}
        </Button>
      )}
    </Box>
  )
}

export interface SeccionIndice {
  id: string
  texto: string
  /** Número pequeño (observaciones, archivos…); 0 no se muestra. */
  n?: number
  /** Una línea tenue bajo el nombre en el carril vertical («por escribir», «312 palabras»; el informe de la Semana). */
  detalle?: string
  /** Falta algo aquí: el detalle en tono de aviso y, en la tira del celular, un punto. */
  aviso?: boolean
}

/**
 * Índice del formulario. `contenedor` es lo que se desplaza: la columna en
 * escritorio, la ventana (null) en el celular. Cada sección lleva el id
 * `sec-<id>` y `scrollMarginTop` para no quedar bajo el índice.
 */
/** Lo que mide el carril vertical recogido: solo el botón que lo vuelve a abrir. */
export const ANCHO_CARRIL_RECOGIDO = '28px'
const CLAVE_CARRIL = 'qillqa_carril_recogido'

/**
 * El carril vertical de las partes se puede RECOGER (2026-12-11, Edison: «sería bueno que esto se oculte para mayor
 * espacio del formulario y el PDF»). Una sola elección para la ficha del documento y los textos del informe de la
 * Semana, recordada en el aparato: quien lo recoge trabaja así hasta que lo vuelva a abrir.
 */
export function useCarrilRecogido(): [boolean, () => void] {
  const [recogido, setRecogido] = useState(() => { try { return localStorage.getItem(CLAVE_CARRIL) === 'si' } catch { return false } })
  const alternar = () => setRecogido((r) => {
    try { if (r) localStorage.removeItem(CLAVE_CARRIL); else localStorage.setItem(CLAVE_CARRIL, 'si') } catch { /* sin almacenamiento, vale para esta visita */ }
    return !r
  })
  return [recogido, alternar]
}

export function IndiceSecciones({ secciones, contenedor, fijo, vertical = false, debajo, margen = 70, recogido = false, alRecoger }: {
  secciones: SeccionIndice[]
  contenedor: HTMLElement | null
  fijo: boolean
  vertical?: boolean
  /** Desde qué altura (px bajo el borde de lo que se desplaza) una parte cuenta como la actual: lo fijo encima. */
  margen?: number
  /** En el carril vertical, bajo las partes (la columna izquierda de la ficha, AccesosDocumento.tsx). */
  debajo?: React.ReactNode
  /** El carril vertical, recogido: queda solo el botón que lo abre (`useCarrilRecogido`). */
  recogido?: boolean
  /** Con esto, el carril vertical trae su botón de recoger y de abrir. */
  alRecoger?: () => void
}) {
  const [activa, setActiva] = useState(secciones[0]?.id ?? '')
  // En la tira (celular), la parte activa se desliza a la vista (2026-11-12: con muchas partes quedaba fuera, a la derecha).
  const tira = useRef<HTMLElement | null>(null)
  useEffect(() => {
    if (vertical || !tira.current) return
    const boton = tira.current.querySelector<HTMLElement>(`[data-parte="${activa}"]`)
    if (boton) tira.current.scrollTo({ left: Math.max(0, boton.offsetLeft - 24), behavior: 'smooth' })
  }, [activa, vertical])
  useEffect(() => {
    const blanco: HTMLElement | Window = contenedor ?? window
    const medir = () => {
      const tope = (contenedor?.getBoundingClientRect().top ?? 0) + margen
      let actual = secciones[0]?.id ?? ''
      for (const s of secciones) {
        const el = document.getElementById(`sec-${s.id}`)
        // Solo cuentan las partes que viven DENTRO de lo que se desplaza, y que se están dibujando.
        // «Formato» se pinta en la OTRA columna, la del PDF, siempre arriba del todo: como va sexta en la
        // lista, ganaba a todas las anteriores y el índice se quedaba clavado en ella (Edison, 2026-11-28:
        // «casi siempre está marcado en formato y no cambia a los demás»). En el celular, donde no hay
        // contenedor, la columna del PDF está oculta y tampoco cuenta.
        if (!el || !el.getClientRects().length || (contenedor && !contenedor.contains(el))) continue
        if (el.getBoundingClientRect().top <= tope) actual = s.id
      }
      setActiva(actual)
    }
    medir()
    blanco.addEventListener('scroll', medir, { passive: true })
    return () => blanco.removeEventListener('scroll', medir)
  }, [contenedor, secciones, margen])

  const irA = (id: string) => {
    setActiva(id)
    document.getElementById(`sec-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  if (vertical) {
    // Carril VERTICAL a la izquierda del formulario (Edison 2026-10-10): las partes del
    // documento una bajo otra, con la activa marcada por una raya a la izquierda.
    if (recogido && alRecoger) {
      return (
        <Box sx={{ position: 'sticky', top: 8 }}>
          <PestanaPanel flotante={false} lado="izquierda" rotulo="Mostrar las partes y los accesos" alPulsar={alRecoger} />
        </Box>
      )
    }
    return (
      <Box component="nav" aria-label="Partes del documento" sx={{ display: 'flex', flexDirection: 'column', gap: 0.25, position: 'sticky', top: 8 }}>
        {alRecoger && <BotonRecoger lado="izquierda" rotulo="Ocultar las partes y los accesos" alPulsar={alRecoger} sx={{ alignSelf: 'flex-start', mb: 0.25 }} />}
        {secciones.map((s) => {
          const sel = activa === s.id
          return (
            <Box
              key={s.id}
              component="button"
              type="button"
              onClick={() => irA(s.id)}
              sx={{
                textAlign: 'left', border: 0, bgcolor: 'transparent', cursor: 'pointer', px: 1.25, py: 0.6, fontSize: 13, fontFamily: 'inherit',
                borderRadius: 1, fontWeight: sel ? 700 : 400, color: sel ? 'primary.main' : 'text.secondary',
                boxShadow: sel ? 'inset 3px 0 0 currentColor' : 'inset 3px 0 0 transparent',
                '&:hover': { color: 'primary.main', bgcolor: 'action.hover' },
              }}
            >
              {s.n ? `${s.texto} · ${s.n}` : s.texto}
              {s.detalle && (
                <Box component="span" sx={{ display: 'block', fontSize: 12, fontWeight: 400, lineHeight: 1.3, color: s.aviso ? 'warning.dark' : 'text.secondary', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {s.detalle}
                </Box>
              )}
            </Box>
          )
        })}
        {debajo && <Box sx={{ mt: 2, pt: 2, borderTop: '1px solid', borderColor: 'divider', display: 'flex', flexDirection: 'column', gap: 2 }}>{debajo}</Box>}
      </Box>
    )
  }
  return (
    <Box
      component="nav"
      ref={tira}
      aria-label="Partes del documento"
      sx={{
        display: 'flex', position: 'relative', overflowX: 'auto', mb: 1.5, borderBottom: '1px solid', borderColor: 'divider', '&::-webkit-scrollbar': { display: 'none' },
        ...(fijo ? { position: 'sticky', top: 0, zIndex: 4, bgcolor: 'background.default' } : {}),
      }}
    >
      {secciones.map((s) => {
        const sel = activa === s.id
        // Pestañas subrayadas, como las etapas de la bandeja (sin cajas).
        return (
          <Box
            key={s.id}
            component="button"
            type="button"
            data-parte={s.id}
            onClick={() => irA(s.id)}
            sx={{
              flexShrink: 0, border: 0, bgcolor: 'transparent', cursor: 'pointer', px: 1.5, py: 0.9, fontSize: 14, fontFamily: 'inherit',
              fontWeight: sel ? 700 : 400, color: sel ? 'primary.main' : 'text.secondary',
              boxShadow: sel ? 'inset 0 -2px 0 currentColor' : 'none', '&:hover': { color: 'primary.main' },
            }}
          >
            {s.n ? `${s.texto} · ${s.n}` : s.texto}
            {s.aviso && <Box component="span" aria-label="por escribir" sx={{ display: 'inline-block', width: 6, height: 6, borderRadius: '50%', bgcolor: 'warning.main', ml: 0.75, verticalAlign: 'middle' }} />}
          </Box>
        )
      })}
    </Box>
  )
}

/** Alto del índice fijo (la barra de formato del cuerpo se pega debajo). */
export const ALTO_INDICE = 38
