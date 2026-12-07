/**
 * Datos de la semana (el expediente): tema, periodo, ámbito, equipo, oficios de
 * convocatoria y los DÍAS del recorrido, que ordenan las actividades y las
 * crónicas. El periodo se escribe una vez: el servidor lo copia al informe.
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import AutoFixHighOutlinedIcon from '@mui/icons-material/AutoFixHighOutlined'
import { CamposFila, type Campo } from './DialogoFila'
import { type Datos, type Dia, type PropsSeccion, conMayuscula, diasDe, fechasEntre, lista, nombreDia, temaDe, texto } from './modelo'
import { api, PALETA } from '@qillqa/tiqsi'
import { Bloque, Titulo } from '@qillqa/tiqsi/estilo'

/** «Nombre, rol» por persona ⇄ [{nombre, rol}] (2026-10-22: se elige del equipo; sin rayas, Edison). Lo escrito antes
 *  con «Nombre — rol» se sigue leyendo. */
const aLineas = (v: unknown) =>
  ((v as { nombre?: string; rol?: string }[] | undefined) ?? []).map((r) => (r.rol ? `${r.nombre ?? ''}, ${r.rol}` : r.nombre ?? ''))
const deLineas = (v: unknown) =>
  lista(v).map((l) => {
    const m = /^(.*?)(?:\s+[—–-]\s+|,\s*)(.*)$/.exec(l)
    return m ? { nombre: m[1].trim(), rol: m[2].trim() } : { nombre: l.trim(), rol: '' }
  })

type Convocatoria = { codigo: string; asunto: string; fecha: string; seguro: boolean }

export default function DatosSemana({ s, voc, recargar, avisar }: PropsSeccion) {
  const exp = s.expediente
  const inicial = (): Datos => ({
    tema: texto(exp.tema) || temaDe(s),
    estado: s.estado,
    inicio: (exp.periodo as Datos | undefined)?.inicio ?? '',
    fin: (exp.periodo as Datos | undefined)?.fin ?? '',
    provincias: (exp.ambito as Datos | undefined)?.provincias ?? [],
    distritos: (exp.ambito as Datos | undefined)?.distritos ?? [],
    responsables: aLineas(exp.responsables),
    oficios: exp.oficios ?? [],
    otros_documentos: exp.otros_documentos ?? [],
    notas: exp.notas ?? [],
  })
  const [datos, setDatosBase] = useState<Datos>(inicial)
  const [dias, setDiasBase] = useState<Dia[]>(diasDe(s))
  const [guardando, setGuardando] = useState(false)
  // El equipo para elegir (las cuentas activas, con su cargo) y los oficios que parecen convocar a la semana.
  const [equipo, setEquipo] = useState<string[]>([])
  const [convocatorias, setConvocatorias] = useState<Convocatoria[]>([])
  useEffect(() => {
    api<{ nombre_completo: string; cargo: string; rol: string }[]>('/api/documentos/equipo')
      .then((l) => setEquipo(l.filter((c) => c.rol !== 'invitado').map((c) => (c.cargo ? `${c.nombre_completo}, ${c.cargo}` : c.nombre_completo))))
      .catch(() => setEquipo([]))
  }, [])
  useEffect(() => {
    api<Convocatoria[]>(`/api/semanas/${s.id}/convocatorias`).then(setConvocatorias).catch(() => setConvocatorias([]))
  }, [s.id, s.expediente])
  // Lo escrito aquí y aún no guardado no se pisa cuando otra sección recarga la semana
  // (agregar una actividad, subir fotos…): antes se perdía sin aviso.
  const [sucio, setSucio] = useState(false)
  const setDatos = (d: Datos) => { setDatosBase(d); setSucio(true) }
  const setDias = (d: Dia[]) => { setDiasBase(d); setSucio(true) }
  useEffect(() => {
    if (!sucio) return
    const aviso = (e: BeforeUnloadEvent) => { e.preventDefault() }
    window.addEventListener('beforeunload', aviso)
    return () => window.removeEventListener('beforeunload', aviso)
  }, [sucio])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (sucio) return
    setDatosBase(inicial())
    setDiasBase(diasDe(s))
  }, [s.expediente, s.resto])

  const campos: Campo[] = [
    { clave: 'tema', etiqueta: 'Tema de la semana', tipo: 'texto', ayuda: 'Como se leerá en la web: «Educación superior».' },
    { clave: 'inicio', etiqueta: 'Del', tipo: 'fecha', medio: true },
    { clave: 'fin', etiqueta: 'Al', tipo: 'fecha', medio: true },
    { clave: 'provincias', etiqueta: 'Provincias recorridas', tipo: 'chips' },
    { clave: 'distritos', etiqueta: 'Distritos', tipo: 'chips' },
    { clave: 'responsables', etiqueta: 'Equipo de la semana', tipo: 'chips', sugerencias: equipo,
      ayuda: 'Elija del equipo o escriba «Nombre, rol» y pulse Enter.' },
    { clave: 'oficios', etiqueta: 'Oficios de convocatoria', tipo: 'chips', sugerencias: convocatorias.map((c) => c.codigo),
      ayuda: 'Se proponen solos (asunto y fecha); también puede escribir el código: OF-0073.' },
    { clave: 'otros_documentos', etiqueta: 'Otros documentos', tipo: 'chips', ayuda: 'Viáticos, bancada… (códigos).' },
    { clave: 'notas', etiqueta: 'Notas internas', tipo: 'lineas' },
    { clave: 'estado', etiqueta: 'Estado de la semana', tipo: 'opcion', medio: true,
      opciones: voc.estados_semana.map((e) => ({ valor: e, etiqueta: e })),
      ayuda: '«hecho» al aprobar; «archivado» al cerrar los pedidos.' },
  ]

  const armarDias = () => {
    const previos = Object.fromEntries(dias.map((d) => [d.fecha, d]))
    setDias(fechasEntre(texto(datos.inicio), texto(datos.fin)).map((f) => previos[f] ?? { fecha: f, nombre: nombreDia(f), ambito: '' }))
  }
  const guardar = async () => {
    setGuardando(true)
    try {
      await api(`/api/semanas/${s.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          estado: datos.estado,
          expediente: {
            tema: datos.tema,
            periodo: { inicio: datos.inicio || null, fin: datos.fin || null },
            ambito: { provincias: lista(datos.provincias), distritos: lista(datos.distritos) },
            responsables: deLineas(datos.responsables),
            oficios: lista(datos.oficios),
            otros_documentos: lista(datos.otros_documentos),
            notas: lista(datos.notas),
          },
          resto: { actividades: { dias: dias.map((d) => ({ ...d, nombre: d.nombre || nombreDia(d.fecha) })) } },
        }),
      })
      setSucio(false)
      avisar('success', 'Datos de la semana guardados.')
      await recargar()
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo guardar.')
    } finally {
      setGuardando(false)
    }
  }

  return (
    <Box sx={{ maxWidth: 900 }}>
      <CamposFila campos={campos} datos={datos} poner={(k, v) => {
        const nuevos = { ...datos, [k]: v }
        setDatos(nuevos)
        // Los días siguen al periodo solos (se conserva el ámbito ya escrito de cada fecha).
        if ((k === 'inicio' || k === 'fin') && nuevos.inicio && nuevos.fin) {
          const previos = Object.fromEntries(dias.map((d) => [d.fecha, d]))
          setDias(fechasEntre(texto(nuevos.inicio), texto(nuevos.fin)).map((f) => previos[f] ?? { fecha: f, nombre: nombreDia(f), ambito: '' }))
        }
      }} />
      {/* Los oficios de convocatoria reconocidos (2026-10-22): un clic los añade; se guardan con «Guardar datos». */}
      {convocatorias.length > 0 && (
        <Box sx={{ mt: 1, p: 1.25, borderRadius: 2, border: '1px solid', borderColor: 'divider', bgcolor: PALETA.superficieTenue }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 0.5 }}>
            <Typography variant="body2" sx={{ fontWeight: 600, flex: 1 }}>
              {convocatorias.length === 1 ? 'Un oficio parece convocar a esta semana' : `${convocatorias.length} oficios parecen convocar a esta semana`}
            </Typography>
            <Button size="small" onClick={() => setDatos({ ...datos, oficios: [...lista(datos.oficios), ...convocatorias.map((c) => c.codigo)] })}>Añadir todos</Button>
          </Box>
          {convocatorias.map((c) => (
            <Box key={c.codigo} sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 0.25 }}>
              <Typography variant="body2" sx={{ fontWeight: 600, minWidth: 140 }}>{c.codigo}</Typography>
              <Typography variant="body2" color="text.secondary" noWrap sx={{ flex: 1, minWidth: 0 }} title={c.asunto}>{c.fecha ? `${c.fecha.slice(8, 10)}/${c.fecha.slice(5, 7)} · ` : ''}{c.asunto}</Typography>
              <Button size="small" disabled={lista(datos.oficios).includes(c.codigo)} onClick={() => setDatos({ ...datos, oficios: [...lista(datos.oficios), c.codigo] })}>
                {lista(datos.oficios).includes(c.codigo) ? 'Añadido' : 'Añadir'}
              </Button>
            </Box>
          ))}
        </Box>
      )}
      <Bloque>
        <Titulo nivel="sub" accion={<Button size="small" startIcon={<AutoFixHighOutlinedIcon />} onClick={armarDias} disabled={!datos.inicio || !datos.fin}>Armar desde el periodo</Button>}>
          Días del recorrido
        </Titulo>
        <Typography variant="caption" color="text.secondary">Siguen al periodo. El ámbito va en el antetítulo de la crónica.</Typography>
        <Box sx={{ display: 'grid', gap: 1, mt: 1 }}>
          {dias.map((d, i) => (
            <Box key={d.fecha + i} sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '150px 110px 1fr' }, gap: 1, alignItems: 'center' }}>
              <TextField size="small" type="date" value={d.fecha} InputLabelProps={{ shrink: true }}
                onChange={(e) => setDias(dias.map((x, j) => (j === i ? { ...x, fecha: e.target.value, nombre: nombreDia(e.target.value) } : x)))} />
              <Typography variant="body2">{conMayuscula(d.nombre || nombreDia(d.fecha))}</Typography>
              <TextField size="small" placeholder="Ámbito del día: distrito o ciudad (provincia)" value={d.ambito}
                onChange={(e) => setDias(dias.map((x, j) => (j === i ? { ...x, ambito: e.target.value } : x)))} />
            </Box>
          ))}
          {dias.length === 0 && <Typography variant="body2" color="text.secondary">Aún no hay días: use «Armar desde el periodo».</Typography>}
        </Box>
      </Bloque>
      <Box sx={{ position: 'sticky', bottom: { xs: 'calc(58px + env(safe-area-inset-bottom))', sm: 0 }, zIndex: 2, display: 'flex', alignItems: 'center', gap: 1, mt: 3, py: 1, bgcolor: PALETA.fondo, borderTop: '1px solid', borderColor: 'divider' }}>
        <Typography variant="caption" color={sucio ? 'warning.dark' : 'text.secondary'} sx={{ mr: 'auto' }}>
          {sucio ? 'Cambios sin guardar' : 'Todo guardado'}
        </Typography>
        <Button variant="contained" onClick={guardar} disabled={guardando || !sucio}>{guardando ? 'Guardando…' : 'Guardar datos'}</Button>
      </Box>
    </Box>
  )
}
