/**
 * GENERAR el informe de la Semana: la acción principal, las de «⋮» y el seguimiento de la generación.
 *
 * 2026-11-09 (Edison: «Textos del informe y Generar informe son complementarios: en una sola pestaña»): lo que era la
 * sección «Generar informe» pasó a una línea sobre los textos. 2026-11-11 (Edison: «el editor del informe debe llegar
 * al nivel del editor de gestión documental»): como en Documentos, la acción principal va en la barra de arriba, junto a
 * «Guardar», y lo demás en sus «⋮» (edición interna, nueva versión, aprobar, oficio de presentación, registrar sin
 * regenerar). Por eso es un gancho: entrega las piezas y TextosInforme las pone en el Marco.
 *
 * El servidor valida, exporta los YAML y lanza el generador del marco en segundo plano; aquí se sigue el avance y, al
 * terminar, el visor muestra el PDF nuevo.
 */
import { useEffect, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import PlayArrowOutlinedIcon from '@mui/icons-material/PlayArrowOutlined'
import VerifiedOutlinedIcon from '@mui/icons-material/VerifiedOutlined'
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined'
import ForwardToInboxOutlinedIcon from '@mui/icons-material/ForwardToInboxOutlined'
import LibraryAddOutlinedIcon from '@mui/icons-material/LibraryAddOutlined'
import ArticleOutlinedIcon from '@mui/icons-material/ArticleOutlined'
import AppRegistrationOutlinedIcon from '@mui/icons-material/AppRegistrationOutlined'
import PhoneAndroidOutlinedIcon from '@mui/icons-material/PhoneAndroidOutlined'
import { type Generacion, type PropsSeccion, texto } from './modelo'
import { ErrorApi, api, confirmar } from '@qillqa/tiqsi'

export interface OpcionInforme {
  etiqueta: string
  secundario?: string
  icono: ReactNode
  alPulsar: () => void
}

export function useGeneracionInforme({ s, recargar, avisar, puedeAprobar, faltan, alGenerado, antes, angosta, alVersion, alListo, conCelular = false, alCelular }: Omit<PropsSeccion, 'voc'> & {
  puedeAprobar: boolean
  /** Cuántos textos faltan (aprobar solo con todo escrito). */
  faltan: number
  /** El PDF que dejó la generación (para mostrarlo en el visor). */
  alGenerado: (pdf: string) => void
  /** Lo que se hace antes de generar: guardar lo escrito (se genera lo que se ve). false = no seguir. */
  antes: () => Promise<boolean>
  angosta: boolean
  alVersion?: (version: number) => void
  /** Al terminar una generación (lista o con error): la pestaña relee lo automático y lanza la que quedó en espera. */
  alListo?: () => void
  /** La versión para celular (una columna) se genera solo si está activada (2026-11-12, Edison: «debe estar
   *  desactivado de forma predeterminada… y compilar solo cuando lo active manualmente»). */
  conCelular?: boolean
  alCelular?: (activar: boolean) => void
}) {
  // Las variantes de la edición pública que se generan: la de dos columnas y, si está activada, la del celular.
  const columnas = conCelular ? [2, 1] : [2]
  const navegar = useNavigate()
  const [g, setG] = useState<Generacion | null>(s.generacion)
  const [errores, setErrores] = useState<string[]>([])
  const [aprobar, setAprobar] = useState(false)
  const [version, setVersion] = useState('1.0')
  const [segundos, setSegundos] = useState(0)
  const enCurso = g?.estado === 'en_curso'

  useEffect(() => {
    if (!enCurso) return
    const desde = g?.inicio ? new Date(g.inicio).getTime() : Date.now()
    const t = setInterval(() => setSegundos(Math.max(0, Math.round((Date.now() - desde) / 1000))), 1000)
    return () => clearInterval(t)
  }, [enCurso, g?.inicio])
  // Mientras genera, se pregunta cada 2 s; el borrador de dos columnas llega primero (el visor lo muestra) y el del
  // celular sigue (`celular`): se pregunta hasta que termine también.
  const celularEnCurso = g?.celular === 'en_curso'
  useEffect(() => {
    if (!enCurso && !celularEnCurso) return
    let avisado = !enCurso
    const t = setInterval(async () => {
      try {
        const r = await api<Generacion>(`/api/semanas/${s.id}/generacion`)
        setG(r)
        if (r.estado !== 'en_curso' && !avisado) {
          avisado = true
          if (r.estado === 'listo') {
            if (r.isr) avisar('success', `Informe aprobado y registrado como ${r.isr.codigo}.`)
            if (r.pdfs?.[0]) alGenerado(r.pdfs[0])
          }
          await recargar()
          alListo?.()
        }
        if (r.estado !== 'en_curso' && r.celular !== 'en_curso') {
          clearInterval(t)
          if (r.celular) await recargar()
        }
      } catch {
        /* se reintenta en el siguiente ciclo */
      }
    }, 2000)
    return () => clearInterval(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enCurso, celularEnCurso, s.id])

  const lanzar = async (cuerpo: object): Promise<boolean> => {
    setErrores([])
    setAprobar(false)
    if (!(await antes())) return false
    try {
      const r = await api<{ version?: number }>(`/api/semanas/${s.id}/generar`, { method: 'POST', body: JSON.stringify(cuerpo) })
      if (typeof r.version === 'number') alVersion?.(r.version)
      setG({ estado: 'en_curso', inicio: new Date().toISOString() })
      return true
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 409) return false
      const det = e instanceof ErrorApi ? (e.detalle as { errores?: string[] } | undefined) : undefined
      setErrores(det?.errores ?? [e instanceof Error ? e.message : 'No se pudo generar.'])
      return false
    }
  }
  const oficioPresentacion = async () => {
    try {
      const r = await api<{ documento_id: number; ya_existia: boolean; sin_pdf?: boolean }>(`/api/referencias/semanas/${s.id}/oficio-presentacion`, { method: 'POST' })
      avisar('success', r.ya_existia ? 'Ya existía; se abre.' : r.sin_pdf ? 'Oficio creado; falta el PDF aprobado para adjuntar.' : 'Oficio creado con el informe adjunto.')
      navegar(`/documentos/${r.documento_id}`)
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo crear el oficio.')
    }
  }
  const registrarExistente = async (pdf: string) => {
    if (!(await confirmar(`Se registrará ${pdf} en la gestión documental como el ISR-${String(s.numero).padStart(2, '0')}, sin regenerarlo. ¿Continuar?`, { aceptar: 'Registrar' }))) return
    try {
      const r = await api<{ id: number; codigo: string }>(`/api/semanas/${s.id}/registrar-isr`, { method: 'POST', body: JSON.stringify({ pdf }) })
      avisar('success', `Registrado como ${r.codigo}.`)
      await recargar()
    } catch (e) {
      avisar('error', e instanceof Error ? e.message : 'No se pudo registrar.')
    }
  }

  const isr = `ISR-${String(s.numero).padStart(2, '0')}`
  const estado = texto(s.informe.estado) || 'borrador'
  const versionActual = texto(s.informe.version) || '0.1'
  const aprobada = ['aprobado', 'hecho', 'publicado'].includes(estado)
  const siguiente = (() => {
    const [a, b] = versionActual.split('.').map(Number)
    return Number.isFinite(a) && Number.isFinite(b) ? `${a}.${b + 1}` : '0.1'
  })()
  // Tras aprobar, el borrador sale con la versión siguiente (el servidor la abre); si no, reemplaza el actual.
  const versionBorrador = aprobada ? siguiente : versionActual
  const aprobadosTodos = s.pdfs.filter((p) => p.estado === 'aprobado')
  const aprobados = aprobadosTodos.some((p) => !p.una_columna) ? aprobadosTodos.filter((p) => !p.una_columna) : aprobadosTodos

  const principal = (
    <Button variant="contained" disabled={enCurso} onClick={() => void lanzar({ edicion: 'publica', columnas, nueva_version: false })}
      startIcon={enCurso ? <CircularProgress size={16} color="inherit" thickness={5} /> : <PlayArrowOutlinedIcon />}
      sx={{ flexShrink: 0, ml: 0.5, whiteSpace: 'nowrap', '&.Mui-disabled': { color: 'text.primary' } }}>
      {enCurso ? `Generando… ${segundos} s` : angosta ? `Generar v${versionBorrador}` : `Generar borrador v${versionBorrador}`}
    </Button>
  )
  const opciones: OpcionInforme[] = [
    { etiqueta: 'Edición interna', secundario: 'Fichas, matriz y anexos de la entidad', icono: <ArticleOutlinedIcon fontSize="small" />, alPulsar: () => void lanzar({ edicion: 'interna', columnas: [2] }) },
    ...(!aprobada ? [{ etiqueta: `Generar como v${siguiente}`, secundario: `Conserva la v${versionActual}`, icono: <LibraryAddOutlinedIcon fontSize="small" />, alPulsar: () => void lanzar({ edicion: 'publica', columnas, nueva_version: true }) }] : []),
    ...(alCelular ? [{ etiqueta: conCelular ? 'Versión para celular: activada' : 'Versión para celular: apagada',
      secundario: conCelular ? 'Se genera con cada Guardar. Pulse para apagarla.' : 'Pulse para activarla: se genera con cada Guardar.',
      icono: <PhoneAndroidOutlinedIcon fontSize="small" />, alPulsar: () => alCelular(!conCelular) }] : []),
    ...(puedeAprobar && faltan === 0 ? [{ etiqueta: 'Aprobar versión…', secundario: `Se registra como ${isr}`, icono: <VerifiedOutlinedIcon fontSize="small" />, alPulsar: () => setAprobar(true) }] : []),
    ...(s.isr || aprobados.length > 0 ? [{ etiqueta: 'Oficio de presentación', icono: <ForwardToInboxOutlinedIcon fontSize="small" />, alPulsar: () => void oficioPresentacion() }] : []),
    ...(s.isr ? [{ etiqueta: `Abrir ${s.isr.codigo} en Documentos`, icono: <DescriptionOutlinedIcon fontSize="small" />, alPulsar: () => navegar(`/documentos/${s.isr!.id}`) }] : []),
    ...(puedeAprobar && !s.isr ? aprobados.map((p) => ({ etiqueta: `Registrar ${p.nombre}`, secundario: 'Sin regenerarlo', icono: <AppRegistrationOutlinedIcon fontSize="small" />, alPulsar: () => void registrarExistente(p.nombre) })) : []),
  ]
  const avisos = (
    <>
      {errores.length > 0 && (
        <Alert severity="warning" sx={{ mb: 1 }} onClose={() => setErrores([])}>
          No se generó: {errores.join(' · ')}
        </Alert>
      )}
      {g?.estado === 'error' && (
        <Alert severity="error" sx={{ mb: 1, '& pre': { whiteSpace: 'pre-wrap', fontSize: 12, m: 0 } }}>
          El generador se detuvo:<pre>{g.error}</pre>
        </Alert>
      )}
      {g?.estado === 'listo' && (g.avisos?.length ?? 0) > 0 && (
        <Alert severity="info" sx={{ mb: 1 }}>
          {g.avisos!.slice(0, 6).join(' · ')}
        </Alert>
      )}
    </>
  )
  const dialogo = (
    <Dialog open={aprobar} onClose={() => setAprobar(false)} maxWidth="xs" fullWidth>
      <DialogTitle>Aprobar el informe</DialogTitle>
      <DialogContent>
        <Typography variant="body2" sx={{ mb: 2 }}>Se generará la versión final y se registrará como {isr}.</Typography>
        <TextField label="Versión" value={version} onChange={(e) => setVersion(e.target.value)} helperText="1.0 la primera aprobada; 1.1, 1.2… las correcciones." fullWidth />
      </DialogContent>
      <DialogActions>
        <Button onClick={() => setAprobar(false)}>Cancelar</Button>
        <Button variant="contained" color="success" onClick={() => void lanzar({ edicion: 'publica', columnas, aprobar: true, version })}>Aprobar y generar</Button>
      </DialogActions>
    </Dialog>
  )
  return {
    enCurso, celular: g?.celular, segundos, principal, opciones, avisos, dialogo, lanzar,
    rotulo: { codigo: s.isr?.codigo || isr, version: versionActual, estado, aprobada },
  }
}

/** El rótulo «ISR-04 · v0.1 · borrador», con el estado en verde si está aprobado. */
export function RotuloInforme({ codigo, version, estado, aprobada }: { codigo: string; version: string; estado: string; aprobada: boolean }) {
  return (
    <Typography component="span" sx={{ fontSize: 14, fontWeight: 600, whiteSpace: 'nowrap' }}>
      {codigo} · v{version} · <Box component="span" sx={{ color: aprobada ? 'success.main' : 'text.secondary', fontWeight: 400 }}>{estado}</Box>
    </Typography>
  )
}
