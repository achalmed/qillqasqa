// BotonGrafico — «Gráfico» en la barra de una parte del proyecto (2026-11-18, Edison: que el módulo de Proyectos de ley
// genere los gráficos que el asesor hacía en otros programas).
//
// Abre un diálogo con el tipo (barras, columnas, líneas, cronología), el título, el eje, la unidad, el orden, la fuente
// (CampoFuente de Tiqsi: APA 7) y la nota, y una tabla de datos que se escribe o se PEGA desde Excel; la vista previa se
// rehace al escribir. Inserta el nodo `grafico` donde está el cursor; con un gráfico seleccionado, lo edita.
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
  TIPOS_GRAFICO, avisosGrafico, desdeTexto, escribirDatos, leerDatos, numero, svgGrafico,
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

const VACIO: AtributosGrafico = { tipo: 'barras', titulo: '', fuente: '', nota: '', eje: '', unidad: '', ordenar: '', datos: '' }
const enTexto = (v: number | null | undefined) => (v === null || v === undefined ? '' : String(v).replace('.', ','))

function aEdicion(d: DatosGrafico): FilaEdicion[] {
  const filas = d.filas.map((f) => ({ etiqueta: f.etiqueta, valores: f.valores.map(enTexto), hasta: enTexto(f.hasta), rotulo: f.rotulo ?? '', texto: f.texto ?? '', destacado: Boolean(f.destacado), estimado: Boolean(f.estimado) }))
  return filas.length ? filas : [{ etiqueta: '', valores: [''], hasta: '', rotulo: '', texto: '', destacado: false, estimado: false }]
}

function aDatos(series: string[], filas: FilaEdicion[], tipo: TipoGrafico): DatosGrafico {
  const k = tipo === 'barras' || tipo === 'cronologia' ? 1 : Math.max(1, series.length)
  return {
    series: k > 1 ? series : [],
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

  const listaSeries = series.split(',').map((s) => s.trim()).filter(Boolean)
  const k = a.tipo === 'barras' || a.tipo === 'cronologia' ? 1 : Math.max(1, listaSeries.length)
  const actual: AtributosGrafico = useMemo(() => ({ ...a, datos: escribirDatos(aDatos(listaSeries, filas, a.tipo)) }), [a, filas, series]) // eslint-disable-line react-hooks/exhaustive-deps
  const vista = useMemo(() => svgGrafico(actual), [actual])
  const faltan = avisosGrafico(actual)

  function abrir() {
    const { selection } = editor.state
    const nodo = selection instanceof NodeSelection ? selection.node : null
    if (nodo?.type.name === 'grafico') {
      const attrs = nodo.attrs as AtributosGrafico
      const d = leerDatos(attrs.datos)
      setPos(selection.from)
      setA({ ...VACIO, ...attrs })
      setSeries(d.series.join(', '))
      setFilas(aEdicion(d))
    } else {
      setPos(null)
      setA(VACIO)
      setSeries('')
      setFilas(aEdicion({ series: [], filas: [] }))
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
      <Tooltip title="Insertar un gráfico (barras, columnas, líneas o cronología) con sus datos, título y fuente." disableInteractive>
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
            {(a.tipo === 'columnas' || a.tipo === 'lineas') && (
              <TextField label="Series" value={series} onChange={(e) => setSeries(e.target.value)} helperText="Varias series, separadas por coma (PIM, Devengado). Vacío: una sola." />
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
              {a.tipo !== 'cronologia' && k === 1 && <TextField size="small" label="Rótulo (opcional)" value={f.rotulo} onChange={(e) => cambiarFila(i, { rotulo: e.target.value })} sx={{ flex: '1 1 130px' }} placeholder="más de 100" />}
              <FormControlLabel control={<Checkbox size="small" checked={f.destacado} onChange={(e) => cambiarFila(i, { destacado: e.target.checked })} />} label="Destacar" />
              {a.tipo !== 'cronologia' && a.tipo !== 'lineas' && <FormControlLabel control={<Checkbox size="small" checked={f.estimado} onChange={(e) => cambiarFila(i, { estimado: e.target.checked })} />} label="Estimación" />}
              <IconButton size="small" aria-label="Quitar fila" onClick={() => setFilas((fs) => (fs.length > 1 ? fs.filter((_, j) => j !== i) : fs))}><DeleteOutlineIcon fontSize="small" /></IconButton>
            </Box>
          ))}
          <Button size="small" startIcon={<AddIcon />} onClick={() => setFilas((fs) => [...fs, { etiqueta: '', valores: Array(k).fill(''), hasta: '', rotulo: '', texto: '', destacado: false, estimado: false }])}>Fila</Button>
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
