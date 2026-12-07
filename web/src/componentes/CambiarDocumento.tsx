// ‹ › DE LA FICHA (2026-10-28, Edison: «unos indicadores para cambiar de documento, para subir o bajar de un documento a
// otro»): junto al número del documento, el anterior y el siguiente de la bandeja sin volver a ella. Abierta desde la
// bandeja, recorre lo que allí se ve (sus filtros, su búsqueda y su orden); por un enlace directo, la bandeja por
// omisión (ordenBandeja.ts). Con el teclado, Alt+↑ y Alt+↓. Pasar de documento reemplaza la entrada del historial:
// «atrás» del navegador vuelve a la bandeja, como la flecha de la barra.
import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import KeyboardArrowUpIcon from '@mui/icons-material/KeyboardArrowUp'
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown'
import { api } from '@qillqa/tiqsi'
import type { DocRapido } from '../visorRapido'
import { leerLista, ordenar, ordenPorOmision, posicionEn, type Ordenable } from '../ordenBandeja'

/** Una fila del listado de la bandeja, con lo que miran el orden, el visor rápido y la ventana del directorio. */
export type FilaBandeja = Ordenable & DocRapido & { instituciones: string[] }

// La bandeja por omisión (sin filtros y con el orden de largo plazo), una vez por minuto como mucho: pasar de un
// documento a otro no vuelve a pedirla.
let enCache: { filas: FilaBandeja[]; en: number } | null = null
export async function bandejaPorOmision(): Promise<FilaBandeja[]> {
  if (enCache && Date.now() - enCache.en < 60_000) return enCache.filas
  const { orden, dir } = ordenPorOmision(localStorage)
  enCache = { filas: ordenar(await api<FilaBandeja[]>('/api/documentos'), orden, dir), en: Date.now() }
  return enCache.filas
}

export default function CambiarDocumento({ id, antes, vertical = false }: {
  id: number
  /** Antes de salir (guardar lo escrito); false se queda. */
  antes?: () => Promise<boolean>
  /** En la columna izquierda de la ficha (la computadora): «Documento 38 de 233» y las flechas debajo. */
  vertical?: boolean
}) {
  const navegar = useNavigate()
  const ubicacion = useLocation()
  const desdeBandeja = (ubicacion.state as { desde?: string } | null)?.desde === 'bandeja'
  const [ids, setIds] = useState<number[] | null>(null)
  useEffect(() => {
    const propia = desdeBandeja ? leerLista(sessionStorage) : null
    if (propia?.includes(id)) { setIds(propia); return }
    let vivo = true
    bandejaPorOmision().then((l) => { if (vivo) setIds(l.map((d) => d.id)) }).catch(() => { if (vivo) setIds([]) })
    return () => { vivo = false }
  }, [id, desdeBandeja])

  const v = posicionEn(ids ?? [], id)
  const yendo = useRef(false)
  const ir = async (otro: number | null) => {
    if (otro == null || yendo.current) return
    yendo.current = true
    try {
      if (antes && !(await antes())) return
      navegar(`/documentos/${otro}`, { replace: true, state: ubicacion.state })
    } finally {
      yendo.current = false
    }
  }
  const irRef = useRef(ir)
  irRef.current = ir
  const vRef = useRef(v)
  vRef.current = v
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return
      if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return
      // Con una ventana encima (el directorio, un diálogo, un menú) las teclas son de ella.
      if (document.querySelector('.MuiModal-root:not(.MuiModal-hidden)')) return
      e.preventDefault()
      void irRef.current(e.key === 'ArrowUp' ? vRef.current.anterior : vRef.current.siguiente)
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [])

  // Fuera de la lista (un documento oculto que la bandeja no muestra) o sin vecinos: no se pinta.
  if (!ids || v.posicion === 0 || v.total < 2) return null
  const donde = `${v.posicion} de ${v.total}${desdeBandeja ? ' en la bandeja' : ''}`
  const boton = (sentido: 'anterior' | 'siguiente') => {
    const otro = v[sentido]
    const titulo = otro == null
      ? (sentido === 'anterior' ? 'Es el primero' : 'Es el último')
      : `${sentido === 'anterior' ? 'Anterior' : 'Siguiente'} · ${donde} (Alt+${sentido === 'anterior' ? '↑' : '↓'})`
    return (
      <Tooltip title={titulo}>
        <span>
          <IconButton size="small" disabled={otro == null} onClick={() => void ir(otro)}
            aria-label={sentido === 'anterior' ? 'Documento anterior' : 'Documento siguiente'}
            sx={{ p: 0.5, color: 'text.primary', '&.Mui-disabled': { color: 'text.disabled' } }}>
            {sentido === 'anterior' ? <KeyboardArrowUpIcon fontSize="small" /> : <KeyboardArrowDownIcon fontSize="small" />}
          </IconButton>
        </span>
      </Tooltip>
    )
  }
  if (vertical) {
    return (
      <Box role="group" aria-label={`Pasar de documento: ${donde}`} sx={{ px: 1.25 }}>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', lineHeight: 1.3 }}>
          Documento <Box component="span" sx={{ color: 'text.primary', fontWeight: 600, fontVariantNumeric: 'tabular-nums' }}>{v.posicion}</Box> de {v.total}
        </Typography>
        <Box sx={{ display: 'flex', gap: 0.5, mt: 0.5 }}>
          {(['anterior', 'siguiente'] as const).map((s) => (
            <Box key={s} sx={{ border: 1, borderColor: 'divider', borderRadius: 5, bgcolor: 'background.paper' }}>{boton(s)}</Box>
          ))}
        </Box>
      </Box>
    )
  }
  // Una pastilla con borde, a la vista (2026-10-28, Edison: «yo no veo esa actualización»; gris sobre gris no se notaba).
  return (
    <Box role="group" aria-label={`Pasar de documento: ${donde}`}
      sx={{ display: 'inline-flex', alignItems: 'center', ml: 0.75, borderRadius: 5, border: 1, borderColor: 'divider', bgcolor: 'background.paper' }}>
      {boton('anterior')}
      <Box component="span" sx={{ display: { xs: 'none', md: 'inline' }, fontSize: 12, fontWeight: 400, color: 'text.primary', fontVariantNumeric: 'tabular-nums', px: 0.25 }}>
        {v.posicion}/{v.total}
      </Box>
      {boton('siguiente')}
    </Box>
  )
}
