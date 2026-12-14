/**
 * Actividades de la semana, por día: lo que el despacho hizo en territorio (A-NN).
 * Son las fichas de `actividades.yaml`; el informe las cuenta (horas, distritos,
 * sectores) y la crónica de cada día las narra.
 */
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import ButtonBase from '@mui/material/ButtonBase'
import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import PlaceOutlinedIcon from '@mui/icons-material/PlaceOutlined'
import ScheduleOutlinedIcon from '@mui/icons-material/ScheduleOutlined'
import AgendaSemana from './AgendaSemana'
import MapaProvincias from './MapaProvincias'
import { claveProvincia, provinciasDe } from './avance'
import DialogoFila, { type Campo } from './DialogoFila'
import DialogoPegarSemana from './DialogoPegarSemana'
import { type Datos, type PropsSeccion, conMayuscula, diasDe, etiquetaDe, fechaLarga, lista, texto } from './modelo'
import { api, confirmar, ElegirEntrada, entrada, levantar } from '@qillqa/tiqsi'
import { Titulo } from '@qillqa/tiqsi/estilo'

const VACIO: Datos = {}

interface Edicion {
  codigo: string | null
  datos: Datos
}

export default function Actividades({ s, voc, recargar, avisar, textoPegar = '', alConsumirPegar }: PropsSeccion & {
  /** Texto del chat (`?pegar=<id>`): abre «Pegar el registro» ya leído. */
  textoPegar?: string
  alConsumirPegar?: () => void
}) {
  const navegar = useNavigate()
  const [editando, setEditando] = useState<Edicion | null>(null)
  const [pegar, setPegar] = useState(false)
  // Entrada doble (fase 9.5): cada «Actividad» del día ofrece formulario o prompt.
  const [eleccion, setEleccion] = useState<{ ancla: HTMLElement; fecha: string } | null>(null)
  useEffect(() => { if (textoPegar) setPegar(true) }, [textoPegar])
  const dias = diasDe(s)
  // Días del recorrido + fechas que solo aparecen en alguna actividad.
  const fechas = useMemo(() => {
    const f = new Set(dias.map((d) => d.fecha))
    for (const a of s.actividades) if (a.datos.fecha) f.add(texto(a.datos.fecha))
    return [...f].sort()
  }, [dias, s.actividades])
  // Dónde estuvo (2026-12-13): tocar una provincia deja solo sus actividades. Si la provincia deja de existir (se
  // corrigió la última actividad que la tenía), el filtro se suelta solo.
  const provincias = useMemo(() => provinciasDe(s.actividades), [s.actividades])
  const [provincia, setProvincia] = useState<string | null>(null)
  const filtro = provincia !== null && provincias.some((p) => p.clave === provincia) ? provincia : null
  const filtrada = provincias.find((p) => p.clave === filtro)
  const pedidosDe = (codigo: string) => s.pedidos.filter((p) => p.datos.actividad === codigo).length

  const campos: Campo[] = [
    { clave: 'titulo', etiqueta: 'Título', tipo: 'texto', ayuda: 'Como se leerá en el informe: «Visita de trabajo al IES …». El título, el día, las horas y el lugar son los de la agenda: corregirlos aquí los corrige allí y en la rendición.' },
    { clave: 'fecha', etiqueta: 'Día', tipo: 'opcion', opciones: fechas.map((f) => ({ valor: f, etiqueta: fechaLarga(f) })) },
    { clave: 'tipo', etiqueta: 'Tipo', tipo: 'opcion', medio: true, opciones: voc.tipos_actividad },
    { clave: 'sector', etiqueta: 'Sector', tipo: 'opcion', medio: true, opciones: voc.sectores },
    { clave: 'hora_inicio', etiqueta: 'Hora de inicio', tipo: 'hora', medio: true },
    { clave: 'hora_fin', etiqueta: 'Hora de fin', tipo: 'hora', medio: true, ayuda: 'Sin hora de fin no cuenta para las horas en territorio.' },
    { clave: 'lugar', etiqueta: 'Lugar', tipo: 'texto', ayuda: 'Institución o local, con su dirección si se conoce.' },
    { clave: 'localidad', etiqueta: 'Localidad', tipo: 'texto', medio: true },
    { clave: 'distrito', etiqueta: 'Distrito', tipo: 'texto', medio: true },
    { clave: 'provincia', etiqueta: 'Provincia', tipo: 'texto', medio: true },
    { clave: 'participantes', etiqueta: 'Participantes', tipo: 'lineas', ayuda: 'Una persona o grupo por línea: «Mg. …, Directora General».' },
    { clave: 'contexto', etiqueta: 'Contexto', tipo: 'area', ayuda: 'Antecedentes en una o dos frases.' },
    { clave: 'hallazgos', etiqueta: 'Hallazgos', tipo: 'lineas', ayuda: 'Un hallazgo o problemática por línea, tal como se expuso.' },
    { clave: 'documentos', etiqueta: 'Documentos de la visita', tipo: 'chips', ayuda: 'Oficios de convocatoria: OF-0073-2026-2027 (Enter para añadir).' },
    { clave: 'observaciones', etiqueta: 'Observaciones internas', tipo: 'area', ayuda: 'No sale en la edición pública.' },
  ]

  const nueva = (fecha: string) => {
    // Lo que suele repetirse de una visita a otra se propone desde la última registrada
    // (del mismo día si hay): tipo, sector y lugar. El orden del día lo pone la hora.
    const delDia = s.actividades.filter((a) => a.datos.fecha === fecha)
    const base = delDia.length ? delDia : s.actividades
    const previa = base[base.length - 1]?.datos ?? {}
    setEditando({
      codigo: null,
      datos: { fecha, tipo: previa.tipo ?? null, sector: previa.sector ?? null,
               localidad: delDia.length ? previa.localidad ?? null : null,
               distrito: delDia.length ? previa.distrito ?? null : null, provincia: previa.provincia ?? null,
               participantes: [], hallazgos: [], pedidos: [], documentos: [], fotos: [],
               hora_inicio: null, hora_fin: null, observaciones: null },
    })
  }
  const guardar = async (datos: Datos) => {
    if (editando?.codigo) {
      await api(`/api/semanas/${s.id}/actividades/${editando.codigo}`, { method: 'PUT', body: JSON.stringify({ datos }) })
    } else {
      await api(`/api/semanas/${s.id}/actividades`, { method: 'POST', body: JSON.stringify({ datos }) })
    }
    setEditando(null)
    await recargar()
  }
  const quitar = async () => {
    if (!editando?.codigo || !(await confirmar(`¿Quitar la actividad ${editando.codigo}?`, { aceptar: 'Quitar', peligro: true }))) return
    try {
      await api(`/api/semanas/${s.id}/actividades/${editando.codigo}`, { method: 'DELETE' })
      setEditando(null)
      await recargar()
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo quitar.')
    }
  }

  return (
    <Box>
      <ElegirEntrada
        ancla={eleccion?.ancla ?? null}
        alCerrar={() => setEleccion(null)}
        tipo="registro-representacion"
        alManual={() => eleccion && nueva(eleccion.fecha)}
        alPrompt={() => setPegar(true)}
      />
      <MapaProvincias provincias={provincias} elegida={filtro} alElegir={setProvincia} />
      <AgendaSemana s={s} recargar={recargar} avisar={avisar} />
      <DialogoPegarSemana abierto={pegar} s={s} textoInicial={textoPegar || undefined} alCerrar={() => { setPegar(false); alConsumirPegar?.() }} recargar={recargar} />
      {fechas.length === 0 && (
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Primero arme los días del recorrido en «Datos de la semana».
        </Typography>
      )}
      {filtrada && (
        <Box sx={{ display: 'flex', alignItems: 'center', columnGap: 1, flexWrap: 'wrap', mb: 2, minHeight: 24 }}>
          <Typography variant="body2" color="text.secondary" sx={{ flex: 1, minWidth: 0 }}>
            Se {filtrada.n === 1 ? 'muestra' : 'muestran'} {filtrada.n} de {s.actividades.length} actividades: {filtrada.clave ? filtrada.nombre : 'las que no tienen provincia'}.
          </Typography>
          <Button size="small" color="inherit" onClick={() => setProvincia(null)}>Ver todas</Button>
        </Box>
      )}
      {fechas.map((fecha, i) => {
        const dia = dias.find((d) => d.fecha === fecha)
        const del = s.actividades
          .filter((a) => a.datos.fecha === fecha && (filtro === null || claveProvincia(a.datos.provincia) === filtro))
          .sort((a, b) => Number(a.datos.orden_dia ?? 0) - Number(b.datos.orden_dia ?? 0))
        // Con una provincia elegida, los días sin actividades suyas no se muestran.
        if (filtro !== null && del.length === 0) return null
        return (
          <Box key={fecha} sx={{ mb: 3, ...entrada(Math.min(i, 4) + 2) }}>
            <Titulo
              nivel="sub"
              accion={<Button size="small" startIcon={<AddIcon />} onClick={(e) => setEleccion({ ancla: e.currentTarget, fecha })}>Actividad</Button>}
            >
              Día {i + 1} · {conMayuscula(fechaLarga(fecha))}
              {dia?.ambito ? <Typography component="span" variant="caption" color="text.secondary"> · {dia.ambito}</Typography> : null}
            </Titulo>
            {del.length === 0 && <Typography variant="caption" color="text.disabled">Sin actividades registradas.</Typography>}
            <Box sx={{ display: 'grid', gap: 1 }}>
              {del.map((a) => {
                const n = pedidosDe(a.codigo)
                // De la agenda (2026-11-09): su estado allí; excluida, con su motivo (no va al informe ni a la rendición).
                const agenda = a.datos.agenda as { estado_nombre?: string } | undefined
                const excluida = a.datos.excluida as { motivo?: string } | undefined
                return (
                  <ButtonBase
                    key={a.codigo}
                    onClick={() => setEditando({ codigo: a.codigo, datos: a.datos })}
                    sx={{ display: 'block', textAlign: 'left', p: 1.5, borderRadius: 2, border: '1px solid', borderColor: 'divider', bgcolor: 'background.paper', opacity: excluida ? 0.6 : 1, ...levantar, '&:hover': { ...levantar['&:hover'], borderColor: 'text.secondary' } }}
                  >
                    <Box sx={{ display: 'flex', gap: 1, alignItems: 'baseline', flexWrap: 'wrap' }}>
                      <Typography sx={{ fontSize: 12, fontWeight: 700, color: 'primary.main' }}>{a.codigo}</Typography>
                      <Typography sx={{ fontWeight: 600, fontSize: 14, flex: 1, minWidth: 200 }}>{texto(a.datos.titulo) || '(sin título)'}</Typography>
                    </Box>
                    <Box sx={{ display: 'flex', gap: 1.25, alignItems: 'center', flexWrap: 'wrap', mt: 0.5, color: 'text.secondary' }}>
                      {a.datos.hora_inicio ? (
                        <Typography variant="caption" sx={{ display: 'flex', alignItems: 'center', gap: 0.25 }}>
                          <ScheduleOutlinedIcon sx={{ fontSize: 14 }} />
                          {texto(a.datos.hora_inicio)}{a.datos.hora_fin ? `–${texto(a.datos.hora_fin)}` : ''}
                        </Typography>
                      ) : null}
                      {a.datos.distrito ? (
                        <Typography variant="caption" sx={{ display: 'flex', alignItems: 'center', gap: 0.25 }}>
                          <PlaceOutlinedIcon sx={{ fontSize: 14 }} />
                          {texto(a.datos.distrito)}{a.datos.provincia ? ` (${texto(a.datos.provincia)})` : ''}
                        </Typography>
                      ) : null}
                      <Typography variant="caption" color="text.secondary">{etiquetaDe(voc.tipos_actividad, a.datos.tipo) || 'sin tipo'} · {etiquetaDe(voc.sectores, a.datos.sector) || 'sin sector'}</Typography>
                      <Typography variant="caption">
                        {lista(a.datos.participantes).length} participantes · {lista(a.datos.hallazgos).length} hallazgos · {n} {n === 1 ? 'pedido' : 'pedidos'}
                      </Typography>
                    </Box>
                    {(agenda || excluida) && (
                      <Typography variant="caption" color="text.secondary" component="div" sx={{ mt: 0.25 }}>
                        {excluida ? `Fuera del informe y de la rendición: ${texto(excluida.motivo)}` : `De la agenda · ${texto(agenda?.estado_nombre)}`}
                      </Typography>
                    )}
                  </ButtonBase>
                )
              })}
            </Box>
          </Box>
        )
      })}
      <DialogoFila
        abierto={editando !== null}
        titulo={editando?.codigo ? `Actividad ${editando.codigo}` : 'Nueva actividad'}
        campos={campos}
        inicial={editando?.datos ?? VACIO}
        alCerrar={() => setEditando(null)}
        alGuardar={guardar}
        pie={editando?.codigo ? (
          <>
            <Button startIcon={<AddIcon />} onClick={() => navegar(`?ver=pedidos&nuevo=${editando.codigo}`)}>Pedido de esta actividad</Button>
            <Button color="error" startIcon={<DeleteOutlineIcon />} onClick={quitar}>Quitar</Button>
          </>
        ) : null}
      />
    </Box>
  )
}
