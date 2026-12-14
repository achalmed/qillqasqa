/**
 * SUBIR EL CARGO DE RECEPCIÓN, en su ventanita (2026-10-26, Edison: «el expediente no debe estar en el seguimiento;
 * debe pedírmelo cuando suba el cargo de recepción, en una ventanita como la de adjuntos, con la información que el
 * sistema procesa sola, como su nombre, que no hay que escribir»).
 *
 * A la izquierda, lo que el sistema ya sabe y lo que leyó del cargo: el nombre (lo pone el sistema: «CR-…»), el
 * destinatario en un oficio múltiple, la FECHA en que la entidad lo recibió (de ahí corre el plazo de respuesta; antes
 * corría desde el día en que se subía) y el n.º de EXPEDIENTE que la entidad le dio. Las dos últimas se leen del PDF
 * (POST …/adjuntos/leer-cargo) y solo se revisan; de un escaneo sin texto se escriben. A la derecha, el cargo tal cual,
 * sin subirlo todavía. Nada se sube hasta «Subir el cargo».
 *
 * POR DÓNDE se entregó (2026-10-26, Edison: «otros no tienen número de cargo porque se envían por correo, WhatsApp o
 * en persona»): solo la mesa de partes da un n.º de expediente, y ese recuadro se resalta porque con él se sigue el
 * trámite en la entidad. Lo leído se toma solo de lo que el cargo AGREGA al documento (el sello): lo que ya decía el
 * oficio —la fecha, el expediente de su referencia— no es del cargo.
 *
 * DE QUIÉN ES (2026-11-12, Edison: «al subir el cargo del destinatario principal no me preguntó su código; a la copia,
 * sí; fue raro y confuso»): una sola lista con el destinatario y cada copia (GET …/destinos); el cargo de una copia sube
 * como `recepcion_copia` desde cualquier lugar (la bandeja, «Enviar», los archivos del trámite), y el n.º de expediente se
 * pide en toda entrega por mesa de partes, del destinatario o de una copia: cada uno guarda el suyo. Si el texto del cargo
 * nombra la entidad de otro destino (`destino` de leer-cargo), se elige ese y se dice.
 */
import { useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import AutoAwesomeOutlinedIcon from '@mui/icons-material/AutoAwesomeOutlined'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import AccountBalanceOutlinedIcon from '@mui/icons-material/AccountBalanceOutlined'
import MailOutlineIcon from '@mui/icons-material/MailOutline'
import WhatsAppIcon from '@mui/icons-material/WhatsApp'
import PersonOutlineIcon from '@mui/icons-material/PersonOutline'
import { PALETA, api, subirArchivo } from '@qillqa/tiqsi'
import { pdfEnLinea } from '@qillqa/tiqsi/estilo'
import { VisorIncrustado, hayVisorIncrustado } from './qillqasqa/piezas'

export type Medio = 'mesa_partes' | 'correo' | 'whatsapp' | 'presencial'

export interface DatosCargo {
  etiqueta: string
  fecha_recepcion: string
  expediente: string
  medio: Medio
  /** El cargo es de una copia: sube como `recepcion_copia` (2026-11-12). */
  copia: boolean
}

interface Opcion { clave: string; rol: 'destinatario' | 'copia' }
const llave = (o: Opcion) => `${o.rol}:${o.clave}`

/** Por dónde se entregó, y qué prueba es el cargo en cada caso (backend: servicios/adjuntos.py MEDIOS). */
export const MEDIOS: { valor: Medio; texto: string; icono: JSX.Element; fecha: string }[] = [
  { valor: 'mesa_partes', texto: 'Mesa de partes', icono: <AccountBalanceOutlinedIcon fontSize="small" />, fecha: 'La del sello de la entidad.' },
  { valor: 'correo', texto: 'Correo', icono: <MailOutlineIcon fontSize="small" />, fecha: 'La del correo enviado.' },
  { valor: 'whatsapp', texto: 'WhatsApp', icono: <WhatsAppIcon fontSize="small" />, fecha: 'La del mensaje entregado.' },
  { valor: 'presencial', texto: 'En persona', icono: <PersonOutlineIcon fontSize="small" />, fecha: 'La de la firma de recibido.' },
]

/** «por correo», «en mesa de partes»… para la fila del cargo; '' si no se dijo. */
export const textoMedio = (m?: string) =>
  ({ mesa_partes: 'en mesa de partes', correo: 'por correo', whatsapp: 'por WhatsApp', presencial: 'en persona' } as Record<string, string>)[m ?? ''] ?? ''

const esPdf = (f: File) => f.type === 'application/pdf' || /\.pdf$/i.test(f.name)
const esImagen = (f: File) => f.type.startsWith('image/') || /\.(jpe?g|png)$/i.test(f.name)
const hoy = () => new Date().toLocaleDateString('en-CA', { timeZone: 'America/Lima' })

export default function DialogoCargo({ documentoId, archivo, destinatarios, destinatario, subiendo, alSubir, alCancelar, medioInicial = 'mesa_partes', copia = false }: {
  documentoId: string
  /** El cargo recién elegido; null = cerrada. */
  archivo: File | null
  /** Los destinatarios del documento: con más de uno se elige a cuál corresponde este cargo. */
  destinatarios: string[]
  /** El destinatario propuesto (el de la fila, o el primero sin cargo). */
  destinatario: string
  subiendo: boolean
  alSubir: (datos: DatosCargo) => void
  alCancelar: () => void
  /** Por dónde se entregó, ya elegido (la ventana «Enviar» abre la captura de WhatsApp o el cargo en físico). */
  medioInicial?: Medio
  /** El cargo de una persona con copia (2026-11-08): `destinatario` es la copia; su n.º de expediente no es el del
   *  trámite (ese lo da la entidad destinataria), así que no se pide. */
  copia?: boolean
}) {
  const tema = useTheme()
  const angosta = useMediaQuery(tema.breakpoints.down('md'))
  const [url, setUrl] = useState('')
  const [leyendo, setLeyendo] = useState(false)
  const [leido, setLeido] = useState({ expediente: false, fecha: false })
  const [fecha, setFecha] = useState('')
  const [expediente, setExpediente] = useState('')
  const [medio, setMedio] = useState<Medio>('mesa_partes')
  const [opciones, setOpciones] = useState<Opcion[]>([])
  const [eleccion, setEleccion] = useState('')
  const [sugerido, setSugerido] = useState('')

  // Los destinos del documento (el destinatario y cada copia), con lo que trae quien abre la ventana como respaldo.
  useEffect(() => {
    if (!archivo) return
    const respaldo: Opcion[] = [
      ...destinatarios.map((clave) => ({ clave, rol: 'destinatario' as const })),
      ...(copia && destinatario ? [{ clave: destinatario, rol: 'copia' as const }] : []),
    ]
    // La que trae quien abre la ventana; si no dice, el primer destinatario.
    const inicial = (lista: Opcion[]) => {
      const rol = copia ? 'copia' : 'destinatario'
      const propia = lista.find((o) => o.rol === rol && o.clave === destinatario)
      const primera = lista.find((o) => o.rol === 'destinatario')
      return propia ? llave(propia) : copia ? `copia:${destinatario}` : primera ? llave(primera) : 'x:'
    }
    setOpciones(respaldo)
    setEleccion(inicial(respaldo))
    setSugerido('')
    let vivo = true
    api<{ destinos: (Opcion & { devuelve_cargo?: boolean })[] }>(`/api/documentos/${documentoId}/destinos`)
      .then((r) => {
        if (!vivo) return
        // Quien no devuelve cargo (el Oficial Mayor, la Mesa Directiva) no se ofrece (2026-12-11); la copia de la fila
        // que abrió la ventana, siempre.
        const lista = r.destinos
          .filter((d) => d.devuelve_cargo !== false || (copia && d.rol === 'copia' && d.clave === destinatario))
          .map((d) => ({ clave: d.clave, rol: d.rol }))
        if (!lista.length) return
        setOpciones(lista)
        setEleccion((e) => (lista.some((o) => llave(o) === e) ? e : inicial(lista)))
      })
      .catch(() => {})
    return () => { vivo = false }
  }, [archivo, documentoId, destinatario, copia, destinatarios.join('\n')])

  useEffect(() => {
    setFecha('')
    setExpediente('')
    setMedio(medioInicial)
    setLeido({ expediente: false, fecha: false })
    if (!archivo) {
      setUrl('')
      return
    }
    const u = URL.createObjectURL(archivo)
    setUrl(u)
    // Lo que dice el cargo: la fecha de recepción y el expediente (solo de un PDF con texto).
    let vivo = true
    if (esPdf(archivo)) {
      setLeyendo(true)
      const fd = new FormData()
      fd.append('archivo', archivo)
      subirArchivo<{ expediente: string; fecha_recepcion: string; destino?: Opcion | null }>(`/api/documentos/${documentoId}/adjuntos/leer-cargo`, fd)
        .then((r) => {
          if (!vivo || !r) return
          if (r.fecha_recepcion) setFecha(r.fecha_recepcion)
          if (r.expediente) setExpediente(r.expediente)
          setLeido({ expediente: !!r.expediente, fecha: !!r.fecha_recepcion })
          // El cargo nombra la entidad de un destino: se elige ese y se dice (puede cambiarse).
          if (r.destino) {
            const k = llave(r.destino)
            setEleccion((e) => {
              const quien = r.destino!.rol === 'copia' ? `la copia a ${r.destino!.clave}` : r.destino!.clave
              if (e !== k) setSugerido(`Este cargo nombra la entidad de ${quien}: se le asignó. Cámbielo si no es así.`)
              return k
            })
          }
        })
        .catch(() => {})
        .finally(() => { if (vivo) setLeyendo(false) })
    }
    return () => {
      vivo = false
      URL.revokeObjectURL(u)
    }
  }, [archivo, destinatario, documentoId, medioInicial])
  if (!archivo) return null

  const pdf = esPdf(archivo)
  const imagen = esImagen(archivo)
  const conVista = !angosta && (imagen || (pdf && pdfEnLinea()))
  const futura = fecha > hoy()
  const listo = !!fecha && !futura && !subiendo && !leyendo
  const porMesa = medio === 'mesa_partes'
  // El n.º de expediente se pide en toda entrega por mesa de partes, del destinatario o de una copia (2026-11-12).
  const pideExpediente = porMesa
  const [rolElegido, ...resto] = eleccion.split(':')
  const claveElegida = resto.join(':')
  const esCopia = rolElegido === 'copia'
  const principales = opciones.filter((o) => o.rol === 'destinatario')
  // El único destinatario sube sin etiqueta, como siempre (cualquier cargo es el suyo); los demás, con su nombre.
  const etiquetaFinal = esCopia || (rolElegido === 'destinatario' && principales.length > 1) ? claveElegida : ''
  const subir = () => {
    if (listo) alSubir({ etiqueta: etiquetaFinal, fecha_recepcion: fecha, expediente: pideExpediente ? expediente.trim() : '', medio, copia: esCopia })
  }

  const ayudaLeida = (si: boolean, sino: string) => (leyendo ? 'Leyendo el cargo…' : si ? 'Leído del sello del cargo; compruébelo.' : sino)
  // En la computadora, el visor de una sola barra (2026-12-11): buscar, hoja, zoom y girar sobre el PDF o la foto, sin la
  // barra propia del lector del navegador. Sin anfitrión, lo de antes.
  const vista = conVista && hayVisorIncrustado() ? (
    <VisorIncrustado url={url} nombre={archivo.name} sx={{ borderRadius: 2 }} />
  ) : imagen ? (
    <Box sx={{ flex: 1, minHeight: 0, overflow: 'auto', display: 'flex', justifyContent: 'center', alignItems: 'flex-start', p: 1, bgcolor: PALETA.superficieMedia, borderRadius: 2 }}>
      <Box component="img" src={url} alt={archivo.name} sx={{ maxWidth: '100%', height: 'auto' }} />
    </Box>
  ) : !pdf || !pdfEnLinea() ? (
    // En el celular el PDF no se muestra dentro de la página (ni otro formato en ninguna): basta su nombre.
    <Typography variant="body2" sx={{ p: 1.5, borderRadius: 2, bgcolor: PALETA.superficieTenue }}>{archivo.name}</Typography>
  ) : (
    <Box component="object" data={`${url}#toolbar=0&navpanes=0&pagemode=none`} type="application/pdf" aria-label={`Vista de ${archivo.name}`}
      sx={{ flex: 1, minHeight: 0, width: '100%', border: 'none', borderRadius: 2, bgcolor: PALETA.superficieMedia }} />
  )

  return (
    <Dialog open onClose={subiendo ? undefined : alCancelar} fullWidth maxWidth={conVista ? 'lg' : 'sm'} fullScreen={angosta}
      PaperProps={{ sx: conVista ? { height: 'min(88dvh, 900px)' } : undefined }}>
      <DialogTitle sx={{ pb: 0.5 }}>{esCopia ? 'Cargo de la copia' : 'Cargo de recepción'}</DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: conVista ? 'row' : 'column', gap: 2.5, pt: '8px !important', minHeight: 0 }}>
        <Box sx={{ width: conVista ? 360 : '100%', flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 2 }}>
          <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', p: 1.25, borderRadius: 2, bgcolor: PALETA.superficieTenue }}>
            <AutoAwesomeOutlinedIcon fontSize="small" sx={{ color: 'primary.main', mt: 0.25 }} />
            <Typography variant="body2" color="text.secondary">
              {esCopia
                ? `Copia a ${claveElegida}. Diga por dónde se entregó y cuándo la recibió.`
                : 'Diga por dónde se entregó y cuándo lo recibió la entidad: de esa fecha corre el plazo.'}
            </Typography>
          </Box>
          {opciones.length > 1 && (
            <TextField select size="small" label="¿De quién es este cargo?" value={eleccion} onChange={(e) => { setEleccion(e.target.value); setSugerido('') }}
              helperText={sugerido || 'La entidad que selló este cargo.'} FormHelperTextProps={{ sx: sugerido ? { color: PALETA.avisoOscuro } : undefined }}>
              {opciones.map((o) => (
                <MenuItem key={llave(o)} value={llave(o)}>
                  <Box component="span" sx={{ color: 'text.secondary', mr: 0.75 }}>{o.rol === 'copia' ? 'Con copia' : 'Destinatario'}</Box>{o.clave}
                </MenuItem>
              ))}
              <MenuItem value="x:">Sin destinatario (constancia extra)</MenuItem>
            </TextField>
          )}
          <Box>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 0.5 }}>¿Por dónde se entregó?</Typography>
            <ToggleButtonGroup exclusive size="small" fullWidth value={medio} onChange={(_, v: Medio | null) => v && setMedio(v)}
              sx={{ flexWrap: 'wrap', '& .MuiToggleButton-root': { textTransform: 'none', gap: 0.5, flex: '1 1 45%', py: 0.6 } }}>
              {MEDIOS.map((m) => <ToggleButton key={m.valor} value={m.valor}>{m.icono}{m.texto}</ToggleButton>)}
            </ToggleButtonGroup>
          </Box>
          {/* El n.º de expediente, resaltado: con él se consulta el trámite en la entidad (Edison 2026-10-26). */}
          {pideExpediente && (
            <Box sx={{ p: 1.5, borderRadius: 2, border: '2px solid', borderColor: PALETA.aviso, bgcolor: PALETA.avisoFondo }}>
              <Typography variant="body2" sx={{ fontWeight: 700, color: PALETA.avisoOscuro, mb: 0.25 }}>
                N.º de expediente o de seguimiento
              </Typography>
              <Typography variant="caption" sx={{ display: 'block', color: PALETA.avisoOscuro, mb: 1 }} title="Con él se consulta el trámite y se reclama la respuesta.">
                El que puso la entidad en el sello (expediente, registro, hoja de ruta, CUT).
              </Typography>
              <TextField size="small" fullWidth placeholder="p. ej. 2026-0012345" value={expediente}
                onChange={(e) => setExpediente(e.target.value)} sx={{ bgcolor: 'background.paper', borderRadius: 1 }}
                helperText={ayudaLeida(leido.expediente, expediente.trim() ? '' : 'Si el sello no trae número, déjelo vacío.')} />
            </Box>
          )}
          <TextField size="small" type="date" label={porMesa ? 'Fecha de recepción' : 'Fecha de entrega'} value={fecha}
            onChange={(e) => setFecha(e.target.value)}
            required InputLabelProps={{ shrink: true }} inputProps={{ max: hoy() }} error={futura}
            helperText={futura ? 'Es una fecha futura.' : ayudaLeida(leido.fecha, MEDIOS.find((m) => m.valor === medio)?.fecha ?? '')} />
          {!conVista && vista}
          <Typography variant="caption" color="text.secondary" sx={{ mt: 'auto' }}>
            Archivo elegido: {archivo.name}. Nada se sube hasta «Subir el cargo».
          </Typography>
        </Box>
        {conVista && <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>{vista}</Box>}
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={alCancelar} disabled={subiendo}>Cancelar</Button>
        <Button variant="contained" disableElevation startIcon={<UploadFileIcon />} onClick={subir} disabled={!listo}>
          {subiendo ? 'Subiendo…' : 'Subir el cargo'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
