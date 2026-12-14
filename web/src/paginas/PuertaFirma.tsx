/**
 * LA PUERTA DE FIRMA: página PÚBLICA, sin iniciar sesión (2026-12-11; qillqasqa/api/puerta_firma.py).
 *
 * Para la laptop que firma y en la que no se puede instalar Qillqa ni dejar una sesión abierta. Se entra con el código
 * temporal que alguien del equipo abrió desde «Sincronizar». Muestra solo los documentos de esa puerta: se descarga el
 * PDF vigente, se firma con el firmador de la laptop y se sube el firmado. Al terminar dice qué archivos borrar.
 *
 * No lleva `Marco` (no hay sesión ni menú). El código vive solo en la memoria de esta página: recargar lo pide otra vez.
 * Primero el celular y las pantallas chicas: una columna de 640 px como mucho.
 */
import { useEffect, useRef, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import Alert from '@mui/material/Alert'
import LinearProgress from '@mui/material/LinearProgress'
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline'
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined'
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined'
import { PALETA } from '@qillqa/tiqsi'
import { ErrorPuerta, descargar, entrar, noAbre, subirFirmado, terminar, type Entrada } from '../firma/cliente'
import { avance, codigoCompleto, formatearCodigo, nombreDelFirmado, restanteAhora, tiempoRestante } from '../firma/puerta'

// `bajados`: con qué nombres quedó el PDF en esta laptop (el documento puede cambiar de nombre entre una bajada y otra).
type Fila = Entrada['documentos'][number] & { bajado?: boolean; bajados?: string[]; aviso?: string; grave?: boolean }

const PASOS = ['Descargue el PDF.', 'Fírmelo con el firmador de esta laptop.', 'Suba el firmado (el archivo que termina en [R].pdf).']

function mensaje(e: unknown): string {
  return e instanceof Error ? e.message : 'No se pudo completar.'
}

export default function PuertaFirma() {
  const [codigo, setCodigo] = useState('')
  const [dentro, setDentro] = useState(false)
  const [filas, setFilas] = useState<Fila[]>([])
  const [segundos, setSegundos] = useState(0)
  const [ocupado, setOcupado] = useState<string>('')          // «entrar», «terminar» o «bajar:12», «subir:12»
  const [fallo, setFallo] = useState('')
  // Al cerrar: qué quedó en esta laptop. `null` mientras la puerta siga abierta.
  const [fin, setFin] = useState<{ porque: string; borrar: string[] } | null>(null)
  const marca = useRef({ segundos: 0, entro: 0 })
  const archivo = useRef<HTMLInputElement>(null)
  const paraSubir = useRef<number | null>(null)
  // Lo que el servidor sabía al entrar que ya salió por esta puerta: sobrevive a una recarga de la página.
  const yaBajados = useRef<string[]>([])

  useEffect(() => {
    document.title = 'Puerta de firma'
  }, [])

  // La cuenta regresiva sale de lo que dijo el servidor al entrar, no del reloj de esta laptop.
  useEffect(() => {
    if (!dentro || fin) return
    const t = window.setInterval(() => {
      const quedan = restanteAhora(marca.current.segundos, marca.current.entro, Date.now())
      setSegundos(quedan)
      if (quedan <= 0) cerrarAqui('La puerta se cerró sola al vencer su tiempo.')
    }, 1000)
    return () => window.clearInterval(t)
  }, [dentro, fin])   // eslint-disable-line react-hooks/exhaustive-deps

  const bajados = () => [...new Set([...yaBajados.current, ...filas.flatMap((f) => (f.bajados ?? []).flatMap((n) => [n, nombreDelFirmado(n)]))])]

  function cerrarAqui(porque: string, borrar?: string[]) {
    setFin({ porque, borrar: borrar ?? bajados() })
    setCodigo('')
    setDentro(false)
  }

  // Un 404 a mitad de camino es la puerta que venció o que alguien cerró desde Qillqa.
  function atender(e: unknown, enFila?: number) {
    if (noAbre(e)) return cerrarAqui('La puerta ya está cerrada: venció o la cerraron desde Qillqa.')
    if (enFila != null) marcar(enFila, { aviso: mensaje(e), grave: true })
    else setFallo(mensaje(e))
  }

  const marcar = (id: number, cambio: Partial<Fila>) => setFilas((fs) => fs.map((f) => (f.id === id ? { ...f, ...cambio } : f)))

  async function alEntrar() {
    setFallo('')
    setOcupado('entrar')
    try {
      const r = await entrar(codigo)
      marca.current = { segundos: r.segundos, entro: Date.now() }
      setSegundos(r.segundos)
      setFilas(r.documentos)
      yaBajados.current = r.por_borrar ?? []
      setFin(null)
      setDentro(true)
    } catch (e) {
      setFallo(e instanceof ErrorPuerta ? e.message : mensaje(e))
    } finally {
      setOcupado('')
    }
  }

  async function alBajar(f: Fila) {
    setOcupado(`bajar:${f.id}`)
    marcar(f.id, { aviso: '', grave: false })
    try {
      const nombre = await descargar(codigo, f.id, f.nombre)
      marcar(f.id, { bajado: true, nombre, bajados: [...new Set([...(f.bajados ?? []), nombre])] })
    } catch (e) {
      atender(e, f.id)
    } finally {
      setOcupado('')
    }
  }

  function elegirFirmado(f: Fila) {
    paraSubir.current = f.id
    archivo.current?.click()
  }

  async function alSubir(lista: FileList | null) {
    const id = paraSubir.current
    const elegido = lista?.[0]
    if (archivo.current) archivo.current.value = ''
    if (id == null || !elegido) return
    setOcupado(`subir:${id}`)
    marcar(id, { aviso: '', grave: false })
    try {
      const r = await subirFirmado(codigo, id, elegido)
      if (r.estado === 'incorporado' || r.estado === 'ya_estaba') marcar(id, { firmado: true, aviso: '' })
      // De una versión anterior: lo que toca es bajar el vigente, así que ese vuelve a ser el botón que resalta.
      else marcar(id, { aviso: r.motivos.join(' ') || 'No se aceptó como firmado.', grave: true, ...(r.estado === 'anterior' ? { bajado: false } : {}) })
    } catch (e) {
      atender(e, id)
    } finally {
      setOcupado('')
    }
  }

  async function alTerminar() {
    setOcupado('terminar')
    let borrar: string[] | undefined
    try {
      borrar = await terminar(codigo)
    } catch {
      // Sin conexión o ya cerrada: igual se sale, con lo que esta página sabe que se bajó.
    }
    setOcupado('')
    cerrarAqui('Puerta cerrada.', borrar && borrar.length ? borrar : undefined)
  }

  const todos = filas.length > 0 && filas.every((f) => f.firmado || !f.disponible)

  return (
    <Box sx={{ minHeight: '100dvh', bgcolor: PALETA.fondo, display: 'flex', flexDirection: 'column' }}>
      <Box component="header" sx={{ bgcolor: 'background.paper', borderBottom: '1px solid', borderColor: 'divider', px: 2, py: { xs: 1.5, sm: 2 } }}>
        {/* 608 = los 640 del contenido menos su margen: el título cae sobre el borde de las tarjetas. */}
        <Box sx={{ maxWidth: 608, mx: 'auto', display: 'flex', alignItems: 'center', gap: 1.5 }}>
          {/* En un celular el tiempo va bajo el título: en una línea los tres no caben y el título se partía. */}
          <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: { xs: 'column', sm: 'row' }, alignItems: { xs: 'flex-start', sm: 'center' }, columnGap: 1.5 }}>
            <Typography component="h1" sx={{ fontWeight: 700, fontSize: 20, lineHeight: 1.25, flex: { sm: 1 }, whiteSpace: 'nowrap' }}>Puerta de firma</Typography>
            {dentro && (
              <Typography variant="body2" color={segundos < 120 ? 'error' : 'text.secondary'} sx={{ whiteSpace: 'nowrap' }} aria-live="polite">
                Se cierra en {tiempoRestante(segundos)}
              </Typography>
            )}
          </Box>
          {dentro && (
            <>
              <Button onClick={() => void alTerminar()} disabled={ocupado !== ''} variant={todos ? 'contained' : 'outlined'} disableElevation size="small">
                Terminar
              </Button>
            </>
          )}
        </Box>
      </Box>

      <Box component="main" sx={{ flex: 1, width: '100%', maxWidth: 640, mx: 'auto', px: 2, py: { xs: 2, sm: 3 }, display: 'flex', flexDirection: 'column', gap: 2 }}>
        {fin && (
          <Box sx={{ bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider', borderRadius: 2, p: 2, display: 'flex', flexDirection: 'column', gap: 1 }}>
            <Typography sx={{ fontWeight: 600 }}>{fin.porque}</Typography>
            {fin.borrar.length > 0 ? (
              <>
                <Typography variant="body2">Antes de irse, borre de esta laptop estos archivos (suelen estar en Descargas) y vacíe la papelera:</Typography>
                <Box component="ul" sx={{ m: 0, pl: 2.5, typography: 'body2', wordBreak: 'break-word', '& li': { mb: 0.25 } }}>
                  {fin.borrar.map((n) => <li key={n}>{n}</li>)}
                </Box>
                <Typography variant="body2" color="text.secondary">{filas.some((f) => f.firmado) ? 'Los firmados que subió ya están en Qillqa. ' : ''}Cierre también esta pestaña.</Typography>
              </>
            ) : (
              <Typography variant="body2" color="text.secondary">No se descargó nada en esta laptop. Puede cerrar esta pestaña.</Typography>
            )}
          </Box>
        )}

        {!dentro && (
          <Box component="form" onSubmit={(e) => { e.preventDefault(); if (codigoCompleto(codigo)) void alEntrar() }}
            sx={{ bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider', borderRadius: 2, p: 2, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
            <Typography variant="body2" color="text.secondary">
              Escriba el código que muestra Qillqa en «Sincronizar», «Firmar en otra laptop». Dura unos minutos y sirve solo para los documentos elegidos.
            </Typography>
            <Typography component="label" htmlFor="codigo-puerta" variant="body2" sx={{ fontWeight: 600, mb: -1 }}>Código</Typography>
            <TextField
              id="codigo-puerta" value={codigo} onChange={(e) => { setCodigo(formatearCodigo(e.target.value)); setFallo('') }}
              autoFocus={!fin} autoComplete="off" spellCheck={false} placeholder="XXXX-XXXX-XXXX" error={!!fallo} helperText={fallo || ' '}
              inputProps={{ inputMode: 'text', autoCapitalize: 'characters', autoCorrect: 'off',
                style: { fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace', fontSize: 22, letterSpacing: 2 } }}
            />
            <Button type="submit" variant="contained" disableElevation size="large" disabled={!codigoCompleto(codigo) || ocupado !== ''}>
              Entrar
            </Button>
            {ocupado === 'entrar' && <LinearProgress />}
          </Box>
        )}

        {dentro && (
          <>
            <Box component="ol" sx={{ m: 0, pl: 2.5, typography: 'body2', color: 'text.secondary', '& li': { mb: 0.25 } }}>
              {PASOS.map((p) => <li key={p}>{p}</li>)}
            </Box>
            {fallo && <Alert severity="error">{fallo}</Alert>}
            <input ref={archivo} type="file" accept="application/pdf,.pdf" hidden onChange={(e) => void alSubir(e.target.files)} />
            <Typography variant="body2" sx={{ fontWeight: 600 }}>{avance(filas)}</Typography>
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
              {filas.map((f) => {
                const bajando = ocupado === `bajar:${f.id}`
                const subiendo = ocupado === `subir:${f.id}`
                return (
                  <Box key={f.id} sx={{ bgcolor: 'background.paper', border: '1px solid', borderColor: 'divider', borderRadius: 2, p: 1.5, display: 'flex', flexDirection: 'column', gap: 0.75 }}>
                    <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 1 }}>
                      <Box sx={{ minWidth: 0, flex: 1 }}>
                        <Typography sx={{ fontWeight: 600, fontSize: 16, wordBreak: 'break-word' }}>{f.numero}</Typography>
                        <Typography variant="body2" color="text.secondary" sx={{ wordBreak: 'break-word' }}>{f.asunto}</Typography>
                      </Box>
                      {f.firmado && (
                        <Typography variant="body2" sx={{ display: 'flex', alignItems: 'center', gap: 0.5, color: 'success.main', fontWeight: 600, whiteSpace: 'nowrap' }}>
                          <CheckCircleOutlineIcon fontSize="small" /> Firmado recibido
                        </Typography>
                      )}
                    </Box>
                    {!f.firmado && !f.disponible && (
                      <Typography variant="body2" color="text.secondary">Ya no espera firma: se firmó por otro lado o volvió a edición.</Typography>
                    )}
                    {!f.firmado && f.disponible && (
                      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                        <Button onClick={() => void alBajar(f)} disabled={ocupado !== ''} startIcon={<DownloadOutlinedIcon />}
                          variant={f.bajado ? 'outlined' : 'contained'} disableElevation>
                          {f.bajado ? 'Descargar de nuevo' : 'Descargar PDF'}
                        </Button>
                        <Button onClick={() => elegirFirmado(f)} disabled={ocupado !== ''} startIcon={<UploadFileOutlinedIcon />}
                          variant={f.bajado ? 'contained' : 'outlined'} disableElevation>
                          Subir firmado
                        </Button>
                      </Box>
                    )}
                    {(bajando || subiendo) && <LinearProgress />}
                    {f.aviso && <Alert severity={f.grave ? 'error' : 'info'} sx={{ py: 0 }}>{f.aviso}</Alert>}
                  </Box>
                )
              })}
            </Box>
            {todos && <Alert severity="success">Todo lo de esta puerta ya está firmado. Pulse «Terminar» para cerrarla.</Alert>}
          </>
        )}
      </Box>
    </Box>
  )
}
