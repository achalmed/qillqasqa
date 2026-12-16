import { useEffect, useState } from 'react'
import Typography from '@mui/material/Typography'
import Container from '@mui/material/Container'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Paper from '@mui/material/Paper'
import Link from '@mui/material/Link'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import DialogActions from '@mui/material/DialogActions'
import Alert from '@mui/material/Alert'
import AlertTitle from '@mui/material/AlertTitle'
import LinearProgress from '@mui/material/LinearProgress'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import CloudSyncIcon from '@mui/icons-material/CloudSync'
import FolderOpenIcon from '@mui/icons-material/FolderOpen'
import FolderSyncIcon from '@mui/icons-material/DriveFolderUpload'
import DeleteSweepIcon from '@mui/icons-material/DeleteSweep'
import LaptopOutlinedIcon from '@mui/icons-material/LaptopOutlined'
import UsbOutlinedIcon from '@mui/icons-material/UsbOutlined'
import { vaciarRetirados, CARPETA_RETIRADOS, CARPETA_IMPORTADOS, type FirmadoImportado, type ResumenSync } from '../sync/sincronizador'
import { CarpetaNoDisponible, DESTINOS, ORDEN_DESTINOS, elegirCarpeta, leerCarpeta, permisoDado, sincronizarEn, ultimaVez, type Destino } from '../sync/destinos'
import { Marco, confirmar } from '@qillqa/tiqsi'
import { firmadosPorSaber, hayProblemas, partirRuta } from '../sync/pendientes'
import PuertaDeFirma from '../componentes/PuertaDeFirma'

function pesoLegible(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export default function Sincronizar() {
  const soportado = typeof window !== 'undefined' && 'showDirectoryPicker' in window
  // Una carpeta por destino (2026-10-26): la de la laptop y la del USB, cada una con su botón.
  const [carpetas, setCarpetas] = useState<Record<Destino, FileSystemDirectoryHandle | null>>({ laptop: null, usb: null })
  const [sincronizando, setSincronizando] = useState<Destino | null>(null)
  const [prog, setProg] = useState<{ hecho: number; total: number; ruta: string } | null>(null)
  // Qué se hace antes de tener archivos que contar (permiso, carpeta, firmados, lista del servidor; 2026-11-23).
  const [paso, setPaso] = useState('')
  // Qué hacer en el selector cuando se abre para volver a dar el permiso (2026-11-23).
  const [guia, setGuia] = useState('')
  // El resumen dice DÓNDE se copió: la confusión que esto viene a evitar.
  const [resumen, setResumen] = useState<{ destino: Destino; carpeta: string; r: ResumenSync } | null>(null)
  // Firmados «…[R].pdf» hallados en la carpeta e incorporados al sistema (USB del firmador).
  const [firmados, setFirmados] = useState<FirmadoImportado[]>([])
  const [error, setError] = useState('')
  const [vaciando, setVaciando] = useState(false)
  const [ayuda, setAyuda] = useState(false)
  const [ultimas, setUltimas] = useState<Record<Destino, string>>(() => ({ laptop: ultimaVez('laptop'), usb: ultimaVez('usb') }))

  // Borrado DEFINITIVO de lo apartado: lo pide la persona, nunca la
  // sincronización. Se confirma porque es lo único de este flujo que no tiene
  // vuelta atrás.
  const vaciar = async () => {
    const dir = resumen ? carpetas[resumen.destino] : null
    if (!dir) return
    const cuantos = resumen?.r.retirados ?? 0
    if (
      !(await confirmar(
        `Se van a borrar definitivamente ${cuantos} archivo(s) de «${CARPETA_RETIRADOS}» ` +
          '(versiones anteriores que el sistema ya reemplazó). Esta acción no se puede deshacer.',
        { titulo: 'Vaciar lo apartado', aceptar: 'Borrar', peligro: true },
      ))
    ) {
      return
    }
    setVaciando(true)
    try {
      await vaciarRetirados(dir)
      setResumen((x) => (x ? { ...x, r: { ...x.r, retirados: 0, carpetas: 0 } } : x))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo vaciar la carpeta.')
    } finally {
      setVaciando(false)
    }
  }

  // Recupera las carpetas elegidas antes (mismo origen); si el enlace cambió,
  // se reeligen y el índice de cada carpeta evita re-descargas.
  useEffect(() => {
    void Promise.all(ORDEN_DESTINOS.map(leerCarpeta)).then(([laptop, usb]) => setCarpetas({ laptop, usb }))
  }, [])

  const correr = async (d: Destino, dir: FileSystemDirectoryHandle, aFondo = false) => {
    setError('')
    setResumen(null)
    setFirmados([])
    try {
      setSincronizando(d)
      setProg({ hecho: 0, total: 0, ruta: '' })
      setPaso('')
      const { resumen: r, firmados: f } = await sincronizarEn(d, dir, (hecho, total, ruta) => setProg({ hecho, total, ruta }), setPaso, { aFondo: aFondo || undefined })
      setFirmados(f)
      setResumen({ destino: d, carpeta: dir.name, r })
      setUltimas((u) => ({ ...u, [d]: ultimaVez(d) }))
    } catch (e) {
      // Una carpeta movida o un permiso revocado a media copia: se dice cuál y qué hacer (la carpeta se conserva:
      // con el USB, casi siempre basta conectarlo).
      const nombre = (e as DOMException)?.name
      setError(e instanceof CarpetaNoDisponible || !(nombre === 'NotFoundError' || nombre === 'NotAllowedError')
        ? (e instanceof Error ? e.message : 'Error al sincronizar.')
        : DESTINOS[d].noEsta(dir.name))
    } finally {
      setSincronizando(null)
      setProg(null)
      setPaso('')
    }
  }

  const elegir = async (d: Destino, inicio: FileSystemDirectoryHandle | null = null, aFondo = false) => {
    setError('')
    try {
      const dir = await elegirCarpeta(d, carpetas[d === 'laptop' ? 'usb' : 'laptop'], inicio)
      setGuia('')
      if (!dir) return
      setCarpetas((c) => ({ ...c, [d]: dir }))
      await correr(d, dir, aFondo)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo abrir la carpeta.')
    } finally {
      setGuia('')
    }
  }

  // EL BOTÓN DE SINCRONIZAR SIN EL AVISO DE CHROME (2026-11-23). Sin permiso, Chrome lo pide con un aviso propio que en
  // la laptop de la secretaria nunca apareció: la pantalla quedaba «Esperando el permiso…». Elegir la carpeta en el
  // selector lo concede ahí mismo, así que, sin permiso, se abre el selector ya parado en la carpeta de siempre.
  const sincronizarBoton = async (d: Destino, dir: FileSystemDirectoryHandle, aFondo = false) => {
    if (await permisoDado(dir)) return correr(d, dir, aFondo)
    setGuia(`Chrome pide confirmar la carpeta «${dir.name}»: en la ventana que se abre, pulse «Seleccionar carpeta» y luego acepte que Qillqa vea y edite los archivos.`)
    await elegir(d, dir, aFondo)
  }

  const pct = prog && prog.total ? Math.round((prog.hecho / prog.total) * 100) : 0

  return (
    // Sincronizar es una opción de Gestión documental (navegacion.ts): el
    // Marco da la barra, la franja de opciones y la vuelta a la bandeja.
    <Marco modulo="documentos">
      <Container maxWidth="md" sx={{ mt: { xs: 2, sm: 4 }, mb: 6, px: { xs: 1.5, sm: 3 } }}>
        <Typography component="h2" sx={{ display: 'flex', alignItems: 'center', gap: 1, fontWeight: 600, fontSize: { xs: 16, sm: 20 }, mb: 1.5 }}>
          <CloudSyncIcon color="primary" /> Sincronizar documentos
        </Typography>
        {!soportado ? (
          <>
          <Alert severity="warning" sx={{ mb: 2 }}>
            <AlertTitle>Este navegador no puede guardar en carpetas</AlertTitle>
            Funciona en <strong>Chrome</strong> o <strong>Edge</strong> de una computadora; ábralo allí para sincronizar.
          </Alert>
          <PuertaDeFirma />
          </>
        ) : (
          <>
            {/* Revisión 9.7 (2026-10-12): dos líneas directas; el detalle, en «Cómo funciona». */}
            <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
              Copia los PDF, firmados, adjuntos y recibidos a la laptop o al USB; cada vez baja solo lo nuevo.{' '}
              <Link component="button" type="button" variant="body2" onClick={() => setAyuda(true)} sx={{ verticalAlign: 'baseline' }}>
                Cómo funciona
              </Link>
            </Typography>
            <Dialog open={ayuda} onClose={() => setAyuda(false)} maxWidth="sm" fullWidth>
              <DialogTitle>Cómo funciona</DialogTitle>
              <DialogContent>
                {/* Revisión 2026-10-12 («mensajes breves»): una línea por idea. */}
                <Box component="ul" sx={{ m: 0, pl: 2.5, '& li': { mb: 0.75 }, typography: 'body2' }}>
                  <li>La laptop y el USB tienen cada uno su carpeta; el botón dice a cuál se copia.</li>
                  <li>En la carpeta se crean Oficios, Cartas, Informes…, cada una con sus documentos, y Recibidos, por mes.</li>
                  <li>Bajan solo PDF, cargos, firmados, adjuntos y recibidos; nada interno.</li>
                  <li>Sin conexión, la bandeja, el editor y Recibidos abren el PDF de la carpeta de la laptop, sin guardarlo otra vez en el navegador.</li>
                  <li>El navegador pide autorizar la carpeta una vez por sesión.</li>
                  <li>Copia solo lo que cambió desde la última vez, así que con dos documentos nuevos termina en segundos.</li>
                  <li>Una vez por semana comprueba archivo por archivo que no falte nada; «Revisar todo» lo hace cuando usted quiera.</li>
                  <li>Si un archivo cambia de nombre, la copia vieja pasa a <code>{CARPETA_RETIRADOS}</code>; lo demás no se toca.</li>
                  <li>Los firmados <code>…[R].pdf</code> que deje en la carpeta se incorporan solos.</li>
                  <li>Sincronice antes de firmar: si el documento cambió, el firmado del PDF anterior no entra y se aparta.</li>
                  <li>Para firmar en una laptop sin Qillqa, «Firmar en otra laptop» abre una puerta temporal con un código, sin USB.</li>
                </Box>
              </DialogContent>
              <DialogActions>
                <Button onClick={() => setAyuda(false)}>Entendido</Button>
              </DialogActions>
            </Dialog>

            {/* Dos destinos, cada uno con su carpeta y su botón (2026-10-26): quien sincroniza ve dónde copia. En el
                celular, uno bajo otro; en pantallas anchas, lado a lado. */}
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 1.5, mb: 2 }}>
              {ORDEN_DESTINOS.map((d) => {
                const dir = carpetas[d]
                const Icono = d === 'laptop' ? LaptopOutlinedIcon : UsbOutlinedIcon
                return (
                  <Paper key={d} variant="outlined" sx={{ p: 2, display: 'flex', flexDirection: 'column', gap: 1, borderRadius: 2 }}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <Icono fontSize="small" color="action" />
                      <Typography sx={{ fontWeight: 600, fontSize: 16 }}>{DESTINOS[d].titulo}</Typography>
                    </Box>
                    <Typography variant="body2" color="text.secondary">{DESTINOS[d].ayuda}</Typography>
                    <Typography variant="body2" sx={{ display: 'flex', alignItems: 'center', gap: 0.75, minWidth: 0 }}>
                      <FolderOpenIcon fontSize="small" color={dir ? 'primary' : 'disabled'} />
                      <Box component="span" sx={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {dir ? <>Carpeta: <b>{dir.name}</b></> : 'Sin carpeta elegida'}
                      </Box>
                    </Typography>
                    {dir && (
                      <Typography variant="caption" color="text.secondary">
                        {ultimas[d] ? `Última vez: ${new Date(ultimas[d]).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' })}` : 'Aún no se sincronizó aquí'}
                      </Typography>
                    )}
                    <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mt: 'auto', pt: 0.5 }}>
                      {dir ? (
                        <>
                          <Button variant="contained" disableElevation startIcon={<CloudSyncIcon />} onClick={() => void sincronizarBoton(d, dir)} disabled={sincronizando !== null}>
                            {DESTINOS[d].boton}
                          </Button>
                          <Button onClick={() => void elegir(d)} disabled={sincronizando !== null}>Cambiar carpeta</Button>
                          {/* La comprobación archivo por archivo, cuando alguien sospecha que falta algo. Sola se
                              hace cada semana; sincronizar normalmente se fía del índice de la carpeta (2026-12-07). */}
                          <Button onClick={() => void sincronizarBoton(d, dir, true)} disabled={sincronizando !== null}>Revisar todo</Button>
                        </>
                      ) : (
                        <Button variant="outlined" startIcon={<FolderSyncIcon />} onClick={() => void elegir(d)} disabled={sincronizando !== null}>
                          {DESTINOS[d].elegir}
                        </Button>
                      )}
                    </Box>
                  </Paper>
                )
              })}
            </Box>

            <PuertaDeFirma />

            {guia && (
              <Alert severity="info" sx={{ mb: 2 }}>
                {guia}
              </Alert>
            )}

            {sincronizando && prog && (
              <Paper variant="outlined" sx={{ p: 2, mb: 2 }}>
                <Typography variant="body2" sx={{ mb: 1 }}>
                  {prog.total === 0
                    ? paso || 'Revisando…'
                    : `Copiando ${DESTINOS[sincronizando].en}${carpetas[sincronizando] ? ` «${carpetas[sincronizando]!.name}»` : ''}: ${prog.hecho} de ${prog.total} archivo${prog.total === 1 ? '' : 's'}`}
                </Typography>
                <LinearProgress variant={prog.total ? 'determinate' : 'indeterminate'} value={pct} sx={{ mb: 1, height: 8, borderRadius: 1 }} />
                <Typography variant="caption" color="text.secondary" sx={{ wordBreak: 'break-all' }}>
                  {prog.ruta}
                </Typography>
              </Paper>
            )}

            {resumen && !sincronizando && (
              <Alert severity={resumen.r.errores ? 'warning' : 'success'} sx={{ mb: 2 }}>
                <AlertTitle>
                  {resumen.r.bajados + resumen.r.actualizados === 0 && !resumen.r.errores
                    ? `Ya estaba todo al día ${DESTINOS[resumen.destino].en}, carpeta «${resumen.carpeta}»`
                    : `Copiado ${DESTINOS[resumen.destino].en}, carpeta «${resumen.carpeta}»`}
                </AlertTitle>
                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap', mt: 0.5 }}>
                  <Chip size="small" color="success" label={`${resumen.r.bajados} nuevos`} />
                  <Chip size="small" color="info" label={`${resumen.r.actualizados} actualizados`} />
                  <Chip size="small" label={`${resumen.r.alDia} ya al día`} />
                  {resumen.r.errores > 0 && (
                    <Chip size="small" color="error" label={`${resumen.r.errores} sin copiar`} />
                  )}
                  {resumen.r.retirados > 0 && (
                    <Chip
                      size="small"
                      color="warning"
                      variant="outlined"
                      label={`${resumen.r.retirados} versiones anteriores apartadas`}
                    />
                  )}
                  {resumen.r.carpetas > 0 && (
                    <Chip size="small" color="warning" variant="outlined"
                      label={`${resumen.r.carpetas} carpeta${resumen.r.carpetas === 1 ? '' : 's'} con nombre anterior apartada${resumen.r.carpetas === 1 ? '' : 's'}`} />
                  )}
                  <Chip size="small" variant="outlined" label={`descargado: ${pesoLegible(resumen.r.bytes)}`} />
                  {resumen.r.revisado && <Chip size="small" variant="outlined" label="revisado archivo por archivo" />}
                </Stack>
                {/* Cuál no se copió y por qué (2026-12-11): el archivo de antes sigue en la carpeta y no es el vigente. */}
                {resumen.r.fallos.map((f) => (
                  <Typography key={f.ruta} variant="body2" sx={{ mt: 1, wordBreak: 'break-word' }}>
                    <b>{partirRuta(f.ruta).nombre}</b>: {f.motivo}.
                  </Typography>
                ))}
                {(resumen.r.retirados > 0 || resumen.r.carpetas > 0) && (
                  <Box sx={{ mt: 1.5 }}>
                    <Typography variant="body2" sx={{ mb: 1 }}>
                      Se apartaron {resumen.r.carpetas > 0 ? `${resumen.r.carpetas} carpeta(s) y ` : ''}{resumen.r.retirados} archivo(s)
                      que el sistema ya no reconoce (copias con el nombre anterior, de un documento que cambió de fecha,
                      asunto o número) en la carpeta{' '}
                      <b>{CARPETA_RETIRADOS}</b>, dentro de la carpeta que eligió. No se borró
                      nada: revíselos si quiere y vacíelos cuando esté conforme.
                    </Typography>
                    <Button
                      size="small"
                      color="warning"
                      variant="outlined"
                      startIcon={<DeleteSweepIcon />}
                      disabled={vaciando}
                      onClick={() => void vaciar()}
                    >
                      {vaciando ? 'Vaciando…' : 'Vaciar definitivamente'}
                    </Button>
                  </Box>
                )}
              </Alert>
            )}

            {firmados.length > 0 && !sincronizando && (() => {
              // Lo que la persona tiene que saber: lo que no se pudo incorporar, lo que se quitó de Qillqa a
              // propósito y lo que se mandó pero sigue en la carpeta (2026-12-03).
              const porSaber = firmadosPorSaber(firmados)
              const retirados = firmados.filter((f) => f.estado === 'retirado').length
              const anteriores = firmados.filter((f) => f.estado === 'anterior').length
              const porRevisar = firmados.filter((f) => f.estado === 'pendiente' || f.estado === 'error').length
              return (
              <Alert severity={hayProblemas([], firmados) || porSaber.some((f) => f.estado === 'retirado') ? 'warning' : 'success'} sx={{ mb: 2 }}>
                <AlertTitle>Firmados encontrados en la carpeta</AlertTitle>
                <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap', mb: 1 }}>
                  <Chip size="small" color="success" label={`${firmados.filter((f) => f.estado === 'incorporado').length} incorporados`} />
                  {firmados.some((f) => f.estado === 'ya_estaba') && <Chip size="small" label={`${firmados.filter((f) => f.estado === 'ya_estaba').length} ya estaban`} />}
                  {retirados > 0 && <Chip size="small" label={`${retirados} se habían eliminado`} />}
                  {anteriores > 0 && <Chip size="small" color="warning" label={`${anteriores} de una versión anterior`} />}
                  {porRevisar > 0 && <Chip size="small" color="warning" label={`${porRevisar} por revisar`} />}
                </Stack>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
                  Los incorporados se apartaron a <b>{CARPETA_IMPORTADOS}</b> (el sistema baja su copia con el nombre oficial FIRM-…) y los de una versión anterior, a <b>{CARPETA_RETIRADOS}</b>. Los demás siguen donde estaban:
                </Typography>
                {porSaber.map((f) => (
                  <Typography key={f.ruta} variant="body2" sx={{ mt: 0.5, wordBreak: 'break-all' }}>
                    <b>{f.ruta}</b>{f.motivos?.length ? `: ${f.motivos.join(' ')}` : ''}
                  </Typography>
                ))}
              </Alert>
              )
            })()}

            {error && (
              <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError('')}>
                {error}
              </Alert>
            )}

          </>
        )}
      </Container>
    </Marco>
  )
}
