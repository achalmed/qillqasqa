/**
 * «06 ENVIAR» CON TODAS LAS VÍAS (2026-10-31). Edison: «no todo se envía por mesa de partes; algunos se envían por
 * WhatsApp, por correo o en físico; esas opciones deben salir justo después de pulsar el botón 06 Enviar».
 *
 * Primero se elige la vía. La mesa de partes abre la de siempre (la pieza `mesa.Dialogo` del anfitrión). WhatsApp y
 * correo arman el mensaje en el servidor (`api/envios.py`): los datos protegidos (el titular, el documento con su
 * número, el destinatario, quien envía y su cargo) salen de los registros y no se escriben; el saludo, la
 * presentación, el propósito, la coordinación y la despedida se ajustan aquí. En físico: el PDF, «Marcar entregado» y,
 * si firmaron un cargo, subirlo.
 *
 * Copiar o abrir WhatsApp no prueba el envío: lo deja «preparado». «Marcar enviado» y «Confirmó la recepción» los
 * declara la persona (confirmación manual); con eso el destinatario queda cubierto y, si ya está todo, el documento pasa
 * a «Enviado» (servicios/envio.py). La captura del mensaje recibido es opcional y se sube como cargo con su medio.
 *
 * 2026-10-31 (Edison): el mensaje se copia con sus negritas (en WhatsApp, `*así*`; para el correo o Word, en HTML), el
 * número de WhatsApp se copia aparte, quien envía elige con qué forma de su nombre firma, y lo que cambia en el
 * formulario (saludo, presentación, coordinación, agradecimiento, despedida, firma) se recuerda en el servidor para
 * los documentos siguientes; «Restablecer» vuelve a la plantilla.
 *
 * 2026-12-11 (Edison: «ya he enviado por correo, ¿en qué momento va a cambiar eso para subir el cargo?»): lo enviado
 * por cuenta propia (el correo de uno, su WhatsApp, en persona) se declara en la primera pantalla, sin armar ningún
 * mensaje: por dónde fue, «Marcar enviado» y, si ya lo hay, «Subir el cargo». Con eso el paso avanza a «Subir cargo».
 *
 * 2026-12-11 (Edison: «enviar un documento por sus diferentes canales y registrar la constancia de recepción de cada
 * uno; no siempre por todos»): cada vía dice en qué va con ese destinatario (enviado, con constancia) y ninguna cierra
 * a las demás: lo enviado por correo puede salir también por WhatsApp y por mesa de partes, cada una con su constancia
 * (`canalesEntrega.ts`). «¿Ya lo envió por su cuenta?» se marca por vía, no una sola vez.
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Dialog from '@mui/material/Dialog'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import Snackbar from '@mui/material/Snackbar'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import CircularProgress from '@mui/material/CircularProgress'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import AccountBalanceOutlinedIcon from '@mui/icons-material/AccountBalanceOutlined'
import ArrowBackIcon from '@mui/icons-material/ArrowBack'
import ContentCopyOutlinedIcon from '@mui/icons-material/ContentCopyOutlined'
import ContentPasteOutlinedIcon from '@mui/icons-material/ContentPasteOutlined'
import DownloadOutlinedIcon from '@mui/icons-material/DownloadOutlined'
import IosShareOutlinedIcon from '@mui/icons-material/IosShareOutlined'
import LocalPrintshopOutlinedIcon from '@mui/icons-material/LocalPrintshopOutlined'
import MailOutlineIcon from '@mui/icons-material/MailOutline'
import WhatsAppIcon from '@mui/icons-material/WhatsApp'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import { mostrarRelacionado } from '../viasDestinatario'
import { PALETA, api, descargarArchivo, descargarBlob, subirArchivo } from '@qillqa/tiqsi'
import { copiarTexto } from './qillqasqa/pegar'
import { copiarTextoConFormato } from './qillqasqa/apoyo'
import { RECORDABLES, difiereDeFabrica, enlaceCorreo, numeroParaCopiar } from '../mensajeEnvio'
import { DialogoMesaDePartes, PegarResultado, hayMesaDePartes } from './qillqasqa/piezas'
import DialogoCargo, { type DatosCargo, type Medio } from './DialogoCargo'
import { EVENTO_ADJUNTOS } from './Adjuntos'
import { canalesDe, estadoDeCanal, type CargoDeCanal } from '../canalesEntrega'
import { avisarCambioDocumentos } from '../canalDocumentos'
import { viva } from '../lecturaViva'

type Via = 'mesa_partes' | 'whatsapp' | 'correo' | 'presencial'
type Estado = 'pendiente' | 'enviado' | 'confirmado'

interface Contacto { numero?: string; correo?: string; etiqueta: string; origen: string }
interface Destino {
  /** El destinatario o una copia (2026-11-12: «Enviar» también envía a las copias, cada una a su mesa de partes). */
  rol?: 'destinatario' | 'copia'
  clave: string
  texto: string
  nombre: string
  cargo: string
  institucion: string
  personas: { id: number; nombre: string }[]
  whatsapp: Contacto[]
  correos: Contacto[]
  mesa_partes: boolean
  canal: string
  institucion_ficha?: { id: number; nombre: string; siglas: string } | null
  /** La vía que ya se usó con este destinatario en un documento anterior, y si por ella respondió (2026-12-13). */
  previa?: { via: Via; respondida: boolean; numero: string; fecha: string; usadas: Partial<Record<Via, number>> } | null
}
interface Plantilla {
  clave: string
  nombre: string
  version: number
  /** Con lo que la cuenta cambió y se recuerda. */
  valores: Record<string, string>
  /** Como viene la plantilla (para «Restablecer»). */
  fabrica: Record<string, string>
  recordada: boolean
}
export interface EnvioRegistrado {
  id: number
  clave: string
  destinatario: string
  via: Via
  via_texto: string
  contacto: string
  estado: Estado
  enviado_por: string
  confirmado_por: string
  enviado_en: string | null
  confirmado_en: string | null
}
interface Preparacion {
  documento: {
    id: number
    tipo: string
    tipo_nombre: string
    numero: string
    numerado: boolean
    asunto: string
    texto: string
    interno: boolean
    pdf: { url: string; nombre: string; firmado: boolean; adjunto_id: number | null; hay?: boolean }
  }
  remitente: { nombre: string; cargo: string }
  /** La forma del nombre con que firma la cuenta y las que puede elegir. */
  firma: string
  firmas: { clave: string; texto: string }[]
  titular: string
  reunion: string
  proposito: string
  finalidad: string
  saludo: string
  destinos: Destino[]
  plantillas: Plantilla[]
  etiquetas: Record<string, string>
  envios: EnvioRegistrado[]
}
interface Parte { t: string; c: '' | 'dato' | 'editable' }
/** `whatsapp` y `html`: el mismo mensaje con los datos en negrita (`*así*` y `<b>`), para copiarlo con formato. */
interface Vista { texto: string; partes: Parte[]; asunto_correo: string; whatsapp: string; html: string }
interface Respuesta { envio: EnvioRegistrado | null; envios: EnvioRegistrado[]; documento_estado: string; envio_automatico: boolean; falta_firmado?: boolean }

const EDITABLES = ['saludo', 'presentacion', 'proposito', 'coordinacion', 'agradecimiento', 'despedida'] as const
const LARGOS = new Set(['proposito', 'coordinacion'])
const OTRO = '__otro__'

const ESTADO_TEXTO: Record<Estado, string> = {
  pendiente: 'Preparado; aún no se marcó enviado.',
  enviado: 'Enviado (lo declaró una persona).',
  confirmado: 'El destinatario confirmó la recepción.',
}

const hora = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString('es-PE', { timeZone: 'America/Lima', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''

/** La vía que conviene primero (2026-12-13, Edison: «la recomendada debe ser la que ya se usó anteriormente y fue
 *  respondida, a menos que manualmente lo cambie»): la que el Directorio fija a mano para la institución; si no fija
 *  ninguna, la que ya dio respuesta con este destinatario; después, la mesa virtual y la que tiene dato. */
function viaSugerida(d: Destino | undefined): Via | '' {
  if (!d) return ''
  if (d.canal === 'virtual') return 'mesa_partes'
  if (d.canal === 'whatsapp' || d.canal === 'correo' || d.canal === 'presencial') return d.canal
  if (d.previa?.respondida) return d.previa.via
  if (d.mesa_partes) return 'mesa_partes'
  if (d.whatsapp.length) return 'whatsapp'
  if (d.correos.length) return 'correo'
  return ''
}

/** El bloque de datos que acompaña al prompt (los protegidos van como referencia: el sistema los pone). */
function datosParaPrompt(p: Preparacion, d: Destino | undefined, plantilla: Plantilla | undefined, valores: Record<string, string>): string {
  const lineas = [
    '---',
    'DATOS DEL DOCUMENTO (los pone el sistema: no los repita en su respuesta)',
    `documento: ${p.documento.numero}`,
    `asunto: ${p.documento.asunto}`,
    `destinatario: ${d?.texto ?? ''}`,
    d?.institucion ? `institucion: ${d.institucion}` : '',
    `titular: ${p.titular}`,
    `quien_envia: ${p.remitente.nombre}${p.remitente.cargo ? ` (${p.remitente.cargo})` : ''}`,
    p.reunion ? `reunion: ${p.reunion}` : 'reunion: sin fecha registrada',
    `finalidad: ${plantilla?.nombre ?? ''}`,
    `proposito_propuesto: ${valores.proposito || p.proposito}`,
    '',
    'TEXTO DEL DOCUMENTO',
    p.documento.texto || '(sin texto en el sistema)',
  ]
  return lineas.filter((l) => l !== '').join('\n')
}

export default function DialogoEnviar({ documentoId, alCerrar, alCambiar: alCambiarDeFuera }: {
  /** null = cerrada. */
  documentoId: number | null
  alCerrar: () => void
  /** Algo cambió en el envío (el documento puede haber pasado a «Enviado»): para recargarlo. */
  alCambiar?: (estadoDocumento: string) => void
}) {
  const tema = useTheme()
  const angosta = useMediaQuery(tema.breakpoints.down('md'))
  const [prep, setPrep] = useState<Preparacion | null>(null)
  const [error, setError] = useState('')
  const [via, setVia] = useState<Via | null>(null)
  const [clave, setClave] = useState('')
  const [finalidad, setFinalidad] = useState('remision')
  const [valores, setValores] = useState<Record<string, string>>({})
  const [firma, setFirma] = useState('')
  // Lo que cambia aquí (un envío declarado, una constancia) mueve también la bandeja del panel de al lado y la de otra
  // pestaña (2026-12-14, Edison: «su estado no se actualiza, tengo que refrescar»).
  const alCambiar = (estadoDocumento: string) => { avisarCambioDocumentos(); alCambiarDeFuera?.(estadoDocumento) }
  // Hay cambios de la persona por recordar (no los que pone la plantilla al abrir o al cambiar de finalidad).
  const porRecordar = useRef(false)
  const [contacto, setContacto] = useState('')
  const [otro, setOtro] = useState('')
  const [vista, setVista] = useState<Vista | null>(null)
  const [ocupado, setOcupado] = useState('')
  const [aviso, setAviso] = useState<{ tipo: 'success' | 'info' | 'error'; texto: string } | null>(null)
  const [mesa, setMesa] = useState(false)
  const [pegar, setPegar] = useState(false)
  const [captura, setCaptura] = useState<File | null>(null)
  // Los cargos ya subidos (con su medio), para decir en cada vía si tiene su constancia.
  const [cargos, setCargos] = useState<(CargoDeCanal & { categoria: string })[]>([])
  // Por dónde se envió lo que ya salió por cuenta propia (la primera pantalla, 2026-12-11).
  // La vía de la que se está marcando el envío o subiendo el cargo desde su tarjeta.
  const [yaVia, setYaVia] = useState<Via>('correo')
  const pdfListo = useRef<File | null>(null)
  const puedeCompartir = typeof navigator !== 'undefined' && typeof navigator.share === 'function'

  // Al abrir: todo lo resuelto en el servidor.
  useEffect(() => {
    setPrep(null)
    setError('')
    setVia(null)
    setVista(null)
    setMesa(false)
    pdfListo.current = null
    if (documentoId == null) return
    let vivo = true
    api<Preparacion>(`/api/documentos/${documentoId}/envio`)
      .then((p) => {
        if (!vivo) return
        setPrep(p)
        setClave(p.destinos[0]?.clave ?? '*')
        setFinalidad(p.finalidad)
        setValores(p.plantillas.find((x) => x.clave === p.finalidad)?.valores ?? {})
        setFirma(p.firma)
        porRecordar.current = false
      })
      .catch((e) => vivo && setError(e instanceof Error ? e.message : 'No se pudo preparar el envío.'))
    return () => { vivo = false }
  }, [documentoId])

  useEffect(() => {
    setCargos([])
    if (documentoId == null) return
    let vivo = true
    const leer = () => {
      // Del servidor, no de la copia del equipo: la constancia recién subida tiene que verse en su vía al instante.
      api<(CargoDeCanal & { categoria: string })[]>(`/api/documentos/${documentoId}/adjuntos`, viva())
        .then((l) => { if (vivo) setCargos((l || []).filter((a) => a.categoria === 'recepcion' || a.categoria === 'recepcion_copia')) })
        .catch(() => {})
    }
    leer()
    window.addEventListener(EVENTO_ADJUNTOS, leer)
    return () => { vivo = false; window.removeEventListener(EVENTO_ADJUNTOS, leer) }
  }, [documentoId])

  const destino = prep?.destinos.find((d) => d.clave === clave) ?? prep?.destinos[0]
  // El Directorio del panel de al lado sigue al destinatario ELEGIDO (2026-12-13, Edison: «puse el botón Enviar pero el
  // Directorio no cambió»): a su ficha si el servidor la reconoció (aunque el documento no guarde su número), o a la de
  // su entidad. Con varios destinatarios, cada uno trae la suya al elegirlo.
  const fichaDestino = destino?.personas.length === 1 ? `/directorio?contacto=${destino.personas[0].id}`
    : destino?.institucion_ficha ? `/directorio?pestana=instituciones&ver=${destino.institucion_ficha.id}` : null
  useEffect(() => { mostrarRelacionado(fichaDestino) }, [fichaDestino])
  // Los canales por los que ya salió hacia ESE destino: sus cargos (los del único destinatario, cualquiera) y sus envíos.
  const canales = useMemo(() => {
    if (!prep || !destino) return []
    const copia = destino.rol === 'copia'
    const unico = !copia && prep.destinos.filter((d) => d.rol !== 'copia').length <= 1
    return canalesDe(
      cargos.filter((c) => c.categoria === (copia ? 'recepcion_copia' : 'recepcion') && (unico || c.etiqueta === destino.clave)),
      prep.envios.filter((e) => e.clave === destino.clave),
    )
  }, [prep, destino, cargos])
  const plantilla = prep?.plantillas.find((p) => p.clave === finalidad)
  const opciones: Contacto[] = via === 'whatsapp' ? destino?.whatsapp ?? [] : via === 'correo' ? destino?.correos ?? [] : []
  const destinoContacto = contacto === OTRO ? otro.trim() : contacto
  const registrado = useMemo(
    () => [...(prep?.envios ?? [])].reverse().find((e) => e.clave === (destino?.clave ?? '') && e.via === via),
    [prep, destino, via],
  )

  // El contacto por omisión: el primero que se conoce (o «otro», para escribirlo).
  useEffect(() => {
    const primero = via === 'whatsapp' ? destino?.whatsapp[0]?.numero : via === 'correo' ? destino?.correos[0]?.correo : ''
    setContacto(primero || (via === 'whatsapp' || via === 'correo' ? OTRO : ''))
    setOtro('')
  }, [via, destino])

  // El mensaje, compuesto en el servidor con los datos protegidos (al cambiar algo, con una pausa breve).
  useEffect(() => {
    if (!prep || documentoId == null || (via !== 'whatsapp' && via !== 'correo')) return
    let vivo = true
    const t = window.setTimeout(() => {
      api<Vista>(`/api/documentos/${documentoId}/envio/vista`, {
        method: 'POST',
        body: JSON.stringify({ destino: destino?.clave ?? '', finalidad, valores, firma }),
      })
        .then((v) => vivo && setVista(v))
        .catch(() => vivo && setVista(null))
    }, 250)
    return () => { vivo = false; window.clearTimeout(t) }
  }, [prep, documentoId, via, destino, finalidad, valores, firma])

  // Lo que la persona cambia se recuerda en el servidor para los documentos siguientes (con una pausa al escribir).
  const conReunion = !!prep?.reunion
  useEffect(() => {
    if (!porRecordar.current || !prep) return
    const t = window.setTimeout(() => {
      porRecordar.current = false
      const recordados = Object.fromEntries(RECORDABLES.map((k) => [k, valores[k] ?? '']))
      api('/api/ajustes/mensajes-envio/cuenta', { method: 'PUT', body: JSON.stringify({ finalidad, valores: recordados, con_reunion: conReunion }) })
        .then(() => setPrep((p) => (p ? {
          ...p,
          plantillas: p.plantillas.map((x) => (x.clave === finalidad
            ? { ...x, valores: { ...x.valores, ...recordados, ...(conReunion ? { coordinacion: x.valores.coordinacion } : {}) }, recordada: difiereDeFabrica(valores, x.fabrica, conReunion) }
            : x)),
        } : p)))
        .catch(() => setAviso({ tipo: 'error', texto: 'No se pudo recordar el cambio; sigue en este mensaje.' }))
    }, 900)
    return () => window.clearTimeout(t)
  }, [prep, valores, finalidad, conReunion])

  const editar = (k: string, texto: string) => {
    if ((RECORDABLES as readonly string[]).includes(k)) porRecordar.current = true
    setValores((v) => ({ ...v, [k]: texto }))
  }

  const cambiarFirma = (clave: string) => {
    setFirma(clave)
    api('/api/ajustes/mensajes-envio/cuenta', { method: 'PUT', body: JSON.stringify({ firma: clave }) })
      .then(() => setPrep((p) => (p ? { ...p, firma: clave, remitente: { ...p.remitente, nombre: p.firmas.find((f) => f.clave === clave)?.texto ?? p.remitente.nombre } } : p)))
      .catch(() => setAviso({ tipo: 'error', texto: 'No se pudo recordar la firma; vale para este mensaje.' }))
  }

  const restablecer = () => {
    if (!plantilla) return
    porRecordar.current = false
    setValores((v) => ({ ...plantilla.fabrica, proposito: v.proposito ?? '' }))
    api('/api/ajustes/mensajes-envio/cuenta', { method: 'PUT', body: JSON.stringify({ finalidad, valores: {} }) })
      .then(() => setPrep((p) => (p ? { ...p, plantillas: p.plantillas.map((x) => (x.clave === finalidad ? { ...x, valores: x.fabrica, recordada: false } : x)) } : p)))
      .catch(() => setAviso({ tipo: 'error', texto: 'No se pudo restablecer.' }))
  }

  // En el celular, el PDF se baja antes para que «Compartir» abra el menú del teléfono al instante.
  useEffect(() => {
    if (!prep || !puedeCompartir || pdfListo.current || !(prep.documento.pdf.firmado || prep.documento.pdf.hay)) return
    descargarBlob(prep.documento.pdf.url)
      .then((b) => { pdfListo.current = new File([b], prep.documento.pdf.nombre || `${prep.documento.numero}.pdf`.replace(/[\\/:*?"<>|]/g, '-'), { type: 'application/pdf' }) })
      .catch(() => {})
  }, [prep, puedeCompartir])

  const cerrar = () => {
    if (ocupado) return
    alCerrar()
  }

  const elegirVia = (v: Via) => {
    if (v === 'mesa_partes') {
      if (!hayMesaDePartes()) {
        setAviso({ tipo: 'info', texto: 'La mesa de partes virtual no está disponible aquí.' })
        return
      }
      setMesa(true)
      return
    }
    setVia(v)
  }

  const cambiarFinalidad = (f: string) => {
    setFinalidad(f)
    const base = prep?.plantillas.find((p) => p.clave === f)?.valores ?? {}
    // Se conserva el propósito; el saludo, el que la persona escribió en este mensaje o el que recuerda esa finalidad.
    porRecordar.current = false
    setValores((v) => ({ ...base, saludo: v.saludo || base.saludo || '', proposito: v.proposito || base.proposito || '' }))
  }

  const aplicarRespuesta = (r: Respuesta, texto: string) => {
    setPrep((p) => (p ? { ...p, envios: r.envios } : p))
    if (r.envio_automatico) {
      setAviso({ tipo: 'success', texto: 'Listo: el documento pasó a «Enviado».' })
      alCambiar(r.documento_estado)
    } else {
      // Como el cargo, el envío declarado cierra el paso cuando el documento tiene su firmado.
      const marcado = r.envio && r.envio.estado !== 'pendiente'
      setAviso({ tipo: 'success', texto: marcado && r.falta_firmado ? `${texto} Pasa a «Enviado» cuando suba el firmado.` : texto })
      alCambiar(r.documento_estado)
    }
  }

  // Registra lo preparado (o lo declara, con `estado`): el servidor vuelve a componer el texto con sus datos.
  const registrar = async (estado: '' | 'enviado' | 'confirmado', texto: string) => {
    if (!prep || !destino || !via || via === 'mesa_partes') return
    setOcupado(estado || 'registrar')
    try {
      const r = await api<Respuesta>(`/api/documentos/${prep.documento.id}/envios`, {
        method: 'POST',
        body: JSON.stringify({ via, destino: destino.clave, finalidad, valores, firma, contacto: destinoContacto, estado }),
      })
      if (estado) aplicarRespuesta(r, texto)
      else setPrep((p) => (p ? { ...p, envios: r.envios } : p))
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo registrar el envío.' })
    } finally {
      setOcupado('')
    }
  }

  // Lo que ya se envió por cuenta propia: se declara enviado por esa vía, sin mensaje que copiar ni abrir.
  const marcarYaEnviado = async (yaVia: Via) => {
    if (!prep || !destino) return
    setYaVia(yaVia)
    setOcupado('ya')
    try {
      const r = await api<Respuesta>(`/api/documentos/${prep.documento.id}/envios`, {
        method: 'POST',
        body: JSON.stringify({ via: yaVia, destino: destino.clave, finalidad, valores, firma, contacto: '', estado: 'enviado' }),
      })
      aplicarRespuesta(r, 'Marcado enviado. Cuando tenga el cargo, súbalo.')
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo marcar enviado.' })
    } finally {
      setOcupado('')
    }
  }

  const declarar = async (estado: Estado | 'anulado', texto: string) => {
    if (!prep) return
    if (!registrado) {
      if (estado === 'enviado' || estado === 'confirmado') await registrar(estado, texto)
      return
    }
    setOcupado(estado)
    try {
      const r = await api<Respuesta>(`/api/documentos/${prep.documento.id}/envios/${registrado.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ estado }),
      })
      aplicarRespuesta(r, texto)
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo guardar.' })
    } finally {
      setOcupado('')
    }
  }

  // Con sus negritas: en WhatsApp con asteriscos; para el correo o Word, en HTML (con el texto plano de respaldo).
  const copiar = async () => {
    if (!vista) return
    try {
      if (via === 'whatsapp') await copiarTexto(vista.whatsapp)
      else await copiarTextoConFormato(vista.html, vista.texto)
      setAviso({ tipo: 'success', texto: 'Mensaje copiado. Cuando lo envíe, márquelo enviado.' })
      void registrar('', '')
    } catch {
      setAviso({ tipo: 'error', texto: 'No se pudo copiar.' })
    }
  }

  const abrirWhatsapp = () => {
    if (!vista) return
    const numero = destinoContacto.replace(/\D/g, '')
    const destinoWa = numero.length === 9 && numero.startsWith('9') ? `51${numero}` : numero
    window.open(`https://wa.me/${destinoWa}?text=${encodeURIComponent(vista.whatsapp)}`, '_blank', 'noopener')
    void registrar('', '')
  }

  const copiarNumero = async () => {
    const numero = numeroParaCopiar(destinoContacto)
    if (!numero) return
    try {
      await copiarTexto(numero)
      setAviso({ tipo: 'success', texto: `Número copiado: ${numero}` })
    } catch {
      setAviso({ tipo: 'error', texto: 'No se pudo copiar.' })
    }
  }

  const abrirCorreo = () => {
    if (!vista) return
    window.location.href = enlaceCorreo(destinoContacto, vista.asunto_correo, vista.texto)
    void registrar('', '')
  }

  const nombrePdf = () => prep?.documento.pdf.nombre || `${prep?.documento.numero ?? 'documento'}.pdf`.replace(/[\\/:*?"<>|]/g, '-')
  const hayPdf = !!prep && (prep.documento.pdf.firmado || prep.documento.pdf.hay !== false)

  const descargar = () => {
    if (!prep) return
    descargarArchivo(prep.documento.pdf.url, nombrePdf()).catch(() => setAviso({ tipo: 'error', texto: 'No se pudo descargar el PDF.' }))
  }

  const compartir = async () => {
    if (!prep) return
    try {
      const archivo = pdfListo.current ?? new File([await descargarBlob(prep.documento.pdf.url)], nombrePdf(), { type: 'application/pdf' })
      const datos: ShareData = { files: [archivo], ...(vista && via !== 'presencial' ? { text: via === 'whatsapp' ? vista.whatsapp : vista.texto } : {}) }
      if (navigator.canShare && !navigator.canShare(datos)) {
        descargar()
        return
      }
      await navigator.share(datos)
      if (via === 'whatsapp' || via === 'correo') void registrar('', '')
    } catch (e) {
      if ((e as Error)?.name !== 'AbortError') setAviso({ tipo: 'error', texto: 'No se pudo compartir el PDF.' })
    }
  }

  const copiarPrompt = async () => {
    if (!prep) return
    setOcupado('prompt')
    try {
      const p = await api<{ texto: string; disponible: boolean; ruta: string }>('/api/pegar/prompt/mensaje-envio')
      if (!p.disponible) throw new Error(`El prompt no está en este equipo. En el vault: ${p.ruta}`)
      await copiarTexto(`${p.texto.trimEnd()}\n\n${datosParaPrompt(prep, destino, plantilla, valores)}`)
      setAviso({ tipo: 'success', texto: 'Prompt copiado con los datos. Péguelo en su IA y traiga la respuesta.' })
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo copiar el prompt.' })
    } finally {
      setOcupado('')
    }
  }

  // La captura (o el cargo firmado en físico) se sube como cargo con su medio: es opcional.
  const elegirCaptura = (de?: Via) => {
    if (de) setYaVia(de)
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = '.pdf,.jpg,.jpeg,.png'
    input.onchange = () => setCaptura(input.files?.[0] ?? null)
    input.click()
  }

  const subirCaptura = async (d: DatosCargo) => {
    if (!prep || !captura) return
    setOcupado('captura')
    try {
      const fd = new FormData()
      fd.append('archivo', captura)
      fd.append('categoria', d.copia ? 'recepcion_copia' : 'recepcion')
      if (d.etiqueta) fd.append('etiqueta', d.etiqueta)
      fd.append('fecha_recepcion', d.fecha_recepcion)
      fd.append('expediente', d.expediente)
      fd.append('medio', d.medio)
      const r = await subirArchivo<{ documento_estado?: string; envio_automatico?: boolean }>(`/api/documentos/${prep.documento.id}/adjuntos`, fd)
      window.dispatchEvent(new Event(EVENTO_ADJUNTOS))
      setCaptura(null)
      setAviso({ tipo: 'success', texto: r?.envio_automatico ? 'Listo: el documento pasó a «Enviado».' : 'Constancia subida.' })
      alCambiar(r?.documento_estado ?? '')
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo subir.' })
    } finally {
      setOcupado('')
    }
  }

  // --- piezas de la pantalla -----------------------------------------------------------------------------------

  /** Lo que se TIENE para una vía con el destinatario elegido (2026-12-13, Edison: «saber rápidamente si cuenta con ese
   *  medio»): el dato del Directorio (el número, el correo, la mesa virtual) o que falta. En físico no depende de un dato. */
  const datoDeVia = (v: Via): { hay: boolean; texto: string } | null => {
    if (!destino) return null
    if (v === 'mesa_partes') return destino.mesa_partes ? { hay: true, texto: 'Mesa virtual' } : { hay: false, texto: 'Sin mesa virtual' }
    if (v === 'whatsapp') return destino.whatsapp.length ? { hay: true, texto: destino.whatsapp[0].numero ?? 'Con celular' } : { hay: false, texto: 'Sin celular' }
    if (v === 'correo') return destino.correos.length ? { hay: true, texto: destino.correos[0].correo ?? 'Con correo' } : { hay: false, texto: 'Sin correo' }
    return null
  }
  const tarjetaVia = (v: Via, titulo: string, detalle: string, icono: JSX.Element, sugerida: boolean, deshabilitada = false) => {
    const dato = datoDeVia(v)
    const antes = destino?.previa?.usadas?.[v] ?? 0
    // Por qué se sugiere: lo fijó el Directorio o por ella ya respondió.
    const motivo = !sugerida ? '' : destino?.canal ? 'sugerida · la del Directorio'
      : 'sugerida'
    // En qué va esta vía con el destinatario elegido; vacía si aún no se usó.
    const usada = estadoDeCanal(canales.find((c) => c.medio === v))
    // Lo ya hecho por esta vía con este destinatario: de ahí salen sus dos acciones (2026-12-13, Edison: «estas dos
    // opciones deben estar dentro de cada medio o canal de envío, no afuera»).
    const marcado = prep?.envios.some((e) => e.clave === (destino?.clave ?? '') && e.via === v && e.estado !== 'pendiente') ?? false
    const constancias = canales.find((c) => c.medio === v)?.cargos ?? []
    const conCargo = constancias.length > 0
    const ultima = constancias[constancias.length - 1]
    return (
    <Box key={v} sx={{ borderRadius: 2.5, border: '1px solid', borderColor: sugerida ? 'text.primary' : 'divider', overflow: 'hidden' }}>
    <ButtonBase onClick={() => elegirVia(v)} disabled={deshabilitada} focusRipple
      sx={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'flex-start', gap: 1.5, p: 1.5, pb: 1, textAlign: 'left', width: '100%',
        opacity: deshabilitada ? 0.5 : 1,
        '&:hover': { bgcolor: PALETA.superficieTenue } }}>
      <Box sx={{ color: 'text.secondary', mt: 0.25 }}>{icono}</Box>
      <Box sx={{ minWidth: 0 }}>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>
          {titulo}{sugerida && <Typography component="span" variant="caption" color="text.secondary" sx={{ ml: 1 }}>{motivo}</Typography>}
        </Typography>
        <Typography variant="caption" color={usada ? 'text.primary' : 'text.secondary'} sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
          {conCargo && <CheckCircleIcon aria-hidden sx={{ fontSize: 14, color: PALETA.exito, flexShrink: 0 }} />}
          {usada || detalle}{constancias.length > 1 ? ` · ${constancias.length} constancias` : ''}
        </Typography>
      </Box>
      {/* A la derecha, en una línea tenue: el dato que hay (punto verde) o que falta (punto hueco), y si ya se usó antes. */}
      {(dato || antes > 0) && (
        <Box sx={{ ml: 'auto', pl: 1, flexShrink: 0, maxWidth: '46%', display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 0.25, textAlign: 'right' }}>
          {dato && (
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.6, minWidth: 0, maxWidth: '100%' }}>
              <Box aria-hidden sx={{ width: 7, height: 7, borderRadius: '50%', flexShrink: 0, bgcolor: dato.hay ? PALETA.exito : 'transparent', boxShadow: dato.hay ? 'none' : `inset 0 0 0 1.5px ${PALETA.textoTenue}` }} />
              <Typography variant="caption" noWrap sx={{ color: dato.hay ? 'text.primary' : 'text.secondary', minWidth: 0 }}>{dato.texto}</Typography>
            </Box>
          )}
          {antes > 0 && <Typography variant="caption" color="text.secondary" noWrap>{antes === 1 ? 'usada 1 vez antes' : `usada ${antes} veces antes`}</Typography>}
        </Box>
      )}
    </ButtonBase>
      {/* Si ya salió por su cuenta: se marca aquí y aquí se sube su cargo. La mesa de partes no se declara: la prueba su cargo. */}
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, pl: 6.5, pr: 1, pb: 0.75, flexWrap: 'wrap' }}>
        {v !== 'mesa_partes' && !marcado && !conCargo && (
          <Button size="small" color="inherit" disabled={!!ocupado || !destino} onClick={() => void marcarYaEnviado(v)}
            sx={{ color: 'text.secondary', fontWeight: 500, minHeight: 28, px: 1 }}>
            {ocupado === 'ya' && yaVia === v ? 'Marcando…' : 'Ya lo envié'}
          </Button>
        )}
        {/* Con su constancia: se abre desde aquí mismo, en cualquier vía (2026-12-14). */}
        {ultima && (
          <Button size="small" color="inherit" startIcon={<DownloadOutlinedIcon sx={{ fontSize: '16px !important' }} />} disabled={!!ocupado}
            onClick={() => void descargarArchivo(`/api/documentos/${documentoId}/adjuntos/${ultima.id}`, ultima.nombre).catch(() => setAviso({ tipo: 'error', texto: 'No se pudo abrir la constancia.' }))}
            sx={{ color: 'text.primary', fontWeight: 600, minHeight: 28, px: 1 }}>
            Ver la constancia
          </Button>
        )}
        <Button size="small" color="inherit" startIcon={<UploadFileIcon sx={{ fontSize: '16px !important' }} />} disabled={!!ocupado} onClick={() => elegirCaptura(v)}
          sx={{ color: marcado && !conCargo ? 'text.primary' : 'text.secondary', fontWeight: marcado && !conCargo ? 600 : 500, minHeight: 28, px: 1 }}>
          {conCargo ? 'Subir otra constancia' : 'Subir el cargo'}
        </Button>
      </Box>
    </Box>
    )
  }

  // Con un destino, solo se dice a quién va; con varios (destinatarios y copias, 2026-11-12), cambiarlo es una acción
  // explícita que rehace el mensaje.
  const hayCopias = !!prep?.destinos.some((d) => d.rol === 'copia')
  const selectorDestino = prep && (prep.destinos.length > 1 ? (
    <TextField select size="small" fullWidth label={hayCopias ? 'A quién se envía' : 'Destinatario'} value={destino?.clave ?? ''} onChange={(e) => setClave(e.target.value)}
      helperText="Al cambiarlo se actualizan el mensaje y el contacto.">
      {prep.destinos.map((d) => (
        <MenuItem key={`${d.rol ?? 'destinatario'}:${d.clave}`} value={d.clave}>
          <Box component="span" sx={{ color: 'text.secondary', mr: 0.75 }}>{d.rol === 'copia' ? 'Con copia' : 'Destinatario'}</Box>{d.texto}
        </MenuItem>
      ))}
    </TextField>
  ) : destino ? (
    <Typography variant="body2"><Box component="span" sx={{ color: 'text.secondary' }}>Para: </Box>
      <Box component="span" sx={{ fontWeight: 600 }}>{destino.texto}</Box>{destino.institucion ? `, ${destino.institucion}` : ''}</Typography>
  ) : null)

  const filaEstado = via && via !== 'mesa_partes' && (
    <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 1, p: 1.25, borderRadius: 2, bgcolor: PALETA.superficieTenue }}>
      <Typography variant="body2" sx={{ flex: '1 1 200px' }}>
        {registrado ? ESTADO_TEXTO[registrado.estado] : 'Sin registrar todavía.'}
        {registrado?.estado === 'enviado' && registrado.enviado_por && (
          <Typography component="span" variant="caption" color="text.secondary"> {registrado.enviado_por}, {hora(registrado.enviado_en)}</Typography>
        )}
        {registrado?.estado === 'confirmado' && registrado.confirmado_por && (
          <Typography component="span" variant="caption" color="text.secondary"> {registrado.confirmado_por}, {hora(registrado.confirmado_en)}</Typography>
        )}
      </Typography>
      {(!registrado || registrado.estado === 'pendiente') && (
        <Button size="small" variant="contained" disableElevation disabled={!!ocupado}
          onClick={() => void declarar('enviado', via === 'presencial' ? 'Marcado entregado.' : 'Marcado enviado.')}>
          {via === 'presencial' ? 'Marcar entregado' : 'Marcar enviado'}
        </Button>
      )}
      {registrado?.estado === 'enviado' && (
        <Button size="small" variant="contained" disableElevation disabled={!!ocupado}
          onClick={() => void declarar('confirmado', 'Recepción confirmada.')}>
          Confirmó la recepción
        </Button>
      )}
      {registrado?.estado === 'confirmado' && (
        <Button size="small" variant="outlined" startIcon={<UploadFileIcon />} disabled={!!ocupado} onClick={() => elegirCaptura()}>
          {via === 'presencial' ? 'Subir el cargo firmado' : 'Subir la captura (opcional)'}
        </Button>
      )}
      {registrado && registrado.estado !== 'pendiente' && (
        <Button size="small" color="inherit" disabled={!!ocupado} onClick={() => void declarar('pendiente', 'Vuelto a pendiente.')}>
          Deshacer
        </Button>
      )}
    </Box>
  )

  const accionesPdf = (
    <>
      <Button size="small" variant="outlined" startIcon={via === 'presencial' ? <LocalPrintshopOutlinedIcon /> : <DownloadOutlinedIcon />}
        disabled={!hayPdf} onClick={descargar}>
        {via === 'presencial' ? 'Descargar para imprimir' : 'Descargar PDF'}
      </Button>
      {puedeCompartir && (
        <Button size="small" variant="outlined" startIcon={<IosShareOutlinedIcon />} disabled={!hayPdf} onClick={() => void compartir()}>
          {via === 'presencial' ? 'Compartir PDF' : 'Compartir PDF y mensaje'}
        </Button>
      )}
    </>
  )

  const pantallaMensaje = prep && destino && (via === 'whatsapp' || via === 'correo') && (
    // Celular primero: a quién y a qué número, luego la vista previa con sus botones y al final lo que se ajusta. En
    // escritorio, dos columnas: a la izquierda lo de antes y los campos; a la derecha, la vista previa.
    <Box sx={{ display: 'grid', gap: angosta ? 2 : 2.5, alignItems: 'start',
      gridTemplateColumns: angosta ? 'minmax(0, 1fr)' : 'minmax(0, 1fr) minmax(0, 1fr)',
      gridTemplateAreas: angosta ? '"cab" "vista" "campos"' : '"cab vista" "campos vista"' }}>
      <Box sx={{ gridArea: 'cab', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        {selectorDestino}
        <Box sx={{ display: 'flex', alignItems: 'flex-start', gap: 0.5 }}>
          <TextField select size="small" fullWidth label={via === 'whatsapp' ? 'Número de WhatsApp' : 'Correo'} value={contacto}
            onChange={(e) => setContacto(e.target.value)}
            helperText={opciones.length ? 'Del Directorio.' : via === 'whatsapp' ? 'Sin celular en el Directorio: escríbalo o elija en WhatsApp.' : 'Sin correo en el Directorio: escríbalo.'}>
            {opciones.map((o) => {
              const v = (via === 'whatsapp' ? o.numero : o.correo) ?? ''
              return <MenuItem key={v} value={v}>{via === 'whatsapp' ? `+${v.slice(0, 2)} ${v.slice(2)}` : v} · {o.etiqueta}</MenuItem>
            })}
            <MenuItem value={OTRO}>Otro…</MenuItem>
          </TextField>
          {via === 'whatsapp' && (
            <Tooltip title="Copiar el número">
              <span>
                <IconButton aria-label="Copiar el número" disabled={!numeroParaCopiar(destinoContacto)} onClick={() => void copiarNumero()} sx={{ mt: 0.25 }}>
                  <ContentCopyOutlinedIcon fontSize="small" />
                </IconButton>
              </span>
            </Tooltip>
          )}
        </Box>
        {contacto === OTRO && (
          <TextField size="small" fullWidth autoFocus label={via === 'whatsapp' ? 'Celular' : 'Correo'} value={otro}
            onChange={(e) => setOtro(e.target.value)} inputProps={{ inputMode: via === 'whatsapp' ? 'tel' : 'email' }} />
        )}
      </Box>
      <Box sx={{ gridArea: 'campos', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 1.5 }}>
        <TextField select size="small" fullWidth label="Finalidad" value={finalidad} onChange={(e) => cambiarFinalidad(e.target.value)}>
          {prep.plantillas.map((p) => <MenuItem key={p.clave} value={p.clave}>{p.nombre}</MenuItem>)}
        </TextField>
        {EDITABLES.map((k) => (
          <TextField key={k} size="small" fullWidth label={prep.etiquetas[k] ?? k} value={valores[k] ?? ''}
            multiline={LARGOS.has(k)} minRows={LARGOS.has(k) ? 2 : undefined}
            placeholder={k === 'saludo' ? `Según la hora: ${prep.saludo}` : k === 'coordinacion' ? 'Opcional' : undefined}
            helperText={k === 'proposito' ? 'Propuesto desde el documento: revíselo.' : k === 'saludo' ? 'Vacío: se pone según la hora al copiar.' : undefined}
            onChange={(e) => editar(k, e.target.value)} />
        ))}
        {prep.firmas.length > 1 && (
          <TextField select size="small" fullWidth label="Firma como" value={firma} onChange={(e) => cambiarFirma(e.target.value)}>
            {prep.firmas.map((f) => <MenuItem key={f.clave} value={f.clave}>{f.texto}</MenuItem>)}
          </TextField>
        )}
        <Typography variant="caption" color="text.secondary">
          Sus cambios se recuerdan para los próximos documentos.
          {plantilla && (plantilla.recordada || difiereDeFabrica(valores, plantilla.fabrica, conReunion)) && (
            <Button size="small" onClick={restablecer} sx={{ ml: 0.5, minWidth: 0, p: 0, verticalAlign: 'baseline', fontSize: 'inherit' }}>Restablecer</Button>
          )}
        </Typography>
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
          <Button size="small" startIcon={<ContentCopyOutlinedIcon fontSize="small" />} disabled={!!ocupado} onClick={() => void copiarPrompt()}>
            Copiar prompt
          </Button>
          <Button size="small" startIcon={<ContentPasteOutlinedIcon fontSize="small" />} onClick={() => setPegar(true)}>
            Pegar respuesta
          </Button>
        </Box>
      </Box>
      <Box sx={{ gridArea: 'vista', minWidth: 0, display: 'flex', flexDirection: 'column', gap: 1.5, position: angosta ? 'static' : 'sticky', top: 0 }}>
        <Typography variant="caption" color="text.secondary">
          Vista previa: en negrita, lo que pone el sistema; se copia con sus negritas.
        </Typography>
        <Box sx={{ p: 1.75, borderRadius: 2.5, bgcolor: PALETA.superficieTenue, whiteSpace: 'pre-wrap', fontSize: 14, lineHeight: 1.55, minHeight: 160 }}>
          {vista
            ? vista.partes.map((p, i) => (
              <Box key={i} component="span" sx={p.c === 'dato' ? { fontWeight: 600 } : undefined}>{p.t}</Box>
            ))
            : <CircularProgress size={18} />}
        </Box>
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
          <Button size="small" variant="contained" disableElevation startIcon={<ContentCopyOutlinedIcon />} disabled={!vista} onClick={() => void copiar()}>
            Copiar mensaje
          </Button>
          {via === 'whatsapp' ? (
            <Button size="small" variant="outlined" startIcon={<WhatsAppIcon />} disabled={!vista} onClick={abrirWhatsapp}>
              Abrir WhatsApp
            </Button>
          ) : (
            <Button size="small" variant="outlined" startIcon={<MailOutlineIcon />} disabled={!vista} onClick={abrirCorreo}>
              Abrir el correo
            </Button>
          )}
          {accionesPdf}
        </Box>
        <Typography variant="caption" color="text.secondary">
          {prep.documento.pdf.firmado ? 'Se adjunta el documento firmado.' : 'Aún no hay firmado: se adjunta el PDF oficial.'}{' '}
          Lo envía {prep.remitente.nombre}{prep.remitente.cargo ? `, ${prep.remitente.cargo}` : ''}.
        </Typography>
        {filaEstado}
      </Box>
    </Box>
  )

  const pantallaFisico = prep && via === 'presencial' && (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1.5 }}>
      {selectorDestino}
      <Typography variant="body2" color="text.secondary">
        Imprima el documento {prep.documento.pdf.firmado ? 'firmado' : 'oficial'}, entréguelo y márquelo; el cargo se sube después.
      </Typography>
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>{accionesPdf}</Box>
      {filaEstado}
    </Box>
  )

  const sugerida = viaSugerida(destino)
  const eleccion = prep && (
    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
      {prep.destinos.length > 1 && selectorDestino}
      {canales.length > 0 && (
        <Typography variant="caption" color="text.secondary">Puede salir por más de una vía: cada una guarda su envío y su constancia.</Typography>
      )}
      {tarjetaVia('mesa_partes', 'Mesa de partes', hayMesaDePartes() ? 'La mesa virtual de la entidad; queda enviado con el cargo.' : 'No disponible aquí.',
        <AccountBalanceOutlinedIcon />, sugerida === 'mesa_partes', !hayMesaDePartes())}
      {tarjetaVia('whatsapp', 'WhatsApp', destino?.whatsapp.length ? 'Mensaje listo para enviar, con el PDF.' : 'Mensaje listo; sin celular en el Directorio.',
        <WhatsAppIcon />, sugerida === 'whatsapp')}
      {tarjetaVia('correo', 'Correo', destino?.correos.length ? 'Mensaje con asunto, para adjuntar el PDF.' : 'Mensaje con asunto; sin correo en el Directorio.',
        <MailOutlineIcon />, sugerida === 'correo')}
      {tarjetaVia('presencial', 'En físico', 'Impreso; se marca entregado y se sube el cargo si lo firman.',
        <LocalPrintshopOutlinedIcon />, sugerida === 'presencial')}
      {prep.envios.length > 0 && (
        <Box sx={{ mt: 1 }}>
          <Typography variant="caption" color="text.secondary">Registrados</Typography>
          {prep.envios.map((e) => (
            <Typography key={e.id} variant="body2" sx={{ display: 'flex', gap: 1, py: 0.25 }}>
              <span style={{ flex: 1, minWidth: 0 }}>{(e.destinatario || 'Destinatario').replace(' — ', ', ')} · {e.via_texto}</span>
              <Typography component="span" variant="caption" color="text.secondary">
                {e.estado === 'confirmado' ? 'recibido' : e.estado === 'enviado' ? 'enviado' : 'preparado'}
              </Typography>
            </Typography>
          ))}
        </Box>
      )}
    </Box>
  )

  const titulo = via === 'whatsapp' ? 'Enviar por WhatsApp' : via === 'correo' ? 'Enviar por correo' : via === 'presencial' ? 'Entregar en físico' : 'Enviar'
  const abierta = documentoId != null && !mesa

  return (
    <>
      <Dialog open={abierta} onClose={cerrar} fullWidth maxWidth={via === 'whatsapp' || via === 'correo' ? 'lg' : 'sm'} fullScreen={angosta}
        scroll="paper">
        <DialogTitle sx={{ display: 'flex', alignItems: 'center', gap: 1, pb: 0.5 }}>
          {via && (
            <Tooltip title="Elegir otra vía">
              <IconButton size="small" onClick={() => setVia(null)} aria-label="Elegir otra vía"><ArrowBackIcon fontSize="small" /></IconButton>
            </Tooltip>
          )}
          <Box sx={{ minWidth: 0 }}>
            <Box>{titulo}</Box>
            {prep && <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }} noWrap>{prep.documento.numero}</Typography>}
          </Box>
        </DialogTitle>
        <DialogContent sx={{ pt: '8px !important' }}>
          {error && <Alert severity="error">{error}</Alert>}
          {!error && !prep && <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}><CircularProgress size={24} /></Box>}
          {prep && !prep.documento.numerado && <Alert severity="info">Primero genere el número oficial.</Alert>}
          {prep && prep.documento.numerado && (via ? (pantallaMensaje || pantallaFisico) : eleccion)}
        </DialogContent>
      </Dialog>
      {documentoId != null && (
        <DialogoMesaDePartes documentoId={mesa ? documentoId : null} alCerrar={() => { setMesa(false); alCerrar() }} alVolver={() => setMesa(false)} />
      )}
      <Dialog open={pegar} onClose={() => setPegar(false)} fullWidth maxWidth="md" fullScreen={angosta} scroll="paper">
        <DialogTitle>Pegar la respuesta de la IA</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
            Pegue el bloque «tipo: mensaje-envio»; número, destinatario y remitente no cambian.
          </Typography>
          {pegar && (
            <PegarResultado
              ruta="/api/pegar/interpretar"
              tipos={['mensaje-envio']}
              cuerpoExtra={{ tipos: ['mensaje-envio'] }}
              actual={valores}
              abiertoAlInicio
              etiquetaBoton="Pegar la respuesta de la IA"
              alAplicar={(c) => {
                // Lo que trae la IA es de este documento: no se recuerda.
                porRecordar.current = false
                setValores((v) => {
                  const nuevo = { ...v }
                  for (const k of EDITABLES) if (typeof c[k] === 'string' && (c[k] as string).trim()) nuevo[k] = (c[k] as string).trim()
                  return nuevo
                })
                setPegar(false)
              }}
            />
          )}
        </DialogContent>
      </Dialog>
      {prep && (
        <DialogoCargo documentoId={String(prep.documento.id)} archivo={captura}
          destinatarios={prep.destinos.filter((d) => d.rol !== 'copia').length > 1 ? prep.destinos.filter((d) => d.rol !== 'copia').map((d) => d.clave) : []}
          destinatario={destino?.rol === 'copia' || prep.destinos.filter((d) => d.rol !== 'copia').length > 1 ? destino?.clave ?? '' : ''}
          copia={destino?.rol === 'copia'}
          medioInicial={(via ?? yaVia) as Medio}
          subiendo={ocupado === 'captura'} alSubir={(d) => void subirCaptura(d)} alCancelar={() => setCaptura(null)} />
      )}
      <Snackbar open={aviso !== null} autoHideDuration={6000} onClose={() => setAviso(null)} anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        {aviso ? <Alert severity={aviso.tipo} variant="filled" onClose={() => setAviso(null)} sx={{ maxWidth: 'calc(100vw - 32px)' }}>{aviso.texto}</Alert> : undefined}
      </Snackbar>
    </>
  )
}
