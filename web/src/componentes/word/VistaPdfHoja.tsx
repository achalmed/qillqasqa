/**
 * La VISTA PDF de una hoja, a la derecha del papel (2026-12-11, Edison: «falta el visor de PDF a la derecha»). Como en
 * la ficha de un documento: se escribe a la izquierda y al lado se ve cómo sale, con el papel elegido. El PDF se arma
 * solo cada vez que la hoja se guarda (cambia su versión, su papel o si imprime el título), con una pausa para no
 * compilar a cada tecla; mientras se arma uno, lo que llegue espera y se arma una sola vez al terminar.
 *
 * Al ENTRAR no se arma si el que hay ya está al día (Edison, el mismo día: «compila cada vez que entro; debería
 * compilar solo cuando hay cambio»): lo dice el servidor (`pdf_al_dia`) y, si no lo dice, este equipo recuerda con qué
 * versión, papel y título armó el último. Entonces solo se trae el PDF guardado. Con el visor completo y la descarga.
 *
 * El PDF es el mismo de «Ver o imprimir el PDF» (`POST` y `GET /api/hojas/{id}/pdf`): aquí no hay otro motor.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import Box from '@mui/material/Box'
import CircularProgress from '@mui/material/CircularProgress'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import DownloadIcon from '@mui/icons-material/Download'
import OpenInFullIcon from '@mui/icons-material/OpenInFull'
import RefreshIcon from '@mui/icons-material/Refresh'
import { PALETA, api } from '@qillqa/tiqsi'
import { apiPdf, descargarPdf } from '../qillqasqa/apoyo'
import { pdfEnLinea } from '@qillqa/tiqsi/estilo'
import { VisorAvanzado, VisorIncrustado, hayVisorIncrustado } from '../qillqasqa/piezas'

const PAUSA_MS = 1500

/** Con qué huella armó este equipo el último PDF de cada hoja. */
const clave = (id: number) => `qillqa_hoja_pdf_${id}`
const recordada = (id: number): string => { try { return localStorage.getItem(clave(id)) ?? '' } catch { return '' } }
const recordar = (id: number, huella: string) => { try { localStorage.setItem(clave(id), huella) } catch { /* sin almacenamiento */ } }

export default function VistaPdfHoja({ hojaId, nombre: nombreHoja, huella, alDia, sucio }: {
  hojaId: number
  nombre?: string
  /** Lo que dice el servidor al abrir la hoja: su PDF es posterior al último guardado. Sin el dato, la memoria del equipo. */
  alDia?: boolean
  /** Lo que, al cambiar, pide armar de nuevo: versión, papel y si imprime el título. */
  huella: string
  /** Hay algo escrito sin guardar: el PDF de al lado aún no lo tiene. */
  sucio: boolean
}) {
  const nombre = (nombreHoja || 'Hoja').trim() || 'Hoja'
  const [url, setUrl] = useState('')
  const [armando, setArmando] = useState(false)
  const [error, setError] = useState('')
  const enCurso = useRef(false)
  const pendiente = useRef(false)
  const vivo = useRef(true)
  const urlActual = useRef('')
  useEffect(() => {
    vivo.current = true
    return () => { vivo.current = false; if (urlActual.current.startsWith('blob:')) URL.revokeObjectURL(urlActual.current) }
  }, [])

  const huellaViva = useRef(huella)
  huellaViva.current = huella
  const [completo, setCompleto] = useState(false)

  /** `soloTraer`: el PDF guardado ya está al día; si no estuviera (se borró), se arma. */
  const armar = useCallback(async (soloTraer = false) => {
    if (enCurso.current) { pendiente.current = true; return }
    enCurso.current = true
    setArmando(true)
    try {
      const de = huellaViva.current
      let nueva = ''
      if (soloTraer) nueva = await apiPdf(`/api/hojas/${hojaId}/pdf?v=${encodeURIComponent(de)}`).catch(() => '')
      if (!nueva) {
        const r = await api<{ marca?: number }>(`/api/hojas/${hojaId}/pdf`, { method: 'POST' })
        nueva = await apiPdf(`/api/hojas/${hojaId}/pdf?v=${r.marca ?? Date.now()}`)
      }
      recordar(hojaId, de)
      if (!vivo.current) { if (nueva.startsWith('blob:')) URL.revokeObjectURL(nueva); return }
      const vieja = urlActual.current
      urlActual.current = nueva
      setUrl(nueva)
      setError('')
      if (vieja.startsWith('blob:') && vieja !== nueva) window.setTimeout(() => URL.revokeObjectURL(vieja), 4000)
    } catch (e) {
      if (vivo.current) setError(e instanceof Error ? e.message : 'No se pudo armar el PDF.')
    } finally {
      enCurso.current = false
      if (vivo.current) {
        setArmando(false)
        if (pendiente.current) { pendiente.current = false; void armar(false) }
      }
    }
  }, [hojaId])

  // Al entrar, enseguida, y solo se arma si el PDF guardado no está al día; después, tras una pausa desde cada guardado.
  const hecha = useRef<string | null>(null)
  const alDiaAlEntrar = useRef(alDia ?? recordada(hojaId) === huella)
  useEffect(() => {
    if (hecha.current === huella) return
    const entrando = hecha.current === null
    const t = window.setTimeout(() => { hecha.current = huella; void armar(entrando && alDiaAlEntrar.current) }, entrando ? 0 : PAUSA_MS)
    return () => window.clearTimeout(t)
  }, [huella, armar])

  const descargar = () => { void descargarPdf(`/api/hojas/${hojaId}/pdf`, nombre).catch((e) => setError(e instanceof Error ? e.message : 'No se pudo descargar.')) }
  const estado = armando ? 'Armando…' : error ? 'No se pudo armar' : sucio ? 'Con cambios sin guardar' : url ? 'Al día' : ''
  // Una sola barra (2026-12-11, Edison: «fusionemos en una sola barra todas las funcionalidades de PDF»): con el visor del
  // anfitrión, el estado, «Armar de nuevo» y «Ocultar» van en la barra del PDF, con buscar, hoja, zoom, descargar y
  // ampliar. Sin PDF todavía, sin anfitrión o en el celular, la fila de siempre.
  const unaBarra = !!url && hayVisorIncrustado() && pdfEnLinea()
  const rotuloEstado = (
    <Typography variant="caption" title={error || estado} noWrap sx={{ color: error ? 'error.main' : sucio && !armando ? 'warning.main' : 'text.secondary', mx: 0.5, minWidth: 0, flexShrink: 1, display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
      {armando && <CircularProgress size={10} thickness={6} color="inherit" />}{estado}
    </Typography>
  )
  const botonArmar = <Tooltip title="Armar de nuevo"><span><IconButton size="small" onClick={() => void armar(false)} disabled={armando} aria-label="Armar de nuevo el PDF"><RefreshIcon fontSize="small" /></IconButton></span></Tooltip>
  // Ocultar la hoja o este PDF: las flechas del borde entre los dos (Hojas.tsx), no esta barra, que en un panel angosto las recogía.
  if (unaBarra) {
    return (
      <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
        <VisorIncrustado url={url} nombre={nombre.endsWith('.pdf') ? nombre : `${nombre}.pdf`} clave={`hoja:${hojaId}`}
          acciones={<>{rotuloEstado}{botonArmar}</>}
          alDescargar={descargar} alAmpliar={() => setCompleto(true)} />
        <VisorAvanzado url={url} nombre={nombre.endsWith('.pdf') ? nombre : `${nombre}.pdf`} abierto={completo} alCerrar={() => setCompleto(false)} alDescargar={descargar} />
      </Box>
    )
  }
  return (
    <Box sx={{ height: '100%', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, minHeight: 36, pb: 0.5 }}>
        <Typography sx={{ fontSize: 13, fontWeight: 600 }}>Vista PDF</Typography>
        <Typography variant="caption" sx={{ color: error ? 'error.main' : sucio && !armando ? 'warning.main' : 'text.secondary', ml: 0.5, display: 'inline-flex', alignItems: 'center', gap: 0.5 }}>
          {armando && <CircularProgress size={10} thickness={6} color="inherit" />}{estado}
        </Typography>
        <Box sx={{ flex: 1 }} />
        {botonArmar}
        <Tooltip title="Abrir en el visor completo"><span><IconButton size="small" disabled={!url} onClick={() => setCompleto(true)} aria-label="Abrir el PDF en el visor completo"><OpenInFullIcon fontSize="small" /></IconButton></span></Tooltip>
        <Tooltip title="Descargar el PDF"><span><IconButton size="small" disabled={!url} onClick={descargar} aria-label="Descargar el PDF"><DownloadIcon fontSize="small" /></IconButton></span></Tooltip>
      </Box>
      {url ? (
        <Box component="object" key={url} data={`${url}#toolbar=0&navpanes=0&pagemode=none&view=FitH`} type="application/pdf" aria-label="Vista PDF de la hoja"
          sx={{ flex: 1, minHeight: 0, width: '100%', border: 'none', borderRadius: 1, bgcolor: PALETA.superficieMedia }} />
      ) : (
        <Box sx={{ flex: 1, minHeight: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', borderRadius: 1, bgcolor: PALETA.superficieMedia, color: 'text.secondary', fontSize: 14, p: 3, textAlign: 'center' }}>
          {error || (armando ? 'Armando el PDF con el papel de la entidad…' : '')}
        </Box>
      )}
      {url && <VisorAvanzado url={url} nombre={nombre.endsWith('.pdf') ? nombre : `${nombre}.pdf`} abierto={completo} alCerrar={() => setCompleto(false)} alDescargar={descargar} />}
    </Box>
  )
}
