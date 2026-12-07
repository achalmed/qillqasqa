/**
 * La franja de la ruta de un proyecto de ley (T1 del Taller, 2026-11-28;
 * `../../../qillqa/docs/plataforma/propuesta-taller-de-produccion.md`).
 *
 * Es la misma franja del escrito y del post: la pinta `FranjaDeRuta` de Tiqsi y la compone «rutas.v1» de Yachay a
 * partir de las catorce fases del Reglamento (`GET /api/proyectos/{id}/ruta`). Lo propio de aquí es el detalle: el
 * estado de la fase, el requisito del Reglamento que falta para cerrarla y el botón que la abre.
 *
 * Si Yachay no está montado, la franja no se dibuja y la página sigue igual: la ruta es una ayuda, no un requisito.
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { FranjaDeRuta, NOMBRE_DE_ESTADO, PALETA, api } from '@qillqa/tiqsi'
import type { PasoDeRuta, RutaCompuesta } from '@qillqa/tiqsi'

/** Un paso de la ruta de un proyecto: una fase, con dónde se abre y de qué naturaleza es su requisito pendiente. */
interface PasoDeProyecto extends PasoDeRuta {
  que?: string
  falta?: string
  /** `oficial` cuando lo que falta es un requisito del Reglamento; `despacho` cuando es del flujo interno. */
  naturaleza?: string
  /** `interna` (dentro de la entidad) o `congreso` (seguimiento tras presentarlo). */
  ambito?: string
  donde?: { accion?: string; etiqueta?: string; fase_id?: number }
}

interface RutaDeProyecto extends RutaCompuesta<PasoDeProyecto> {
  clase: string
  codigo: string
  metodo: string
}

const CLAVE_ABIERTA = 'qillqasqa.ruta.abierta'

function leerAbierta(): boolean {
  try { return localStorage.getItem(CLAVE_ABIERTA) === '1' } catch { return false }
}

function guardarAbierta(a: boolean): boolean {
  try { localStorage.setItem(CLAVE_ABIERTA, a ? '0' : '1') } catch { /* sin almacenamiento */ }
  return !a
}

export default function RutaDelProyecto({ pid, version, alVerFase }: {
  pid: number
  /** Cambia cuando cambian las fases: la ruta se vuelve a leer. */
  version: string
  alVerFase: (faseId?: number) => void
}) {
  const [ruta, setRuta] = useState<RutaDeProyecto | null>(null)
  const [abierta, setAbierta] = useState(leerAbierta)
  const [elegido, setElegido] = useState<string | null>(null)
  useEffect(() => {
    const c = new AbortController()
    api<RutaDeProyecto>(`/api/proyectos/${pid}/ruta`, { signal: c.signal })
      .then(setRuta)
      .catch(() => { if (!c.signal.aborted) setRuta(null) })   // sin Yachay montado, no hay franja
    return () => c.abort()
  }, [pid, version])
  if (!ruta) return null
  return (
    <Box sx={{ mb: { xs: 1.25, md: 2 } }}>
      <FranjaDeRuta<PasoDeProyecto> ruta={ruta} titulo="La ruta del proyecto de ley" paleta={PALETA} abierta={abierta}
        alAlternar={() => setAbierta(guardarAbierta)} elegido={elegido} alElegir={setElegido}
        detalle={(p) => <Detalle paso={p} alVerFase={alVerFase} />} />
    </Box>
  )
}

function Detalle({ paso, alVerFase }: { paso: PasoDeProyecto; alVerFase: (faseId?: number) => void }) {
  const estado = NOMBRE_DE_ESTADO[paso.estado]
  return (
    <Stack spacing={1}>
      <Box>
        <Typography sx={{ fontSize: 14, fontWeight: 700 }}>{paso.nombre}
          {paso.ambito === 'congreso' && (
            <Box component="span" sx={{ fontWeight: 400, color: PALETA.textoTenue }}> · en el Congreso</Box>)}
        </Typography>
        {paso.que && <Typography sx={{ fontSize: 13, color: 'text.secondary' }}>{paso.que}</Typography>}
      </Box>
      <Typography sx={{ fontSize: 13 }}>
        <b>{estado[0].toUpperCase() + estado.slice(1)}</b>{paso.cuenta ? ` · ${paso.cuenta}` : ''}</Typography>
      {paso.falta && (
        <Typography sx={{ fontSize: 13, color: PALETA.textoSecundario }}>
          {paso.naturaleza === 'oficial' ? 'Lo exige el Reglamento: ' : 'Para seguir: '}{paso.falta}</Typography>)}
      <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', rowGap: 1 }}>
        <Button variant="outlined" size="small" onClick={() => alVerFase(paso.donde?.fase_id)}
          sx={{ minHeight: { xs: 44, sm: 36 } }}>Ver la fase</Button>
      </Stack>
    </Stack>
  )
}
