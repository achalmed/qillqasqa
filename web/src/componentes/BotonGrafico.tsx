// BotonGrafico — «Gráfico» en la barra de una parte del proyecto (2026-11-18, Edison: que el módulo de Proyectos de ley
// genere los gráficos que el asesor hacía en otros programas).
//
// Abre un diálogo con el tipo (barras, columnas, líneas, cronología), el título, el eje, la unidad, el orden, la fuente
// (CampoFuente de Tiqsi: APA 7) y la nota, y una tabla de datos que se escribe o se PEGA desde Excel; la vista previa se
// rehace al escribir. Inserta el nodo `grafico` donde está el cursor; con un gráfico seleccionado, lo edita.
//
// Desde el 2026-12-07 (Hojas, el lugar de las tablas y figuras de Consolidados y del Observatorio): columnas apiladas,
// áreas, columnas y líneas con eje derecho, dispersión con su recta de tendencia, pendiente y mapa de calor, y líneas de
// referencia (una meta, el promedio). Todo va en `datos`: el nodo no cambia de forma (la edición simultánea no se toca).
import { useMemo, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import BarChartIcon from '@mui/icons-material/BarChart'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import AddIcon from '@mui/icons-material/Add'
import { NodeSelection } from '@tiptap/pm/state'
import type { Editor } from '@tiptap/react'
import { CampoFuente } from '@qillqa/tiqsi/editor/CampoFuente.tsx'
import {
  MAX_SERIES, TIPOS_GRAFICO, avisosGrafico, conReferencias, desdeTexto, escribirDatos, leerDatos, numero, seriesFijas, svgGrafico, tipoGrafico,
  type AtributosGrafico, type DatosGrafico, type TipoGrafico,
} from '../grafico'

interface Props {
  editor: Editor
  alAvisar: (tipo: 'success' | 'error' | 'info', t: string) => void
  /** Solo el icono (la píldora del Formato Word). */
  soloIcono?: boolean
}

/** Una fila mientras se escribe: las cifras como texto (se convierten al guardar). */
interface FilaEdicion { etiqueta: string; valores: string[]; hasta: string; rotulo: string; texto: string; destacado: boolean; estimado: boolean }
/** Lo que el gráfico lleva además de sus filas (va en `datos`). */
interface Extras { referencias: { valor: string; etiqueta: string }[]; eje2: string; tendencia: boolean }
const SIN_EXTRAS: Extras = { referencias: [], eje2: '', tendencia: false }

/** Cómo se llaman las series en cada tipo (el campo y su ayuda). */
function campoSeries(tipo: TipoGrafico): { etiqueta: string; ayuda: string } | null {
  switch (tipo) {
    case 'barras': case 'cronologia': return null
    case 'dispersion': return { etiqueta: 'Las dos variables', ayuda: 'X y Y, separadas por coma: Pobreza monetaria (%), Anemia infantil (%).' }
    case 'pendiente': return { etiqueta: 'Los dos momentos', ayuda: 'Separados por coma: 2015, 2024.' }
    case 'calor': return { etiqueta: 'Columnas', ayuda: `Las columnas de la matriz, separadas por coma (T1, T2, T3, T4); hasta ${MAX_SERIES}.` }
    case 'combinado': return { etiqueta: 'Series', ayuda: 'La primera va en columnas; las demás, en líneas (PIM, Avance %).' }
    case 'columnas_apiladas': return { etiqueta: 'Partes', ayuda: 'Las partes del total, separadas por coma (Recursos ordinarios, Canon).' }
    default: return { etiqueta: 'Series', ayuda: 'Varias series, separadas por coma (PIM, Devengado). Vacío: una sola.' }
  }
}
const POR_OMISION: Partial<Record<TipoGrafico, string[]>> = { dispersion: ['X', 'Y'], pendiente: ['Antes', 'Después'] }

const VACIO: AtributosGrafico = { tipo: 'barras', titulo: '', fuente: '', nota: '', eje: '', unidad: '', ordenar: '', datos: '' }
const enTexto = (v: number | null | undefined) => (v === null || v === undefined ? '' : String(v).replace('.', ','))

function aEdicion(d: DatosGrafico): FilaEdicion[] {
  const filas = d.filas.map((f) => ({ etiqueta: f.etiqueta, valores: f.valores.map(enTexto), hasta: enTexto(f.hasta), rotulo: f.rotulo ?? '', texto: f.texto ?? '', destacado: Boolean(f.destacado), estimado: Boolean(f.estimado) }))
  return filas.length ? filas : [{ etiqueta: '', valores: [''], hasta: '', rotulo: '', texto: '', destacado: false, estimado: false }]
}

function aDatos(series: string[], filas: FilaEdicion[], tipo: TipoGrafico, extras: Extras = SIN_EXTRAS): DatosGrafico {
  const k = seriesFijas(tipo) ?? Math.max(1, Math.min(MAX_SERIES, series.length))
  const referencias = conReferencias(tipo) ? extras.referencias.map((r) => ({ valor: numero(r.valor), etiqueta: r.etiqueta.trim() })).filter((r): r is { valor: number; etiqueta: string } => r.valor !== null) : []
  return {
    ...(referencias.length ? { referencias } : {}),
    ...(tipo === 'combinado' && extras.eje2.trim() ? { eje2: extras.eje2.trim() } : {}),
    ...(tipo === 'dispersion' && extras.tendencia ? { tendencia: true } : {}),
    series: k > 1 ? series.slice(0, k) : [],
    filas: filas.filter((f) => f.etiqueta.trim() || f.texto.trim() || f.valores.some((v) => v.trim())).map((f) => ({
      etiqueta: f.etiqueta.trim(),
      valores: Array.from({ length: k }, (_, i) => numero(f.valores[i] ?? '')),
      ...(tipo === 'barras' && numero(f.hasta) !== null ? { hasta: numero(f.hasta) } : {}),
      ...(f.rotulo.trim() ? { rotulo: f.rotulo.trim() } : {}),
      ...(tipo === 'cronologia' ? { texto: f.texto.trim() } : {}),
      ...(f.destacado ? { destacado: true } : {}),
      ...(f.estimado ? { estimado: true } : {}),
    })),
  }
}

export default function BotonGrafico({ editor, alAvisar, soloIcono = false }: Props) {
  const celular = useMediaQuery('(max-width:900px)')
  const [abierto, setAbierto] = useState(false)
  const [pos, setPos] = useState<number | null>(null)
  const [a, setA] = useState<AtributosGrafico>(VACIO)
  const [series, setSeries] = useState('')
  const [filas, setFilas] = useState<FilaEdicion[]>(aEdicion({ series: [], filas: [] }))
  const [pegado, setPegado] = useState('')
  const [extras, setExtras] = useState<Extras>(SIN_EXTRAS)

  const escritas = series.split(',').map((s) => s.trim()).filter(Boolean)
  const fijas = seriesFijas(a.tipo)
  const k = fijas ?? Math.max(1, Math.min(MAX_SERIES, escritas.length))
  // En dispersión y pendiente, las dos series siempre tienen nombre (X e Y; Antes y Después si no se escribe otro).
  const listaSeries = fijas === 2 ? [0, 1].map((i) => escritas[i] || POR_OMISION[a.tipo]![i]) : escritas
  const actual: AtributosGrafico = useMemo(() => ({ ...a, datos: escribirDatos(aDatos(listaSeries, filas, a.tipo, extras)) }), [a, filas, series, extras]) // eslint-disable-line react-hooks/exhaustive-deps
  const vista = useMemo(() => svgGrafico(actual), [actual])
  const faltan = avisosGrafico(actual)

  function abrir() {
    const { selection } = editor.state
    const nodo = selection instanceof NodeSelection ? selection.node : null
    if (nodo?.type.name === 'grafico') {
      const attrs = nodo.attrs as AtributosGrafico
      const d = leerDatos(attrs.datos)
      setPos(selection.from)
      setA({ ...VACIO, ...attrs, tipo: tipoGrafico(attrs.tipo) })
      setSeries(d.series.join(', '))
      setFilas(aEdicion(d))
      setExtras({ referencias: (d.referencias ?? []).map((r) => ({ valor: String(r.valor).replace('.', ','), etiqueta: r.etiqueta })), eje2: d.eje2 ?? '', tendencia: Boolean(d.tendencia) })
    } else {
      setPos(null)
      setA(VACIO)
      setSeries('')
      setFilas(aEdicion({ series: [], filas: [] }))
      setExtras(SIN_EXTRAS)
    }
    setPegado('')
    setAbierto(true)
  }

  function guardar() {
    if (pos !== null) editor.chain().focus().setNodeSelection(pos).updateAttributes('grafico', actual).run()
    else editor.chain().focus().insertarGrafico(actual).run()
    setAbierto(false)
    alAvisar('success', pos !== null ? 'Gráfico actualizado.' : 'Gráfico insertado.')
  }

  function usarPegado() {
    const d = desdeTexto(pegado, a.tipo)
    if (!d.filas.length) return alAvisar('info', 'No se reconocieron filas: una por renglón, con la etiqueta y la cifra separadas por tabulador o punto y coma.')
    if (d.series.length) setSeries(d.series.join(', '))
    setFilas(aEdicion(d))
    setPegado('')
  }

  const cambiarFila = (i: number, cambio: Partial<FilaEdicion>) => setFilas((fs) => fs.map((f, j) => (j === i ? { ...f, ...cambio } : f)))
  const campo = (nombre: keyof AtributosGrafico) => ({ value: a[nombre], onChange: (e: React.ChangeEvent<HTMLInputElement>) => setA({ ...a, [nombre]: e.target.value }) })

  return (
    <>
      <Tooltip title="Insertar un gráfico (barras, columnas, líneas, áreas, dispersión, pendiente, mapa de calor o cronología) con sus datos, título y fuente." disableInteractive>
        {soloIcono ? (
          <IconButton size="small" aria-label="Insertar gráfico" onClick={abrir} sx={{ p: 0.5 }}><BarChartIcon fontSize="small" /></IconButton>
        ) : (
          <Button size="small" startIcon={<BarChartIcon />} onClick={abrir}>Gráfico</Button>
        )}
      </Tooltip>
      <Dialog open={abierto} onClose={() => setAbierto(false)} fullWidth maxWidth="md" fullScreen={celular}>
        <DialogTitle>{pos !== null ? 'Editar gráfico' : 'Nuevo gráfico'}</DialogTitle>
        <DialogContent>
          <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 1.5, mt: 1 }}>
            <TextField select label="Tipo" value={a.tipo} onChange={(e) => setA({ ...a, tipo: e.target.value as TipoGrafico })}
              helperText={TIPOS_GRAFICO.find((t) => t.valor === a.tipo)?.ayuda}>
              {TIPOS_GRAFICO.map((t) => <MenuItem key={t.valor} value={t.valor}>{t.texto}</MenuItem>)}
            </TextField>
            <TextField label="Título" {...campo('titulo')} helperText="Va encima, bajo «FIGURA — N° …»: qué, dónde y cuándo." />
            {a.tipo !== 'cronologia' && <>
              <TextField label="Título del eje" {...campo('eje')} helperText="Qué se mide y en qué unidad (y el total: n = 49)." />
              <TextField label="Unidad de las cifras" {...campo('unidad')} helperText="%, días, S/, personas… (opcional)." />
            </>}
            {a.tipo === 'barras' && (
              <TextField select label="Orden" value={a.ordenar || 'desc'} onChange={(e) => setA({ ...a, ordenar: e.target.value as AtributosGrafico['ordenar'] })}>
                <MenuItem value="desc">De mayor a menor</MenuItem>
                <MenuItem value="asc">De menor a mayor</MenuItem>
                <MenuItem value="no">Como están escritas</MenuItem>
              </TextField>
            )}
            {campoSeries(a.tipo) && (
              <TextField label={campoSeries(a.tipo)!.etiqueta} value={series} onChange={(e) => setSeries(e.target.value)} helperText={campoSeries(a.tipo)!.ayuda} />
            )}
            {a.tipo === 'combinado' && (
              <TextField label="Eje derecho (opcional)" value={extras.eje2} onChange={(e) => setExtras({ ...extras, eje2: e.target.value })}
                helperText="Si las líneas miden otra cosa (%, tasa): su título. Vacío: un solo eje." />
            )}
            {a.tipo === 'dispersion' && (
              <FormControlLabel control={<Checkbox checked={extras.tendencia} onChange={(e) => setExtras({ ...extras, tendencia: e.target.checked })} />}
                label="Recta de tendencia, con su r" />
            )}
          </Box>
          <Typography variant="subtitle2" sx={{ mt: 2, mb: 0.5 }}>Datos</Typography>
          {filas.map((f, i) => (
            <Box key={i} sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, alignItems: 'center', mb: 1, pb: 1, borderBottom: '1px solid', borderColor: 'divider' }}>
              <TextField size="small" label={a.tipo === 'cronologia' ? 'Fecha' : 'Categoría'} value={f.etiqueta} onChange={(e) => cambiarFila(i, { etiqueta: e.target.value })} sx={{ flex: '2 1 180px' }} />
              {a.tipo === 'cronologia' ? (
                <TextField size="small" label="Hecho" value={f.texto} onChange={(e) => cambiarFila(i, { texto: e.target.value })} multiline sx={{ flex: '4 1 260px' }} />
              ) : Array.from({ length: k }, (_, s) => (
                <TextField key={s} size="small" label={k > 1 ? listaSeries[s] || `Serie ${s + 1}` : a.tipo === 'barras' ? 'Valor (desde)' : 'Valor'} value={f.valores[s] ?? ''}
                  onChange={(e) => cambiarFila(i, { valores: Array.from({ length: k }, (_, j) => (j === s ? e.target.value : f.valores[j] ?? '')) })} sx={{ flex: '1 1 90px' }} inputProps={{ inputMode: 'decimal' }} />
              ))}
              {a.tipo === 'barras' && <TextField size="small" label="Hasta (rango)" value={f.hasta} onChange={(e) => cambiarFila(i, { hasta: e.target.value })} sx={{ flex: '1 1 90px' }} inputProps={{ inputMode: 'decimal' }} />}
              {(a.tipo === 'barras' || a.tipo === 'columnas' || a.tipo === 'columnas_apiladas') && (k === 1 || a.tipo === 'columnas_apiladas') && <TextField size="small" label={a.tipo === 'columnas_apiladas' ? 'Rótulo del total (opcional)' : 'Rótulo (opcional)'} value={f.rotulo} onChange={(e) => cambiarFila(i, { rotulo: e.target.value })} sx={{ flex: '1 1 130px' }} placeholder="más de 100" />}
              {!['area', 'combinado', 'columnas_apiladas'].includes(a.tipo) && <FormControlLabel control={<Checkbox size="small" checked={f.destacado} onChange={(e) => cambiarFila(i, { destacado: e.target.checked })} />} label="Destacar" />}
              {(a.tipo === 'barras' || (a.tipo === 'columnas' && k === 1)) && <FormControlLabel control={<Checkbox size="small" checked={f.estimado} onChange={(e) => cambiarFila(i, { estimado: e.target.checked })} />} label="Estimación" />}
              <IconButton size="small" aria-label="Quitar fila" onClick={() => setFilas((fs) => (fs.length > 1 ? fs.filter((_, j) => j !== i) : fs))}><DeleteOutlineIcon fontSize="small" /></IconButton>
            </Box>
          ))}
          <Button size="small" startIcon={<AddIcon />} onClick={() => setFilas((fs) => [...fs, { etiqueta: '', valores: Array(k).fill(''), hasta: '', rotulo: '', texto: '', destacado: false, estimado: false }])}>Fila</Button>
          {conReferencias(a.tipo) && (
            <Box sx={{ mt: 1.5 }}>
              <Typography variant="subtitle2" sx={{ mb: 0.5 }}>Líneas de referencia</Typography>
              {extras.referencias.map((r, i) => (
                <Box key={i} sx={{ display: 'flex', gap: 1, alignItems: 'center', mb: 1 }}>
                  <TextField size="small" label="Qué marca" placeholder="Meta, Promedio nacional" value={r.etiqueta} sx={{ flex: '2 1 180px' }}
                    onChange={(e) => setExtras({ ...extras, referencias: extras.referencias.map((x, j) => (j === i ? { ...x, etiqueta: e.target.value } : x)) })} />
                  <TextField size="small" label="Valor" value={r.valor} sx={{ flex: '1 1 90px' }} inputProps={{ inputMode: 'decimal' }}
                    onChange={(e) => setExtras({ ...extras, referencias: extras.referencias.map((x, j) => (j === i ? { ...x, valor: e.target.value } : x)) })} />
                  <IconButton size="small" aria-label="Quitar la línea de referencia" onClick={() => setExtras({ ...extras, referencias: extras.referencias.filter((_, j) => j !== i) })}><DeleteOutlineIcon fontSize="small" /></IconButton>
                </Box>
              ))}
              {extras.referencias.length < 3 && (
                <Button size="small" startIcon={<AddIcon />} onClick={() => setExtras({ ...extras, referencias: [...extras.referencias, { valor: '', etiqueta: '' }] })}>Línea de referencia</Button>
              )}
            </Box>
          )}
          <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', mt: 1.5 }}>
            <TextField size="small" fullWidth multiline minRows={2} label="Pegar desde Excel" value={pegado} onChange={(e) => setPegado(e.target.value)}
              helperText={a.tipo === 'cronologia' ? 'Una fila por hito: fecha y hecho.' : 'Una fila por categoría: nombre y cifra (con encabezado, varias series).'} />
            <Button size="small" variant="outlined" disabled={!pegado.trim()} onClick={usarPegado} sx={{ mt: 0.5, flexShrink: 0 }}>Usar</Button>
          </Box>
          <Box sx={{ mt: 2 }}>
            <CampoFuente clase="cuadro" valor={a.fuente} alCambiar={(fuente) => setA({ ...a, fuente })} />
            <TextField fullWidth size="small" label="Nota (opcional)" {...campo('nota')} helperText="Lo que el lector debe saber para leer bien las cifras." sx={{ mt: 1.5 }} />
          </Box>
          <Typography variant="subtitle2" sx={{ mt: 2 }}>Vista previa</Typography>
          <Typography variant="caption" color="text.secondary" component="div" sx={{ mb: 0.5 }}>
            El PDF lo dibuja en vectores con la letra del documento; aquí, un esbozo.
          </Typography>
          {/* El SVG lo arma grafico.ts escapando todo texto. */}
          <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1, p: 1 }} dangerouslySetInnerHTML={{ __html: vista || '<p>Escriba los datos.</p>' }} />
          {faltan.length > 0 && <Typography variant="caption" sx={{ color: 'warning.dark', display: 'block', mt: 0.5 }}>{faltan.join(' ')}</Typography>}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setAbierto(false)}>Cancelar</Button>
          <Button variant="contained" onClick={guardar}>{pos !== null ? 'Guardar' : 'Insertar'}</Button>
        </DialogActions>
      </Dialog>
    </>
  )
}
