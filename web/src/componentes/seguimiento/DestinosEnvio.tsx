/**
 * EL SEGUIMIENTO EN LA FICHA, SOLO LO NECESARIO (2026-11-14, Edison: «todo el cuadro grande debe estar en el laboratorio;
 * aquí solo dejar lo necesario, como el botón, el número de seguimiento y algún dato más»): una región con
 * «Seguimiento completo» (VentanaSeguimiento: cada destino con su expediente, su ruta, sus movimientos, las actuaciones,
 * «Pegar seguimiento» y los ajustes del plazo), y debajo, en líneas tenues alineadas: cuántos destinos recibieron y
 * respondieron con su n.º de expediente, el plazo en una línea y la última actuación.
 *
 * Historia: el 2026-11-12 nació como una fila por destino; el mismo día, una línea con «Abrir laboratorio» y «Pegar
 * seguimiento» junto a la lista grande de actuaciones. El 2026-11-14 la lista y «Pegar seguimiento» se fueron a la
 * ventana (estaba dos veces en la ficha) y «laboratorio» pasó a llamarse «Seguimiento completo».
 *
 * Cada destino con lo suyo (GET /api/documentos/{id}/destinos, servicios/destinos.py::situacion): en qué está (sin
 * cargo, recibido, en trámite, respondido), su n.º de expediente en la entidad y su último movimiento.
 */
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import TimelineOutlinedIcon from '@mui/icons-material/TimelineOutlined'
import { PALETA, api } from '@qillqa/tiqsi'

export interface Destino {
  clave: string
  rol: 'destinatario' | 'copia'
  cargo: string
  entidad: string
  devuelve_cargo: boolean
  etapa: 'sin_cargo' | 'recibido' | 'en_tramite' | 'respondido' | 'no_devuelve'
  expediente: string
  enlace: string
  cargo_recepcion: { id: number; nombre: string; fecha_recepcion: string; medio: string; expediente: string } | null
  ultimo: { fecha: string; clase: string; clase_texto?: string; texto: string; oficina?: string; funcionario?: string; confirmada?: boolean } | null
  movimientos: number
}

/** Lo que se lee de una actuación para la línea de la ficha (GET /api/actuaciones, api/actuaciones.py). */
interface Actuacion { id: number; fecha: string; clase: string; clase_texto?: string; texto: string; destino?: string; confirmada?: boolean }

const fechaCorta = (iso?: string) => (iso && iso.length >= 10 ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : '')

/** En qué está, en palabras (sin pastillas: una línea de texto). */
export function textoEtapa(d: Destino): string {
  const recibido = d.cargo_recepcion?.fecha_recepcion
  switch (d.etapa) {
    case 'respondido': return 'Respondió'
    case 'en_tramite': return d.ultimo?.oficina ? `En trámite en ${d.ultimo.oficina}` : 'En trámite'
    case 'recibido': return recibido ? `Recibido el ${fechaCorta(recibido)}` : 'Recibido'
    case 'no_devuelve': return 'No devuelve cargo'
    default: return 'Sin cargo todavía'
  }
}

/** Una línea tenue de la región: a 375 px se parte; en la computadora, en una línea con puntos suspensivos. */
function Linea({ children, titulo }: { children: ReactNode; titulo?: string }) {
  return (
    <Typography variant="caption" title={titulo} sx={{ display: 'block', color: 'text.secondary', lineHeight: 1.5,
      overflowWrap: 'anywhere', whiteSpace: { sm: 'nowrap' }, overflow: { sm: 'hidden' }, textOverflow: { sm: 'ellipsis' } }}>
      {children}
    </Typography>
  )
}

export default function ResumenSeguimiento({ documentoId, version = 0, enviado, conDestinos, expediente, plazo, alAbrir }: {
  documentoId: number | string
  /** Sube cuando cambian las actuaciones (un pegado, una anotación): se vuelve a leer. */
  version?: number
  /** Con el documento enviado se muestra lo de cada destino aunque nadie tenga cargo todavía. */
  enviado: boolean
  /** El documento espera cargo de alguien (externo): hay destinos que seguir. */
  conDestinos: boolean
  /** El n.º de expediente del trámite (leído del cargo), si los destinos no traen el suyo. */
  expediente?: string
  /** La línea del plazo (PlazoSeguimiento breve), o null si no lleva. */
  plazo?: ReactNode
  /** Abre la ventana del seguimiento completo. */
  alAbrir: () => void
}) {
  const [destinos, setDestinos] = useState<Destino[]>([])
  const [ultima, setUltima] = useState<Actuacion | null>(null)

  const cargar = useCallback(() => {
    // La última actuación del documento entero (también la que no es de un destino: una llamada, un compromiso).
    api<{ actuaciones: Actuacion[] }>(`/api/actuaciones?entidad=${encodeURIComponent(`doc:${documentoId}`)}`)
      .then((r) => setUltima([...r.actuaciones].sort((a, b) => (b.fecha || '').localeCompare(a.fecha || '') || b.id - a.id)[0] ?? null))
      .catch(() => setUltima(null))
    if (!conDestinos) { setDestinos([]); return }
    api<{ destinos: Destino[] }>(`/api/documentos/${documentoId}/destinos`)
      .then((r) => setDestinos(r.destinos))
      .catch(() => setDestinos([]))
  }, [documentoId, conDestinos])
  useEffect(cargar, [cargar, version])
  // Un cargo subido o quitado en otra parte del documento cambia lo de su destino.
  useEffect(() => {
    window.addEventListener('qillqa:adjuntos', cargar)
    return () => window.removeEventListener('qillqa:adjuntos', cargar)
  }, [cargar])

  const cuenta = (f: (d: Destino) => boolean) => destinos.filter(f).length
  const recibieron = cuenta((d) => d.etapa !== 'sin_cargo' && d.etapa !== 'no_devuelve')
  const verDestinos = destinos.length > 0 && (enviado || recibieron > 0)
  const respondieron = cuenta((d) => d.etapa === 'respondido')
  // Con un solo destino, en qué está; con varios, la cuenta.
  const situacion = !verDestinos ? '' : destinos.length === 1
    ? textoEtapa(destinos[0])
    : [`${destinos.length} destinos`, `${recibieron} recibieron`, `${respondieron} respondieron`].join(' · ')
  // El n.º de seguimiento: el expediente de cada destino (sin repetir); dos a la vista y «y N más».
  const expedientes = [...new Set(destinos.map((d) => d.expediente).filter(Boolean))]
  if (!expedientes.length && expediente) expedientes.push(expediente)
  const textoExpediente = expedientes.length
    ? `${expedientes.length === 1 ? 'Expediente' : 'Expedientes'} ${expedientes.slice(0, 2).join(', ')}${expedientes.length > 2 ? ` y ${expedientes.length - 2} más` : ''}`
    : ''
  // La última actuación, en una línea: fecha, qué fue, de quién y qué pasó; «por confirmar» si vino de un pegado.
  const textoUltimo = ultima
    ? [fechaCorta(ultima.fecha), ultima.clase_texto || ultima.clase, ultima.destino, ultima.texto, ultima.confirmada ? '' : 'por confirmar']
      .filter(Boolean).join(' · ')
    : ''
  const primera = [situacion, textoExpediente].filter(Boolean).join(' · ')

  return (
    <Box sx={{ mt: 1.25, p: 1.25, borderRadius: 1.5, border: '1px solid', borderColor: 'divider', bgcolor: PALETA.superficieTenue,
      display: 'grid', gridTemplateColumns: { xs: 'minmax(0, 1fr)', sm: 'minmax(0, 1fr) auto' }, columnGap: 1.5, rowGap: 1, alignItems: 'center' }}>
      <Box sx={{ minWidth: 0 }}>
        <Typography variant="subtitle2" sx={{ lineHeight: 1.4 }}>{verDestinos ? 'Después del envío' : 'Seguimiento'}</Typography>
        {primera && <Linea titulo={primera}>{primera}</Linea>}
        {plazo}
        {textoUltimo && <Linea titulo={textoUltimo}>Última actuación: {textoUltimo}</Linea>}
        {!primera && !plazo && !textoUltimo && (
          <Linea>Las actuaciones, “Pegar seguimiento” y el plazo están en el seguimiento completo.</Linea>
        )}
      </Box>
      {/* Secundaria (delineada): la rellena de la pantalla es la del paso, en la barra del editor. */}
      <Button size="small" variant="outlined" startIcon={<TimelineOutlinedIcon fontSize="small" />} onClick={alAbrir}
        sx={{ whiteSpace: 'nowrap', justifySelf: 'start', minHeight: { xs: 44, sm: 0 } }}>
        Seguimiento completo
      </Button>
    </Box>
  )
}
